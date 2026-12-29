"""Bounded application and user global variables for Native Actions.

Persisted values are versioned and atomically published. Ephemeral values live
only for the lifetime of this store instance and are never written to disk.
User keys are isolated by provider, platform, broadcaster account and immutable actor ID. Legacy three-part Twitch scopes remain readable and are upgraded on write.
"""
from __future__ import annotations

import copy
import json
import math
import os
import secrets
import stat
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 1
MAX_STORE_BYTES = 4 * 1024 * 1024
MAX_GLOBALS = 10000
MAX_NAME_LENGTH = 64
MAX_VALUE_BYTES = 32768
MAX_USER_SCOPES = 10000
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _validate_value(value: Any) -> Any:
    try:
        raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        encoded = raw.encode("utf-8")
    except (TypeError, ValueError, UnicodeError, OverflowError, RecursionError):
        raise ValueError("Global values must be bounded JSON-compatible data.") from None
    if len(encoded) > MAX_VALUE_BYTES:
        raise ValueError("Global value exceeds the 32 KiB limit.")
    return json.loads(raw)


def _name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_NAME_LENGTH:
        raise ValueError("Global variable name must be 1–64 characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("Global variable name contains unsupported characters.")
    return value.strip()


def validate_user_identity(identity: Any) -> tuple[str, str, str, str]:
    if type(identity) is not dict or set(identity) != {"provider", "platform", "account_id", "actor_id"}:
        raise ValueError("User globals require a verified provider, platform, account ID and actor ID.")
    values = []
    for key, maximum in (("provider", 48), ("platform", 48), ("account_id", 256), ("actor_id", 256)):
        value = identity.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError("User global identity is incomplete.")
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("User global identity contains unsupported characters.")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ValueError("Global user identity must contain valid Unicode.") from None
        values.append(value.strip())
    return tuple(values)  # type: ignore[return-value]


class GlobalVariableStore:
    def __init__(self, path: str | Path, *, max_bytes: int = MAX_STORE_BYTES) -> None:
        self.path = Path(path)
        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or not 1024 <= max_bytes <= MAX_STORE_BYTES:
            raise ValueError("Global variable store size limit is invalid.")
        self.max_bytes = max_bytes
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._ephemeral_globals: dict[str, Any] = {}
        self._ephemeral_users: dict[str, dict[str, Any]] = {}
        with _LOCKS_GUARD:
            self._thread_lock = _LOCKS.setdefault(str(self.path.absolute()), threading.RLock())

    @contextmanager
    def _guard(self) -> Iterator[None]:
        if not self.path.parent.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if os.name == "posix":
                os.chmod(self.path.parent, 0o700)
        parent = self.path.parent.lstat()
        if stat.S_ISLNK(parent.st_mode) or not stat.S_ISDIR(parent.st_mode):
            raise OSError("Unsafe global-variable directory.")
        if os.name == "posix" and (parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) & 0o077):
            raise OSError("Unsafe global-variable directory permissions.")
        with self._thread_lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe global-variable lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Unsafe global-variable lock permissions.")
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

    @staticmethod
    def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate global-variable document key.")
            result[key] = value
        return result

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "revision": 0, "globals": {}, "user_globals": {}}
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > self.max_bytes:
                raise OSError("Unsafe or oversized global-variable store.")
            if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077):
                raise OSError("Unsafe global-variable store permissions.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw = stream.read(self.max_bytes + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > self.max_bytes:
            raise ValueError("Global-variable store exceeds its size limit.")
        try:
            document = json.loads(raw.decode("utf-8"), object_pairs_hook=self._pairs)
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Global-variable store is invalid.") from None
        if (not isinstance(document, dict) or set(document) != {"schema_version", "revision", "globals", "user_globals"}
                or type(document["schema_version"]) is not int or document["schema_version"] != SCHEMA_VERSION
                or type(document["revision"]) is not int or document["revision"] < 0
                or not isinstance(document["globals"], dict) or not isinstance(document["user_globals"], dict)
                or len(document["globals"]) > MAX_GLOBALS or len(document["user_globals"]) > MAX_USER_SCOPES):
            raise ValueError("Global-variable store schema is invalid.")
        def normalize_values(values: dict[str, Any], label: str) -> dict[str, Any]:
            normalized: dict[str, Any] = {}
            for raw_name, raw_value in values.items():
                name = _name(raw_name)
                # The writer always persists canonical names. Do not silently
                # collapse corrupt keys such as " score " and "score": that
                # would make the surviving value depend on JSON member order.
                if name != raw_name or name in normalized:
                    raise ValueError(f"{label} contains a non-canonical or duplicate name.")
                normalized[name] = _validate_value(raw_value)
            return normalized

        normalized_globals = normalize_values(document["globals"], "Global variables")
        normalized_users: dict[str, dict[str, Any]] = {}
        for identity_key, values in document["user_globals"].items():
            if not isinstance(identity_key, str) or len(identity_key) > 800 or not isinstance(values, dict) or len(values) > MAX_GLOBALS:
                raise ValueError("User global store entry is invalid.")
            # User scopes are persisted as canonical JSON tuples. Validate the
            # tuple itself rather than trusting an arbitrary map key: otherwise
            # malformed/corrupt keys can create unreachable namespaces and
            # consume the bounded scope inventory indefinitely.
            try:
                identity_parts = json.loads(identity_key)
                if not isinstance(identity_parts, list) or len(identity_parts) not in {3, 4}:
                    raise ValueError
                if len(identity_parts) == 3:
                    # Legacy scopes have no provider dimension. Preserve their
                    # exact key until a verified matching provider claims them.
                    legacy_platform, legacy_account, legacy_actor = identity_parts
                    validate_user_identity({
                        "provider": legacy_platform,
                        "platform": legacy_platform,
                        "account_id": legacy_account,
                        "actor_id": legacy_actor,
                    })
                    canonical_key = json.dumps(
                        [legacy_platform, legacy_account, legacy_actor],
                        ensure_ascii=False, separators=(",", ":"),
                    )
                else:
                    provider, platform, account_id, actor_id = validate_user_identity({
                        "provider": identity_parts[0],
                        "platform": identity_parts[1],
                        "account_id": identity_parts[2],
                        "actor_id": identity_parts[3],
                    })
                    canonical_key = json.dumps(
                        [provider, platform, account_id, actor_id],
                        ensure_ascii=False, separators=(",", ":"),
                    )
            except (TypeError, ValueError, json.JSONDecodeError, RecursionError):
                raise ValueError("User global store identity is invalid.") from None
            if canonical_key != identity_key or canonical_key in normalized_users:
                raise ValueError("User global store identity is not canonical or is duplicated.")
            normalized_users[canonical_key] = normalize_values(values, "User globals")
        return {"schema_version": SCHEMA_VERSION, "revision": document["revision"],
                "globals": normalized_globals, "user_globals": normalized_users}

    def _write(self, document: dict[str, Any]) -> None:
        raw = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > self.max_bytes:
            raise ValueError("Global-variable store exceeds its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".globals-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    @staticmethod
    def _user_key(identity: dict[str, Any] | None) -> str:
        provider, platform, account_id, actor_id = validate_user_identity(identity)
        return json.dumps([provider, platform, account_id, actor_id], ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _legacy_user_key(identity: dict[str, Any] | None) -> str | None:
        provider, platform, account_id, actor_id = validate_user_identity(identity)
        # A legacy scope can be claimed only when provider and platform match.
        if provider != platform:
            return None
        return json.dumps([platform, account_id, actor_id], ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def _migrate_legacy_scope(cls, document: dict[str, Any], identity: dict[str, Any] | None,
                              user_key: str) -> None:
        legacy_key = cls._legacy_user_key(identity)
        if legacy_key is None or legacy_key not in document["user_globals"]:
            return
        if user_key in document["user_globals"]:
            raise ValueError("Legacy user-global scope conflicts with its provider-scoped replacement.")
        document["user_globals"][user_key] = document["user_globals"].pop(legacy_key)

    @staticmethod
    def _target(document: dict[str, Any], scope: str, user_key: str | None) -> dict[str, Any]:
        if scope == "global":
            return document["globals"]
        if scope == "user" and user_key is not None:
            return document["user_globals"].setdefault(user_key, {})
        raise ValueError("Global variable scope is unsupported.")

    def get(self, name: str, *, scope: str = "global", persisted: bool = True,
            user_identity: dict[str, Any] | None = None, create_if_missing: bool = False,
            default_value: Any = None) -> tuple[bool, Any]:
        key = _name(name)
        if not isinstance(persisted, bool) or not isinstance(create_if_missing, bool):
            raise ValueError("Global variable options must be boolean.")
        user_key = self._user_key(user_identity) if scope == "user" else None
        if not isinstance(scope, str) or scope not in {"global", "user"}:
            raise ValueError("Global variable scope is unsupported.")
        if not persisted:
            with self._thread_lock:
                if scope == "global":
                    target = self._ephemeral_globals
                else:
                    # A read-only miss must not allocate a per-user namespace.
                    # Otherwise arbitrary viewers probing absent keys can
                    # exhaust MAX_USER_SCOPES without storing a single value.
                    target = self._ephemeral_users.get(user_key)
                    if target is None:
                        if not create_if_missing:
                            return False, None
                        if len(self._ephemeral_users) >= MAX_USER_SCOPES:
                            raise ValueError("Global variable capacity has been reached.")
                        target = self._ephemeral_users.setdefault(user_key, {})
                if key in target:
                    return True, copy.deepcopy(target[key])
                if create_if_missing:
                    if len(target) >= MAX_GLOBALS:
                        raise ValueError("Global variable capacity has been reached.")
                    target[key] = _validate_value(default_value)
                    return True, copy.deepcopy(target[key])
                return False, None
        with self._guard():
            document = self._read()
            if scope == "user" and user_key is not None:
                self._migrate_legacy_scope(document, user_identity, user_key)
            # Check scope capacity before _target() creates a missing user
            # namespace. Checking afterwards can never detect that new scope.
            if (create_if_missing and scope == "user" and user_key not in document["user_globals"]
                    and len(document["user_globals"]) >= MAX_USER_SCOPES):
                raise ValueError("Global variable capacity has been reached.")
            target = self._target(document, scope, user_key)
            if key in target:
                return True, copy.deepcopy(target[key])
            if create_if_missing:
                if len(target) >= MAX_GLOBALS:
                    raise ValueError("Global variable capacity has been reached.")
                target[key] = _validate_value(default_value)
                document["revision"] += 1
                self._write(document)
                return True, copy.deepcopy(target[key])
            return False, None

    def set(self, name: str, value: Any, *, scope: str = "global", persisted: bool = True,
            user_identity: dict[str, Any] | None = None, mode: str = "set") -> Any:
        key = _name(name)
        if not isinstance(persisted, bool):
            raise ValueError("Global persisted flag must be boolean.")
        if not isinstance(mode, str) or mode not in {"set", "increment", "decrement"}:
            raise ValueError("Global update mode is unsupported.")
        user_key = self._user_key(user_identity) if scope == "user" else None
        if not isinstance(scope, str) or scope not in {"global", "user"}:
            raise ValueError("Global variable scope is unsupported.")
        if mode == "set":
            next_value = _validate_value(value)
        else:
            amount = 1 if value is None else value
            if isinstance(amount, bool) or not isinstance(amount, (int, float)):
                raise ValueError("Global increment/decrement requires a finite number.")
            try:
                if not math.isfinite(float(amount)):
                    raise ValueError("Global increment/decrement requires a finite number.")
            except (OverflowError, TypeError, ValueError):
                raise ValueError("Global increment/decrement requires a finite number.") from None
        if not persisted:
            with self._thread_lock:
                if scope == "user" and user_key not in self._ephemeral_users and len(self._ephemeral_users) >= MAX_USER_SCOPES:
                    raise ValueError("Global variable capacity has been reached.")
                target = self._ephemeral_globals if scope == "global" else self._ephemeral_users.setdefault(user_key, {})
                if key not in target and len(target) >= MAX_GLOBALS:
                    raise ValueError("Global variable capacity has been reached.")
                current = target.get(key, 0)
                if mode != "set":
                    if isinstance(current, bool) or not isinstance(current, (int, float)):
                        raise ValueError("Only numeric global variables can be incremented or decremented.")
                    next_value = current + amount if mode == "increment" else current - amount
                    next_value = _validate_value(next_value)
                target[key] = next_value
                return copy.deepcopy(next_value)
        with self._guard():
            document = self._read()
            if scope == "user" and user_key is not None:
                self._migrate_legacy_scope(document, user_identity, user_key)
            if scope == "user" and user_key not in document["user_globals"] and len(document["user_globals"]) >= MAX_USER_SCOPES:
                raise ValueError("Global variable capacity has been reached.")
            target = self._target(document, scope, user_key)
            if key not in target and len(target) >= MAX_GLOBALS:
                raise ValueError("Global variable capacity has been reached.")
            if mode != "set":
                current = target.get(key, 0)
                if isinstance(current, bool) or not isinstance(current, (int, float)):
                    raise ValueError("Only numeric global variables can be incremented or decremented.")
                next_value = _validate_value(current + amount if mode == "increment" else current - amount)
            target[key] = next_value
            document["revision"] += 1
            self._write(document)
            return copy.deepcopy(next_value)

    def delete(self, name: str, *, scope: str = "global", persisted: bool = True,
               user_identity: dict[str, Any] | None = None) -> tuple[bool, Any]:
        """Delete one global value and atomically return whether/value it held."""
        key = _name(name)
        if not isinstance(persisted, bool):
            raise ValueError("Global persisted flag must be boolean.")
        if not isinstance(scope, str) or scope not in {"global", "user"}:
            raise ValueError("Global variable scope is unsupported.")
        user_key = self._user_key(user_identity) if scope == "user" else None
        if not persisted:
            with self._thread_lock:
                target = self._ephemeral_globals if scope == "global" else self._ephemeral_users.get(user_key)
                if target is None or key not in target:
                    return False, None
                return True, copy.deepcopy(target.pop(key))
        with self._guard():
            document = self._read()
            if scope == "user" and user_key is not None:
                self._migrate_legacy_scope(document, user_identity, user_key)
            target = self._target(document, scope, user_key)
            if key not in target:
                return False, None
            previous = copy.deepcopy(target.pop(key))
            if scope == "user" and not target:
                document["user_globals"].pop(user_key, None)
            document["revision"] += 1
            self._write(document)
            return True, previous

    def clear_non_persisted_globals_with_values(self) -> list[tuple[str, Any]]:
        """Atomically clear ephemeral application globals and return their old values."""
        with self._thread_lock:
            removed = [(name, copy.deepcopy(value)) for name, value in self._ephemeral_globals.items()]
            self._ephemeral_globals.clear()
            return removed

    def clear_non_persisted_user_globals_with_values(self) -> list[tuple[str, str, Any]]:
        """Atomically clear ephemeral user globals, retaining their opaque user-scope key."""
        with self._thread_lock:
            removed = [
                (user_key, name, copy.deepcopy(value))
                for user_key, values in self._ephemeral_users.items()
                for name, value in values.items()
            ]
            self._ephemeral_users.clear()
            return removed

    def clear_non_persisted_globals(self) -> int:
        return len(self.clear_non_persisted_globals_with_values())

    def clear_non_persisted_user_globals(self) -> int:
        return len(self.clear_non_persisted_user_globals_with_values())

    def snapshot(self) -> dict[str, Any]:
        with self._guard():
            document = self._read()
            return {"revision": document["revision"], "global_count": len(document["globals"]),
                    "user_scope_count": len(document["user_globals"]),
                    "user_value_count": sum(len(values) for values in document["user_globals"].values()),
                    "ephemeral_global_count": len(self._ephemeral_globals),
                    "ephemeral_user_scope_count": len(self._ephemeral_users)}
