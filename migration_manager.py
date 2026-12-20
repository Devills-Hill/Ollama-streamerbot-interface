"""Versioned, additive application-data migrations with backup checkpoints."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path

from backup_manager import create_backup

SCHEMA_VERSION = 1
_SCHEMA_FILE = "application-schema.json"
_MAX_SCHEMA_FILE_BYTES = 16 * 1024


def _schema_path(data_dir: Path) -> Path:
    return Path(data_dir) / _SCHEMA_FILE


def _read_version(data_dir: Path) -> int:
    path = _schema_path(data_dir)
    try:
        descriptor = os.open(
            path,
            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0),
        )
    except FileNotFoundError:
        return 0
    except OSError as exc:
        raise ValueError("Application schema marker is unavailable or must not be a symbolic link.") from exc
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("Application schema marker must be a regular file.")
        if metadata.st_size > _MAX_SCHEMA_FILE_BYTES:
            raise ValueError("Application schema marker exceeds the maximum supported file size.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            raw = handle.read(_MAX_SCHEMA_FILE_BYTES + 1)
        if len(raw) > _MAX_SCHEMA_FILE_BYTES:
            raise ValueError("Application schema marker exceeds the maximum supported file size.")
        payload = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Application schema marker is unreadable or invalid.") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if not isinstance(payload, dict) or type(payload.get("schema_version")) is not int or payload.get("schema_version") != 1:
        raise ValueError("Application schema marker is invalid or unsupported.")
    version = payload.get("current_version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 0 or version > SCHEMA_VERSION:
        raise ValueError("Application data schema version is unsupported.")
    return version


def migration_status(data_dir: Path) -> dict:
    current = _read_version(data_dir)
    migrations = [{
        "version": 1,
        "id": "initial-data-layout",
        "title": "Initialize protected application-data directories",
        "description": "Ensure owner-only backup, profile, prompt-draft and character-history directories exist.",
        "status": "applied" if current >= 1 else "pending",
    }]
    return {
        "current_version": current,
        "target_version": SCHEMA_VERSION,
        "pending": [item for item in migrations if item["status"] == "pending"],
        "migrations": migrations,
    }


def _apply_initial_layout(data_dir: Path) -> None:
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    for name in ("backups", "profiles", "prompt-drafts", "character-profile-history"):
        path = Path(data_dir) / name
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, directory_flags)
        except OSError as exc:
            raise ValueError(f"Migration requires a real application-data directory: {name}") from exc
        try:
            if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
                raise ValueError(f"Migration requires a real application-data directory: {name}")
            os.fchmod(descriptor, 0o700)
        finally:
            os.close(descriptor)


def _write_version(data_dir: Path, version: int) -> None:
    root = Path(data_dir)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = _schema_path(root)
    if path.is_symlink():
        raise ValueError("Application schema marker must not be a symbolic link.")
    fd, temporary = tempfile.mkstemp(prefix=".application-schema-", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            os.fchmod(handle.fileno(), 0o600)
            json.dump({"schema_version": 1, "current_version": version}, handle)
            handle.write("\\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def apply_migrations(data_dir: Path, confirmation: str) -> dict:
    if confirmation != "APPLY DATA MIGRATIONS":
        raise PermissionError("Type APPLY DATA MIGRATIONS to confirm.")
    status = migration_status(data_dir)
    if not status["pending"]:
        return {"applied": [], "status": status, "safety_checkpoint": None}
    checkpoint = create_backup(data_dir)
    applied = []
    current = status["current_version"]
    try:
        if current < 1:
            _apply_initial_layout(data_dir)
            _write_version(data_dir, 1)
            applied.append("initial-data-layout")
        verified = migration_status(data_dir)
        if verified["pending"]:
            raise ValueError("Application data migrations did not reach the target schema.")
    except Exception:
        _write_version(data_dir, current)
        raise
    return {
        "applied": applied, "status": verified,
        "safety_checkpoint": checkpoint["filename"],
    }
