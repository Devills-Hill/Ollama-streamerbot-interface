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
import stat
import tarfile
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

_BACKUP_LOCK = threading.RLock()
_SCHEMA_VERSION = 1
_MAX_FILES = 10000
_MAX_SOURCE_ENTRIES = 100000
_MAX_SOURCE_DEPTH = 128
_MAX_TOTAL_BYTES = 1024 * 1024 * 1024
_MAX_MANIFEST_BYTES = 16 * 1024 * 1024
_MAX_ARCHIVE_BYTES = _MAX_TOTAL_BYTES + _MAX_MANIFEST_BYTES + (_MAX_FILES * 3 + 8) * 512 + 1024 * 1024
_MANIFEST_NAME = "backup-manifest.json"


def _backup_root(data_dir: Path) -> Path:
    data_dir = Path(data_dir)
    if data_dir.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    root = data_dir / "backups"
    if root.is_symlink():
        raise ValueError("Backup destination must not be a symbolic link.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Pin the directory itself before changing permissions. A pathname check
    # followed by chmod() could otherwise follow a replacement symlink.
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(root, flags)
    except OSError as error:
        raise ValueError("Backup destination must be a real directory, not a symbolic link.") from error
    try:
        if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise ValueError("Backup destination must be a directory.")
        os.fchmod(descriptor, 0o700)
    finally:
        os.close(descriptor)
    return root


def _source_files(data_dir: Path):
    # fwalk supplies a pinned descriptor for each visited directory. Inspect
    # entries relative to that descriptor rather than resolving names through
    # the process namespace, which could follow a concurrently substituted
    # symlink or escape the application-data tree.
    root = Path(data_dir)
    files = []
    total = 0
    visited_entries = 0
    root_identity = None
    try:
        walker = os.fwalk(root, topdown=True, follow_symlinks=False)
        for current, dirs, names, directory_fd in walker:
            if root_identity is None:
                opened_root = os.fstat(directory_fd)
                try:
                    named_root = os.stat(root, follow_symlinks=False)
                except OSError as error:
                    raise ValueError("Application data root changed during backup enumeration.") from error
                if (not stat.S_ISDIR(opened_root.st_mode)
                        or not stat.S_ISDIR(named_root.st_mode)
                        or (opened_root.st_dev, opened_root.st_ino)
                        != (named_root.st_dev, named_root.st_ino)):
                    raise ValueError("Application data root changed during backup enumeration.")
                root_identity = (opened_root.st_dev, opened_root.st_ino)
            relative_directory = Path(current).relative_to(root)
            if relative_directory == Path("."):
                relative_directory = Path()
            if len(relative_directory.parts) > _MAX_SOURCE_DEPTH:
                raise ValueError("Application data exceeds the safe backup directory-depth limit.")
            visited_entries += len(dirs) + len(names)
            if visited_entries > _MAX_SOURCE_ENTRIES:
                raise ValueError("Application data exceeds the safe backup directory-entry limit.")
            retained_dirs = []
            for name in sorted(dirs):
                relative = (relative_directory / name).as_posix()
                if relative == "backups" or relative.startswith("backups/"):
                    continue
                try:
                    entry_stat = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                except FileNotFoundError:
                    raise ValueError("Application data changed during backup enumeration.")
                if stat.S_ISDIR(entry_stat.st_mode):
                    retained_dirs.append(name)
            dirs[:] = retained_dirs
            for name in sorted(names):
                relative = (relative_directory / name).as_posix()
                if (relative == _MANIFEST_NAME or relative.startswith("backups/")
                        or relative in {"web-ui-token", "runtime.log", "obs-websocket-secret",
                                        "emergency-stop.json", "allowed-networks.json",
                                        "recovery-audit-checkpoint-anchor.json"}):
                    continue
                try:
                    entry_stat = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                except FileNotFoundError:
                    raise ValueError("Application data changed during backup enumeration.")
                if not stat.S_ISREG(entry_stat.st_mode):
                    continue
                if not _safe_archive_relative_path(relative):
                    raise ValueError(
                        "Application data contains a file path that cannot be safely restored from a backup."
                    )
                size = entry_stat.st_size
                total += size
                if len(files) >= _MAX_FILES or total > _MAX_TOTAL_BYTES:
                    raise ValueError("Application data exceeds the safe backup size or file-count limit.")
                files.append((root / relative, relative, size, entry_stat.st_dev, entry_stat.st_ino, *root_identity))
    except OSError as error:
        raise ValueError("Application data could not be safely enumerated for backup.") from error
    return files



def _open_source_file(data_dir: Path, relative: str, expected_root_device: int, expected_root_inode: int) -> int:
    """Open a source beneath the data root without following descendant symlinks."""
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    )
    file_flags = (
        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
    )
    if os.open not in os.supports_dir_fd:
        raise RuntimeError("Backup source opening requires descriptor-relative filesystem operations.")
    current_fd = os.open(data_dir, directory_flags)
    try:
        opened_root = os.fstat(current_fd)
        try:
            named_root = os.stat(data_dir, follow_symlinks=False)
        except OSError as error:
            raise RuntimeError("Application-data directory changed while opening a backup source.") from error
        if (not stat.S_ISDIR(opened_root.st_mode)
                or not stat.S_ISDIR(named_root.st_mode)
                or (opened_root.st_dev, opened_root.st_ino)
                != (named_root.st_dev, named_root.st_ino)
                or (opened_root.st_dev, opened_root.st_ino)
                != (expected_root_device, expected_root_inode)):
            raise RuntimeError("Application-data directory changed while opening a backup source.")
        components = relative.split("/")
        for component in components[:-1]:
            next_fd = os.open(component, directory_flags, dir_fd=current_fd)
            os.close(current_fd)
            current_fd = next_fd
        result_fd = os.open(components[-1], file_flags, dir_fd=current_fd)
        if not stat.S_ISREG(os.fstat(result_fd).st_mode):
            os.close(result_fd)
            raise ValueError("An application-data backup source is not a regular file.")
        return result_fd
    finally:
        os.close(current_fd)


def _unique_manifest_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Backup manifest contains duplicate JSON keys.")
        result[key] = value
    return result


def _reject_manifest_constant(value: str):
    raise ValueError("Backup manifest contains a non-standard JSON number.")


def _safe_archive_relative_path(name: str) -> bool:
    """Accept only bounded, canonical relative paths usable by restore cleanup."""
    if not isinstance(name, str) or not name or "\\" in name:
        return False
    relative = PurePosixPath(name)
    if (relative.is_absolute() or not relative.parts
            or relative.as_posix() != name or ".." in relative.parts
            or len(relative.parts) > _MAX_SOURCE_DEPTH):
        return False
    try:
        encoded = name.encode("utf-8")
        components = [part.encode("utf-8") for part in relative.parts]
    except UnicodeEncodeError:
        return False
    return len(encoded) <= 4096 and all(0 < len(part) <= 255 for part in components)


def _validate_archive(path: Path | object) -> dict:
    if hasattr(path, "read") and hasattr(path, "seek"):
        source = path
        source.seek(0, os.SEEK_END)
        archive_size = source.tell()
        if archive_size < 0 or archive_size > _MAX_ARCHIVE_BYTES:
            raise ValueError("Backup archive exceeds the safe compressed-size limit.")
        source.seek(0)
        with tarfile.open(fileobj=source, mode="r:gz") as archive:
            with archive:
                members = archive.getmembers()
                if len(members) > _MAX_FILES + 1:
                    raise ValueError("Backup contains too many files.")
                names = [member.name for member in members]
                if len(names) != len(set(names)) or names.count(_MANIFEST_NAME) != 1:
                    raise ValueError("Backup archive has duplicate entries or no unique manifest.")
                by_name = {}
                for member in members:
                    relative = PurePosixPath(member.name)
                    if not member.isfile() or not _safe_archive_relative_path(member.name):
                        raise ValueError("Backup archive contains an unsafe entry.")
                    by_name[member.name] = member
                manifest_member = by_name[_MANIFEST_NAME]
                if manifest_member.size > _MAX_MANIFEST_BYTES:
                    raise ValueError("Backup manifest exceeds the safe inspection limit.")
                manifest_stream = archive.extractfile(manifest_member)
                if manifest_stream is None:
                    raise ValueError("Backup manifest is unreadable.")
                manifest_bytes = manifest_stream.read(_MAX_MANIFEST_BYTES + 1)
                if len(manifest_bytes) > _MAX_MANIFEST_BYTES:
                    raise ValueError("Backup manifest exceeds the safe inspection limit.")
                manifest = json.loads(
                    manifest_bytes, object_pairs_hook=_unique_manifest_object,
                    parse_constant=_reject_manifest_constant,
                )
                if (not isinstance(manifest, dict)
                        or type(manifest.get("schema_version")) is not int
                        or manifest.get("schema_version") != _SCHEMA_VERSION
                        or manifest.get("scope") != "application-data-only"
                        or manifest.get("includes_models") is not False
                        or not isinstance(manifest.get("files"), list)
                        or len(manifest["files"]) > _MAX_FILES):
                    raise ValueError("Backup manifest is invalid or unsupported.")
                created_at = manifest.get("created_at")
                if not isinstance(created_at, str):
                    raise ValueError("Backup manifest creation timestamp is invalid.")
                try:
                    created_datetime = datetime.fromisoformat(created_at)
                except ValueError as error:
                    raise ValueError("Backup manifest creation timestamp is invalid.") from error
                if created_datetime.tzinfo is None or created_datetime.utcoffset() != timezone.utc.utcoffset(created_datetime):
                    raise ValueError("Backup manifest creation timestamp must be timezone-aware UTC.")
                records = manifest["files"]
                paths = []
                total = 0
                for record in records:
                    if not isinstance(record, dict) or set(record) != {"path", "size", "sha256"}:
                        raise ValueError("Backup manifest file record is invalid.")
                    name, size, expected_hash = record["path"], record["size"], record["sha256"]
                    if (name == _MANIFEST_NAME or not _safe_archive_relative_path(name)
                            or not isinstance(size, int) or isinstance(size, bool) or size < 0
                            or not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash)):
                        raise ValueError("Backup manifest contains an unsafe file record.")
                    paths.append(name)
                    total += size
                    if total > _MAX_TOTAL_BYTES:
                        raise ValueError("Backup exceeds the safe uncompressed size limit.")
                path_set = set(paths)
                if len(paths) != len(path_set) or set(names) != path_set | {_MANIFEST_NAME}:
                    raise ValueError("Backup archive contents do not match its manifest.")
                # A regular-file path cannot also be a parent directory for
                # another archive member (for example, "prefs" and
                # "prefs/theme.json"). Reject the conflict before extraction.
                for name in paths:
                    components = PurePosixPath(name).parts
                    if any("/".join(components[:index]) in path_set
                           for index in range(1, len(components))):
                        raise ValueError("Backup manifest contains conflicting file and directory paths.")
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
        return manifest
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as error:
        raise ValueError("Backup archive is unavailable or must not be a symbolic link.") from error
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise ValueError("Backup archive must be a regular file.")
        with os.fdopen(descriptor, "rb") as source:
            descriptor = -1
            return _validate_archive(source)
    finally:
        if descriptor >= 0:
            os.close(descriptor)

def create_backup(data_dir: Path) -> dict:
    data_dir = Path(data_dir)
    if data_dir.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup_root = _backup_root(data_dir)
    # All archive publication operations are relative to one pinned directory
    # descriptor. Do not silently fall back to raceable pathname operations.
    # os.replace() shares os.rename()'s dir_fd implementation, but CPython
    # advertises only os.rename in supports_dir_fd.
    required_dir_fd = (os.open, os.stat, os.unlink, os.rename)
    if any(operation not in os.supports_dir_fd for operation in required_dir_fd):
        raise RuntimeError("Backup publication requires descriptor-relative filesystem operations.")
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        directory_descriptor = os.open(backup_root, directory_flags)
    except OSError as error:
        raise ValueError("Backup destination must be a real directory, not a symbolic link.") from error
    temporary_name = None
    temporary_identity = None
    archive_stream = None
    replaced = False
    try:
        pinned_stat = os.fstat(directory_descriptor)
        try:
            path_stat = os.stat(backup_root, follow_symlinks=False)
        except OSError as error:
            raise RuntimeError("Backup directory changed before publication.") from error
        if (not stat.S_ISDIR(pinned_stat.st_mode) or not stat.S_ISDIR(path_stat.st_mode)
                or (pinned_stat.st_dev, pinned_stat.st_ino) != (path_stat.st_dev, path_stat.st_ino)):
            raise RuntimeError("Backup directory changed before publication.")
        with _BACKUP_LOCK:
            files = _source_files(data_dir)
            created = datetime.now(timezone.utc).isoformat(timespec="seconds")
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            filename = f"nr5-data-{stamp}-{secrets.token_hex(4)}.tar.gz"
            # O_EXCL + O_NOFOLLOW + dir_fd pins temporary creation to the
            # already-validated backup directory and prevents name substitution.
            temp_flags = (
                os.O_RDWR | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
            )
            for _ in range(10):
                candidate = f".backup-{secrets.token_hex(16)}.tmp"
                try:
                    descriptor = os.open(candidate, temp_flags, 0o600, dir_fd=directory_descriptor)
                except FileExistsError:
                    continue
                temporary_name = candidate
                break
            else:
                raise RuntimeError("Could not allocate a unique temporary backup archive.")
            temporary_stat = os.fstat(descriptor)
            if not stat.S_ISREG(temporary_stat.st_mode) or temporary_stat.st_nlink != 1:
                os.close(descriptor)
                raise RuntimeError("Temporary backup archive must be a singly-linked regular file.")
            temporary_identity = (temporary_stat.st_dev, temporary_stat.st_ino)
            archive_stream = os.fdopen(descriptor, "w+b")

            class BoundedArchiveWriter:
                """Reject compressed output before it exceeds the restore size limit."""
                def __init__(self, target):
                    self.target = target

                def write(self, data):
                    if self.target.tell() + len(data) > _MAX_ARCHIVE_BYTES:
                        raise ValueError("Backup archive exceeds the maximum supported compressed size.")
                    return self.target.write(data)

                def __getattr__(self, name):
                    return getattr(self.target, name)

            bounded_archive_stream = BoundedArchiveWriter(archive_stream)
            manifest_files = []
            with tarfile.open(fileobj=bounded_archive_stream, mode="w:gz") as archive:
                for (_path, relative, expected_size, expected_device, expected_inode,
                     expected_root_device, expected_root_inode) in files:
                    digest = hashlib.sha256()
                    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0)
                    try:
                        source_descriptor = _open_source_file(
                            data_dir, relative, expected_root_device, expected_root_inode
                        )
                    except OSError as error:
                        raise ValueError("An application-data file became unavailable or unsafe during backup.") from error
                    try:
                        source_stat = os.fstat(source_descriptor)
                        if (not stat.S_ISREG(source_stat.st_mode)
                                or (source_stat.st_dev, source_stat.st_ino) != (expected_device, expected_inode)):
                            raise ValueError("An application-data backup source changed identity after enumeration.")
                        with os.fdopen(source_descriptor, "rb") as stream:
                            source_descriptor = -1
                            info = archive.gettarinfo(relative, arcname=relative, fileobj=stream)
                            if not info.isfile() or info.size != expected_size or info.size != source_stat.st_size:
                                raise ValueError("An application-data file changed while the backup was being prepared.")
                            info.mode = 0o600

                            class HashingReader:
                                def __init__(self, source):
                                    self.source = source
                                    self.bytes_read = 0

                                def read(self, size=-1):
                                    chunk = self.source.read(size)
                                    digest.update(chunk)
                                    self.bytes_read += len(chunk)
                                    return chunk

                            hashing_reader = HashingReader(stream)
                            archive.addfile(info, hashing_reader)
                            final_source_stat = os.fstat(stream.fileno())
                            source_identity_before = (
                                source_stat.st_dev, source_stat.st_ino, source_stat.st_mode,
                                source_stat.st_size, source_stat.st_mtime_ns, source_stat.st_ctime_ns,
                            )
                            source_identity_after = (
                                final_source_stat.st_dev, final_source_stat.st_ino, final_source_stat.st_mode,
                                final_source_stat.st_size, final_source_stat.st_mtime_ns, final_source_stat.st_ctime_ns,
                            )
                            if (hashing_reader.bytes_read != expected_size
                                    or source_identity_before != source_identity_after):
                                raise ValueError("An application-data file changed while its backup copy was being read.")
                    finally:
                        if source_descriptor >= 0:
                            os.close(source_descriptor)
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
                if len(encoded) > _MAX_MANIFEST_BYTES:
                    raise ValueError(
                        "Backup manifest exceeds the safe inspection limit; reduce the number or path lengths of stored files."
                    )
                info = tarfile.TarInfo(_MANIFEST_NAME)
                info.size = len(encoded)
                info.mode = 0o600
                archive.addfile(info, io.BytesIO(encoded))
            archive_stream.flush()
            completed_temp_stat = os.fstat(archive_stream.fileno())
            if (not stat.S_ISREG(completed_temp_stat.st_mode)
                    or completed_temp_stat.st_nlink != 1
                    or (completed_temp_stat.st_dev, completed_temp_stat.st_ino) != temporary_identity):
                raise ValueError("Temporary backup archive identity changed during preparation.")
            archive_stream.seek(0)
            _validate_archive(archive_stream)
            archive_stream.flush()
            os.fsync(archive_stream.fileno())
            archive_stream.close()
            archive_stream = None
            # Bind the temporary name to the file descriptor that was written
            # and validated before allowing that name to be published.
            current_temp_stat = os.stat(
                temporary_name, dir_fd=directory_descriptor, follow_symlinks=False
            )
            if (not stat.S_ISREG(current_temp_stat.st_mode)
                    or current_temp_stat.st_nlink != 1
                    or (current_temp_stat.st_dev, current_temp_stat.st_ino) != temporary_identity):
                raise RuntimeError("Temporary backup archive name was substituted before publication.")
            # Recheck the directory name before descriptor-relative publication.
            current_path_stat = os.stat(backup_root, follow_symlinks=False)
            if (not stat.S_ISDIR(current_path_stat.st_mode)
                    or (pinned_stat.st_dev, pinned_stat.st_ino)
                    != (current_path_stat.st_dev, current_path_stat.st_ino)):
                raise RuntimeError("Backup directory changed during archive preparation.")
            os.replace(
                temporary_name, filename,
                src_dir_fd=directory_descriptor, dst_dir_fd=directory_descriptor,
            )
            replaced = True
            temporary_name = None
            # Persist the new directory entry on the same pinned directory.
            os.fsync(directory_descriptor)
            final_stat = os.stat(filename, dir_fd=directory_descriptor, follow_symlinks=False)
            if not stat.S_ISREG(final_stat.st_mode):
                raise RuntimeError("Published backup archive is not a regular file.")
            return {
                "filename": filename,
                "created_at": created,
                "size_bytes": final_stat.st_size,
                "file_count": len(manifest_files),
                "scope": "application-data-only",
                "includes_models": False,
            }
    except Exception as error:
        if archive_stream is not None:
            try:
                archive_stream.close()
            except OSError:
                pass
        if temporary_name is not None and not replaced:
            try:
                cleanup_stat = os.stat(
                    temporary_name, dir_fd=directory_descriptor, follow_symlinks=False
                )
                if (stat.S_ISREG(cleanup_stat.st_mode) and cleanup_stat.st_nlink == 1
                        and (cleanup_stat.st_dev, cleanup_stat.st_ino) == temporary_identity):
                    os.unlink(temporary_name, dir_fd=directory_descriptor)
            except OSError:
                pass
        if replaced:
            raise RuntimeError(
                "Backup archive was published, but directory durability is ambiguous; "
                "reload the backup list before retrying."
            ) from error
        raise
    finally:
        os.close(directory_descriptor)


def _inspect_archive_file(path: Path) -> tuple[dict, int]:
    """Validate an archive and obtain its size from the same pinned file handle."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0))
    except OSError as error:
        raise ValueError("Backup archive is unavailable or must not be a symbolic link.") from error
    try:
        file_stat = os.fstat(descriptor)
        if not stat.S_ISREG(file_stat.st_mode):
            raise ValueError("Backup archive must be a regular file.")
        with os.fdopen(descriptor, "rb") as source:
            descriptor = -1
            try:
                manifest = _validate_archive(source)
            except (tarfile.TarError, OSError) as exc:
                raise ValueError("Backup archive is not a valid gzip tar archive.") from exc
            return manifest, os.fstat(source.fileno()).st_size
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def list_backups(data_dir: Path) -> list[dict]:
    backup_root = _backup_root(Path(data_dir))
    results = []
    # Keep archive validation and metadata reads atomic with retention pruning.
    with _BACKUP_LOCK:
        for path in sorted(backup_root.glob("nr5-data-*.tar.gz"), key=lambda item: item.name, reverse=True):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                manifest, size_bytes = _inspect_archive_file(path)
                results.append({
                    "filename": path.name,
                    "created_at": manifest["created_at"],
                    "size_bytes": size_bytes,
                    "file_count": len(manifest["files"]),
                    "scope": "application-data-only",
                    "includes_models": False,
                })
            except Exception:
                continue
    return results


def inspect_backup(data_dir: Path, filename: str) -> dict:
    """Return verified archive metadata without extracting or changing application data."""
    if not isinstance(filename, str) or not re.fullmatch(r"nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz", filename):
        raise ValueError("Backup filename is invalid.")
    root = _backup_root(Path(data_dir))
    path = root / filename
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError("Backup does not exist.")
    # Retention pruning and restore must not remove an archive mid-inspection.
    with _BACKUP_LOCK:
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError("Backup does not exist.")
        manifest, size_bytes = _inspect_archive_file(path)
    return {
        "filename": filename,
        "created_at": manifest["created_at"],
        "size_bytes": size_bytes,
        "file_count": len(manifest["files"]),
        "scope": manifest["scope"],
        "includes_models": False,
        "files": [
            {"path": item["path"], "size_bytes": item["size"], "sha256": item["sha256"]}
            for item in manifest["files"]
        ],
        "integrity": "verified",
        "restore_effect": "Replaces application data files and folders; preserves the backups folder and model volume.",
    }


def restore_backup(data_dir: Path, filename: str) -> dict:
    """Restore a verified application-data snapshot with a pre-restore checkpoint.

    The caller must ensure the chatbot runtime is stopped. Model files and the
    backup directory are never modified. All current application-data entries
    are moved to a rollback staging area before the validated snapshot is
    installed; a failed installation moves the previous entries back.
    """
    data_dir = Path(data_dir)
    if data_dir.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    if not isinstance(filename, str) or not re.fullmatch(r"nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz", filename):
        raise ValueError("Backup filename is invalid.")
    # Match the scheduler's global order: application stores and schedule
    # metadata first, then the archive lock. create_backup() re-enters the
    # archive lock while producing the pre-restore safety checkpoint.
    # Keep restore transaction moves anchored to pinned directory descriptors.
    # Fail closed rather than falling back to pathname-based replacement.
    required_dir_fd = (os.open, os.stat, os.rename, os.mkdir, os.unlink, os.rmdir)
    if (not all(operation in os.supports_dir_fd for operation in required_dir_fd)
            or os.listdir not in os.supports_fd):
        raise RuntimeError("This platform cannot safely perform descriptor-relative backup restores.")

    from backup_scheduler import application_data_snapshot_lock
    with application_data_snapshot_lock():
        with _BACKUP_LOCK:
            backup_root = _backup_root(data_dir)
            # Pin the backup directory itself and open the selected archive
            # relative to it. This prevents a substituted intermediate directory
            # or final archive symlink from being followed during archive open.
            directory_flags = (
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
            )
            try:
                backup_root_fd = os.open(backup_root, directory_flags)
            except OSError as error:
                raise ValueError("Backup destination must be a real directory, not a symbolic link.") from error
            try:
                backup_root_stat = os.fstat(backup_root_fd)
                backup_root_path_stat = os.stat(backup_root, follow_symlinks=False)
                if (not stat.S_ISDIR(backup_root_stat.st_mode)
                        or not stat.S_ISDIR(backup_root_path_stat.st_mode)
                        or (backup_root_stat.st_dev, backup_root_stat.st_ino)
                        != (backup_root_path_stat.st_dev, backup_root_path_stat.st_ino)):
                    raise RuntimeError("Backup directory changed while opening the restore source.")
                try:
                    backup_descriptor = os.open(
                        filename,
                        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                        | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0),
                        dir_fd=backup_root_fd,
                    )
                except OSError as error:
                    raise ValueError("Backup archive is unavailable or must not be a symbolic link.") from error
                try:
                    backup_initial_stat = os.fstat(backup_descriptor)
                    archive_entry_stat = os.stat(
                        filename, dir_fd=backup_root_fd, follow_symlinks=False,
                    )
                    if (not stat.S_ISREG(backup_initial_stat.st_mode)
                            or not stat.S_ISREG(archive_entry_stat.st_mode)
                            or (backup_initial_stat.st_dev, backup_initial_stat.st_ino)
                            != (archive_entry_stat.st_dev, archive_entry_stat.st_ino)):
                        raise RuntimeError(
                            "Backup archive entry changed while its restore descriptor was opened."
                        )
                except Exception:
                    os.close(backup_descriptor)
                    backup_descriptor = -1
                    raise
            finally:
                os.close(backup_root_fd)

            def verify_backup_archive_unchanged():
                current = os.fstat(backup_descriptor if backup_descriptor >= 0 else backup_stream.fileno())
                initial_identity = (
                    backup_initial_stat.st_dev, backup_initial_stat.st_ino,
                    backup_initial_stat.st_size, backup_initial_stat.st_mtime_ns,
                    backup_initial_stat.st_ctime_ns,
                )
                current_identity = (
                    current.st_dev, current.st_ino, current.st_size,
                    current.st_mtime_ns, current.st_ctime_ns,
                )
                if not stat.S_ISREG(current.st_mode) or current_identity != initial_identity:
                    raise RuntimeError(
                        "Backup archive changed while restore was validating or extracting it."
                    )

            # Pin the application-data directory before creating transaction
            # directories. Create each child relative to that descriptor and open
            # it immediately, so setup cleanup never follows a mutable pathname.
            directory_flags = (
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
            )
            data_fd = stage_fd = rollback_fd = -1
            stage_name = rollback_name = None
            stage_identity = rollback_identity = None
            try:
                data_fd = os.open(data_dir, directory_flags)
                data_stat = os.fstat(data_fd)
                current_data_stat = os.stat(data_dir, follow_symlinks=False)
                if (not stat.S_ISDIR(data_stat.st_mode)
                        or (data_stat.st_dev, data_stat.st_ino)
                        != (current_data_stat.st_dev, current_data_stat.st_ino)):
                    raise RuntimeError("Application-data directory changed during restore setup.")
                checkpoint = create_backup(data_dir)

                def verify_pinned_data_directory():
                    opened = os.fstat(data_fd)
                    try:
                        current = os.stat(data_dir, follow_symlinks=False)
                    except OSError as error:
                        raise RuntimeError(
                            "Application-data directory is no longer reachable at its configured path."
                        ) from error
                    if (not stat.S_ISDIR(current.st_mode)
                            or (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino)):
                        raise RuntimeError(
                            "Application-data directory changed during backup checkpoint creation or restore."
                        )

                # create_backup() necessarily uses the configured pathname. Confirm
                # that it did not change while the safety checkpoint was produced.
                verify_pinned_data_directory()

                def create_transaction_directory(prefix):
                    for _ in range(100):
                        candidate = prefix + next(tempfile._get_candidate_names())
                        try:
                            os.mkdir(candidate, mode=0o700, dir_fd=data_fd)
                        except FileExistsError:
                            continue
                        descriptor = -1
                        try:
                            descriptor = os.open(candidate, directory_flags, dir_fd=data_fd)
                            identity = os.fstat(descriptor)
                            if not stat.S_ISDIR(identity.st_mode):
                                raise RuntimeError("Restore transaction entry is not a directory.")
                            os.fsync(data_fd)
                            return candidate, descriptor, (identity.st_dev, identity.st_ino)
                        except Exception:
                            if descriptor >= 0:
                                os.close(descriptor)
                            # If opening or pinning fails, leave the newly
                            # created name untouched rather than risk deleting
                            # a replacement entry during setup cleanup.
                            raise
                    raise RuntimeError("Could not allocate a unique restore transaction directory.")

                stage_name, stage_fd, stage_identity = create_transaction_directory(".restore-stage-")
                rollback_name, rollback_fd, rollback_identity = create_transaction_directory(".restore-rollback-")
                stage = data_dir / stage_name
                rollback = data_dir / rollback_name
            except Exception:
                if backup_descriptor >= 0:
                    os.close(backup_descriptor)
                    backup_descriptor = -1
                for name, descriptor, identity in (
                    (rollback_name, rollback_fd, rollback_identity),
                    (stage_name, stage_fd, stage_identity),
                ):
                    if descriptor >= 0:
                        try:
                            os.close(descriptor)
                        except OSError:
                            pass
                    if name is not None and data_fd >= 0:
                        try:
                            current = os.stat(name, dir_fd=data_fd, follow_symlinks=False)
                            if (identity is not None and stat.S_ISDIR(current.st_mode)
                                    and (current.st_dev, current.st_ino) == identity):
                                os.rmdir(name, dir_fd=data_fd)
                        except OSError:
                            pass
                if data_fd >= 0:
                    os.close(data_fd)
                raise
            moved_old = []
            installed = []
            restored_file_count = 0
            committed = False
            try:
                def remove_tree_entry(parent_fd, entry_name, depth=0, budget=None):
                    if budget is None:
                        budget = [0]
                    if depth > 128:
                        raise RuntimeError("Restore transaction cleanup exceeds the safe directory depth.")
                    budget[0] += 1
                    if budget[0] > 100000:
                        raise RuntimeError("Restore transaction cleanup exceeds the safe entry limit.")
                    entry_stat = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                    if stat.S_ISDIR(entry_stat.st_mode):
                        child_fd = os.open(entry_name, directory_flags, dir_fd=parent_fd)
                        try:
                            opened = os.fstat(child_fd)
                            if (not stat.S_ISDIR(opened.st_mode)
                                    or (opened.st_dev, opened.st_ino) != (entry_stat.st_dev, entry_stat.st_ino)):
                                raise RuntimeError("Restore transaction directory changed during cleanup.")
                            for nested_name in os.listdir(child_fd):
                                remove_tree_entry(child_fd, nested_name, depth + 1, budget)
                            current = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                            if (not stat.S_ISDIR(current.st_mode)
                                    or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino)):
                                raise RuntimeError("Restore transaction directory was replaced during cleanup.")
                        finally:
                            os.close(child_fd)
                        os.rmdir(entry_name, dir_fd=parent_fd)
                    else:
                        # Recheck the directory entry immediately before unlink.
                        # unlinkat never follows a symlink, but without this check
                        # a swapped name could still cause deletion of a replacement.
                        current = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                        if ((current.st_dev, current.st_ino, stat.S_IFMT(current.st_mode))
                                != (entry_stat.st_dev, entry_stat.st_ino, stat.S_IFMT(entry_stat.st_mode))):
                            raise RuntimeError("Restore transaction entry was replaced during cleanup.")
                        os.unlink(entry_name, dir_fd=parent_fd)

                def remove_directory_contents(directory_fd):
                    budget = [0]
                    for entry_name in os.listdir(directory_fd):
                        remove_tree_entry(directory_fd, entry_name, 1, budget)

                def remove_extracted_file(parent_fd, file_name, identity):
                    try:
                        current = os.stat(file_name, dir_fd=parent_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        return
                    if (not stat.S_ISREG(current.st_mode)
                            or (current.st_dev, current.st_ino) != identity):
                        raise RuntimeError(
                            "A staged restore file was replaced; refusing to remove the replacement."
                        )
                    os.unlink(file_name, dir_fd=parent_fd)
                    os.fsync(parent_fd)

                with os.fdopen(backup_descriptor, "rb") as backup_stream:
                    backup_descriptor = -1
                    manifest = _validate_archive(backup_stream)
                    verify_backup_archive_unchanged()
                    backup_stream.seek(0)
                    with tarfile.open(fileobj=backup_stream, mode="r:gz") as archive:
                        for record in manifest["files"]:
                            relative = PurePosixPath(record["path"])
                            # Dashboard authentication and the current emergency-stop
                            # state are local security controls, not restorable snapshot data.
                            if record["path"] in {"web-ui-token", "emergency-stop.json", "allowed-networks.json", "runtime.log", "recovery-audit-checkpoint-anchor.json"}:
                                continue
                            # Resolve/create each staging parent beneath the pinned
                            # stage descriptor. No archive path component is ever
                            # followed through a pathname or a symbolic link.
                            parent_fd = stage_fd
                            owned_parent_fd = False
                            try:
                                for component in relative.parts[:-1]:
                                    created = False
                                    try:
                                        os.mkdir(component, mode=0o700, dir_fd=parent_fd)
                                        created = True
                                    except FileExistsError:
                                        pass
                                    if created:
                                        os.fsync(parent_fd)
                                    # Bind the opened staging directory to the
                                    # no-follow entry observed through its parent.
                                    # O_DIRECTORY|O_NOFOLLOW prevents symlink traversal;
                                    # this identity comparison also rejects a directory
                                    # swapped between the stat and open operations.
                                    component_stat = os.stat(
                                        component, dir_fd=parent_fd, follow_symlinks=False,
                                    )
                                    if not stat.S_ISDIR(component_stat.st_mode):
                                        raise RuntimeError(
                                            "A staged restore parent is not a real directory."
                                        )
                                    child_fd = os.open(component, directory_flags, dir_fd=parent_fd)
                                    try:
                                        opened_child = os.fstat(child_fd)
                                        if (not stat.S_ISDIR(opened_child.st_mode)
                                                or (opened_child.st_dev, opened_child.st_ino)
                                                != (component_stat.st_dev, component_stat.st_ino)):
                                            raise RuntimeError(
                                                "A staged restore parent changed while being opened."
                                            )
                                    except Exception:
                                        os.close(child_fd)
                                        raise
                                    if owned_parent_fd:
                                        os.close(parent_fd)
                                    parent_fd = child_fd
                                    owned_parent_fd = True

                                flags = (
                                    os.O_WRONLY | os.O_CREAT | os.O_EXCL
                                    | getattr(os, "O_NOFOLLOW", 0)
                                    | getattr(os, "O_CLOEXEC", 0)
                                )
                                file_fd = os.open(relative.parts[-1], flags, 0o600, dir_fd=parent_fd)
                                opened_file = os.fstat(file_fd)
                                if not stat.S_ISREG(opened_file.st_mode):
                                    os.close(file_fd)
                                    file_fd = -1
                                    raise RuntimeError("Staged restore entry is not a regular file.")
                                extracted_identity = (opened_file.st_dev, opened_file.st_ino)
                                source = archive.extractfile(record["path"])
                                if source is None:
                                    os.close(file_fd)
                                    file_fd = -1
                                    remove_extracted_file(parent_fd, relative.parts[-1], extracted_identity)
                                    raise ValueError("A backup file could not be read.")
                                try:
                                    copied_size = 0
                                    extracted_digest = hashlib.sha256()
                                    with os.fdopen(file_fd, "wb") as output, source:
                                        file_fd = -1
                                        while True:
                                            chunk = source.read(1024 * 1024)
                                            if not chunk:
                                                break
                                            copied_size += len(chunk)
                                            if copied_size > record["size"]:
                                                raise ValueError(
                                                    "Extracted backup file exceeds its manifest size."
                                                )
                                            extracted_digest.update(chunk)
                                            written = output.write(chunk)
                                            if written != len(chunk):
                                                raise OSError("Could not write the complete restored file.")
                                        if copied_size != record["size"]:
                                            raise ValueError(
                                                "Extracted backup file size does not match its manifest."
                                            )
                                        if extracted_digest.hexdigest() != record["sha256"]:
                                            raise ValueError(
                                                "Extracted backup file integrity does not match its manifest."
                                            )
                                        output.flush()
                                        os.fchmod(output.fileno(), 0o600)
                                        staged_stat = os.fstat(output.fileno())
                                        if (not stat.S_ISREG(staged_stat.st_mode)
                                                or (staged_stat.st_dev, staged_stat.st_ino)
                                                != extracted_identity
                                                or staged_stat.st_size != record["size"]):
                                            raise RuntimeError(
                                                "Staged restore file identity or size changed during extraction."
                                            )
                                        os.fsync(output.fileno())
                                    # Confirm the staging name still refers to the
                                    # exact file written through the pinned descriptor.
                                    named_stat = os.stat(
                                        relative.parts[-1], dir_fd=parent_fd,
                                        follow_symlinks=False,
                                    )
                                    if (not stat.S_ISREG(named_stat.st_mode)
                                            or (named_stat.st_dev, named_stat.st_ino)
                                            != extracted_identity
                                            or named_stat.st_size != record["size"]):
                                        raise RuntimeError(
                                            "Staged restore file was replaced during extraction."
                                        )
                                    os.fsync(parent_fd)
                                except Exception:
                                    if file_fd >= 0:
                                        os.close(file_fd)
                                    remove_extracted_file(
                                        parent_fd, relative.parts[-1], extracted_identity,
                                    )
                                    raise
                                restored_file_count += 1
                            finally:
                                if owned_parent_fd:
                                    os.close(parent_fd)
                    # Reject any concurrent archive rewrite observed during the
                    # extraction pass before existing application data is moved.
                    verify_backup_archive_unchanged()

                # Inventory the existing tree through the pinned application-data
                # descriptor. Never resolve a child through a pathname or follow a
                # substituted directory/symlink during this safety check.
                def inspect_existing_tree(directory_fd, depth=0, budget=None):
                    if budget is None:
                        budget = [0]
                    if depth > 128:
                        raise ValueError("Restore refused because application data exceeds the safe directory depth.")
                    for entry_name in os.listdir(directory_fd):
                        budget[0] += 1
                        if budget[0] > 100000:
                            raise ValueError("Restore refused because application data exceeds the safe inventory limit.")
                        entry_stat = os.stat(entry_name, dir_fd=directory_fd, follow_symlinks=False)
                        if stat.S_ISLNK(entry_stat.st_mode):
                            raise ValueError("Restore refused because application data contains a symbolic link.")
                        if stat.S_ISDIR(entry_stat.st_mode):
                            child_fd = os.open(entry_name, directory_flags, dir_fd=directory_fd)
                            try:
                                opened = os.fstat(child_fd)
                                if (not stat.S_ISDIR(opened.st_mode)
                                        or (opened.st_dev, opened.st_ino)
                                        != (entry_stat.st_dev, entry_stat.st_ino)):
                                    raise RuntimeError("Application data changed during restore inventory.")
                                inspect_existing_tree(child_fd, depth + 1, budget)
                            finally:
                                os.close(child_fd)

                inspect_existing_tree(data_fd)


                # Reconfirm that the descriptor still represents the configured
                # application-data path immediately before the first destructive move.
                verify_pinned_data_directory()
                preserved = {"backups", "web-ui-token", "obs-websocket-secret", "runtime.log", "emergency-stop.json", "allowed-networks.json", "recovery-audit-checkpoint-anchor.json", stage_name, rollback_name}
                for child_name in os.listdir(data_fd):
                    if child_name in preserved:
                        continue
                    os.replace(child_name, child_name, src_dir_fd=data_fd, dst_dir_fd=rollback_fd)
                    moved_old.append(child_name)

                for child_name in os.listdir(stage_fd):
                    os.replace(child_name, child_name, src_dir_fd=stage_fd, dst_dir_fd=data_fd)
                    installed.append(child_name)

                # Make both sides of the transaction durable before declaring
                # commit. A failed fsync leaves the outcome explicitly uncertain.
                # Do not declare success if the configured data path was
                # detached while the transaction was being installed.
                verify_pinned_data_directory()
                os.fsync(rollback_fd)
                os.fsync(stage_fd)
                os.fsync(data_fd)
                committed = True
                # The restored settings and memory files are now in place. Keep
                # the pre-restore checkpoint in backups/ for immediate recovery.
                try:
                    remove_directory_contents(rollback_fd)
                    os.fsync(rollback_fd)
                    remove_directory_contents(stage_fd)
                    os.fsync(stage_fd)
                    os.rmdir(rollback_name, dir_fd=data_fd)
                    os.rmdir(stage_name, dir_fd=data_fd)
                    os.fsync(data_fd)
                except Exception as cleanup_error:
                    # Identity checks and bounded-cleanup guards can fail with
                    # RuntimeError as well as filesystem OSError. Once committed,
                    # every cleanup failure has the same ambiguous-recovery status.
                    raise RuntimeError(
                        "Restore committed, but transaction cleanup or its durability "
                        "could not be confirmed. Inspect the restore and recovery directories "
                        "before retrying."
                    ) from cleanup_error
                return {
                    "restored": True,
                    "filename": filename,
                    "file_count": restored_file_count,
                    "safety_checkpoint": checkpoint["filename"],
                    "models_preserved": True,
                    "backups_preserved": True,
                    "runtime_restarted": False,
                }
            except Exception as restore_error:
                if committed:
                    raise
                # Remove only entries installed by this transaction. Entries that
                # were never moved into rollback remain untouched in data_dir.
                import shutil
                def remove_installed_entry(parent_fd, entry_name, depth=0, budget=None):
                    if budget is None:
                        budget = [0]
                    if depth > 128:
                        raise RuntimeError("Installed restore data exceeds the safe cleanup depth.")
                    budget[0] += 1
                    if budget[0] > 100000:
                        raise RuntimeError("Installed restore data exceeds the safe cleanup limit.")
                    entry_stat = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                    if stat.S_ISDIR(entry_stat.st_mode):
                        child_fd = os.open(entry_name, directory_flags, dir_fd=parent_fd)
                        try:
                            opened = os.fstat(child_fd)
                            if (not stat.S_ISDIR(opened.st_mode)
                                    or (opened.st_dev, opened.st_ino)
                                    != (entry_stat.st_dev, entry_stat.st_ino)):
                                raise RuntimeError("Installed restore directory changed during cleanup.")
                            for nested_name in os.listdir(child_fd):
                                remove_installed_entry(child_fd, nested_name, depth + 1, budget)
                            current = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                            if (not stat.S_ISDIR(current.st_mode)
                                    or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino)):
                                raise RuntimeError("Installed restore directory was replaced during cleanup.")
                        finally:
                            os.close(child_fd)
                        os.rmdir(entry_name, dir_fd=parent_fd)
                    else:
                        # unlink() does not follow symlinks. Revalidate the
                        # entry identity first so an observed substitution is
                        # preserved for recovery rather than deleted.
                        current = os.stat(entry_name, dir_fd=parent_fd, follow_symlinks=False)
                        if ((current.st_dev, current.st_ino, stat.S_IFMT(current.st_mode))
                                != (entry_stat.st_dev, entry_stat.st_ino, stat.S_IFMT(entry_stat.st_mode))):
                            raise RuntimeError("Installed restore entry was replaced during cleanup.")
                        os.unlink(entry_name, dir_fd=parent_fd)

                cleanup_error = None
                for name in reversed(installed):
                    try:
                        remove_installed_entry(data_fd, name)
                    except FileNotFoundError:
                        continue
                    except Exception as error:
                        cleanup_error = error
                        break
                if cleanup_error is not None:
                    # Do not move originals back over a partially cleaned install.
                    # Keep rollback intact for manual recovery instead.
                    raise RuntimeError(
                        "Restore failed and installed-entry cleanup was incomplete. "
                        f"Original data remains in recovery directory {rollback}; "
                        "do not remove that directory."
                    ) from cleanup_error

                # Restore each original entry independently. If any move fails,
                # leave every not-yet-restored entry in rollback for manual recovery.
                rollback_error = None
                for name in moved_old:
                    try:
                        os.replace(name, name, src_dir_fd=rollback_fd, dst_dir_fd=data_fd)
                    except OSError as error:
                        rollback_error = error
                        break
                if rollback_error is not None:
                    remaining = sorted(os.listdir(rollback_fd))
                    raise RuntimeError(
                        "Restore failed and automatic rollback was incomplete. "
                        f"Original data remains in recovery directory {rollback}; "
                        f"remaining entries: {', '.join(remaining)}"
                    ) from rollback_error
                if moved_old:
                    try:
                        # These descriptors are valid once the first original
                        # entry has been moved into the rollback directory.
                        os.fsync(rollback_fd)
                        os.fsync(data_fd)
                    except OSError as durability_error:
                        raise RuntimeError(
                            "Restore failed; original entries were moved back, but rollback "
                            "directory durability is ambiguous. Inspect application data before retrying."
                        ) from durability_error
                raise restore_error
            finally:
                stage_cleanup_error = None
                if stage_fd >= 0:
                    try:
                        remove_directory_contents(stage_fd)
                        os.fsync(stage_fd)
                    except Exception as error:
                        # Preserve the staging directory for inspection rather
                        # than allowing a cleanup guard failure to silently
                        # replace the primary restore outcome.
                        stage_cleanup_error = error
                if (stage_cleanup_error is None and stage_name is not None
                        and data_fd >= 0 and stage_fd >= 0):
                    try:
                        if os.listdir(stage_fd):
                            raise RuntimeError("Restore staging directory is not empty after cleanup.")
                        current_stage = os.stat(
                            stage_name, dir_fd=data_fd, follow_symlinks=False,
                        )
                        if (not stat.S_ISDIR(current_stage.st_mode)
                                or stage_identity is None
                                or (current_stage.st_dev, current_stage.st_ino) != stage_identity):
                            raise RuntimeError("Restore staging directory was replaced before cleanup.")
                        os.rmdir(stage_name, dir_fd=data_fd)
                        os.fsync(data_fd)
                    except FileNotFoundError:
                        # The successful commit path already removed this directory.
                        pass
                    except Exception as error:
                        stage_cleanup_error = error
                # Preserve any rollback directory that may contain original data.
                if rollback_fd >= 0:
                    try:
                        if not os.listdir(rollback_fd):
                            os.rmdir(rollback.name, dir_fd=data_fd)
                            os.fsync(data_fd)
                    except OSError:
                        pass
                close_error = None
                for descriptor in (data_fd, stage_fd, rollback_fd):
                    if descriptor >= 0:
                        try:
                            os.close(descriptor)
                        except OSError as error:
                            if close_error is None:
                                close_error = error
                if stage_cleanup_error is not None:
                    status = "Restore committed, but " if committed else "Restore did not complete, and "
                    raise RuntimeError(
                        status + "staging cleanup could not be confirmed; inspect the "
                        "preserved restore staging directory before retrying."
                    ) from stage_cleanup_error
                if close_error is not None:
                    status = "Restore committed, but " if committed else "Restore processing ended, but "
                    raise RuntimeError(
                        status + "transaction descriptors could not all be closed cleanly."
                    ) from close_error
