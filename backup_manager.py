"""Safe, non-disruptive application-data backup creation and inspection.

Backups exclude model binaries and their own destination. Archives contain private
settings and viewer data and are always created with owner-only permissions.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import secrets
import tarfile
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

_BACKUP_LOCK = threading.Lock()
_SCHEMA_VERSION = 1
_MAX_FILES = 10000
_MAX_TOTAL_BYTES = 1024 * 1024 * 1024
_MANIFEST_NAME = "backup-manifest.json"


def _backup_root(data_dir: Path) -> Path:
    root = data_dir / "backups"
    if root.is_symlink():
        raise ValueError("Backup destination must not be a symbolic link.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    return root


def _source_files(data_dir: Path, backup_root: Path):
    root = data_dir.resolve()
    backup_real = backup_root.resolve()
    files = []
    total = 0
    for current, dirs, names in os.walk(root, followlinks=False):
        current_path = Path(current)
        dirs[:] = sorted(
            name for name in dirs
            if not (current_path / name).is_symlink()
            and (current_path / name).resolve() != backup_real
            and backup_real not in (current_path / name).resolve().parents
        )
        for name in sorted(names):
            path = current_path / name
            if path.is_symlink() or not path.is_file():
                continue
            resolved = path.resolve()
            if resolved == backup_real or backup_real in resolved.parents:
                continue
            relative = resolved.relative_to(root).as_posix()
            if relative == _MANIFEST_NAME or relative.startswith("backups/"):
                continue
            size = path.stat().st_size
            total += size
            if len(files) >= _MAX_FILES or total > _MAX_TOTAL_BYTES:
                raise ValueError("Application data exceeds the safe backup size or file-count limit.")
            files.append((path, relative, size))
    return files


def _validate_archive(path: Path) -> dict:
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) > _MAX_FILES + 1:
            raise ValueError("Backup contains too many files.")
        names = [member.name for member in members]
        if len(names) != len(set(names)) or names.count(_MANIFEST_NAME) != 1:
            raise ValueError("Backup archive has duplicate entries or no unique manifest.")
        by_name = {}
        for member in members:
            relative = PurePosixPath(member.name)
            if (not member.isfile() or relative.is_absolute()
                    or "\\" in member.name or ".." in relative.parts):
                raise ValueError("Backup archive contains an unsafe entry.")
            by_name[member.name] = member
        manifest_stream = archive.extractfile(_MANIFEST_NAME)
        if manifest_stream is None:
            raise ValueError("Backup manifest is unreadable.")
        manifest = json.load(manifest_stream)
        if (not isinstance(manifest, dict)
                or manifest.get("schema_version") != _SCHEMA_VERSION
                or manifest.get("scope") != "application-data-only"
                or manifest.get("includes_models") is not False
                or not isinstance(manifest.get("files"), list)
                or len(manifest["files"]) > _MAX_FILES):
            raise ValueError("Backup manifest is invalid or unsupported.")
        records = manifest["files"]
        paths = []
        total = 0
        for record in records:
            if not isinstance(record, dict) or set(record) != {"path", "size", "sha256"}:
                raise ValueError("Backup manifest file record is invalid.")
            name, size, expected_hash = record["path"], record["size"], record["sha256"]
            if (not isinstance(name, str) or not name or name == _MANIFEST_NAME
                    or PurePosixPath(name).is_absolute() or "\\" in name
                    or ".." in PurePosixPath(name).parts
                    or not isinstance(size, int) or isinstance(size, bool) or size < 0
                    or not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash)):
                raise ValueError("Backup manifest contains an unsafe file record.")
            paths.append(name)
            total += size
            if total > _MAX_TOTAL_BYTES:
                raise ValueError("Backup exceeds the safe uncompressed size limit.")
        if len(paths) != len(set(paths)) or set(names) != set(paths) | {_MANIFEST_NAME}:
            raise ValueError("Backup archive contents do not match its manifest.")
        for record in records:
            member = by_name[record["path"]]
            if member.size != record["size"]:
                raise ValueError("Backup file size does not match its manifest.")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("Backup file cannot be read.")
            digest = hashlib.sha256()
            actual_size = 0
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                actual_size += len(chunk)
                digest.update(chunk)
            if actual_size != record["size"] or digest.hexdigest() != record["sha256"]:
                raise ValueError("Backup file integrity check failed.")
        return manifest


def create_backup(data_dir: Path) -> dict:
    data_dir = Path(data_dir)
    if data_dir.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup_root = _backup_root(data_dir)
    with _BACKUP_LOCK:
        files = _source_files(data_dir, backup_root)
        created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        filename = f"nr5-data-{stamp}-{secrets.token_hex(4)}.tar.gz"
        fd, temporary = tempfile.mkstemp(prefix=".backup-", suffix=".tmp", dir=backup_root)
        os.close(fd)
        temp_path = Path(temporary)
        final_path = backup_root / filename
        try:
            manifest_files = []
            with tarfile.open(temp_path, "w:gz") as archive:
                for path, relative, expected_size in files:
                    digest = hashlib.sha256()
                    with path.open("rb") as stream:
                        info = archive.gettarinfo(str(path), arcname=relative)
                        if not info.isfile():
                            continue
                        info.mode = 0o600

                        class HashingReader:
                            def __init__(self, source):
                                self.source = source

                            def read(self, size=-1):
                                chunk = self.source.read(size)
                                digest.update(chunk)
                                return chunk

                        archive.addfile(info, HashingReader(stream))
                    manifest_files.append({
                        "path": relative, "size": expected_size, "sha256": digest.hexdigest(),
                    })
                manifest = {
                    "schema_version": _SCHEMA_VERSION,
                    "created_at": created,
                    "scope": "application-data-only",
                    "includes_models": False,
                    "files": manifest_files,
                }
                encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
                info = tarfile.TarInfo(_MANIFEST_NAME)
                info.size = len(encoded)
                info.mode = 0o600
                archive.addfile(info, io.BytesIO(encoded))
            os.chmod(temp_path, 0o600)
            _validate_archive(temp_path)
            os.replace(temp_path, final_path)
            os.chmod(final_path, 0o600)
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise
        return {
            "filename": filename,
            "created_at": created,
            "size_bytes": final_path.stat().st_size,
            "file_count": len(manifest_files),
            "scope": "application-data-only",
            "includes_models": False,
        }


def list_backups(data_dir: Path) -> list[dict]:
    backup_root = _backup_root(Path(data_dir))
    results = []
    for path in sorted(backup_root.glob("nr5-data-*.tar.gz"), key=lambda item: item.name, reverse=True):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            manifest = _validate_archive(path)
            results.append({
                "filename": path.name,
                "created_at": manifest["created_at"],
                "size_bytes": path.stat().st_size,
                "file_count": len(manifest["files"]),
                "scope": "application-data-only",
                "includes_models": False,
            })
        except (OSError, tarfile.TarError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            continue
    return results
