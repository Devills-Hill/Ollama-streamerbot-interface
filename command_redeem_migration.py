"""Safe migration of unscoped Commands & Redeems profiles to discovered identities."""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import tempfile
from pathlib import Path
from typing import Any

from backup_manager import create_backup
from command_redeem_profiles import MAX_PROFILE_DOCUMENT_BYTES, MAX_PROFILES, ProfileStore, validate_profile

_CHECKPOINT_RE = re.compile(r"^commands-redeems-pre-migration-[a-f0-9]{16}\.json$")


def _read_private_bounded(path: Path, label: str) -> bytes:
    """Read a private, single-link regular file without following symlinks."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(path, flags)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ValueError(f"{label} must be a single-link regular file.")
        if metadata.st_size > MAX_PROFILE_DOCUMENT_BYTES:
            raise ValueError(f"{label} exceeds the profile-store size limit.")
        if os.name == "posix" and (
            metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) & 0o077
        ):
            raise ValueError(f"{label} ownership or permissions are unsafe.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            raw = handle.read(MAX_PROFILE_DOCUMENT_BYTES + 1)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if len(raw) > MAX_PROFILE_DOCUMENT_BYTES:
        raise ValueError(f"{label} exceeds the profile-store size limit.")
    return raw


def build_migration_preview(
    profiles: list[dict[str, Any]], mappings: Any, discovered_targets: set[tuple[str, str]],
) -> dict[str, Any]:
    """Validate explicit old->discovered identity mappings without changing storage."""
    if not isinstance(mappings, list) or not mappings or len(mappings) > 2000:
        raise ValueError("Provide between 1 and 2,000 explicit migration mappings.")
    if not isinstance(profiles, list) or len(profiles) > MAX_PROFILES:
        raise ValueError("The stored profile collection is invalid.")
    by_source = {}
    for item in profiles:
        normalized_source = validate_profile(item)
        key = (normalized_source["kind"], normalized_source["id"].casefold())
        if key in by_source:
            raise ValueError("Stored profile identities must be unique.")
        by_source[key] = normalized_source
    sources: set[tuple[str, str]] = set()
    targets: set[tuple[str, str]] = set()
    planned: list[dict[str, Any]] = []
    existing = set(by_source)
    for mapping in mappings:
        if not isinstance(mapping, dict) or set(mapping) != {"kind", "old_id", "new_id"}:
            raise ValueError("Each mapping must contain only kind, old_id and new_id.")
        kind, old_id, new_id = mapping["kind"], mapping["old_id"], mapping["new_id"]
        if kind not in {"command", "redeem"} or not all(
            isinstance(value, str) and 1 <= len(value) <= 200 for value in (old_id, new_id)
        ):
            raise ValueError("A mapping contains an invalid profile kind or identity.")
        source = (kind, old_id.casefold())
        target = (kind, new_id)
        if source in sources or target in targets:
            raise ValueError("Migration mappings must have unique source and destination identities.")
        sources.add(source)
        targets.add(target)
        profile = by_source.get(source)
        if profile is None or profile["identity_scope"] != "legacy_unscoped":
            raise ValueError("Every source must identify an existing unscoped legacy profile.")
        if target not in discovered_targets:
            raise ValueError("A destination must match a currently discovered provider resource.")
        if target in existing and target != source:
            raise ValueError("A destination identity is already occupied by another saved profile.")
        migrated = dict(profile)
        migrated["id"] = new_id
        migrated["enabled"] = False
        # These fields are derived from the stable profile ID. A migrated
        # account-scoped ID must not retain the old legacy identity metadata.
        for field in ("identity_provider", "account_id", "resource_id", "identity_scope"):
            migrated.pop(field, None)
        normalized = validate_profile(migrated)
        planned.append({
            "kind": kind, "display_name": normalized["display_name"],
            "old_id": old_id, "new_id": new_id, "mode": normalized["mode"],
            "enabled_after_import": False,
            "preserves": ["prompt", "template", "handler", "random_values", "permission",
                          "cooldown_seconds", "per_user_cooldown_seconds",
                          "rate_limit_per_minute", "output_destination"],
            "_profile": normalized,
        })
    return {
        "count": len(planned), "profiles": planned,
        "warnings": [
            "Every imported profile remains disabled and requires manual review.",
            "Only explicit mappings to currently discovered resources are accepted.",
            "Provider commands/rewards are not created, edited or deleted by this migration.",
        ],
    }


def _write_private_atomic(path: Path, raw: bytes) -> None:
    if path.parent.is_symlink():
        raise ValueError("Migration backup directory must not be a symbolic link.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISDIR(os.fstat(directory_fd).st_mode):
            raise ValueError("Migration backup path must be a real directory.")
        os.fchmod(directory_fd, 0o700)
    finally:
        os.close(directory_fd)
    fd, temporary = tempfile.mkstemp(prefix=".commands-redeems-migration-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        # Persist the directory entry as well as file contents. Without this
        # fsync, a power loss after replace can lose the checkpoint name even
        # though the checkpoint file itself was fsynced.
        directory_fd = os.open(
            path.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def apply_migration(
    store: ProfileStore, mappings: Any, discovered_targets: set[tuple[str, str]],
    expected_revision: Any, data_dir: Path,
) -> dict[str, Any]:
    snapshot = store.snapshot()
    if isinstance(expected_revision, bool) or expected_revision != snapshot["revision"]:
        raise RuntimeError("conflict")
    plan = build_migration_preview(snapshot["profiles"], mappings, discovered_targets)
    # Full application-data backup first; the narrower checkpoint supports safe,
    # profile-only rollback without reverting unrelated settings or history.
    application_backup = create_backup(Path(data_dir))
    source = store.path
    original = _read_private_bounded(source, "The profile store")
    checkpoint_name = "commands-redeems-pre-migration-" + secrets.token_hex(8) + ".json"
    checkpoint_path = Path(data_dir) / "backups" / checkpoint_name
    _write_private_atomic(checkpoint_path, original)
    migrated = [item["_profile"] for item in plan["profiles"]]
    migrated_by_source = {(item["kind"], item["old_id"].casefold()): item["_profile"]
                          for item in plan["profiles"]}
    replacement = [
        migrated_by_source.get((item["kind"], item["id"].casefold()), item)
        for item in snapshot["profiles"]
    ]
    result = store.replace_all(replacement, expected_revision)
    persisted = store.snapshot()["profiles"]
    comparison_fields = (
        "display_name", "mode", "prompt", "template", "handler", "random_values",
        "permission", "cooldown_seconds", "per_user_cooldown_seconds",
        "rate_limit_per_minute", "output_destination",
    )
    comparisons = []
    for item in plan["profiles"]:
        expected = item["_profile"]
        actual = next((profile for profile in persisted
                       if profile["kind"] == item["kind"] and profile["id"].casefold() == item["new_id"].casefold()), None)
        matches = bool(actual) and all(actual[field] == expected[field] for field in comparison_fields)
        comparisons.append({
            "kind": item["kind"], "old_id": item["old_id"], "new_id": item["new_id"],
            "preserved_fields": list(comparison_fields), "matches": matches,
        })
    if not all(item["matches"] for item in comparisons):
        rollback_migration(store, Path(data_dir), checkpoint_name, result["revision"])
        raise ValueError("Post-migration comparison failed; profile store was rolled back to its checkpoint.")
    return {
        "imported": plan["count"], "revision": result["revision"], "comparison": comparisons,
        "checkpoint": checkpoint_name,
        "application_backup": application_backup["filename"],
        "profiles": [{key: value for key, value in item.items() if key != "_profile"}
                     for item in plan["profiles"]],
        "warnings": plan["warnings"],
    }


def rollback_migration(store: ProfileStore, data_dir: Path, checkpoint_name: Any, expected_revision: Any) -> dict[str, Any]:
    if not isinstance(checkpoint_name, str) or not _CHECKPOINT_RE.fullmatch(checkpoint_name):
        raise ValueError("A valid Commands & Redeems migration checkpoint is required.")
    backup_root = Path(data_dir) / "backups"
    if backup_root.is_symlink():
        raise ValueError("Migration backup directory must not be a symbolic link.")
    path = backup_root / checkpoint_name
    raw = _read_private_bounded(path, "Migration checkpoint")
    document = json.loads(raw.decode("utf-8"))
    current = store.snapshot()
    if isinstance(expected_revision, bool) or expected_revision != current["revision"]:
        raise RuntimeError("conflict")
    if (not isinstance(document, dict) or type(document.get("schema_version")) is not int
            or document.get("schema_version") != 1 or type(document.get("revision")) is not int
            or document.get("revision") < 0 or not isinstance(document.get("profiles"), list)
            or len(document["profiles"]) > MAX_PROFILES):
        raise ValueError("Migration checkpoint does not contain a valid profile document.")
    restored = [validate_profile(profile) for profile in document["profiles"]]
    for profile in restored:
        if profile["identity_scope"] == "legacy_unscoped":
            profile["enabled"] = False
    result = store.replace_all(restored, expected_revision)
    return {"rolled_back": True, "profile_count": len(restored), "revision": result["revision"], "checkpoint": checkpoint_name}
