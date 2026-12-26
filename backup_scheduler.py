"""Opt-in scheduled application-data backups with bounded retention.

The scheduler only creates verified application-data archives. It never stops
services, touches model files or changes Docker volumes.
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import stat
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backup_manager import _BACKUP_LOCK, create_backup, list_backups

_LOG = logging.getLogger("saint-backup-scheduler")
_SCHEMA_VERSION = 1
_DEFAULTS = {
    "enabled": False,
    "interval_hours": 24,
    "retention_count": 14,
    "last_run_at": None,
    "last_filename": None,
}
_LOCK = threading.RLock()
BACKUP_SCHEDULE_LOCK = _LOCK
_START_LOCK = threading.Lock()
_THREAD = None
_STOP_EVENT = threading.Event()
_ARCHIVE_RE = re.compile(r"nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz")


def _path(data_dir: Path) -> Path:
    root = Path(data_dir)
    if root.is_symlink():
        raise ValueError("Application data directory must not be a symbolic link.")
    root.mkdir(parents=True, exist_ok=True)
    path = root / "backup-schedule.json"
    if path.is_symlink():
        raise ValueError("Backup schedule must not be a symbolic link.")
    return path


def _clean(value: object) -> dict:
    if not isinstance(value, dict) or set(value) != set(_DEFAULTS):
        raise ValueError("Backup schedule has an unsupported shape.")
    if not isinstance(value["enabled"], bool):
        raise ValueError("Backup schedule enabled must be boolean.")
    for key, low, high in (("interval_hours", 6, 168), ("retention_count", 1, 60)):
        item = value[key]
        if isinstance(item, bool) or not isinstance(item, int) or not low <= item <= high:
            raise ValueError(f"{key} must be between {low} and {high}.")
    for key in ("last_run_at", "last_filename"):
        item = value[key]
        if item is not None and not isinstance(item, str):
            raise ValueError(f"{key} must be text or null.")
    if value["last_filename"] is not None and not _ARCHIVE_RE.fullmatch(value["last_filename"]):
        raise ValueError("Last backup filename is invalid.")
    if value["last_run_at"] is not None:
        timestamp = value["last_run_at"]
        if len(timestamp) > 64:
            raise ValueError("Last backup timestamp is invalid.")
        try:
            parsed = datetime.fromisoformat(timestamp)
        except ValueError as exc:
            raise ValueError("Last backup timestamp is invalid.") from exc
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ValueError("Last backup timestamp must include a timezone with UTC offset.")
    return dict(value)


def _write(path: Path, schedule: dict) -> None:
    # Keep temporary creation, replacement and cleanup anchored to one pinned
    # application-data directory. Path-based mkstemp/replace could otherwise
    # follow a substituted parent between the initial safety check and rename.
    required_dirfd = (os.open, os.stat, os.unlink, os.rename)
    if any(operation not in os.supports_dir_fd for operation in required_dirfd):
        raise RuntimeError("Backup schedule storage requires descriptor-relative filesystem operations.")
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        directory_fd = os.open(path.parent, directory_flags)
    except OSError as error:
        raise ValueError("Backup schedule parent must be a real directory.") from error
    temporary = f".backup-schedule-{secrets.token_hex(12)}.tmp"
    descriptor = -1
    temporary_identity = None
    replaced = False
    try:
        pinned = os.fstat(directory_fd)
        named = os.stat(path.parent, follow_symlinks=False)
        if (not stat.S_ISDIR(pinned.st_mode) or not stat.S_ISDIR(named.st_mode)
                or (pinned.st_dev, pinned.st_ino) != (named.st_dev, named.st_ino)):
            raise RuntimeError("Backup schedule parent changed before writing.")
        descriptor = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0),
            0o600, dir_fd=directory_fd,
        )
        temporary_stat = os.fstat(descriptor)
        if not stat.S_ISREG(temporary_stat.st_mode) or temporary_stat.st_nlink != 1:
            raise OSError("Backup schedule temporary file failed identity checks.")
        temporary_identity = (temporary_stat.st_dev, temporary_stat.st_ino)
        payload = (json.dumps(
            {"schema_version": _SCHEMA_VERSION, **schedule},
            indent=2, sort_keys=True,
        ) + "\n").encode("utf-8")
        view = memoryview(payload)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise OSError("Backup schedule write made no progress.")
            view = view[written:]
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise OSError("Backup schedule temporary file failed identity checks.")
        os.fchmod(descriptor, 0o600)
        os.fsync(descriptor)
        os.close(descriptor)
        descriptor = -1
        # Ensure the temporary name still identifies the descriptor that was
        # written and synced before publishing it.
        temporary_named = os.stat(temporary, dir_fd=directory_fd, follow_symlinks=False)
        if (not stat.S_ISREG(temporary_named.st_mode) or temporary_named.st_nlink != 1
                or (temporary_named.st_dev, temporary_named.st_ino) != temporary_identity):
            raise RuntimeError("Backup schedule temporary file was substituted before publication.")
        # Detect a detached/replaced configured directory before publication.
        named = os.stat(path.parent, follow_symlinks=False)
        if (not stat.S_ISDIR(named.st_mode)
                or (pinned.st_dev, pinned.st_ino) != (named.st_dev, named.st_ino)):
            raise RuntimeError("Backup schedule parent changed before publication.")
        os.replace(
            temporary, path.name,
            src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
        )
        replaced = True
        # The rename is not crash-durable until the pinned directory is synced.
        named = os.stat(path.parent, follow_symlinks=False)
        if (not stat.S_ISDIR(named.st_mode)
                or (pinned.st_dev, pinned.st_ino) != (named.st_dev, named.st_ino)):
            raise OSError("Backup schedule parent changed after replacement.")
        os.fsync(directory_fd)
    except Exception as error:
        if not replaced:
            if descriptor >= 0:
                try:
                    os.close(descriptor)
                except OSError:
                    pass
            try:
                temporary_named = os.stat(
                    temporary, dir_fd=directory_fd, follow_symlinks=False
                )
                if (stat.S_ISREG(temporary_named.st_mode) and temporary_named.st_nlink == 1
                        and (temporary_named.st_dev, temporary_named.st_ino) == temporary_identity):
                    os.unlink(temporary, dir_fd=directory_fd)
            except OSError:
                pass
            raise
        raise RuntimeError(
            "Backup schedule replacement completed, but directory durability is ambiguous; reload before retrying."
        ) from error
    finally:
        os.close(directory_fd)


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Backup schedule contains duplicate JSON keys.")
        result[key] = value
    return result


def _reject_json_constant(value: str):
    raise ValueError("Backup schedule contains a non-standard JSON number.")


def _read_schedule(path: Path) -> dict:
    required_dirfd = (os.open, os.stat)
    if any(operation not in os.supports_dir_fd for operation in required_dirfd):
        raise RuntimeError("Backup schedule storage requires descriptor-relative filesystem operations.")
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        directory_fd = os.open(path.parent, directory_flags)
    except OSError as error:
        raise ValueError("Backup schedule parent must be a real directory.") from error
    descriptor = -1
    try:
        pinned = os.fstat(directory_fd)

        def verify_parent() -> None:
            named_parent = os.stat(path.parent, follow_symlinks=False)
            if (not stat.S_ISDIR(named_parent.st_mode)
                    or (pinned.st_dev, pinned.st_ino)
                    != (named_parent.st_dev, named_parent.st_ino)):
                raise ValueError("Backup schedule parent changed while reading.")

        verify_parent()
        try:
            descriptor = os.open(
                path.name,
                os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0),
                dir_fd=directory_fd,
            )
        except FileNotFoundError:
            verify_parent()
            return dict(_DEFAULTS)
        except OSError as error:
            raise ValueError("Backup schedule is unavailable or must not be a symbolic link.") from error
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ValueError("Backup schedule must be a singly-linked regular file.")
        if metadata.st_size > 64 * 1024:
            raise ValueError("Backup schedule exceeds the maximum supported size.")
        expected = (
            metadata.st_dev, metadata.st_ino, metadata.st_size,
            metadata.st_mtime_ns, metadata.st_ctime_ns,
        )
        try:
            named = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as error:
            raise ValueError("Backup schedule changed while opening it.") from error
        named_identity = (
            named.st_dev, named.st_ino, named.st_size,
            named.st_mtime_ns, named.st_ctime_ns,
        )
        if not stat.S_ISREG(named.st_mode) or named.st_nlink != 1 or named_identity != expected:
            raise ValueError("Backup schedule entry does not match the opened file.")
        chunks = []
        remaining = 64 * 1024 + 1
        while remaining:
            chunk = os.read(descriptor, min(remaining, 8192))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        payload = b"".join(chunks)
        if len(payload) > 64 * 1024:
            raise ValueError("Backup schedule exceeds the maximum supported size.")
        if len(payload) != expected[2]:
            raise ValueError("Backup schedule read was shorter than its pinned file size.")
        after = os.fstat(descriptor)
        after_identity = (
            after.st_dev, after.st_ino, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns,
        )
        try:
            named_after = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
        except OSError as error:
            raise ValueError("Backup schedule entry changed while reading it.") from error
        named_after_identity = (
            named_after.st_dev, named_after.st_ino, named_after.st_size,
            named_after.st_mtime_ns, named_after.st_ctime_ns,
        )
        verify_parent()
        if (after_identity != expected or named_after_identity != expected
                or not stat.S_ISREG(named_after.st_mode) or named_after.st_nlink != 1):
            raise ValueError("Backup schedule changed while reading it.")
        stored = json.loads(
            payload.decode("utf-8"), object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        os.close(directory_fd)
    if (not isinstance(stored, dict)
            or type(stored.get("schema_version")) is not int
            or stored.get("schema_version") != _SCHEMA_VERSION):
        raise ValueError("Backup schedule schema is invalid or unsupported.")
    return _clean({key: stored.get(key) for key in _DEFAULTS})

def read_backup_schedule(data_dir: Path) -> dict:
    path = _path(data_dir)
    return _read_schedule(path)


def save_backup_schedule(data_dir: Path, payload: object) -> dict:
    if not isinstance(payload, dict) or set(payload) != {"enabled", "interval_hours", "retention_count"}:
        raise ValueError("Schedule update requires enabled, interval_hours and retention_count.")
    with _LOCK:
        # Read and update the schedule in the same critical section as the
        # background worker. Otherwise a dashboard save can capture stale
        # last_run_at while a backup is running and overwrite its completion.
        current = read_backup_schedule(data_dir)
        candidate = {
            **current,
            "enabled": payload["enabled"],
            "interval_hours": payload["interval_hours"],
            "retention_count": payload["retention_count"],
        }
        candidate = _clean(candidate)
        # Enabling or changing the cadence starts a fresh interval rather than
        # unexpectedly creating a backup immediately during a settings save.
        if candidate["enabled"] and (
            not current["enabled"] or candidate["interval_hours"] != current["interval_hours"]
        ):
            candidate["last_run_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            candidate["last_filename"] = current["last_filename"]
        _write(_path(data_dir), candidate)
        return candidate


def _prune(data_dir: Path, retention_count: int) -> int:
    # Hold the archive lock across inventory and deletion so readers and manual
    # operations cannot observe or open an archive halfway through pruning.
    with _BACKUP_LOCK:
        removed = 0
        root = Path(data_dir) / "backups"
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
        try:
            directory_fd = os.open(root, flags)
        except OSError as error:
            raise ValueError("Backup destination must be a real directory, not a symbolic link.") from error
        try:
            pinned = os.fstat(directory_fd)
            try:
                named = os.stat(root, follow_symlinks=False)
            except OSError as error:
                raise RuntimeError("Backup directory changed before retention cleanup.") from error
            if (not stat.S_ISDIR(pinned.st_mode) or not stat.S_ISDIR(named.st_mode)
                    or (pinned.st_dev, pinned.st_ino) != (named.st_dev, named.st_ino)):
                raise RuntimeError("Backup directory changed before retention cleanup.")
            # list_backups intentionally omits unreadable/corrupt archives for
            # display. Retention must not interpret that partial view as a
            # complete inventory and prune otherwise-valid older backups.
            try:
                directory_names = os.listdir(directory_fd)
            except OSError as error:
                raise RuntimeError("Cannot inventory backup directory safely for retention.") from error
            archive_names = {
                name for name in directory_names
                if isinstance(name, str) and _ARCHIVE_RE.fullmatch(name)
            }
            # Bind every candidate name to the inode present at the start of
            # this pinned-directory inventory. list_backups validates content
            # through paths; retention must not later delete a replacement
            # that appeared between that validation and the unlink pass.
            inventory_identities = {}
            for filename in archive_names:
                try:
                    candidate_fd = os.open(
                        filename,
                        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                        | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0),
                        dir_fd=directory_fd,
                    )
                except OSError as error:
                    raise RuntimeError("Backup retention inventory contains an entry that cannot be safely pinned.") from error
                try:
                    candidate_stat = os.fstat(candidate_fd)
                    if not stat.S_ISREG(candidate_stat.st_mode):
                        raise RuntimeError("Backup retention inventory contains a non-regular archive entry.")
                    inventory_identities[filename] = (
                        candidate_stat.st_dev, candidate_stat.st_ino,
                        candidate_stat.st_size, candidate_stat.st_mtime_ns,
                        candidate_stat.st_ctime_ns,
                    )
                finally:
                    os.close(candidate_fd)
            backups = list_backups(data_dir)
            # list_backups performs its own path-based validation pass. Confirm
            # that the configured backup path still names this pinned directory
            # before using that result to authorize descriptor-relative deletion.
            try:
                current_root = os.stat(root, follow_symlinks=False)
            except OSError as error:
                raise RuntimeError("Backup directory changed during retention validation.") from error
            if (not stat.S_ISDIR(current_root.st_mode)
                    or (pinned.st_dev, pinned.st_ino) != (current_root.st_dev, current_root.st_ino)):
                raise RuntimeError("Backup directory changed during retention validation.")
            verified_names = {item.get("filename") for item in backups}
            if archive_names != verified_names:
                raise RuntimeError(
                    "Backup retention inventory is incomplete or contains an unverified archive; no backups were pruned."
                )
            for item in backups[retention_count:]:
                filename = item.get("filename", "")
                if not isinstance(filename, str) or not _ARCHIVE_RE.fullmatch(filename):
                    continue
                try:
                    entry_fd = os.open(
                        filename,
                        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                        | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_CLOEXEC", 0),
                        dir_fd=directory_fd,
                    )
                except FileNotFoundError:
                    continue
                except OSError:
                    # Preserve entries that cannot be safely pinned as regular files.
                    continue
                try:
                    opened = os.fstat(entry_fd)
                    try:
                        named = os.stat(filename, dir_fd=directory_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    expected_identity = inventory_identities.get(filename)
                    opened_identity = (
                        opened.st_dev, opened.st_ino, opened.st_size,
                        opened.st_mtime_ns, opened.st_ctime_ns,
                    )
                    named_identity = (
                        named.st_dev, named.st_ino, named.st_size,
                        named.st_mtime_ns, named.st_ctime_ns,
                    )
                    if (not stat.S_ISREG(opened.st_mode) or not stat.S_ISREG(named.st_mode)
                            or expected_identity != opened_identity
                            or opened_identity != named_identity):
                        # The entry no longer names the file inspected during
                        # retention inventory. Leave it for a later safe pass.
                        continue
                    # Unlink relative to the pinned backup directory. A pathname
                    # swap cannot redirect cleanup into another folder. The
                    # open descriptor and no-follow stat also detect substitution
                    # during acquisition; unlink itself remains name-based.
                    os.unlink(filename, dir_fd=directory_fd)
                    removed += 1
                finally:
                    os.close(entry_fd)
        finally:
            os.close(directory_fd)
        return removed




@contextmanager
def application_data_snapshot_lock():
    """Freeze every application-data writer while a consistent backup is captured.

    Import the web control-plane locks lazily: webapp imports this scheduler, but
    backup work only starts after module initialization has completed.
    """
    from webapp import (
        SETTINGS_LOCK, VIEWER_MEMORY_LOCK, VIEWER_CONVERSATION_MEMORY_LOCK,
        CHANNEL_CONVERSATION_MEMORY_LOCK, CHARACTER_CONTINUITY_LOCK,
        PROMPT_DRAFT_STORE_LOCK, USAGE_ANALYTICS_LOCK, BACKUP_SCHEDULE_LOCK,
    )
    with (SETTINGS_LOCK, VIEWER_MEMORY_LOCK, VIEWER_CONVERSATION_MEMORY_LOCK,
          CHANNEL_CONVERSATION_MEMORY_LOCK, CHARACTER_CONTINUITY_LOCK,
          PROMPT_DRAFT_STORE_LOCK, USAGE_ANALYTICS_LOCK, BACKUP_SCHEDULE_LOCK):
        yield


def run_scheduled_backup_if_due(data_dir: Path, *, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Scheduler time must be timezone-aware.")
    # Use the same lock order as restore: application stores first, scheduler
    # metadata last. This avoids mixed snapshots and lock-order deadlocks.
    with application_data_snapshot_lock():
        with _LOCK:
            schedule = read_backup_schedule(data_dir)
            if not schedule["enabled"]:
                return {"ran": False, "reason": "disabled"}
            last = schedule["last_run_at"]
            if last:
                last_time = datetime.fromisoformat(last)
                if now < last_time + timedelta(hours=schedule["interval_hours"]):
                    return {"ran": False, "reason": "not_due"}
            result = create_backup(data_dir)
            schedule["last_run_at"] = now.astimezone(timezone.utc).isoformat(timespec="seconds")
            schedule["last_filename"] = result["filename"]
            _write(_path(data_dir), schedule)
            removed = _prune(data_dir, schedule["retention_count"])
            return {"ran": True, "backup": result, "pruned": removed}


def _worker(data_dir: Path) -> None:
    while not _STOP_EVENT.is_set():
        try:
            result = run_scheduled_backup_if_due(data_dir)
            if result.get("ran"):
                _LOG.info("Scheduled application-data backup completed: %s", result["backup"]["filename"])
        except Exception:
            _LOG.exception("Scheduled application-data backup failed; existing backups were preserved.")
        # Wake promptly during process shutdown instead of sleeping through the
        # full polling interval. An in-progress archive remains non-interruptible.
        _STOP_EVENT.wait(60)


def stop_backup_scheduler(timeout: float = 5.0) -> bool:
    """Request worker shutdown and wait up to timeout seconds.

    Returns False when a backup is still in progress at the deadline. The
    worker reference is retained in that case so a second start cannot create
    a competing scheduler while the original worker is still alive.
    """
    global _THREAD
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not 0 < timeout <= 30):
        raise ValueError("Backup scheduler shutdown timeout must be greater than zero and at most 30 seconds.")
    with _START_LOCK:
        thread = _THREAD
        if thread is None:
            return True
        _STOP_EVENT.set()
    if thread is not threading.current_thread():
        thread.join(float(timeout))
    if thread.is_alive():
        return False
    with _START_LOCK:
        if _THREAD is thread:
            _THREAD = None
    return True


def start_backup_scheduler(data_dir: Path) -> None:
    global _THREAD
    with _START_LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            return
        _STOP_EVENT.clear()
        _THREAD = threading.Thread(
            target=_worker, args=(Path(data_dir),),
            name="application-backup-scheduler", daemon=True,
        )
        _THREAD.start()
