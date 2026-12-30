"""Validated command/redeem reaction profiles and event-scoped random values.

This module is deliberately transport- and UI-independent. Live dispatch must call
these helpers only after validating the provider event and resolving an enabled
profile; preview callers must pass preview=True and never deliver output.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import tempfile
import threading
import warnings
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any

PROFILE_SCHEMA_VERSION = 1
MAX_PROFILES = 2000
MAX_PROFILE_DOCUMENT_BYTES = 32 * 1024 * 1024
MAX_PROMPT_LENGTH = 8000
MAX_TEMPLATE_LENGTH = 4000
MAX_RNG_SOURCES = 16
MAX_RANGE_ABS = 1_000_000_000
MAX_DECIMAL_PLACES = 6
MAX_ROLL_CACHE_ENTRIES = 5000
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")
_PROFILE_ID_RE = re.compile(r"^[a-zA-Z0-9:_-]{1,200}$")
_TWITCH_SCOPED_PROFILE_RE = re.compile(r"^twitch:([0-9]{1,32}):(command|redeem):([A-Za-z0-9:_-]{1,160})$")
_TWITCH_LEGACY_PROFILE_RE = re.compile(r"^twitch:(command|redeem):([A-Za-z0-9:_-]{1,160})$")
_ALLOWED_MODES = {"ai_prompt", "fixed_template", "built_in", "observe_only"}
_BUILTIN_HANDLERS = {"greet_user", "random_roll"}
_ALLOWED_PLACEHOLDERS = {
    "user", "user_id", "command", "reward", "reward_cost", "input", "channel",
    "redeemer_user_id", "redeemer_login", "redeemer_display_name",
    "redemption_id", "redeemed_at",
}


def _bounded_int(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer between {minimum} and {maximum}.")
    return value


def validate_rng_sources(value: Any) -> list[dict[str, Any]]:
    """Validate a list of independent, named integer/decimal random sources."""
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > MAX_RNG_SOURCES:
        raise ValueError(f"random_values must be a list of at most {MAX_RNG_SOURCES} entries.")
    result: list[dict[str, Any]] = []
    names: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) - {"name", "minimum", "maximum", "type", "precision"}:
            raise ValueError("Each random value must contain only name, minimum, maximum, type and precision.")
        name = item.get("name")
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
            raise ValueError("Random value names must start with a letter and contain only letters, numbers or underscores (max 32).")
        if name.casefold() in names:
            raise ValueError(f"Random value name {name!r} is duplicated.")
        names.add(name.casefold())
        kind = item.get("type", "integer")
        if type(kind) is not str or kind not in {"integer", "decimal"}:
            raise ValueError("Random value type must be integer or decimal.")
        minimum = item.get("minimum")
        maximum = item.get("maximum")
        if kind == "integer":
            minimum = _bounded_int(minimum, f"{name}.minimum", -MAX_RANGE_ABS, MAX_RANGE_ABS)
            maximum = _bounded_int(maximum, f"{name}.maximum", -MAX_RANGE_ABS, MAX_RANGE_ABS)
            precision = 0
        else:
            for label, number in (("minimum", minimum), ("maximum", maximum)):
                if isinstance(number, bool) or not isinstance(number, (int, float)) or not Decimal(str(number)).is_finite():
                    raise ValueError(f"{name}.{label} must be a finite number.")
                if abs(Decimal(str(number))) > MAX_RANGE_ABS:
                    raise ValueError(f"{name}.{label} exceeds the supported range.")
            precision = _bounded_int(item.get("precision", 2), f"{name}.precision", 0, MAX_DECIMAL_PLACES)
            scale = Decimal(10) ** precision
            if any((Decimal(str(number)) * scale) != (Decimal(str(number)) * scale).to_integral_value()
                   for number in (minimum, maximum)):
                raise ValueError(f"{name} bounds must be representable at {precision} decimal places.")
            minimum, maximum = float(minimum), float(maximum)
        if minimum > maximum:
            raise ValueError(f"{name}.minimum must not exceed its maximum.")
        result.append({"name": name, "minimum": minimum, "maximum": maximum,
                       "type": kind, "precision": precision})
    return result


def validate_profile(value: Any) -> dict[str, Any]:
    """Return a normalized, safe profile or raise ValueError."""
    if not isinstance(value, dict):
        raise ValueError("A command/redeem profile must be an object.")
    allowed = {"schema_version", "id", "kind", "display_name", "enabled", "mode",
               "prompt", "template", "handler", "cooldown_seconds",
               "per_user_cooldown_seconds", "rate_limit_per_minute", "permission",
               "output_destination", "random_values", "identity_provider",
               "account_id", "resource_id", "identity_scope"}
    if set(value) - allowed:
        raise ValueError("Profile contains unsupported fields.")
    schema_version = value.get("schema_version", PROFILE_SCHEMA_VERSION)
    if type(schema_version) is not int or schema_version != PROFILE_SCHEMA_VERSION:
        raise ValueError("Unsupported command/redeem profile schema version.")
    profile_id = value.get("id")
    if not isinstance(profile_id, str) or not _PROFILE_ID_RE.fullmatch(profile_id):
        raise ValueError("Profile id must be a stable, bounded provider identity.")
    kind = value.get("kind")
    if type(kind) is not str or kind not in {"command", "redeem"}:
        raise ValueError("Profile kind must be command or redeem.")
    scoped = _TWITCH_SCOPED_PROFILE_RE.fullmatch(profile_id)
    legacy_twitch = _TWITCH_LEGACY_PROFILE_RE.fullmatch(profile_id)
    if scoped:
        identity_provider, account_id, resource_kind, resource_id, identity_scope = (
            "twitch", scoped.group(1), scoped.group(2), scoped.group(3), "account_scoped"
        )
    elif legacy_twitch:
        identity_provider, account_id, resource_kind, resource_id, identity_scope = (
            "twitch", "", legacy_twitch.group(1), legacy_twitch.group(2), "legacy_unscoped"
        )
    else:
        identity_provider, account_id, resource_kind, resource_id, identity_scope = (
            "legacy", "", kind, profile_id, "legacy_unscoped"
        )
    if resource_kind != kind:
        raise ValueError("Profile kind does not match its stable provider resource identity.")
    derived_identity = {
        "identity_provider": identity_provider, "account_id": account_id,
        "resource_id": resource_id, "identity_scope": identity_scope,
    }
    if any(field in value and value[field] != expected
           for field, expected in derived_identity.items()):
        raise ValueError("Stored provider/account identity metadata does not match the stable profile id.")
    display_name = value.get("display_name", "")
    if not isinstance(display_name, str) or not display_name.strip() or len(display_name) > 160:
        raise ValueError("Profile display_name must contain 1-160 characters.")
    mode = value.get("mode", "observe_only")
    if type(mode) is not str or mode not in _ALLOWED_MODES:
        raise ValueError("Unsupported reaction mode.")
    prompt = value.get("prompt", "")
    template = value.get("template", "")
    if not isinstance(prompt, str) or len(prompt) > MAX_PROMPT_LENGTH:
        raise ValueError("Prompt must be text no longer than 8000 characters.")
    if not isinstance(template, str) or len(template) > MAX_TEMPLATE_LENGTH:
        raise ValueError("Template must be text no longer than 4000 characters.")
    if mode == "fixed_template" and not template.strip():
        raise ValueError("A fixed-template profile requires a non-empty template.")
    if mode == "ai_prompt" and not prompt.strip():
        raise ValueError("An AI-prompt profile requires non-empty instructions.")
    handler = value.get("handler", "")
    if type(handler) is not str or len(handler) > 80:
        raise ValueError("Built-in handler must be a bounded identifier.")
    if mode == "built_in" and handler not in _BUILTIN_HANDLERS:
        raise ValueError("Built-in profile requires a supported handler identifier.")
    if mode != "built_in" and handler:
        raise ValueError("A handler identifier is only valid for built-in profiles.")
    permission = value.get("permission", "everyone")
    if type(permission) is not str or permission not in {"everyone", "subscriber", "vip", "moderator", "broadcaster"}:
        raise ValueError("Unsupported permission policy.")
    destination = value.get("output_destination", "default")
    if type(destination) is not str or destination not in {"default", "twitch", "youtube", "kick"}:
        raise ValueError("Unsupported output destination.")
    enabled = value.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a boolean.")
    random_sources = validate_rng_sources(value.get("random_values", []))
    if mode == "built_in" and handler == "random_roll" and not random_sources:
        raise ValueError("The random_roll built-in requires at least one configured random value.")

    normalized = {
        "schema_version": PROFILE_SCHEMA_VERSION, "id": profile_id, "kind": kind,
        "display_name": display_name.strip(), "enabled": enabled,
        "mode": mode, "prompt": prompt, "template": template, "handler": handler,
        "cooldown_seconds": _bounded_int(value.get("cooldown_seconds", 0), "cooldown_seconds", 0, 86400),
        "per_user_cooldown_seconds": _bounded_int(value.get("per_user_cooldown_seconds", 0), "per_user_cooldown_seconds", 0, 86400),
        "rate_limit_per_minute": _bounded_int(value.get("rate_limit_per_minute", 1), "rate_limit_per_minute", 1, 120),
        "permission": permission, "output_destination": destination,
        "random_values": random_sources,
        "identity_provider": identity_provider,
        "account_id": account_id,
        "resource_id": resource_id,
        "identity_scope": identity_scope,
    }
    return normalized


def generate_random_values(sources: list[dict[str, Any]]) -> dict[str, int | float]:
    """Generate authoritative values with unbiased secrets.randbelow sampling."""
    normalized = validate_rng_sources(sources)
    values: dict[str, int | float] = {}
    for source in normalized:
        name, low, high = source["name"], source["minimum"], source["maximum"]
        if source["type"] == "integer":
            values[name] = low + secrets.randbelow(high - low + 1)
        else:
            precision = source["precision"]
            scale = 10 ** precision
            low_scaled = int(Decimal(str(low)) * scale)
            high_scaled = int(Decimal(str(high)) * scale)
            if Decimal(str(low)) * scale != low_scaled or Decimal(str(high)) * scale != high_scaled:
                raise ValueError(f"{name} bounds cannot be represented at the configured precision.")
            values[name] = round((low_scaled + secrets.randbelow(high_scaled - low_scaled + 1)) / scale, precision)
    return values


class EventRollStore:
    """Atomic, bounded, cross-process event-roll cache.

    Delivery retries must observe the same generated values even when multiple
    dispatch workers or application processes race to handle the same event.
    """

    MAX_STORE_BYTES = 4 * 1024 * 1024

    def __init__(self, path: str | Path, max_entries: int = MAX_ROLL_CACHE_ENTRIES):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.max_entries = _bounded_int(max_entries, "max_entries", 1, MAX_ROLL_CACHE_ENTRIES)
        self._lock = threading.RLock()

    @contextmanager
    def _guard(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        parent = self.path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or __import__("stat").S_ISLNK(parent.st_mode):
            raise OSError("Unsafe command/redeem random-roll directory.")
        if os.name == "posix":
            if parent.st_uid != os.geteuid():
                raise OSError("Unsafe command/redeem random-roll directory owner.")
            os.chmod(self.path.parent, 0o700)
        with self._lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                info = os.fstat(fd)
                if not __import__("stat").S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe command/redeem random-roll lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or __import__("stat").S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Unsafe command/redeem random-roll lock permissions.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                else:
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                yield
            finally:
                try:
                    if os.name == "posix":
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    else:
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {}
        try:
            info = os.fstat(fd)
            if (not __import__("stat").S_ISREG(info.st_mode)
                    or info.st_nlink != 1  ):
                raise OSError("Command/redeem random-roll cache is unsafe.")
            if info.st_size > self.MAX_STORE_BYTES:
                raise ValueError("Stored command/redeem random-roll cache exceeds the size limit.")
            if os.name == "posix" and (
                info.st_uid != os.geteuid() or __import__("stat").S_IMODE(info.st_mode) & 0o077
            ):
                raise OSError("Command/redeem random-roll cache permissions are unsafe.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(self.MAX_STORE_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > self.MAX_STORE_BYTES:
            raise ValueError("Stored command/redeem random-roll cache exceeds the size limit.")
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("Duplicate JSON object key.")
                result[key] = item
            return result

        def reject_nonstandard_constant(value: str) -> None:
            raise ValueError("Non-standard JSON numeric constant.")

        try:
            value = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_nonstandard_constant,
            )
        except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
            raise ValueError("Stored command/redeem random-roll cache is corrupt.") from None
        if not isinstance(value, dict) or len(value) > self.max_entries:
            raise ValueError("Stored command/redeem random-roll cache is invalid or oversized.")
        for key, rolls in value.items():
            if (not isinstance(key, str) or not key or len(key) > 512
                    or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in key)
                    or not isinstance(rolls, dict) or len(rolls) > MAX_RNG_SOURCES):
                raise ValueError("Stored command/redeem random-roll entry is invalid.")
            for name, number in rolls.items():
                if (not isinstance(name, str) or not _NAME_RE.fullmatch(name)
                        or isinstance(number, bool) or not isinstance(number, (int, float))
                        or not Decimal(str(number)).is_finite()
                        or abs(Decimal(str(number))) > MAX_RANGE_ABS):
                    raise ValueError("Stored command/redeem random-roll value is invalid.")
        return value

    def _write(self, value: dict[str, Any]) -> None:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > self.MAX_STORE_BYTES:
            raise ValueError("Command/redeem random-roll cache exceeds the size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".event-rolls-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            # POSIX directory descriptors are fsyncable; Windows does not
            # support opening directories this way, despite using atomic replace.
            if os.name == "posix":
                try:
                    directory_fd = os.open(
                        self.path.parent,
                        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
                    )
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except OSError:
                    # The cache replacement is already visible. Report uncertain
                    # crash durability without making the caller generate a new roll.
                    warnings.warn(
                        "command/redeem random-roll cache was replaced but directory fsync failed; durability is uncertain",
                        RuntimeWarning,
                    )
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def values_for_event(self, profile: dict[str, Any], event_id: str, *, preview: bool = False) -> dict[str, int | float]:
        validated = validate_profile(profile)
        if type(event_id) is not str or not event_id or event_id != event_id.strip():
            raise ValueError("A valid provider event id is required to generate retry-safe random values.")
        try:
            event_id_bytes = event_id.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise ValueError(
                "A valid provider event id is required to generate retry-safe random values."
            ) from None
        if (len(event_id_bytes) > 256
                or any(ord(char) < 32 or ord(char) == 127 for char in event_id)):
            raise ValueError("A valid provider event id is required to generate retry-safe random values.")
        if preview:
            return generate_random_values(validated["random_values"])
        # Profile identities are case-insensitive throughout the profile
        # store. Use the same canonical identity for event rolls so an
        # operator changing display casing cannot generate a second roll for
        # an already admitted provider delivery.
        key = validated["kind"] + ":" + validated["id"].casefold() + ":" + event_id
        legacy_key = validated["kind"] + ":" + validated["id"] + ":" + event_id
        with self._guard():
            cache = self._read()
            if key not in cache and legacy_key in cache:
                # Preserve retry stability for cache entries written before
                # profile IDs were canonicalized.
                cache[key] = cache.pop(legacy_key)
                self._write(cache)
            if key in cache:
                existing = cache[key]
                expected = {source["name"]: source for source in validated["random_values"]}
                if set(existing) != set(expected):
                    raise ValueError("Stored event random values do not match the profile's configured sources.")
                normalized_existing: dict[str, int | float] = {}
                for name, source in expected.items():
                    value = existing[name]
                    if source["type"] == "integer":
                        if (isinstance(value, bool) or not isinstance(value, int)
                                or not source["minimum"] <= value <= source["maximum"]):
                            raise ValueError("Stored event integer random value is invalid.")
                        normalized_existing[name] = value
                    else:
                        if (isinstance(value, bool) or not isinstance(value, (int, float))
                                or not Decimal(str(value)).is_finite()
                                or not source["minimum"] <= value <= source["maximum"]):
                            raise ValueError("Stored event decimal random value is invalid.")
                        quantized = round(float(value), source["precision"])
                        if quantized != value:
                            raise ValueError("Stored event decimal random value has invalid precision.")
                        normalized_existing[name] = quantized
                return normalized_existing
            generated = generate_random_values(validated["random_values"])
            cache[key] = generated
            while len(cache) > self.max_entries:
                del cache[next(iter(cache))]
            self._write(cache)
            return dict(generated)



def render_template(template: str, context: dict[str, Any], random_values: dict[str, Any]) -> str:
    """Render only explicit safe placeholders; no Python formatting/evaluation."""
    if not isinstance(template, str) or len(template) > MAX_TEMPLATE_LENGTH:
        raise ValueError("Template is invalid or too long.")
    if not isinstance(context, dict) or not isinstance(random_values, dict):
        raise ValueError("Template context and random values must be objects.")
    values: dict[str, str] = {}
    for key in _ALLOWED_PLACEHOLDERS:
        value = context.get(key, "")
        if value is None:
            value = ""
        if not isinstance(value, (str, int, float, bool)):
            raise ValueError("Template context values must be scalar.")
        if isinstance(value, float) and not Decimal(str(value)).is_finite():
            raise ValueError("Template context numbers must be finite.")
        values[key] = str(value)[:500]
    for key, value in random_values.items():
        if not isinstance(key, str) or not _NAME_RE.fullmatch(key):
            raise ValueError("Random value reference contains an invalid name.")
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not Decimal(str(value)).is_finite()
                or abs(Decimal(str(value))) > MAX_RANGE_ABS):
            raise ValueError("Random value references must be finite, bounded numbers.")
        values["random." + key] = str(value)
    pattern = re.compile(r"\{([A-Za-z][A-Za-z0-9_.]{0,40})\}")
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise ValueError("Unknown template placeholder: " + name)
        return values[name]
    return pattern.sub(replace, template)


class ProfileStore:
    """Versioned atomic profile persistence with cross-process concurrency control."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._lock = threading.RLock()

    @contextmanager
    def _guard(self):
        """Serialize profile read/modify/write transactions across processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        parent = self.path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or stat.S_ISLNK(parent.st_mode):
            raise OSError("Unsafe command/redeem profile directory.")
        if os.name == "posix":
            if parent.st_uid != os.geteuid():
                raise OSError("Command/redeem profile directory owner is unsafe.")
            os.chmod(self.path.parent, 0o700)
        with self._lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe command/redeem profile lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Command/redeem profile lock permissions are unsafe.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                else:
                    import msvcrt
                    if info.st_size == 0:
                        os.write(fd, b"0")
                        os.fsync(fd)
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                yield
            finally:
                try:
                    if os.name == "posix":
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    else:
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "profiles": []}
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                     ):
                raise OSError("Command/redeem profile file is unsafe.")
            if info.st_size > MAX_PROFILE_DOCUMENT_BYTES:
                raise ValueError("Stored command/redeem profile document exceeds the size limit.")
            if os.name == "posix" and (
                info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077
            ):
                raise OSError("Command/redeem profile file permissions are unsafe.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_PROFILE_DOCUMENT_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_PROFILE_DOCUMENT_BYTES:
            raise ValueError("Stored command/redeem profile document exceeds the size limit.")
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("Duplicate JSON object key.")
                result[key] = item
            return result

        def reject_nonstandard_constant(value: str) -> None:
            raise ValueError("Non-standard JSON numeric constant.")

        try:
            value = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=reject_duplicate_keys,
                parse_constant=reject_nonstandard_constant,
            )
        except (OSError, UnicodeError, json.JSONDecodeError, RecursionError, ValueError):
            raise ValueError("Stored command/redeem profiles are unreadable.") from None
        if (not isinstance(value, dict) or type(value.get("schema_version")) is not int
                or value["schema_version"] != 1
                or isinstance(value.get("revision"), bool) or not isinstance(value.get("revision"), int)
                or value["revision"] < 0 or not isinstance(value.get("profiles"), list)
                or len(value["profiles"]) > MAX_PROFILES):
            raise ValueError("Stored command/redeem profile document is invalid.")
        profiles = [validate_profile(item) for item in value["profiles"]]
        # Legacy profiles without a stable account identity remain visible as drafts,
        # but are never allowed to stay active after the identity contract is upgraded.
        for profile in profiles:
            if profile["identity_scope"] == "legacy_unscoped":
                profile["enabled"] = False
        identities = {(item["kind"], item["id"].casefold()) for item in profiles}
        if len(identities) != len(profiles):
            raise ValueError("Stored command/redeem profiles contain duplicate identities.")
        return {"schema_version": 1, "revision": value["revision"], "profiles": profiles}

    def _write(self, document: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_PROFILE_DOCUMENT_BYTES:
            raise ValueError("Command/redeem profile document exceeds the size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".command-redeem-profiles-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            # Directory descriptors are fsyncable on POSIX. Windows does not
            # support opening directories this way, although os.replace still
            # provides the atomic name replacement used by this store.
            if os.name == "posix":
                try:
                    directory_fd = os.open(
                        self.path.parent,
                        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
                    )
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except OSError:
                    # os.replace already committed the new profile document.
                    # A directory sync failure makes crash durability uncertain,
                    # but must not report the committed mutation as rolled back.
                    warnings.warn(
                        "command/redeem profiles were replaced but directory fsync failed; durability is uncertain",
                        RuntimeWarning,
                    )
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def snapshot(self) -> dict[str, Any]:
        with self._guard():
            return self._read()

    def export_document(self) -> dict[str, Any]:
        """Return a portable, validated profile backup without store internals."""
        with self._guard():
            document = self._read()
            profiles = [dict(profile) for profile in document["profiles"]]
            return {"schema_version": 1, "profile_count": len(profiles),
                    "profiles": profiles}

    def get(self, kind: Any, profile_id: Any) -> dict[str, Any] | None:
        if type(kind) is not str or kind not in {"command", "redeem"} or not isinstance(profile_id, str) or not _PROFILE_ID_RE.fullmatch(profile_id):
            raise ValueError("A valid profile kind and identity are required.")
        with self._guard():
            document = self._read()
            return next((dict(item) for item in document["profiles"]
                         if item["kind"] == kind and item["id"].casefold() == profile_id.casefold()), None)

    def save(self, profile: Any, expected_revision: Any) -> dict[str, Any]:
        normalized = validate_profile(profile)
        if normalized["enabled"] and normalized["identity_scope"] == "legacy_unscoped":
            raise ValueError("An unscoped legacy profile must be migrated to a provider/account identity and remain disabled until reviewed.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            profiles = document["profiles"]
            match = next((i for i, item in enumerate(profiles)
                          if item["kind"] == normalized["kind"]
                          and item["id"].casefold() == normalized["id"].casefold()), None)
            if match is None and len(profiles) >= MAX_PROFILES:
                raise ValueError("The maximum number of command/redeem profiles has been reached.")
            if match is None:
                profiles.append(normalized)
            else:
                profiles[match] = normalized
            document["revision"] += 1
            self._write(document)
            return document

    def disable_all(self, expected_revision: Any) -> tuple[dict[str, Any], int]:
        """Atomically disable every active local response profile."""
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            changed = 0
            for profile in document["profiles"]:
                if profile["enabled"]:
                    profile["enabled"] = False
                    changed += 1
            if changed:
                document["revision"] += 1
                self._write(document)
            return document, changed

    def set_enabled(self, kind: Any, profile_id: Any, state: Any, expected_revision: Any) -> dict[str, Any]:
        """Atomically enable, disable or toggle one stable provider-scoped profile."""
        if type(kind) is not str or kind not in {"command", "redeem"} or not isinstance(profile_id, str) or not _PROFILE_ID_RE.fullmatch(profile_id):
            raise ValueError("A valid profile kind and identity are required.")
        if type(state) is not str or state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Profile state must be Enabled, Disabled or Toggle.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            matches = [item for item in document["profiles"]
                       if item["kind"] == kind and item["id"].casefold() == profile_id.casefold()]
            if not matches:
                raise KeyError("profile_not_found")
            if len(matches) != 1:
                raise ValueError("Profile identity is ambiguous.")
            profile = matches[0]
            enabled = not profile["enabled"] if state == "Toggle" else state == "Enabled"
            if enabled and profile["identity_scope"] == "legacy_unscoped":
                raise ValueError("An unscoped legacy profile must be migrated before it can be enabled.")
            if profile["enabled"] != enabled:
                profile["enabled"] = enabled
                document["revision"] += 1
                self._write(document)
            return document

    def replace_all(self, profiles: Any, expected_revision: Any) -> dict[str, Any]:
        """Atomically replace all profiles under one optimistic revision."""
        if not isinstance(profiles, list) or len(profiles) > MAX_PROFILES:
            raise ValueError("A bounded profile list is required.")
        normalized = [validate_profile(item) for item in profiles]
        for item in normalized:
            if item["identity_scope"] == "legacy_unscoped":
                item["enabled"] = False
        identities = {(item["kind"], item["id"].casefold()) for item in normalized}
        if len(identities) != len(normalized):
            raise ValueError("Profile migration produced duplicate identities.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            document["profiles"] = normalized
            document["revision"] += 1
            self._write(document)
            return document

    def import_disabled(self, profiles: Any, expected_revision: Any) -> dict[str, Any]:
        """Atomically merge a bounded set of imported profiles as disabled drafts."""
        if not isinstance(profiles, list) or not profiles or len(profiles) > 500:
            raise ValueError("Provide between 1 and 500 profiles to import.")
        normalized = [validate_profile({**item, "enabled": False}) if isinstance(item, dict)
                      else validate_profile(item) for item in profiles]
        identities = [(item["kind"], item["id"].casefold()) for item in normalized]
        if len(set(identities)) != len(identities):
            raise ValueError("Import contains duplicate profile identities.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            existing = {(item["kind"], item["id"].casefold()): index
                        for index, item in enumerate(document["profiles"])}
            new_count = sum(identity not in existing for identity in identities)
            if len(document["profiles"]) + new_count > MAX_PROFILES:
                raise ValueError("The maximum number of command/redeem profiles would be exceeded.")
            changed = False
            for identity, profile in zip(identities, normalized):
                index = existing.get(identity)
                if index is None:
                    document["profiles"].append(profile)
                    changed = True
                elif document["profiles"][index] != profile:
                    document["profiles"][index] = profile
                    changed = True
            if changed:
                document["revision"] += 1
                self._write(document)
            return document

    def delete(self, kind: Any, profile_id: Any, expected_revision: Any) -> dict[str, Any]:
        if type(kind) is not str or kind not in {"command", "redeem"} or not isinstance(profile_id, str) or not _PROFILE_ID_RE.fullmatch(profile_id):
            raise ValueError("A valid profile kind and identity are required.")
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("expected_revision must be a non-negative integer.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("conflict")
            remaining = [item for item in document["profiles"]
                         if not (item["kind"] == kind and item["id"].casefold() == profile_id.casefold())]
            if len(remaining) == len(document["profiles"]):
                raise KeyError("profile_not_found")
            document["profiles"] = remaining
            document["revision"] += 1
            self._write(document)
            return document


def streamerbot_command_profile_id(provider_id: str, command_name: str = "") -> str:
    """Return a stable legacy command identity for imported discovery catalogs.

    This compatibility helper is kept local to the command/redeem profile layer;
    it does not connect to or invoke Streamer.bot. Provider IDs are preferred,
    while name-only legacy entries receive a deterministic opaque suffix.
    """
    import hashlib

    if type(provider_id) is str and provider_id.strip():
        value = provider_id.strip()
        if len(value) > 160 or not re.fullmatch(r"[A-Za-z0-9:_-]+", value):
            raise ValueError("Command provider ID is invalid.")
        return "streamerbot:command:" + value
    if type(command_name) is not str or not command_name.strip() or len(command_name) > 140:
        raise ValueError("A valid command name is required for legacy identity.")
    digest = hashlib.sha256(" ".join(command_name.strip().split()).casefold().encode("utf-8")).hexdigest()[:32]
    return "streamerbot:command:name:" + digest
