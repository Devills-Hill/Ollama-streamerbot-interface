"""Durable, non-replaying journal for native action queue invocations.

A process restart never requeues work. Pending/running records from a prior
process are classified as interrupted/unknown because side effects may have
occurred before the crash became observable.
"""
from __future__ import annotations

import errno
import hashlib
import hmac
import json
import os
import stat
import tempfile
import threading
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MAX_RECORDS = 5000
MAX_BYTES = 4 * 1024 * 1024
TERMINAL = {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled", "interrupted"}


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate keys instead of silently accepting the last value."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Invocation journal JSON contains duplicate object keys.")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError("Invocation journal JSON contains a non-standard numeric constant.")


def _strict_json_loads(payload: str) -> Any:
    try:
        return json.loads(
            payload,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )
    except RecursionError as exc:
        raise ValueError("Invocation journal JSON nesting exceeds the parser limit.") from exc


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _monotonic_timestamp(candidate: str, previous: str) -> str:
    """Keep persisted per-record timestamps valid if the wall clock moves backwards."""
    return previous if _parse_utc_timestamp(candidate) < _parse_utc_timestamp(previous) else candidate


def _validate_identifier(value: Any, limit: int, label: str) -> str:
    """Validate persisted identifiers as bounded, encodable text without controls."""
    if (type(value) is not str or not 1 <= len(value) <= limit
            or value != value.strip()
            or any(unicodedata.category(char) == "Cc"
                   or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
        raise ValueError(f"Invocation journal {label} is invalid.")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ValueError(f"Invocation journal {label} is invalid.") from None
    return value


def _validate_idempotency_key(value: Any) -> str:
    """Require the same canonical bounded UTF-8 identity as queue admission."""
    if (type(value) is not str or not 1 <= len(value) <= 256
            or value != value.strip()
            or any(unicodedata.category(char) == "Cc"
                   or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
        raise ValueError("Invocation idempotency key is invalid.")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ValueError("Invocation idempotency key is invalid.") from None
    return value



def _parse_utc_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        raise ValueError("Invocation journal timestamp is invalid.")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise ValueError("Invocation journal timestamp is invalid.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError("Invocation journal timestamps must include UTC timezone.")
    return parsed.astimezone(timezone.utc)


def _validate_document(doc: Any, max_records: int = MAX_RECORDS) -> dict[str, Any]:
    if (not isinstance(doc, dict) or set(doc) != {"schema_version", "revision", "records"}
            or isinstance(doc.get("schema_version"), bool) or not isinstance(doc.get("schema_version"), int)
            or doc.get("schema_version") != SCHEMA_VERSION
            or isinstance(doc.get("revision"), bool) or not isinstance(doc.get("revision"), int)
            or not 0 <= doc["revision"] <= 2**63 - 1
            or not isinstance(doc.get("records"), list) or len(doc["records"]) > max_records):
        raise ValueError("Invocation journal schema is invalid.")
    seen: set[str] = set()
    required = {"job_id", "action_id", "queue_id", "status", "created_at", "updated_at"}
    allowed = required | {"acknowledged_at", "idempotency_key"}
    seen_idempotency: set[str] = set()
    for item in doc["records"]:
        if not isinstance(item, dict) or not required.issubset(item) or set(item) - allowed:
            raise ValueError("Invocation journal record fields are invalid.")
        _validate_identifier(item.get("job_id"), 64, "job identifier")
        _validate_identifier(item.get("action_id"), 128, "action identifier")
        _validate_identifier(item.get("queue_id"), 64, "queue identifier")
        if not isinstance(item.get("status"), str) or not 1 <= len(item["status"]) <= 16:
            raise ValueError("Invocation journal record metadata is invalid.")
        if item["status"] not in {"pending", "running"} | TERMINAL or item["job_id"] in seen:
            raise ValueError("Invocation journal status or identity is invalid.")
        seen.add(item["job_id"])
        if "idempotency_key" in item:
            key = item["idempotency_key"]
            _validate_idempotency_key(key)
            if key in seen_idempotency:
                raise ValueError("Invocation journal idempotency identity is invalid or duplicated.")
            seen_idempotency.add(key)
        created = _parse_utc_timestamp(item["created_at"])
        updated = _parse_utc_timestamp(item["updated_at"])
        if updated < created:
            raise ValueError("Invocation journal record timestamps are out of order.")
        if "acknowledged_at" in item:
            if item["status"] != "interrupted":
                raise ValueError("Only interrupted invocations may be acknowledged.")
            acknowledged = _parse_utc_timestamp(item["acknowledged_at"])
            if acknowledged < updated:
                raise ValueError("Invocation acknowledgement timestamp is out of order.")
    return doc

def inspect_interrupted_restore_temps(directory: str | Path) -> dict[str, Any]:
    """Report orphaned restore temp files without opening, deleting or promoting them."""
    found = []
    truncated = False
    directory_fd = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(directory, flags)
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode):
            raise PermissionError("Invocation journal directory is not a regular directory.")
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                if not (entry.name.startswith(".action-invocations-restore-")
                        and entry.name.endswith(".tmp")):
                    continue
                if len(found) >= 16:
                    truncated = True
                    break
                try:
                    info = entry.stat(follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode):
                        category = "not_regular"
                        size = None
                    elif info.st_size > MAX_BYTES:
                        category = "oversized"
                        size = info.st_size
                    else:
                        category = "unverified"
                        size = info.st_size
                except OSError:
                    category, size = "unavailable", None
                found.append({"filename": entry.name, "size_bytes": size, "category": category})
    except OSError:
        return {"status": "unavailable", "count": 0, "items": [], "truncated": False}
    finally:
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                # Diagnostics must not escape startup recovery because descriptor cleanup failed.
                pass
    return {
        "status": "detected" if found else "clear",
        "count": len(found),
        "items": found,
        "truncated": truncated,
    }


def inspect_pre_restore_backups(directory: str | Path) -> dict[str, Any]:
    """Read-only checksum inventory of retained pre-install forensic backups."""
    found = []
    truncated = False
    directory_fd = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(directory, flags)
        info = os.fstat(directory_fd)
        if not stat.S_ISDIR(info.st_mode) or (os.name == "posix" and info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                if not (entry.name.startswith("native_action_invocations-pre-restore-")
                        and entry.name.endswith(".evidence")):
                    continue
                if len(found) >= 16:
                    truncated = True
                    break
                record = {"filename": entry.name, "size_bytes": None,
                          "category": "unavailable", "sha256": None, "checksum_status": "unavailable"}
                try:
                    file_info = entry.stat(follow_symlinks=False)
                    if not stat.S_ISREG(file_info.st_mode):
                        record["category"] = "not_regular"
                    elif file_info.st_size > MAX_BYTES:
                        record.update(category="oversized", size_bytes=file_info.st_size,
                                      checksum_status="not_checked")
                    else:
                        fd = os.open(entry.name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                                     dir_fd=directory_fd)
                        try:
                            opened = os.fstat(fd)
                            if (not stat.S_ISREG(opened.st_mode)
                                    or (opened.st_ino, opened.st_dev) != (file_info.st_ino, file_info.st_dev)
                                    or (os.name == "posix" and opened.st_mode & 0o077)
                                    or opened.st_size > MAX_BYTES):
                                raise ValueError("Backup file changed or is unsafe.")
                            digest = hashlib.sha256()
                            total = 0
                            while total <= MAX_BYTES:
                                chunk = os.read(fd, min(65536, MAX_BYTES + 1 - total))
                                if not chunk:
                                    break
                                digest.update(chunk)
                                total += len(chunk)
                            after = os.fstat(fd)
                            if (total > MAX_BYTES or total != opened.st_size
                                    or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                                        after.st_ctime_ns, stat.S_IMODE(after.st_mode))
                                    != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns,
                                        opened.st_ctime_ns, stat.S_IMODE(opened.st_mode))):
                                raise ValueError("Backup changed while being checked.")
                            actual = digest.hexdigest()
                            suffix = entry.name[:-len(".evidence")].rsplit("-", 1)[-1]
                            recorded = suffix if len(suffix) == 64 and all(ch in "0123456789abcdef" for ch in suffix) else None
                            if recorded is not None:
                                record.update(category="checksum_match" if actual == recorded else "checksum_mismatch",
                                              checksum_status="verified" if actual == recorded else "mismatch")
                            else:
                                record.update(category="legacy_checksum_unanchored",
                                              checksum_status="computed_unanchored")
                            record.update(size_bytes=total, sha256=actual)
                        finally:
                            try:
                                os.close(fd)
                            except OSError:
                                # Diagnostic descriptor cleanup must not discard a completed checksum.
                                pass
                except (OSError, ValueError):
                    record["category"] = "changed_or_unreadable"
                    record["checksum_status"] = "not_verified"
                found.append(record)
    except FileNotFoundError:
        return {"status": "clear", "count": 0, "items": [], "truncated": False}
    except OSError:
        return {"status": "unavailable", "count": 0, "items": [], "truncated": False}
    finally:
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                # A diagnostic cleanup failure must not escape startup recovery.
                pass
    return {"status": "detected" if found else "clear", "count": len(found),
            "items": found, "truncated": truncated}


def inspect_unverified_evidence_files(directory: str | Path) -> dict[str, Any]:
    """Inventory evidence copies without trusting, opening, modifying or promoting them."""
    found = []
    truncated = False
    directory_fd = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(directory, flags)
        info = os.fstat(directory_fd)
        if not stat.S_ISDIR(info.st_mode) or (os.name == "posix" and info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                if (not entry.name.startswith("native_action_invocations-")
                        or not entry.name.endswith(".evidence")
                        or entry.name.startswith("native_action_invocations-pre-restore-")):
                    continue
                if len(found) >= 16:
                    truncated = True
                    break
                try:
                    item = entry.stat(follow_symlinks=False)
                    if not stat.S_ISREG(item.st_mode):
                        category, size = "not_regular", None
                    elif item.st_size > MAX_BYTES:
                        category, size = "oversized", item.st_size
                    else:
                        category, size = "unverified", item.st_size
                except OSError:
                    category, size = "unavailable", None
                found.append({"filename": entry.name, "size_bytes": size, "category": category})
    except FileNotFoundError:
        return {"status": "clear", "count": 0, "items": [], "truncated": False}
    except OSError:
        return {"status": "unavailable", "count": 0, "items": [], "truncated": False}
    finally:
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                # A diagnostic cleanup failure must not escape startup recovery.
                pass
    return {"status": "detected" if found else "clear", "count": len(found),
            "items": found, "truncated": truncated}


def inspect_interrupted_candidate_temps(directory: str | Path) -> dict[str, Any]:
    """Report hidden candidate-copy temporaries through a verified private directory fd."""
    found = []
    truncated = False
    directory_fd = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(directory, flags)
        directory_info = os.fstat(directory_fd)
        if (not stat.S_ISDIR(directory_info.st_mode)
                or (os.name == "posix" and directory_info.st_mode & 0o077)):
            raise PermissionError("Journal recovery directory is not private.")
        with os.scandir(directory_fd) as entries:
            for entry in entries:
                if not (entry.name.startswith(".native-action-invocation-candidate-")
                        and entry.name.endswith(".tmp")):
                    continue
                if len(found) >= 16:
                    truncated = True
                    break
                try:
                    info = entry.stat(follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode):
                        category, size = "not_regular", None
                    elif info.st_size > MAX_BYTES:
                        category, size = "oversized", info.st_size
                    else:
                        category, size = "unverified", info.st_size
                except OSError:
                    category, size = "unavailable", None
                found.append({"filename": entry.name, "size_bytes": size, "category": category})
    except FileNotFoundError:
        return {"status": "clear", "count": 0, "items": [], "truncated": False}
    except OSError:
        return {"status": "unavailable", "count": 0, "items": [], "truncated": False}
    finally:
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                # A diagnostic cleanup failure must not escape startup recovery.
                pass
    return {"status": "detected" if found else "clear", "count": len(found),
            "items": found, "truncated": truncated}


class ActionInvocationJournal:
    """Atomic bounded state journal. Stores metadata only, never arguments or configs."""

    def __init__(self, path: str | Path, *, max_records: int = MAX_RECORDS,
                 idempotency_archive_path: str | Path | None = None) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= MAX_RECORDS:
            raise ValueError("Journal retention is outside the supported range.")
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.max_records = max_records
        self.idempotency_archive_path = Path(idempotency_archive_path) if idempotency_archive_path else None
        if self.idempotency_archive_path is not None:
            journal_root = self.path.parent.resolve()
            archive_path = self.idempotency_archive_path.resolve()
            if archive_path == journal_root or journal_root in archive_path.parents:
                raise ValueError("Idempotency archive must be stored outside the active runtime data directory.")
        self._lock = threading.RLock()
        self._recovery = self.reconcile_startup()
        self._recovery["orphaned_restore_temps"] = inspect_interrupted_restore_temps(self.path.parent)
        self._recovery["orphaned_candidate_temps"] = inspect_interrupted_candidate_temps(self.path.parent / "journal-recovery")
        self._recovery["unverified_evidence_files"] = inspect_unverified_evidence_files(self.path.parent / "journal-recovery")
        self._recovery["pre_restore_backups"] = inspect_pre_restore_backups(self.path.parent / "journal-recovery")
        self._recovery["initialization_complete"] = True
        self._recovery["initialized_at"] = _now()

    @contextmanager
    def _guard(self):
        """Serialize journal read/modify/write transactions across processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self._lock:
            fd = os.open(
                self.lock_path,
                os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
            locked = False
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Invocation journal lock is unsafe.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Invocation journal lock ownership or permissions are unsafe.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    locked = True
                else:
                    import msvcrt
                    if info.st_size == 0:
                        os.write(fd, b"0")
                        os.fsync(fd)
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                    locked = True
                yield
            finally:
                try:
                    if locked:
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
    def _empty() -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "revision": 0, "records": []}

    def _read(self) -> dict[str, Any]:
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            return self._empty()
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                raise ValueError("Unsafe invocation journal file.") from exc
            raise
        raw_fd_error = None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Unsafe invocation journal file.")
            if os.name == "posix" and info.st_mode & 0o077:
                raise PermissionError("Invocation journal permissions are too broad.")
            if info.st_size > MAX_BYTES:
                raise ValueError("Invocation journal exceeds its size limit.")
            stream = os.fdopen(fd, "rb")
            fd = -1
            read_error = None
            try:
                raw = stream.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES or len(raw) != info.st_size:
                    raise ValueError("Invocation journal changed or exceeded its size limit while being read.")
                # Filesystems with coarse timestamp resolution can leave
                # same-size in-place rewrites indistinguishable by mtime/ctime.
                # Re-read the bounded bytes from the same pinned descriptor and
                # compare content before accepting the snapshot.
                verify_fd = stream.fileno()
                os.lseek(verify_fd, 0, os.SEEK_SET)
                verified_chunks = []
                verified_size = 0
                while verified_size <= MAX_BYTES:
                    chunk = os.read(verify_fd, min(65536, MAX_BYTES + 1 - verified_size))
                    if not chunk:
                        break
                    verified_chunks.append(chunk)
                    verified_size += len(chunk)
                if verified_size > MAX_BYTES or b"".join(verified_chunks) != raw:
                    raise ValueError("Invocation journal changed while being read.")
                after = os.fstat(verify_fd)
                if (
                    after.st_dev != info.st_dev
                    or after.st_ino != info.st_ino
                    or after.st_size != info.st_size
                    or after.st_mtime_ns != info.st_mtime_ns
                    or after.st_ctime_ns != info.st_ctime_ns
                    or stat.S_IMODE(after.st_mode) != stat.S_IMODE(info.st_mode)
                ):
                    raise ValueError("Invocation journal changed while being read.")
                text = raw.decode("utf-8")
                doc = json.loads(
                    text, object_pairs_hook=_unique_json_object,
                    parse_constant=_reject_json_constant,
                )
            except RecursionError as exc:
                read_error = ValueError("Invocation journal JSON nesting exceeds the parser limit.")
                read_error.__cause__ = exc
                raise read_error from exc
            except BaseException as exc:
                read_error = exc
                raise
            finally:
                try:
                    stream.close()
                except BaseException as close_exc:
                    if read_error is not None:
                        raise read_error from close_exc
                    raise
        except BaseException as exc:
            raw_fd_error = exc
            raise
        finally:
            if fd >= 0:
                try:
                    os.close(fd)
                except BaseException as close_exc:
                    if raw_fd_error is not None:
                        raise raw_fd_error from close_exc
                    raise
        return _validate_document(doc, self.max_records)

    def _write(self, doc: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Invocation journal exceeds its size limit.")
        fd, temp = tempfile.mkstemp(prefix=".action-invocations-", suffix=".tmp", dir=str(self.path.parent))
        write_error = None
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            stream = os.fdopen(fd, "wb")
            fd = -1
            stream_error = None
            try:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as exc:
                stream_error = exc
                raise
            finally:
                try:
                    stream.close()
                except BaseException as close_exc:
                    if stream_error is not None:
                        raise stream_error from close_exc
                    raise
            os.replace(temp, self.path)
            if os.name == "posix":
                parent_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                parent_fd = os.open(self.path.parent, parent_flags)
                directory_sync_error = None
                try:
                    # Treat directory-entry durability as part of the commit.
                    # If this fails after replace, callers conservatively treat
                    # the write as uncertain and must not start new side effects.
                    os.fsync(parent_fd)
                except BaseException as exc:
                    directory_sync_error = exc
                    raise
                finally:
                    try:
                        os.close(parent_fd)
                    except BaseException as close_exc:
                        if directory_sync_error is not None:
                            raise directory_sync_error from close_exc
                        raise
        except BaseException as exc:
            write_error = exc
            try:
                os.unlink(temp)
            except BaseException:
                # Cleanup is secondary: never replace the write/replace error
                # that explains why this journal commit did not complete.
                pass
            raise
        finally:
            if fd >= 0:
                try:
                    os.close(fd)
                except BaseException as close_exc:
                    if write_error is not None:
                        # The raw descriptor is already being released; retain
                        # the original write/setup failure as the useful cause.
                        raise write_error from close_exc
                    raise

    def _trim_terminal_records(self, records: list[dict[str, Any]], *, incoming: int = 0) -> list[dict[str, Any]]:
        """Retain active invocations preferentially; never prune pending/running work."""
        result = list(records)
        excess = len(result) + incoming - self.max_records
        if excess <= 0:
            return result
        kept = []
        for item in result:
            if excess > 0 and item.get("status") in TERMINAL and not item.get("idempotency_key"):
                excess -= 1
                continue
            kept.append(item)
        if excess > 0:
            raise ValueError("Invocation journal is full of active records; refusing new invocation.")
        return kept

    def _write_configured_idempotency_archive(self, doc: dict[str, Any]) -> None:
        """Atomically refresh the configured external archive after a journal commit."""
        if self.idempotency_archive_path is None:
            return
        archive_path = self.idempotency_archive_path
        parent = archive_path.parent
        parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory_fd = self._open_configured_idempotency_archive_directory()
        try:
            # A configured archive must already be bootstrapped from a verified
            # export. Never silently create an empty archive that could hide history.
            current = self._read_configured_idempotency_archive(directory_fd=directory_fd)
            if not isinstance(current, dict) or set(current) != {
                "schema_version", "source_journal_revision", "exported_at",
                "record_count", "records", "sha256", "replayed", "records_removed",
            }:
                raise ValueError("External idempotency archive metadata is invalid.")
            payload = {key: current[key] for key in (
                "schema_version", "source_journal_revision", "exported_at", "record_count", "records"
            )}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False).encode("utf-8")
            if len(canonical) + 128 > MAX_BYTES:
                raise ValueError("External idempotency archive exceeds its size limit.")
            if (current.get("schema_version") != 1 or isinstance(current.get("schema_version"), bool)
                    or not isinstance(current.get("source_journal_revision"), int)
                    or isinstance(current.get("source_journal_revision"), bool)
                    or current["source_journal_revision"] < 0
                    or current["source_journal_revision"] > 2**63 - 1
                    or not isinstance(current.get("record_count"), int)
                    or isinstance(current.get("record_count"), bool)
                    or not isinstance(current.get("records"), list)
                    or not 0 <= current["record_count"] <= MAX_RECORDS
                    or current["record_count"] != len(current["records"])
                    or current.get("replayed") is not False
                    or not isinstance(current.get("records_removed"), int)
                    or isinstance(current.get("records_removed"), bool)
                    or current["records_removed"] != 0
                    or not isinstance(current.get("sha256"), str)
                    or current["sha256"] != hashlib.sha256(canonical).hexdigest()
                    or not isinstance(current.get("records"), list)):
                raise ValueError("External idempotency archive checksum or metadata is invalid.")
            _parse_utc_timestamp(current.get("exported_at"))
            merged = {}
            seen_jobs = set()
            record_fields = {
                "idempotency_key", "job_id", "action_id", "queue_id",
                "status", "created_at", "updated_at",
            }
            for item in current["records"]:
                if not isinstance(item, dict) or set(item) != record_fields:
                    raise ValueError("External idempotency archive record is invalid.")
                key = _validate_idempotency_key(item.get("idempotency_key"))
                _validate_identifier(item.get("job_id"), 64, "job identifier")
                _validate_identifier(item.get("action_id"), 128, "action identifier")
                _validate_identifier(item.get("queue_id"), 64, "queue identifier")
                if (key in merged or item["job_id"] in seen_jobs
                        or not isinstance(item["status"], str)
                        or item["status"] not in {"pending", "running"} | TERMINAL):
                    raise ValueError("External idempotency archive contains duplicate or invalid records.")
                created = _parse_utc_timestamp(item["created_at"])
                updated = _parse_utc_timestamp(item["updated_at"])
                if updated < created or updated > _parse_utc_timestamp(current["exported_at"]):
                    raise ValueError("External idempotency archive record timestamps are invalid.")
                seen_jobs.add(item["job_id"])
                merged[key] = dict(item)
            for item in doc["records"]:
                key = item.get("idempotency_key")
                if not key:
                    continue
                candidate = {
                    "idempotency_key": key, "job_id": item["job_id"],
                    "action_id": item["action_id"], "queue_id": item["queue_id"],
                    "status": item["status"], "created_at": item["created_at"],
                    "updated_at": item["updated_at"],
                }
                prior = merged.get(key)
                if prior is not None and any(prior[name] != candidate[name] for name in (
                    "idempotency_key", "job_id", "action_id", "queue_id", "created_at"
                )):
                    raise ValueError("External idempotency archive identity conflicts with the journal.")
                if prior is not None:
                    terminal_statuses = TERMINAL
                    if prior["status"] in terminal_statuses:
                        if candidate["status"] in terminal_statuses and candidate["status"] != prior["status"]:
                            raise ValueError(
                                "External idempotency archive contains conflicting terminal outcomes."
                            )
                        # An older local snapshot must never roll back a durable
                        # terminal tombstone to pending/running after restore/reset.
                        candidate["status"] = prior["status"]
                    elif candidate["status"] not in terminal_statuses:
                        rank = {"pending": 0, "running": 1}
                        candidate["status"] = max(
                            (prior["status"], candidate["status"]), key=rank.__getitem__
                        )
                    candidate["updated_at"] = _monotonic_timestamp(
                        candidate["updated_at"], prior["updated_at"]
                    )
                merged[key] = candidate
            records = sorted(merged.values(), key=lambda item: item["idempotency_key"])
            merged_job_ids: set[str] = set()
            for item in records:
                if item["job_id"] in merged_job_ids:
                    raise ValueError(
                        "External idempotency archive contains conflicting job identities."
                    )
                merged_job_ids.add(item["job_id"])
            # Historical archive-only tombstones survive local journal resets.
            # Enforce the schema's record-count ceiling before publishing; a
            # size-only check could otherwise write an archive that every
            # subsequent strict reader rejects.
            if len(records) > MAX_RECORDS:
                raise ValueError("External idempotency archive exceeds its record limit.")
            exported_at = _now()
            exported_at = _monotonic_timestamp(exported_at, current["exported_at"])
            for item in records:
                exported_at = _monotonic_timestamp(item["updated_at"], exported_at)
            archive_payload = {
                "schema_version": 1,
                # A recovered local journal can legitimately restart at a lower
                # revision than its durable archive. Preserve the highest observed
                # revision; identity coverage, not cross-lineage revision ordering,
                # is the safety condition for duplicate lookup.
                "source_journal_revision": max(
                    doc["revision"], current["source_journal_revision"]
                ),
                "exported_at": exported_at,
                "record_count": len(records),
                "records": records,
            }
            encoded_payload = json.dumps(
                archive_payload, sort_keys=True, separators=(",", ":"),
                ensure_ascii=True, allow_nan=False,
            ).encode("utf-8")
            if len(encoded_payload) + 128 > MAX_BYTES:
                raise ValueError("External idempotency archive exceeds its size limit.")
            archive = {**archive_payload, "sha256": hashlib.sha256(encoded_payload).hexdigest(),
                       "replayed": False, "records_removed": 0}
            encoded = json.dumps(archive, sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=True, allow_nan=False).encode("utf-8")
            temp_name = f".idempotency-archive-{uuid.uuid4().hex}.tmp"
            fd = os.open(
                temp_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
                0o600,
                dir_fd=directory_fd,
            )
            try:
                view = memoryview(encoded)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        raise OSError("External archive write did not complete.")
                    view = view[written:]
                os.fsync(fd)
                closing_fd = fd
                fd = -1
                os.close(closing_fd)
                os.replace(
                    temp_name, archive_path.name,
                    src_dir_fd=directory_fd, dst_dir_fd=directory_fd,
                )
                if os.name == "posix":
                    os.fsync(directory_fd)
                installed = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                if installed != archive:
                    raise OSError("External idempotency archive read-back did not match the committed snapshot.")
            except BaseException:
                if fd >= 0:
                    os.close(fd)
                try:
                    os.unlink(temp_name, dir_fd=directory_fd)
                except OSError:
                    pass
                raise
        finally:
            os.close(directory_fd)

    def record(self, job_id: str, action_id: str, queue_id: str, status: str,
               idempotency_key: str | None = None) -> dict[str, Any]:
        _validate_identifier(job_id, 64, "job identifier")
        _validate_identifier(action_id, 128, "action identifier")
        _validate_identifier(queue_id, 64, "queue identifier")
        if (not isinstance(status, str) or status not in {"pending", "running"} | TERMINAL):
            raise ValueError("Invalid invocation journal transition.")
        if idempotency_key is not None:
            _validate_idempotency_key(idempotency_key)
        with self._guard():
            doc = self._read()
            if doc["revision"] >= 2**63 - 1:
                raise OSError("Invocation journal revision is exhausted.")
            existing = next((r for r in doc["records"] if r["job_id"] == job_id), None)
            now = _now()
            if idempotency_key is not None:
                duplicate = next((r for r in doc["records"] if r.get("idempotency_key") == idempotency_key and r["job_id"] != job_id), None)
                if duplicate is not None:
                    raise ValueError("Invocation idempotency key is already recorded.")
            if existing is None:
                if status != "pending":
                    raise ValueError("A journal invocation must be created as pending.")
                if idempotency_key is not None:
                    # Keep a fixed share of the bounded journal available to ordinary
                    # native actions. Durable idempotency tombstones are never evicted,
                    # but watcher traffic must not consume every admission slot.
                    keyed_limit = max(1, (self.max_records * 3) // 4)
                    keyed_count = sum(1 for item in doc["records"] if item.get("idempotency_key"))
                    if keyed_count >= keyed_limit:
                        raise ValueError(
                            "Invocation journal idempotency quota is full; "
                            "ordinary native-action capacity is reserved."
                        )
                doc["records"] = self._trim_terminal_records(doc["records"], incoming=1)
                existing = {"job_id": job_id, "action_id": action_id, "queue_id": queue_id,
                            "status": status, "created_at": now, "updated_at": now}
                if idempotency_key is not None:
                    existing["idempotency_key"] = idempotency_key
                doc["records"].append(existing)
            else:
                if (existing["action_id"] != action_id or existing["queue_id"] != queue_id
                        or (idempotency_key is not None and existing.get("idempotency_key") != idempotency_key)):
                    raise ValueError("Invocation identity cannot change.")
                if existing["status"] in TERMINAL:
                    raise ValueError("Terminal invocation records are immutable.")
                allowed = {"pending": {"running", "failed", "cancelled", "interrupted"},
                           "running": TERMINAL}
                if status not in allowed.get(existing["status"], set()):
                    raise ValueError("Invalid invocation state transition.")
                existing["status"] = status
                existing["updated_at"] = _monotonic_timestamp(now, existing["updated_at"])
            doc["revision"] += 1
            self._write(doc)
            if idempotency_key is not None or existing.get("idempotency_key"):
                # Journal first, archive second: a crash can leave the archive
                # stale (which fails closed), never an archive-only admission.
                self._write_configured_idempotency_archive(doc)
            return dict(existing)


    def _open_configured_idempotency_archive_directory(self) -> int:
        """Pin and validate the private directory that contains the external archive."""
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        directory_fd = os.open(self.idempotency_archive_path.parent, flags)
        try:
            info = os.fstat(directory_fd)
            if (not stat.S_ISDIR(info.st_mode)
                    or (os.name == "posix" and
                        (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077))):
                raise PermissionError("External idempotency archive directory is not private.")
            return directory_fd
        except BaseException:
            os.close(directory_fd)
            raise

    def _read_configured_idempotency_archive(
        self, *, directory_fd: int | None = None
    ) -> dict[str, Any]:
        """Read a configured archive relative to a pinned, private directory descriptor."""
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        owns_directory_fd = directory_fd is None
        if directory_fd is None:
            directory_fd = self._open_configured_idempotency_archive_directory()
        fd = -1
        try:
            fd = os.open(
                self.idempotency_archive_path.name,
                os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=directory_fd,
            )
            before = os.fstat(fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_size > MAX_BYTES
                    or (os.name == "posix" and
                        (before.st_uid != os.geteuid() or stat.S_IMODE(before.st_mode) & 0o077))):
                raise ValueError("Configured idempotency archive is unsafe or exceeds its size limit.")
            chunks = []
            total = 0
            while total <= MAX_BYTES:
                chunk = os.read(fd, min(65536, MAX_BYTES + 1 - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
            after = os.fstat(fd)
            if (total > MAX_BYTES or total != before.st_size
                    or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                        after.st_ctime_ns, stat.S_IMODE(after.st_mode))
                    != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                        before.st_ctime_ns, stat.S_IMODE(before.st_mode))):
                raise ValueError("Configured idempotency archive changed while being read.")
            try:
                return _strict_json_loads(b"".join(chunks).decode("utf-8"))
            except (UnicodeError, ValueError, TypeError) as exc:
                raise ValueError("Configured idempotency archive is not valid strict JSON.") from exc
        finally:
            try:
                if fd >= 0:
                    os.close(fd)
            finally:
                if owns_directory_fd:
                    os.close(directory_fd)

    def bootstrap_configured_idempotency_archive(self, archive: Any) -> dict[str, Any]:
        """Install a verified export exactly once while journal admissions are locked."""
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        # Hold the same cross-process journal lock from coverage verification
        # through exclusive archive creation. A concurrent keyed admission can
        # therefore neither slip between verification and installation nor make
        # the just-installed archive stale before it becomes visible.
        with self._guard():
            journal = self._read()
            verification = self.verify_idempotency_archive(
                archive, _journal_document=journal
            )
            if verification.get("status") != "verified":
                raise ValueError("Bootstrap archive does not cover every current journal identity.")
            return self._install_configured_idempotency_archive(archive, verification)

    def _install_configured_idempotency_archive(
        self, archive: Any, verification: dict[str, Any]
    ) -> dict[str, Any]:
        payload = {key: archive[key] for key in (
            "schema_version", "source_journal_revision", "exported_at", "record_count", "records"
        )}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                ensure_ascii=True, allow_nan=False).encode("utf-8")
        encoded = json.dumps(
            {**payload, "sha256": hashlib.sha256(canonical).hexdigest(),
             "replayed": False, "records_removed": 0},
            sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Bootstrap archive exceeds its size limit.")
        path = self.idempotency_archive_path
        parent = path.parent
        directory_fd = self._open_configured_idempotency_archive_directory()
        fd = -1
        try:
            # O_EXCL is the no-overwrite guarantee. A crash during this first
            # installation leaves an invalid file, which blocks admission safely.
            fd = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=directory_fd)
            view = memoryview(encoded)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("Short write while bootstrapping external archive.")
                view = view[written:]
            os.fsync(fd)
            closing_fd = fd
            fd = -1
            os.close(closing_fd)
            if os.name == "posix":
                os.fsync(directory_fd)
            installed = self._read_configured_idempotency_archive(
                directory_fd=directory_fd
            )
            if installed != {**payload, "sha256": hashlib.sha256(canonical).hexdigest(),
                             "replayed": False, "records_removed": 0}:
                raise OSError("Bootstrapped archive read-back did not match the verified export.")
        finally:
            if fd >= 0:
                os.close(fd)
            os.close(directory_fd)
        return {**verification, "bootstrapped": True, "replayed": False,
                "records_removed": 0, "retention_authorized": False}

    def find_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any] | None:
        """Find a retained key locally or in a configured, fully verified external archive.

        An unavailable, corrupt, stale or incomplete configured archive fails closed:
        the caller must not interpret an unverifiable archive as an unused key.
        """
        _validate_idempotency_key(idempotency_key)
        # Keep the journal snapshot and external archive read in one transaction.
        # Every write-through update uses this same lock, so a concurrent admission
        # cannot make the archive stale between coverage verification and lookup.
        with self._guard():
            doc = self._read()
            item = next((r for r in doc["records"] if r.get("idempotency_key") == idempotency_key), None)
            if item is not None:
                return dict(item)
            if self.idempotency_archive_path is None:
                return None
            archive = self._read_configured_idempotency_archive()
            verification = self.verify_idempotency_archive(
                archive, _journal_document=doc
            )
            if verification.get("status") != "verified":
                raise ValueError("Configured idempotency archive is incomplete against the active journal.")
            archived = next((r for r in archive["records"]
                             if r["idempotency_key"] == idempotency_key), None)
            if archived is None:
                return None
            # An archive-only identity proves that this key was already admitted,
            # but it cannot prove that the corresponding work completed. In
            # particular, pending/running state may have been captured immediately
            # before a crash or may be stale after loss of the active journal.
            # Never surface that ambiguous state as live work: report it as
            # interrupted to callers while leaving the external evidence untouched.
            recovered = dict(archived)
            recovered["recovered_from_archive"] = True
            if recovered["status"] in {"pending", "running"}:
                # Preserve the exact archived state for audit while exposing a
                # conservative effective state to duplicate/recovery callers.
                recovered["archived_status"] = recovered["status"]
                recovered["status"] = "interrupted"
                recovered["recovery_reason"] = "archive_only_execution_outcome_unknown"
            return recovered

    def reconcile_startup(self) -> dict[str, Any]:
        """Mark prior pending/running work interrupted; never replay it."""
        with self._guard():
            doc = self._read()
            if (doc["revision"] >= 2**63 - 1
                    and any(item["status"] in {"pending", "running"} for item in doc["records"])):
                raise OSError("Invocation journal revision is exhausted.")
            interrupted = []
            now = _now()
            for item in doc["records"]:
                if item["status"] in {"pending", "running"}:
                    item["status"] = "interrupted"
                    item["updated_at"] = _monotonic_timestamp(now, item["updated_at"])
                    interrupted.append(item["job_id"])
            if interrupted:
                doc["revision"] += 1
                self._write(doc)
            # Retry archive synchronization on every startup, not only when this
            # pass found pending work. If the journal commit succeeds but archive
            # storage fails, the next startup must be able to heal that partial
            # cross-file commit instead of leaving keyed lookup stale forever.
            if (self.idempotency_archive_path is not None
                    and any(item.get("idempotency_key") for item in doc["records"])):
                self._write_configured_idempotency_archive(doc)
            return {"status": "recovered" if interrupted else "clear",
                    "interrupted_count": len(interrupted), "interrupted_job_ids": interrupted,
                    "replayed": False}

    def acknowledge_interrupted(self, job_ids: list[str]) -> dict[str, Any]:
        """Record operator review without changing status or replaying an invocation."""
        if not isinstance(job_ids, list) or not 1 <= len(job_ids) <= 100:
            raise ValueError("Select between 1 and 100 interrupted invocations.")
        for job_id in job_ids:
            _validate_identifier(job_id, 64, "job identifier")
        if len(set(job_ids)) != len(job_ids):
            raise ValueError("Invocation identifiers must be unique.")
        with self._guard():
            doc = self._read()
            by_id = {item["job_id"]: item for item in doc["records"]}
            selected = []
            for job_id in job_ids:
                item = by_id.get(job_id)
                if item is None or item["status"] != "interrupted":
                    raise ValueError("Only retained interrupted invocations can be acknowledged.")
                selected.append(item)
            now = _now()
            changed = False
            for item in selected:
                if not item.get("acknowledged_at"):
                    item["acknowledged_at"] = (
                        item["updated_at"]
                        if _parse_utc_timestamp(now) < _parse_utc_timestamp(item["updated_at"])
                        else now
                    )
                    changed = True
            if changed:
                if doc["revision"] >= 2**63 - 1:
                    raise OSError("Invocation journal revision is exhausted.")
                doc["revision"] += 1
                self._write(doc)
            return {"acknowledged": [item["job_id"] for item in selected],
                    "revision": doc["revision"], "replayed": False}

    def interrupted_review_snapshot(self, *, page: int = 1, page_size: int = 50,
                                    cursor: str | None = None) -> dict[str, Any]:
        """Return a bounded page; cursor traversal remains stable as new records arrive."""
        if (isinstance(page, bool) or not isinstance(page, int) or page < 1
                or isinstance(page_size, bool) or not isinstance(page_size, int)
                or not 1 <= page_size <= 100):
            raise ValueError("Review page must be positive and page size must be between 1 and 100.")
        anchor = None
        if cursor is not None:
            if (not isinstance(cursor, str) or len(cursor) > 160 or cursor.count("|") != 2):
                raise ValueError("Review cursor is invalid.")
            revision_text, stamp, reference = cursor.split("|", 2)
            if (not revision_text.isdigit() or len(revision_text) > 19
                    or len(reference) != 64
                    or any(ch not in "0123456789abcdef" for ch in reference)):
                raise ValueError("Review cursor is invalid.")
            cursor_revision = int(revision_text)
            try:
                _parse_utc_timestamp(stamp)
            except (TypeError, ValueError):
                raise ValueError("Review cursor is invalid.") from None
            anchor = (stamp, reference)
        with self._guard():
            doc = self._read()
            if anchor is not None and doc["revision"] != cursor_revision:
                raise ValueError("Review records changed while browsing; refresh the list to continue.")
            records = []
            for item in doc["records"]:
                if item["status"] != "interrupted":
                    continue
                reference = hashlib.sha256(("native-action-review:" + item["job_id"]).encode("utf-8")).hexdigest()
                records.append({"reference": reference, "action_id": item["action_id"],
                    "queue_id": item["queue_id"], "created_at": item["created_at"],
                    "updated_at": item["updated_at"], "acknowledged": "acknowledged_at" in item,
                    "acknowledged_at": item.get("acknowledged_at")})
            records.sort(key=lambda item: (item["updated_at"], item["reference"]), reverse=True)
            total = len(records)
            if anchor is not None:
                records = [item for item in records if (item["updated_at"], item["reference"]) < anchor]
                selected = records[:page_size]
                has_more = len(records) > len(selected)
                next_cursor = (
                    str(doc["revision"]) + "|" + selected[-1]["updated_at"] + "|" + selected[-1]["reference"]
                    if has_more and selected else None
                )
                return {"status": "healthy", "revision": doc["revision"], "records": selected,
                        "page": None, "page_size": page_size, "total": total,
                        "has_more": has_more, "next_cursor": next_cursor,
                        "truncated": False, "replayed": False}
            start = (page - 1) * page_size
            selected = records[start:start + page_size]
            has_more = start + len(selected) < total
            next_cursor = (
                str(doc["revision"]) + "|" + selected[-1]["updated_at"] + "|" + selected[-1]["reference"]
                if has_more and selected else None
            )
            return {"status": "healthy", "revision": doc["revision"], "records": selected,
                    "page": page, "page_size": page_size, "total": total,
                    "has_more": has_more, "next_cursor": next_cursor,
                    "truncated": False, "replayed": False}

    def acknowledge_interrupted_references(self, references: list[str]) -> dict[str, Any]:
        """Acknowledge opaque review references; never schedules or replays work."""
        if (not isinstance(references, list) or not 1 <= len(references) <= 100
                or any(not isinstance(value, str) or len(value) != 64
                       or any(ch not in "0123456789abcdef" for ch in value) for value in references)
                or len(set(references)) != len(references)):
            raise ValueError("Select between 1 and 100 unique valid review references.")
        with self._guard():
            doc = self._read()
            by_reference = {hashlib.sha256(("native-action-review:" + item["job_id"]).encode("utf-8")).hexdigest(): item
                for item in doc["records"] if item["status"] == "interrupted"}
            selected = []
            for reference in references:
                item = by_reference.get(reference)
                if item is None:
                    raise ValueError("Only retained interrupted invocations can be acknowledged.")
                selected.append(item)
            changed = False
            now = _now()
            for item in selected:
                if "acknowledged_at" not in item:
                    # Preserve the journal's monotonic timestamp invariant if the
                    # system clock moved backwards after the invocation was recorded.
                    item["acknowledged_at"] = (
                        item["updated_at"]
                        if _parse_utc_timestamp(now) < _parse_utc_timestamp(item["updated_at"])
                        else now
                    )
                    changed = True
            if changed:
                if doc["revision"] >= 2**63 - 1:
                    raise OSError("Invocation journal revision is exhausted.")
                doc["revision"] += 1
                self._write(doc)
            return {"acknowledged_count": len(selected), "revision": doc["revision"],
                    "replayed": False, "state_changed": changed}

    def inspect_configured_idempotency_archive(self) -> dict[str, Any]:
        """Inspect the installed external archive without changing either store."""
        if self.idempotency_archive_path is None:
            return {
                "status": "not_configured",
                "configured": False,
                "retention_authorized": False,
                "replayed": False,
                "records_removed": 0,
                "storage_independence_verified": False,
            }
        with self._guard():
            journal = self._read()
            directory_fd = self._open_configured_idempotency_archive_directory()
            try:
                archive = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                verification = self.verify_idempotency_archive(
                    archive, _journal_document=journal
                )
                archive_payload = {
                    key: archive[key] for key in (
                        "schema_version", "source_journal_revision", "exported_at",
                        "record_count", "records",
                    )
                }
                canonical = json.dumps(
                    archive_payload, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=True, allow_nan=False,
                ).encode("utf-8")
                return {
                    **verification,
                    "configured": True,
                    "archive_payload_bytes": len(canonical),
                    "archive_sha256": hashlib.sha256(canonical).hexdigest(),
                    "storage_independence_verified": False,
                    "retention_authorized": False,
                    "replayed": False,
                    "records_removed": 0,
                }
            finally:
                closing_directory_fd = directory_fd
                directory_fd = -1
                os.close(closing_directory_fd)

    def list_archive_only_invocations(
        self, *, limit: int = 50, offset: int = 0,
        status_filter: str = "all", assessment_filter: str = "all",
        assessment_lookup: Any = None, expected_snapshot: str | None = None,
    ) -> dict[str, Any]:
        """Return a verified, filtered and paginated archive-only history page."""
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
            raise ValueError("Archive history limit must be between 1 and 100.")
        if not isinstance(offset, int) or isinstance(offset, bool) or not 0 <= offset <= 1000000:
            raise ValueError("Archive history offset is invalid.")
        if not isinstance(status_filter, str) or status_filter not in {"all", "ambiguous", "terminal"}:
            raise ValueError("Archive history status filter is invalid.")
        if not isinstance(assessment_filter, str) or assessment_filter not in {"all", "assessed", "unassessed"}:
            raise ValueError("Archive history assessment filter is invalid.")
        if assessment_filter != "all" and not callable(assessment_lookup):
            raise ValueError("Archive assessment lookup is unavailable.")
        if self.idempotency_archive_path is None:
            return {
                "status": "not_configured", "configured": False,
                "records": [], "total": 0, "returned": 0, "offset": offset,
                "has_more": False, "retention_authorized": False,
                "replayed": False, "records_removed": 0,
            }
        with self._guard():
            journal = self._read()
            directory_fd = self._open_configured_idempotency_archive_directory()
            try:
                archive = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                verification = self.verify_idempotency_archive(
                    archive, _journal_document=journal
                )
                # Bind continuation to one complete audit-assessment snapshot.
                # This prevents assessed/unassessed membership or page metadata
                # from shifting when an operator records a review between pages.
                archived_keys = [item["idempotency_key"] for item in archive["records"]]
                assessments = {}
                if callable(assessment_lookup):
                    assessments = assessment_lookup(archived_keys)
                    if not isinstance(assessments, dict):
                        raise ValueError("Archive assessment lookup returned an invalid snapshot.")
                    allowed_digests = {
                        hashlib.sha256(key.encode("utf-8")).hexdigest()
                        for key in archived_keys
                    }
                    for digest, assessment in assessments.items():
                        if (not isinstance(digest, str)
                                or len(digest) != 64
                                or any(ch not in "0123456789abcdef" for ch in digest)
                                or digest not in allowed_digests
                                or not isinstance(assessment, dict)
                                or set(assessment) != {
                                    "assessment", "archive_sha256", "audit_sequence",
                                    "audit_hash", "recorded_at", "assertion_verified",
                                }
                                or assessment.get("assessment") not in {
                                    "outcome_unknown", "operator_reports_completed",
                                    "operator_reports_not_executed",
                                }
                                or not isinstance(assessment.get("archive_sha256"), str)
                                or assessment.get("archive_sha256") != archive.get("sha256")
                                or len(assessment["archive_sha256"]) != 64
                                or any(ch not in "0123456789abcdef" for ch in assessment["archive_sha256"])
                                or type(assessment.get("audit_sequence")) is not int
                                or not 1 <= assessment["audit_sequence"] <= 2**63 - 1
                                or not isinstance(assessment.get("audit_hash"), str)
                                or len(assessment["audit_hash"]) != 64
                                or any(ch not in "0123456789abcdef" for ch in assessment["audit_hash"])
                                or assessment.get("assertion_verified") is not False):
                            raise ValueError("Archive assessment lookup returned invalid or unrelated audit metadata.")
                        _parse_utc_timestamp(assessment.get("recorded_at"))
                elif assessment_filter != "all":
                    raise ValueError("Archive assessment lookup is unavailable.")
                assessment_digest = hashlib.sha256(json.dumps(
                    assessments, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=True, allow_nan=False,
                ).encode("utf-8")).hexdigest()
                snapshot_payload = {
                    "archive_sha256": archive.get("sha256"),
                    "source_journal_revision": archive.get("source_journal_revision"),
                    "current_journal_revision": journal.get("revision"),
                    "status_filter": status_filter,
                    "assessment_filter": assessment_filter,
                    "assessment_sha256": assessment_digest,
                }
                snapshot_token = hashlib.sha256(json.dumps(
                    snapshot_payload, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")).hexdigest()
                if expected_snapshot is not None:
                    if (not isinstance(expected_snapshot, str)
                            or len(expected_snapshot) != 64
                            or any(ch not in "0123456789abcdef" for ch in expected_snapshot)):
                        raise ValueError("Archive history snapshot token is invalid.")
                    if not hmac.compare_digest(expected_snapshot, snapshot_token):
                        raise ValueError("Archive history changed while browsing; refresh the list.")
                if verification.get("status") != "verified":
                    raise ValueError(
                        "Configured idempotency archive is incomplete against the active journal."
                    )
                active_keys = {
                    item.get("idempotency_key") for item in journal["records"]
                    if item.get("idempotency_key")
                }
                history = []
                for archived in archive["records"]:
                    if archived["idempotency_key"] in active_keys:
                        continue
                    item = dict(archived)
                    item["recovered_from_archive"] = True
                    if item["status"] in {"pending", "running"}:
                        item["archived_status"] = item["status"]
                        item["status"] = "interrupted"
                        item["recovery_reason"] = "archive_only_execution_outcome_unknown"
                    history.append(item)
                history.sort(
                    key=lambda item: (item["created_at"], item["idempotency_key"]),
                    reverse=True,
                )
                if status_filter == "ambiguous":
                    history = [item for item in history if item.get("archived_status") in {"pending", "running"}]
                elif status_filter == "terminal":
                    history = [item for item in history if item.get("archived_status") not in {"pending", "running"}]
                if callable(assessment_lookup):
                    for item in history:
                        digest = hashlib.sha256(
                            item["idempotency_key"].encode("utf-8")
                        ).hexdigest()
                        item["operator_assessment"] = assessments.get(digest)
                if assessment_filter == "assessed":
                    history = [item for item in history if item.get("operator_assessment")]
                elif assessment_filter == "unassessed":
                    history = [item for item in history if not item.get("operator_assessment")]
                total = len(history)
                page = history[offset:offset + limit]
                return {
                    "status": "verified",
                    "configured": True,
                    "records": page,
                    "total": total,
                    "returned": len(page),
                    "offset": offset,
                    "limit": limit,
                    "has_more": offset + len(page) < total,
                    "truncated": offset + len(page) < total,
                    "source_journal_revision": archive["source_journal_revision"],
                    "current_journal_revision": journal["revision"],
                    "snapshot_token": snapshot_token,
                    "retention_authorized": False,
                    "replayed": False,
                    "records_removed": 0,
                }
            finally:
                closing_directory_fd = directory_fd
                directory_fd = -1
                os.close(closing_directory_fd)

    def export_archive_only_history(
        self, *, status_filter: str = "all"
    ) -> dict[str, Any]:
        """Build a bounded read-only export of archive-only journal evidence."""
        if not isinstance(status_filter, str) or status_filter not in {"all", "ambiguous", "terminal"}:
            raise ValueError("Archive history status filter is invalid.")
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        from action_recovery_audit import GENESIS
        with self._guard():
            journal = self._read()
            directory_fd = self._open_configured_idempotency_archive_directory()
            try:
                archive = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                verification = self.verify_idempotency_archive(
                    archive, _journal_document=journal
                )
                if verification.get("status") != "verified":
                    raise ValueError("Configured idempotency archive is incomplete.")
                active_keys = {
                    item.get("idempotency_key") for item in journal["records"]
                    if item.get("idempotency_key")
                }
                records = []
                for archived in archive["records"]:
                    if archived["idempotency_key"] in active_keys:
                        continue
                    item = dict(archived)
                    if status_filter == "ambiguous" and item["status"] not in {"pending", "running"}:
                        continue
                    if status_filter == "terminal" and item["status"] in {"pending", "running"}:
                        continue
                    records.append(item)
                records.sort(
                    key=lambda item: (item["created_at"], item["idempotency_key"]),
                    reverse=True,
                )
                document = {
                    "schema_version": 1,
                    "exported_at": _now(),
                    "source_archive_sha256": archive["sha256"],
                    "source_journal_revision": archive["source_journal_revision"],
                    "current_journal_revision": journal["revision"],
                    "filter": {
                        "execution_status": status_filter,
                        "assessment_status": "all",
                    },
                    # This export has no operator assessments; its portable
                    # audit boundary is the verified empty-chain genesis.
                    "audit_snapshot": {"sequence": 0, "head": GENESIS},
                    "record_count": len(records),
                    "records": records,
                    "operator_assessments": [],
                    "integrity": {
                        "archive_verified": True,
                        "audit_chain_verified": True,
                        "sha256_is_signature": False,
                        "operator_assessments_are_assertions": True,
                    },
                    "retention_authorized": False,
                    "replayed": False,
                    "records_removed": 0,
                }
                canonical = json.dumps(
                    document, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=True, allow_nan=False,
                ).encode("utf-8")
                if len(canonical) + 128 > MAX_BYTES:
                    raise ValueError("Archive-only history export exceeds its size limit.")
                document["export_sha256"] = hashlib.sha256(canonical).hexdigest()
                return document
            finally:
                closing_directory_fd = directory_fd
                directory_fd = -1
                os.close(closing_directory_fd)

    def verify_archive_only_history_export(
        self, document: Any, *, assessment_lookup: Any = None,
        audit_archive: Any = None, trusted_checkpoint: Any = None
    ) -> dict[str, Any]:
        """Verify a portable review export without importing or mutating state."""
        fields = {
            "schema_version", "exported_at", "source_archive_sha256",
            "source_journal_revision", "current_journal_revision", "filter",
            "record_count", "records", "operator_assessments", "audit_snapshot", "integrity",
            "retention_authorized", "replayed", "records_removed", "export_sha256",
        }
        if not isinstance(document, dict) or set(document) != fields:
            raise ValueError("Review export fields are invalid.")
        if (type(document["schema_version"]) is not int or document["schema_version"] != 1
                or document["retention_authorized"] is not False
                or document["replayed"] is not False
                or type(document["records_removed"]) is not int or document["records_removed"] != 0
                or type(document["record_count"]) is not int
                or not isinstance(document["records"], list)
                or len(document["records"]) != document["record_count"]
                or not isinstance(document["operator_assessments"], list)
                or not isinstance(document["filter"], dict)
                or set(document["filter"]) != {"execution_status", "assessment_status"}
                or document["filter"]["execution_status"] not in {"all", "ambiguous", "terminal"}
                or document["filter"]["assessment_status"] not in {"all", "assessed", "unassessed"}
                or not isinstance(document["integrity"], dict)
                or document["integrity"] != {
                    "archive_verified": True, "audit_chain_verified": True,
                    "sha256_is_signature": False, "operator_assessments_are_assertions": True,
                }):
            raise ValueError("Review export metadata is invalid.")
        _parse_utc_timestamp(document["exported_at"])
        audit_snapshot = document["audit_snapshot"]
        if (not isinstance(audit_snapshot, dict)
                or set(audit_snapshot) != {"sequence", "head"}
                or type(audit_snapshot["sequence"]) is not int
                or not 0 <= audit_snapshot["sequence"] <= 2**63 - 1
                or not isinstance(audit_snapshot["head"], str)
                or len(audit_snapshot["head"]) != 64
                or any(ch not in "0123456789abcdef" for ch in audit_snapshot["head"])):
            raise ValueError("Review export audit snapshot is invalid.")
        for name in ("source_archive_sha256", "export_sha256"):
            value = document[name]
            if not isinstance(value, str) or len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value):
                raise ValueError("Review export digest is invalid.")
        for name in ("source_journal_revision", "current_journal_revision"):
            if type(document[name]) is not int or not 0 <= document[name] <= 2**63 - 1:
                raise ValueError("Review export journal revision is invalid.")
        unsigned = {key: value for key, value in document.items() if key != "export_sha256"}
        canonical = json.dumps(
            unsigned, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
        if len(canonical) + 128 > MAX_BYTES or not hmac.compare_digest(
            hashlib.sha256(canonical).hexdigest(), document["export_sha256"]
        ):
            raise ValueError("Review export checksum or size is invalid.")
        archive_payload = {
            "schema_version": 1,
            "source_journal_revision": document["source_journal_revision"],
            "exported_at": document["exported_at"],
            "record_count": document["record_count"],
            "records": document["records"],
        }
        archive_canonical = json.dumps(
            archive_payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False,
        ).encode("utf-8")
        archive_document = {
            **archive_payload,
            "sha256": hashlib.sha256(archive_canonical).hexdigest(),
            "replayed": False,
            "records_removed": 0,
        }
        self.verify_idempotency_archive(
            archive_document, _journal_document={"revision": 0, "records": []}
        )
        if document["record_count"] > MAX_RECORDS:
            raise ValueError("Review export exceeds its record limit.")
        keys = [item["idempotency_key"] for item in document["records"]]
        if audit_archive is not None:
            from action_recovery_audit import (
                GENESIS, RecoveryAuditStore, _validate_recovery_archive,
            )
            validated_audit = _validate_recovery_archive(audit_archive)
            boundary_sequence = document["audit_snapshot"]["sequence"]
            if boundary_sequence > validated_audit["record_count"]:
                raise ValueError("Review export audit snapshot is beyond the supplied audit archive.")
            boundary_head = (
                validated_audit["records"][boundary_sequence - 1]["hash"]
                if boundary_sequence else GENESIS
            )
            if boundary_head != document["audit_snapshot"]["head"]:
                raise ValueError("Review export audit snapshot does not match the supplied audit archive.")
            # The archive extractor performs full checkpoint schema, timestamp,
            # fingerprint and chain-prefix validation before accepting coverage.
            current_assessments = RecoveryAuditStore.archive_only_assessments_from_archive(
                audit_archive, keys, trusted_checkpoint=trusted_checkpoint,
                max_sequence=boundary_sequence,
            )
            audit_verification_mode = (
                "portable_audit_archive_with_trusted_checkpoint"
                if trusted_checkpoint is not None else "portable_audit_archive_self_consistent_only"
            )
        elif callable(assessment_lookup):
            current_assessments = assessment_lookup(keys)
            if type(current_assessments) is not dict:
                raise ValueError("Local audit assessment lookup returned an invalid snapshot.")
            audit_verification_mode = "current_local_audit_chain_assessments_only"
        else:
            raise ValueError("A verified audit archive or local audit verifier is required.")
        seen = set()
        for item in document["operator_assessments"]:
            if not isinstance(item, dict) or set(item) != {
                "identity_sha256", "assessment", "archive_sha256",
                "audit_sequence", "audit_hash", "recorded_at", "assertion_verified",
            }:
                raise ValueError("Review export assessment fields are invalid.")
            digest = item["identity_sha256"]
            if not isinstance(digest, str) or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest) or digest in seen:
                raise ValueError("Review export assessment identity is invalid.")
            seen.add(digest)
            if item["assessment"] not in {"outcome_unknown", "operator_reports_completed", "operator_reports_not_executed"}:
                raise ValueError("Review export assessment value is invalid.")
            if (not isinstance(item["archive_sha256"], str)
                    or len(item["archive_sha256"]) != 64
                    or any(ch not in "0123456789abcdef" for ch in item["archive_sha256"])
                    or item["assertion_verified"] is not False):
                raise ValueError("Review export assessment provenance is invalid.")
            if type(item["audit_sequence"]) is not int or item["audit_sequence"] < 1:
                raise ValueError("Review export audit sequence is invalid.")
            if not isinstance(item["audit_hash"], str) or len(item["audit_hash"]) != 64 or any(ch not in "0123456789abcdef" for ch in item["audit_hash"]):
                raise ValueError("Review export audit hash is invalid.")
            _parse_utc_timestamp(item["recorded_at"])
            current = current_assessments.get(digest)
            if not current or any(current.get(key) != item.get(key) for key in (
                "assessment", "archive_sha256", "audit_sequence", "audit_hash",
                "recorded_at", "assertion_verified",
            )):
                raise ValueError("Review export assessment does not match the current verified audit chain.")
            if digest not in {
                hashlib.sha256(key.encode("utf-8")).hexdigest() for key in keys
            }:
                raise ValueError("Review export assessment refers to an absent identity.")
        expected_assessments = (
            set(current_assessments)
            if document["filter"]["assessment_status"] in {"all", "assessed"}
            else set()
        )
        if seen != expected_assessments:
            raise ValueError("Review export assessment set is incomplete or inconsistent with the current audit chain.")
        if document["filter"]["execution_status"] == "ambiguous" and any(
            item["status"] not in {"pending", "running"} for item in document["records"]
        ):
            raise ValueError("Review export execution-state filter does not match its records.")
        if document["filter"]["execution_status"] == "terminal" and any(
            item["status"] in {"pending", "running"} for item in document["records"]
        ):
            raise ValueError("Review export execution-state filter does not match its records.")
        return {
            "status": "verified",
            "export_sha256": document["export_sha256"],
            "source_archive_sha256": document["source_archive_sha256"],
            "record_count": document["record_count"],
            "assessment_count": len(document["operator_assessments"]),
            "audit_chain_matched": True,
            "audit_snapshot_matched": True if audit_archive is not None else None,
            "audit_snapshot_verification": (
                "portable_archive_boundary_matched"
                if audit_archive is not None else "not_checked_by_assessment_lookup"
            ),
            "audit_verification_mode": audit_verification_mode,
            "audit_archive_head": audit_archive.get("head") if audit_archive is not None else None,
            "audit_archive_sequence": audit_archive.get("record_count") if audit_archive is not None else None,
            "trusted_checkpoint_matched": trusted_checkpoint is not None and audit_archive is not None,
            "trusted_checkpoint_sequence": trusted_checkpoint.get("sequence") if trusted_checkpoint is not None else None,
            "trusted_checkpoint_id": trusted_checkpoint.get("checkpoint_id") if trusted_checkpoint is not None else None,
            "trusted_checkpoint_authenticity": "externally_pinned_provenance_required" if trusted_checkpoint is not None else "not_verified",
            "source_archive_current_match": None,
            "retention_authorized": False,
            "replayed": False,
            "records_removed": 0,
            "imported": False,
        }

    def record_archive_only_assessment(
        self, *, idempotency_key: str, assessment: str, audit_writer: Any
    ) -> dict[str, Any]:
        """Record an operator assertion about one ambiguous archive-only identity.

        This is audit evidence only. It never changes the archive/journal or
        changes admission, acknowledgement, retry, replay or retention state.
        """
        if not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 128:
            raise ValueError("A valid idempotency key is required.")
        if not isinstance(assessment, str) or assessment not in {
            "outcome_unknown", "operator_reports_completed",
            "operator_reports_not_executed",
        }:
            raise ValueError("Unsupported archive-only assessment.")
        if not callable(audit_writer):
            raise ValueError("Recovery audit writer is unavailable.")
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        with self._guard():
            journal = self._read()
            directory_fd = self._open_configured_idempotency_archive_directory()
            try:
                archive = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                verification = self.verify_idempotency_archive(
                    archive, _journal_document=journal
                )
                if verification.get("status") != "verified":
                    raise ValueError("Configured idempotency archive is incomplete.")
                active_keys = {
                    item.get("idempotency_key") for item in journal["records"]
                    if item.get("idempotency_key")
                }
                record = next(
                    (item for item in archive["records"]
                     if item["idempotency_key"] == idempotency_key),
                    None,
                )
                if record is None or idempotency_key in active_keys:
                    raise ValueError("Invocation is not archive-only.")
                if record["status"] not in {"pending", "running"}:
                    raise ValueError("Only ambiguous archive-only invocations can be assessed.")
                identity_digest = hashlib.sha256(
                    idempotency_key.encode("utf-8")
                ).hexdigest()
                receipt = audit_writer(
                    "native_action_invocation_archive_only_assessed",
                    {
                        "sha256": archive["sha256"],
                        "candidate_sha256": identity_digest,
                        "outcome": assessment,
                        "replayed": False,
                    },
                )
                if not isinstance(receipt, dict) or not isinstance(receipt.get("sequence"), int):
                    raise OSError("Recovery audit writer did not return a durable receipt.")
                return {
                    "status": "assessed",
                    "assessment": assessment,
                    "identity_sha256": identity_digest,
                    "archive_sha256": archive["sha256"],
                    "audit_sequence": receipt["sequence"],
                    "audit_hash": receipt["hash"],
                    "assertion_verified": False,
                    "replayed": False,
                    "records_removed": 0,
                    "retention_authorized": False,
                }
            finally:
                closing_directory_fd = directory_fd
                directory_fd = -1
                os.close(closing_directory_fd)

    def audit_archive_only_review(self, audit_store: Any) -> dict[str, Any]:
        """Append a review receipt for the current archive-only set without changing it."""
        if not callable(audit_store):
            raise ValueError("Recovery audit writer is unavailable.")
        if self.idempotency_archive_path is None:
            raise ValueError("No external idempotency archive is configured.")
        with self._guard():
            journal = self._read()
            directory_fd = self._open_configured_idempotency_archive_directory()
            try:
                archive = self._read_configured_idempotency_archive(
                    directory_fd=directory_fd
                )
                verification = self.verify_idempotency_archive(
                    archive, _journal_document=journal
                )
                if verification.get("status") != "verified":
                    raise ValueError("Configured idempotency archive is incomplete.")
                active_keys = {
                    item.get("idempotency_key") for item in journal["records"]
                    if item.get("idempotency_key")
                }
                reviewed_count = sum(
                    1 for item in archive["records"]
                    if item["idempotency_key"] not in active_keys
                )
                receipt = audit_store(
                    "native_action_invocation_archive_only_reviewed",
                    {
                        "sha256": archive["sha256"],
                        "outcome": f"reviewed_{reviewed_count}_archive_only_records",
                        "replayed": False,
                    },
                )
                return {
                    "status": "reviewed",
                    "reviewed_count": reviewed_count,
                    "archive_sha256": archive["sha256"],
                    "audit_sequence": receipt["sequence"],
                    "audit_hash": receipt["hash"],
                    "replayed": False,
                    "records_removed": 0,
                    "retention_authorized": False,
                }
            finally:
                closing_directory_fd = directory_fd
                directory_fd = -1
                os.close(closing_directory_fd)

    def export_idempotency_archive(self) -> dict[str, Any]:
        """Build a verifiable, read-only archive of retained idempotency tombstones.

        Export never removes journal records, changes admission state, or enables
        replay. Operators must retain the returned document outside the runtime
        data directory before any future retention migration can be considered.
        """
        with self._guard():
            doc = self._read()
            # When a configured archive is present, it may contain historical
            # tombstones from before a local journal reset. Never let a fresh
            # export silently replace that superset with only the local subset.
            retained: dict[str, dict[str, Any]] = {}
            source_revision = doc["revision"]
            if self.idempotency_archive_path is not None:
                installed = self._read_configured_idempotency_archive()
                checked = self.verify_idempotency_archive(
                    installed, _journal_document=doc
                )
                if checked.get("status") != "verified":
                    raise ValueError(
                        "Configured idempotency archive is incomplete against the active journal."
                    )
                source_revision = max(
                    source_revision, installed["source_journal_revision"]
                )
                retained = {
                    item["idempotency_key"]: dict(item)
                    for item in installed["records"]
                }
            for item in doc["records"]:
                key = item.get("idempotency_key")
                if not key:
                    continue
                candidate = {
                    "idempotency_key": key,
                    "job_id": item["job_id"],
                    "action_id": item["action_id"],
                    "queue_id": item["queue_id"],
                    "status": item["status"],
                    "created_at": item["created_at"],
                    "updated_at": item["updated_at"],
                }
                prior = retained.get(key)
                if prior is not None and any(
                    prior[name] != candidate[name]
                    for name in ("idempotency_key", "job_id", "action_id", "queue_id", "created_at")
                ):
                    raise ValueError(
                        "Configured idempotency archive conflicts with the active journal."
                    )
                retained[key] = candidate
            records = sorted(retained.values(), key=lambda item: item["idempotency_key"])
            if len(records) > MAX_RECORDS:
                raise ValueError("Idempotency archive exceeds its record limit.")
            exported_at = _now()
            for item in records:
                exported_at = _monotonic_timestamp(item["updated_at"], exported_at)
            payload = {
                "schema_version": 1,
                "source_journal_revision": source_revision,
                "exported_at": exported_at,
                "record_count": len(records),
                "records": records,
            }
            canonical = json.dumps(
                payload, sort_keys=True, separators=(",", ":"),
                ensure_ascii=True, allow_nan=False,
            ).encode("utf-8")
            if len(canonical) + 128 > MAX_BYTES:
                raise ValueError("Idempotency archive exceeds its size limit.")
            return {**payload, "sha256": hashlib.sha256(canonical).hexdigest(),
                    "replayed": False, "records_removed": 0}

    def verify_idempotency_archive(
        self, archive: Any, *, _journal_document: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Verify an exported archive and prove it covers the current live key set.

        Historical extra keys are allowed; every currently retained keyed record
        must be represented with identical identity, status and update timestamp.
        This prevents a stale but checksum-valid export from being bootstrapped
        after a journal transition that occurred after the export was created.
        Verification is read-only and never authorizes deletion or replay.
        """
        if not isinstance(archive, dict) or set(archive) != {
            "schema_version", "source_journal_revision", "exported_at",
            "record_count", "records", "sha256", "replayed", "records_removed",
        }:
            raise ValueError("Idempotency archive fields are invalid.")
        if (archive["schema_version"] != 1 or isinstance(archive["schema_version"], bool)
                or not isinstance(archive["source_journal_revision"], int)
                or isinstance(archive["source_journal_revision"], bool)
                or archive["source_journal_revision"] < 0
                or archive["source_journal_revision"] > 2**63 - 1
                or not isinstance(archive["record_count"], int)
                or isinstance(archive["record_count"], bool)
                or not 0 <= archive["record_count"] <= MAX_RECORDS
                or not isinstance(archive["records"], list)
                or len(archive["records"]) != archive["record_count"]
                or archive["replayed"] is not False
                or not isinstance(archive["records_removed"], int)
                or isinstance(archive["records_removed"], bool)
                or archive["records_removed"] != 0
                or not isinstance(archive["sha256"], str)
                or len(archive["sha256"]) != 64
                or any(ch not in "0123456789abcdef" for ch in archive["sha256"])):
            raise ValueError("Idempotency archive metadata is invalid.")
        exported_at = _parse_utc_timestamp(archive["exported_at"])
        fields = {"idempotency_key", "job_id", "action_id", "queue_id",
                  "status", "created_at", "updated_at"}
        seen: set[str] = set()
        seen_jobs: set[str] = set()
        for item in archive["records"]:
            if not isinstance(item, dict) or set(item) != fields:
                raise ValueError("Idempotency archive record fields are invalid.")
            _validate_idempotency_key(item["idempotency_key"])
            _validate_identifier(item["job_id"], 64, "job identifier")
            _validate_identifier(item["action_id"], 128, "action identifier")
            _validate_identifier(item["queue_id"], 64, "queue identifier")
            if (item["idempotency_key"] in seen or item["job_id"] in seen_jobs
                    or not isinstance(item["status"], str)
                    or item["status"] not in {"pending", "running"} | TERMINAL):
                raise ValueError("Idempotency archive contains duplicate or invalid records.")
            seen.add(item["idempotency_key"])
            seen_jobs.add(item["job_id"])
            created, updated = _parse_utc_timestamp(item["created_at"]), _parse_utc_timestamp(item["updated_at"])
            if updated < created or updated > exported_at:
                raise ValueError("Idempotency archive record timestamps are out of order.")
        payload = {key: archive[key] for key in (
            "schema_version", "source_journal_revision", "exported_at", "record_count", "records"
        )}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                ensure_ascii=True, allow_nan=False).encode("utf-8")
        if len(canonical) + 128 > MAX_BYTES:
            raise ValueError("Idempotency archive exceeds its size limit.")
        actual = hashlib.sha256(canonical).hexdigest()
        if actual != archive["sha256"]:
            raise ValueError("Idempotency archive checksum does not match.")
        if _journal_document is None:
            with self._guard():
                live = self._read()
                verification = self._verify_idempotency_archive_against_journal(archive, live)
        else:
            verification = self._verify_idempotency_archive_against_journal(
                archive, _journal_document
            )
        # This receipt fingerprints the exact uploaded/exported artifact and the
        # journal snapshot checked at this instant. It is not a signature, proof
        # of independent storage, or authorization to prune retained identities.
        verified_at = _now()
        verification["verification_receipt"] = {
            "schema_version": 1,
            "archive_sha256": actual,
            "archive_payload_bytes": len(canonical),
            "archive_records": verification["archive_records"],
            "source_journal_revision": verification["source_journal_revision"],
            "current_journal_revision": verification["current_journal_revision"],
            "verified_at": verified_at,
            "covers_current_identities": verification["covers_current_identities"],
            "storage_independence_verified": False,
            "retention_authorized": False,
            "replayed": False,
            "records_removed": 0,
        }
        return verification

    def _verify_idempotency_archive_against_journal(
        self, archive: dict[str, Any], live: dict[str, Any]
    ) -> dict[str, Any]:
        # Revisions are local counters, not globally unique lineage IDs. A
        # restored local journal may restart below an older external archive.
        # Coverage of every live immutable key identity is the authoritative
        # compatibility check; historical archive-only keys remain valid guards.
        archived = {item["idempotency_key"]: item for item in archive["records"]}
        missing = []
        mismatched = []
        for item in live["records"]:
            key = item.get("idempotency_key")
            if not key:
                continue
            candidate = archived.get(key)
            if candidate is None:
                missing.append(key)
            elif any(candidate[name] != item[name] for name in (
                "idempotency_key", "job_id", "action_id", "queue_id",
                "created_at", "status", "updated_at",
            )):
                mismatched.append(key)
        return {
            "status": "verified" if not missing and not mismatched else "incomplete",
            "checksum_valid": True,
            "covers_current_identities": not missing and not mismatched,
            "archive_records": len(archive["records"]),
            "current_identities": sum(1 for item in live["records"] if item.get("idempotency_key")),
            "missing_current_identities": len(missing),
            "mismatched_current_identities": len(mismatched),
            "source_journal_revision": archive["source_journal_revision"],
            "current_journal_revision": live["revision"],
            "replayed": False,
            "records_removed": 0,
            "retention_authorized": False,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._guard():
            doc = self._read()
            keyed = sum(1 for item in doc["records"] if item.get("idempotency_key"))
            keyed_limit = max(1, (self.max_records * 3) // 4)
            return {"status": "healthy", "revision": doc["revision"], "records": [dict(r) for r in doc["records"]],
                    "retained": len(doc["records"]), "capacity": {
                        "maximum_records": self.max_records,
                        "idempotency_records": keyed,
                        "idempotency_limit": keyed_limit,
                        "ordinary_reserved": max(0, self.max_records - keyed_limit),
                        "ordinary_records": len(doc["records"]) - keyed,
                        "ordinary_available": max(0, self.max_records - keyed_limit - (len(doc["records"]) - keyed)),
                        "idempotency_quota_exhausted": keyed >= keyed_limit,
                    }, "recovery": dict(self._recovery)}


def preserve_corrupt_journal_evidence(path: str | Path) -> dict[str, Any]:
    """Copy a bounded regular journal file into a pinned private evidence directory.

    The source is never renamed, truncated, repaired or deleted. Symlinks,
    non-regular files and oversized files are deliberately not followed/copied.
    """
    source = Path(path)
    quarantine = source.parent / "journal-recovery"
    directory_fd = None
    destination_name = None
    created_quarantine = False
    try:
        try:
            quarantine.mkdir(mode=0o700, parents=False, exist_ok=False)
            created_quarantine = True
        except FileExistsError:
            pass
        directory_flags = (
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        )
        directory_fd = os.open(quarantine, directory_flags)
        directory_info = os.fstat(directory_fd)
        if (
            not stat.S_ISDIR(directory_info.st_mode)
            or (os.name == "posix" and directory_info.st_mode & 0o077)
        ):
            raise PermissionError("Evidence directory is not private.")

        source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        source_read_error = None
        try:
            info = os.fstat(source_fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Source is not a regular file.")
            if info.st_size > MAX_BYTES:
                raise ValueError("Source exceeds the evidence size limit.")
            chunks = []
            remaining = MAX_BYTES + 1
            while remaining:
                chunk = os.read(source_fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            after = os.fstat(source_fd)
            if (
                after.st_dev != info.st_dev
                or after.st_ino != info.st_ino
                or after.st_size != info.st_size
                or after.st_mtime_ns != info.st_mtime_ns
                or after.st_ctime_ns != info.st_ctime_ns
                or stat.S_IMODE(after.st_mode) != stat.S_IMODE(info.st_mode)
            ):
                raise OSError("Source changed during evidence preservation.")
            payload = b"".join(chunks)
            if len(payload) != info.st_size or len(payload) > MAX_BYTES:
                raise ValueError("Source size changed or exceeds the evidence limit.")
        except BaseException as exc:
            source_read_error = exc
            raise
        finally:
            try:
                os.close(source_fd)
            except OSError as close_exc:
                if source_read_error is not None:
                    raise source_read_error from close_exc
                raise

        destination_name = (
            f"native_action_invocations-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-"
            f"{uuid.uuid4().hex}.evidence"
        )
        destination_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        destination_fd = os.open(
            destination_name, destination_flags, 0o600, dir_fd=directory_fd
        )
        destination_write_error = None
        try:
            view = memoryview(payload)
            while view:
                written = os.write(destination_fd, view)
                if written <= 0:
                    raise OSError("Evidence copy did not complete.")
                view = view[written:]
            os.fsync(destination_fd)
        except BaseException as exc:
            destination_write_error = exc
            raise
        finally:
            try:
                os.close(destination_fd)
            except OSError as close_exc:
                if destination_write_error is not None:
                    raise destination_write_error from close_exc
                raise

        if os.name == "posix":
            os.fsync(directory_fd)
        # Relinquish ownership before close: an error may follow descriptor release,
        # so retrying cleanup with the same integer could target a reused descriptor.
        closing_directory_fd = directory_fd
        directory_fd = None
        os.close(closing_directory_fd)
        return {
            "status": "preserved",
            "filename": destination_name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "source_unchanged": True,
        }
    except Exception as exc:
        if destination_name is not None and directory_fd is not None:
            try:
                os.unlink(destination_name, dir_fd=directory_fd)
            except OSError:
                pass
        if directory_fd is not None:
            try:
                os.close(directory_fd)
            except OSError:
                pass
            directory_fd = None
        if created_quarantine and destination_name is None:
            try:
                quarantine.rmdir()
            except OSError:
                # A concurrent writer or unrelated file now owns the directory.
                pass
        # Return only a bounded category; never leak paths, file contents or OS details.
        category = "source_unsafe" if isinstance(exc, ValueError) else "preservation_failed"
        return {"status": "not_preserved", "category": category, "source_unchanged": True}


def inspect_journal_evidence(directory: str | Path, filename: str, *, max_records: int = MAX_RECORDS) -> dict[str, Any]:
    """Validate a named evidence copy and return a non-sensitive restore preview."""
    if (not isinstance(filename, str) or not filename.startswith("native_action_invocations-")
            or not (filename.endswith(".evidence") or filename.endswith(".candidate"))
            or Path(filename).name != filename or len(filename) > 160):
        raise ValueError("Invalid journal evidence filename.")
    root = Path(directory) / "journal-recovery"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    fd = None
    directory_error = None
    try:
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode) or (os.name == "posix" and directory_info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        fd = os.open(filename, flags, dir_fd=directory_fd)
    except BaseException as exc:
        directory_error = exc
        raise
    finally:
        try:
            os.close(directory_fd)
        except OSError as close_exc:
            # Preserve a failed directory validation/open as the primary error.
            # If the evidence file was opened, do not leak its descriptor.
            evidence_close_error = None
            if fd is not None:
                try:
                    os.close(fd)
                except OSError as exc:
                    evidence_close_error = exc
            if evidence_close_error is not None:
                # Keep both cleanup failures in the exception chain.
                close_exc.__cause__ = evidence_close_error
                close_exc.__suppress_context__ = True
            if directory_error is not None:
                raise directory_error from close_exc
            if evidence_close_error is not None:
                raise close_exc from evidence_close_error
            raise
    evidence_read_error = None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError("Journal evidence is unsafe or oversized.")
        if os.name == "posix" and info.st_mode & 0o077:
            raise PermissionError("Journal evidence permissions are too broad.")
        chunks = []
        total = 0
        while total <= MAX_BYTES:
            chunk = os.read(fd, min(65536, MAX_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        if total > MAX_BYTES:
            raise ValueError("Journal evidence exceeds its size limit.")
        payload = b"".join(chunks)
        after = os.fstat(fd)
        if ((after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, stat.S_IMODE(after.st_mode))
                != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, stat.S_IMODE(info.st_mode))):
            raise OSError("Journal evidence changed during validation.")
    except BaseException as exc:
        evidence_read_error = exc
        raise
    finally:
        try:
            os.close(fd)
        except OSError as close_exc:
            if evidence_read_error is not None:
                raise evidence_read_error from close_exc
            raise
    if len(payload) != info.st_size or len(payload) > MAX_BYTES:
        raise ValueError("Journal evidence size changed or exceeds its limit.")
    try:
        doc = _strict_json_loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Journal evidence is not valid UTF-8 JSON.") from exc
    _validate_document(doc, max_records)
    counts = {}
    for item in doc["records"]:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {"filename": filename, "sha256": hashlib.sha256(payload).hexdigest(),
            "size_bytes": len(payload), "revision": doc["revision"], "retained": len(doc["records"]),
            "status_counts": counts, "active_outcomes_to_mark_interrupted": counts.get("pending", 0) + counts.get("running", 0),
            "valid": True}



class JournalEvidenceChecksumMismatch(ValueError):
    """A retained pre-restore backup no longer matches its filename-bound digest."""

    def __init__(self, filename: str, expected_sha256: str, actual_sha256: str) -> None:
        super().__init__("Forensic backup checksum does not match its recorded digest.")
        self.filename = filename
        self.expected_sha256 = expected_sha256
        self.actual_sha256 = actual_sha256


class JournalCandidateCleanupError(OSError):
    """An incomplete hidden candidate temporary could not be removed."""

    def __init__(self, filename: str, operation_error: str, cleanup_error: str) -> None:
        super().__init__("Repair candidate temporary cleanup failed.")
        self.filename = filename
        self.operation_error = operation_error
        self.cleanup_error = cleanup_error


class JournalCandidateDurabilityUncertain(OSError):
    """A complete candidate was published but directory durability is uncertain."""

    def __init__(self, filename: str, sha256: str) -> None:
        super().__init__("Repair candidate is visible but directory durability is uncertain.")
        self.filename = filename
        self.sha256 = sha256


def create_journal_restore_candidate(directory: str | Path, evidence_filename: str) -> dict[str, Any]:
    """Atomically publish a complete candidate; incomplete copies stay hidden as .tmp files."""
    if (not isinstance(evidence_filename, str) or not evidence_filename.startswith("native_action_invocations-")
            or not evidence_filename.endswith(".evidence") or Path(evidence_filename).name != evidence_filename):
        raise ValueError("Invalid preserved journal evidence filename.")
    root = Path(directory) / "journal-recovery"
    directory_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    published_name = None
    published_digest = None
    candidate_published = False
    cleanup_failure = None
    try:
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode) or (os.name == "posix" and directory_info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        source_fd = os.open(evidence_filename, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=directory_fd)
        source_error = None
        try:
            info = os.fstat(source_fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("Preserved evidence is unsafe or oversized.")
            if os.name == "posix" and info.st_mode & 0o077:
                raise PermissionError("Preserved evidence permissions are too broad.")
            chunks = []
            total = 0
            while total <= MAX_BYTES:
                part = os.read(source_fd, min(65536, MAX_BYTES + 1 - total))
                if not part:
                    break
                chunks.append(part)
                total += len(part)
            payload = b"".join(chunks)
            after = os.fstat(source_fd)
            if (total > MAX_BYTES or
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, stat.S_IMODE(after.st_mode))
                    != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, stat.S_IMODE(info.st_mode))
                    or len(payload) != info.st_size):
                raise OSError("Preserved evidence changed or exceeded its limit while copying.")
        except Exception as exc:
            source_error = exc
            raise
        finally:
            try:
                os.close(source_fd)
            except OSError as close_exc:
                if source_error is not None:
                    raise source_error from close_exc
                raise

        # New pre-restore backups bind their expected digest into the immutable
        # filename. Never promote a backup whose bytes no longer match it.
        if evidence_filename.startswith("native_action_invocations-pre-restore-"):
            suffix = evidence_filename[:-len(".evidence")].rsplit("-", 1)[-1]
            if len(suffix) == 64 and all(ch in "0123456789abcdef" for ch in suffix):
                actual_digest = hashlib.sha256(payload).hexdigest()
                if actual_digest != suffix:
                    raise JournalEvidenceChecksumMismatch(evidence_filename, suffix, actual_digest)

        token = uuid.uuid4().hex
        name = f"native_action_invocations-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{token}.candidate"
        temp_name = f".native-action-invocation-candidate-{token}.tmp"
        digest = hashlib.sha256(payload).hexdigest()
        published_name = name
        published_digest = digest
        destination_fd = os.open(
            temp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600, dir_fd=directory_fd,
        )
        descriptor_open = True
        published = False
        try:
            view = memoryview(payload)
            while view:
                written = os.write(destination_fd, view)
                if written <= 0:
                    raise OSError("Candidate copy did not complete.")
                view = view[written:]
            os.fsync(destination_fd)
            # A failed close has an ambiguous descriptor state on some
            # platforms. Never retry close(): the numeric fd may be reused.
            descriptor_open = False
            os.close(destination_fd)
            os.rename(temp_name, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
            published = True
            candidate_published = True
            if os.name == "posix":
                try:
                    os.fsync(directory_fd)
                except OSError as exc:
                    raise JournalCandidateDurabilityUncertain(name, digest) from exc
        except JournalCandidateDurabilityUncertain:
            raise
        except BaseException as exc:
            # Even process-level failures must close the candidate descriptor
            # and remove an unpublished partial copy before propagating.
            if descriptor_open:
                try:
                    os.close(destination_fd)
                except BaseException:
                    pass
            if not published:
                try:
                    os.unlink(temp_name, dir_fd=directory_fd)
                except FileNotFoundError:
                    pass
                except BaseException as cleanup_exc:
                    cleanup_failure = JournalCandidateCleanupError(
                        temp_name, type(exc).__name__, type(cleanup_exc).__name__
                    )
                    raise cleanup_failure from exc
            raise
        return {"status": "created", "filename": name, "relative_path": "journal-recovery/" + name,
                "size_bytes": len(payload), "sha256": digest, "evidence_unchanged": True}
    finally:
        try:
            os.close(directory_fd)
        except OSError as close_exc:
            if candidate_published and published_name is not None and published_digest is not None:
                raise JournalCandidateDurabilityUncertain(
                    published_name, published_digest
                ) from close_exc
            if cleanup_failure is not None:
                raise cleanup_failure from close_exc
            raise


def journal_restore_preview(directory: str | Path, active_path: str | Path, filename: str) -> dict[str, Any]:
    """Bind a restore preview to a private repair candidate and active-file bytes."""
    if not isinstance(filename, str) or not filename.endswith(".candidate"):
        raise ValueError("Only a separate repair candidate can be previewed for restoration.")
    evidence = inspect_journal_evidence(directory, filename)
    target = Path(active_path)
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        active_hash = None
    else:
        preview_error = None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("Active journal is unsafe or oversized.")
            chunks = []
            total = 0
            while total <= MAX_BYTES:
                part = os.read(fd, min(65536, MAX_BYTES + 1 - total))
                if not part:
                    break
                chunks.append(part)
                total += len(part)
            if total > MAX_BYTES:
                raise ValueError("Active journal exceeds its size limit.")
            raw = b"".join(chunks)
            after = os.fstat(fd)
            if (len(raw) != info.st_size
                    or (after.st_ino, after.st_size, after.st_mtime_ns)
                    != (info.st_ino, info.st_size, info.st_mtime_ns)):
                raise ValueError("Active journal changed during preview.")
            active_hash = hashlib.sha256(raw).hexdigest()
        except Exception as exc:
            preview_error = exc
            raise
        finally:
            try:
                os.close(fd)
            except OSError as close_exc:
                if preview_error is not None:
                    raise preview_error from close_exc
                raise
    binding = json.dumps({"filename": filename, "evidence": evidence["sha256"],
                          "active": active_hash}, sort_keys=True, separators=(",", ":")).encode()
    return {**evidence, "active_sha256": active_hash,
            "preview_id": hashlib.sha256(binding).hexdigest()}


def _preserve_active_journal_snapshot(active_path: Path, directory: str | Path,
                                       expected_sha256: str | None,
                                       *, active_directory_fd: int | None = None,
                                       recovery_directory_fd: int | None = None) -> dict[str, Any] | None:
    """Preserve the exact active bytes before replacement; never alter the source."""
    try:
        source_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        if active_directory_fd is None:
            source_fd = os.open(active_path, source_flags)
        else:
            source_fd = os.open(active_path.name, source_flags, dir_fd=active_directory_fd)
    except FileNotFoundError:
        if expected_sha256 is not None:
            raise ValueError("Active journal disappeared before backup.")
        return None
    source_error = None
    try:
        info = os.fstat(source_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError("Active journal is unsafe or oversized.")
        chunks = []
        total = 0
        while total <= MAX_BYTES:
            part = os.read(source_fd, min(65536, MAX_BYTES + 1 - total))
            if not part:
                break
            chunks.append(part)
            total += len(part)
        if total > MAX_BYTES:
            raise ValueError("Active journal exceeds its size limit.")
        payload = b"".join(chunks)
        after = os.fstat(source_fd)
        if ((after.st_ino, after.st_size, after.st_mtime_ns)
                != (info.st_ino, info.st_size, info.st_mtime_ns)
                or len(payload) != info.st_size):
            raise ValueError("Active journal changed while its backup was created.")
    except BaseException as exc:
        source_error = exc
        raise
    finally:
        try:
            os.close(source_fd)
        except BaseException as close_exc:
            if source_error is not None:
                raise source_error from close_exc
            raise
    digest = hashlib.sha256(payload).hexdigest()
    if digest != expected_sha256:
        raise ValueError("Active journal no longer matches the confirmed preview.")
    recovery_path = Path(directory) / "journal-recovery"
    owns_directory_fd = recovery_directory_fd is None
    directory_fd = recovery_directory_fd
    if directory_fd is None:
        directory_fd = os.open(
            recovery_path,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
        )
    backup_result = None
    backup_error = None
    try:
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode) or (
                os.name == "posix" and directory_info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        name = (f"native_action_invocations-pre-restore-"
                f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex}-{digest}.evidence")
        backup_fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory_fd,
        )
        write_complete = False
        try:
            view = memoryview(payload)
            while view:
                written = os.write(backup_fd, view)
                if written <= 0:
                    raise OSError("Active journal backup write did not complete.")
                view = view[written:]
            write_complete = True
            # Once all bytes have been written, retain the file even if fsync
            # reports an error: its durability is uncertain and it may be
            # valuable forensic evidence.
            os.fsync(backup_fd)
        except BaseException as write_or_sync_exc:
            if write_complete:
                # The complete bytes exist, but file sync did not confirm durability.
                # Retain the forensic artifact and report its identity explicitly.
                raise JournalRestoreBackupDurabilityUncertain(
                    name, len(payload), digest
                ) from write_or_sync_exc
            # A partial forensic copy is not evidence. Remove it even when the
            # write adapter raises a process-level exception, then preserve the
            # original failure for the restore caller.
            try:
                os.unlink(name, dir_fd=directory_fd)
                if os.name == "posix":
                    os.fsync(directory_fd)
            except BaseException:
                pass
            raise
        finally:
            try:
                os.close(backup_fd)
            except BaseException as close_exc:
                if write_complete:
                    # The complete evidence file may already be durable, but
                    # descriptor close did not complete normally.
                    raise JournalRestoreBackupDurabilityUncertain(
                        name, len(payload), digest
                    ) from close_exc
                raise
        backup_result = {"filename": name, "size_bytes": len(payload), "sha256": digest}
        if os.name == "posix":
            try:
                os.fsync(directory_fd)
            except BaseException as sync_exc:
                raise JournalRestoreBackupDurabilityUncertain(
                    name, len(payload), digest
                ) from sync_exc
        return backup_result
    except JournalRestoreBackupDurabilityUncertain as exc:
        backup_error = exc
        raise
    finally:
        if owns_directory_fd:
            try:
                os.close(directory_fd)
            except BaseException as close_exc:
                if backup_error is not None:
                    raise backup_error
                if backup_result is not None:
                    raise JournalRestoreBackupDurabilityUncertain(
                        backup_result["filename"], backup_result["size_bytes"],
                        backup_result["sha256"]
                    ) from close_exc
                raise


class JournalRestoreDurabilityUncertain(OSError):
    """Atomic replacement occurred, but parent-directory durability was not confirmed."""

    def __init__(self, filename: str, sha256: str, active_backup: dict[str, Any] | None) -> None:
        super().__init__("Journal replacement occurred but directory durability is uncertain.")
        self.filename = filename
        self.sha256 = sha256
        self.active_backup = dict(active_backup) if active_backup else None


class JournalRestoreTemporaryCleanupError(OSError):
    """Restore failed before installation and its temporary file could not be removed."""

    def __init__(self, filename: str, operation_error: str, cleanup_error: str) -> None:
        super().__init__("Restore temporary cleanup failed before journal installation.")
        self.filename = filename
        self.operation_error = operation_error
        self.cleanup_error = cleanup_error


class JournalRestoreBackupDurabilityUncertain(OSError):
    """A complete forensic backup was written, but descriptor close failed."""

    def __init__(self, filename: str, size_bytes: int, sha256: str) -> None:
        super().__init__("Pre-restore backup was written but its descriptor close is uncertain.")
        self.filename = filename
        self.size_bytes = size_bytes
        self.sha256 = sha256


def _restore_journal_evidence_unlocked(directory: str | Path, active_path: str | Path, filename: str,
                             expected_evidence_sha256: str, expected_active_sha256: str) -> dict[str, Any]:
    """Install a validated evidence copy only after preview-bound operator confirmation.

    Every pending/running record is converted to interrupted before installation.
    The evidence copy is never modified. The caller must restart the application;
    the current in-memory unavailable scheduler is never hot-swapped.
    """
    if not isinstance(filename, str) or not filename.endswith(".candidate"):
        raise ValueError("Only a separate repair candidate can be installed.")
    preview = inspect_journal_evidence(directory, filename)
    if preview["sha256"] != expected_evidence_sha256:
        raise ValueError("Journal evidence changed after preview.")
    target = Path(active_path)
    active_hash = None
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        pass
    else:
        active_read_error = None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("Active journal is unsafe or oversized.")
            raw = bytearray()
            while len(raw) <= MAX_BYTES:
                part = os.read(fd, min(65536, MAX_BYTES + 1 - len(raw)))
                if not part:
                    break
                raw.extend(part)
            if len(raw) > MAX_BYTES:
                raise ValueError("Active journal exceeds its size limit.")
            after = os.fstat(fd)
            if ((after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                 after.st_ctime_ns, stat.S_IMODE(after.st_mode))
                    != (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
                        info.st_ctime_ns, stat.S_IMODE(info.st_mode))
                    or len(raw) != info.st_size):
                raise ValueError("Active journal changed during confirmation read.")
            active_hash = hashlib.sha256(raw).hexdigest()
        except Exception as exc:
            active_read_error = exc
            raise
        finally:
            try:
                os.close(fd)
            except OSError as close_exc:
                if active_read_error is not None:
                    raise active_read_error from close_exc
                raise
    if active_hash != expected_active_sha256:
        raise ValueError("Active journal changed after preview.")
    recovery_directory_fd = os.open(
        Path(directory) / "journal-recovery",
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )
    source_fd = None
    try:
        recovery_info = os.fstat(recovery_directory_fd)
        if not stat.S_ISDIR(recovery_info.st_mode) or (os.name == "posix" and recovery_info.st_mode & 0o077):
            raise PermissionError("Journal recovery directory is not private.")
        source_fd = os.open(filename, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=recovery_directory_fd)
    finally:
        try:
            os.close(recovery_directory_fd)
        except OSError:
            # Do not leak the already-open candidate descriptor if directory cleanup fails.
            if source_fd is not None:
                try:
                    os.close(source_fd)
                except OSError:
                    pass
            raise
    source_error = None
    try:
        source_info = os.fstat(source_fd)
        if not stat.S_ISREG(source_info.st_mode) or source_info.st_size > MAX_BYTES:
            raise ValueError("Journal evidence is unsafe or oversized.")
        if os.name == "posix" and source_info.st_mode & 0o077:
            raise PermissionError("Journal evidence permissions are too broad.")
        chunks = []
        total = 0
        while total <= MAX_BYTES:
            part = os.read(source_fd, min(65536, MAX_BYTES + 1 - total))
            if not part:
                break
            chunks.append(part)
            total += len(part)
        if total > MAX_BYTES:
            raise ValueError("Journal evidence exceeds its size limit.")
        payload = b"".join(chunks)
        source_after = os.fstat(source_fd)
        if ((source_after.st_dev, source_after.st_ino, source_after.st_size, source_after.st_mtime_ns,
             source_after.st_ctime_ns, stat.S_IMODE(source_after.st_mode))
                != (source_info.st_dev, source_info.st_ino, source_info.st_size, source_info.st_mtime_ns,
                    source_info.st_ctime_ns, stat.S_IMODE(source_info.st_mode))
                or len(payload) != source_info.st_size
                or hashlib.sha256(payload).hexdigest() != expected_evidence_sha256):
            raise ValueError("Journal evidence changed after validation.")
    except Exception as exc:
        source_error = exc
        raise
    finally:
        try:
            os.close(source_fd)
        except OSError as close_exc:
            if source_error is not None:
                raise source_error from close_exc
            raise
    doc = _validate_document(_strict_json_loads(payload.decode("utf-8")))
    if doc["revision"] >= 2**63 - 1:
        raise ValueError("Restored journal revision cannot be incremented safely.")
    now = _now()
    changed = 0
    for item in doc["records"]:
        if item["status"] in {"pending", "running"}:
            item["status"] = "interrupted"
            item["updated_at"] = _monotonic_timestamp(now, item["updated_at"])
            changed += 1
    doc["revision"] += 1
    encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_BYTES:
        raise ValueError("Restored journal exceeds its size limit.")
    # Pin the active journal's parent directory before creating or replacing
    # anything. All installation-time opens, cleanup and rename are relative to
    # this descriptor, so a concurrent pathname/symlink swap cannot redirect it.
    target_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    target_directory_fd = os.open(target.parent, target_flags)
    replacement_completed = False
    active_backup = None
    restored_sha256 = hashlib.sha256(encoded).hexdigest()
    try:
        target_directory_info = os.fstat(target_directory_fd)
        if not stat.S_ISDIR(target_directory_info.st_mode):
            raise ValueError("Active journal parent is not a directory.")
        temp_name = f".action-invocations-restore-{uuid.uuid4().hex}.tmp"
        fd = os.open(
            temp_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=target_directory_fd,
        )
        replacement_completed = False
        active_backup = None
        restored_sha256 = hashlib.sha256(encoded).hexdigest()
        descriptor_open = True
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            stream = os.fdopen(fd, "wb")
            descriptor_open = False
            with stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())

            def active_hash_from_pinned_directory() -> str | None:
                try:
                    current_fd = os.open(
                        target.name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0),
                        dir_fd=target_directory_fd,
                    )
                except FileNotFoundError:
                    return None
                current_read_error = None
                try:
                    current_info = os.fstat(current_fd)
                    if not stat.S_ISREG(current_info.st_mode) or current_info.st_size > MAX_BYTES:
                        raise ValueError("Active journal became unsafe before installation.")
                    current_chunks = []
                    current_total = 0
                    while current_total <= MAX_BYTES:
                        part = os.read(current_fd, min(65536, MAX_BYTES + 1 - current_total))
                        if not part:
                            break
                        current_chunks.append(part)
                        current_total += len(part)
                    if current_total > MAX_BYTES:
                        raise ValueError("Active journal exceeds its size limit.")
                    current_bytes = b"".join(current_chunks)
                    current_after = os.fstat(current_fd)
                    if ((current_after.st_dev, current_after.st_ino, current_after.st_size,
                         current_after.st_mtime_ns, current_after.st_ctime_ns,
                         stat.S_IMODE(current_after.st_mode))
                            != (current_info.st_dev, current_info.st_ino, current_info.st_size,
                                current_info.st_mtime_ns, current_info.st_ctime_ns,
                                stat.S_IMODE(current_info.st_mode))
                            or len(current_bytes) != current_info.st_size):
                        raise ValueError("Active journal changed during final verification.")
                    return hashlib.sha256(current_bytes).hexdigest()
                except Exception as exc:
                    current_read_error = exc
                    raise
                finally:
                    try:
                        os.close(current_fd)
                    except OSError as close_exc:
                        if current_read_error is not None:
                            raise current_read_error from close_exc
                        raise

            if active_hash_from_pinned_directory() != expected_active_sha256:
                raise ValueError("Active journal changed immediately before installation.")
            # Preserve the exact bytes from this same pinned parent directory.
            recovery_backup_fd = os.open(
                Path(directory) / "journal-recovery",
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0),
            )
            backup_error = None
            try:
                recovery_backup_info = os.fstat(recovery_backup_fd)
                if (not stat.S_ISDIR(recovery_backup_info.st_mode)
                        or (os.name == "posix" and recovery_backup_info.st_mode & 0o077)):
                    raise PermissionError("Journal recovery directory is not private.")
                active_backup = _preserve_active_journal_snapshot(
                    target, directory, expected_active_sha256,
                    active_directory_fd=target_directory_fd,
                    recovery_directory_fd=recovery_backup_fd,
                )
            except JournalRestoreBackupDurabilityUncertain as exc:
                backup_error = exc
                raise
            finally:
                try:
                    os.close(recovery_backup_fd)
                except OSError as close_exc:
                    if backup_error is not None:
                        raise backup_error
                    if active_backup is not None:
                        raise JournalRestoreBackupDurabilityUncertain(
                            active_backup["filename"], active_backup["size_bytes"],
                            active_backup["sha256"]
                        ) from close_exc
                    raise
            if active_hash_from_pinned_directory() != expected_active_sha256:
                raise ValueError("Active journal changed after its forensic backup.")

            os.replace(
                temp_name, target.name,
                src_dir_fd=target_directory_fd,
                dst_dir_fd=target_directory_fd,
            )
            replacement_completed = True
            if os.name == "posix":
                os.fsync(target_directory_fd)
        except BaseException as exc:
            # Fatal host/process exceptions must follow the same transactional
            # cleanup path as ordinary I/O failures; never strand an unpublished
            # restore image beside the active journal.
            if replacement_completed:
                raise JournalRestoreDurabilityUncertain(
                    filename, restored_sha256, active_backup
                ) from exc
            if descriptor_open:
                try:
                    os.close(fd)
                except BaseException:
                    pass
                descriptor_open = False
            try:
                # The temporary image has never been published as the active
                # journal. Removing it is best-effort cleanup, not a durable
                # state transition; syncing the parent here would mask the
                # original write/fsync failure if the filesystem remains
                # unable to sync.
                os.unlink(temp_name, dir_fd=target_directory_fd)
            except FileNotFoundError:
                pass
            except BaseException as cleanup_exc:
                raise JournalRestoreTemporaryCleanupError(
                    temp_name, type(exc).__name__, type(cleanup_exc).__name__
                ) from exc
            raise
        return {"restored": True, "filename": filename, "sha256": restored_sha256,
                "interrupted_count": changed, "retained": len(doc["records"]),
                "restart_required": True, "replayed": False,
                "active_backup": active_backup}
    finally:
        try:
            os.close(target_directory_fd)
        except OSError as exc:
            # The replacement may already be visible and synced. Preserve the
            # explicit uncertain-durability result instead of reporting a plain failure.
            if replacement_completed:
                raise JournalRestoreDurabilityUncertain(
                    filename, restored_sha256, active_backup
                ) from exc
            raise



def restore_journal_evidence(directory: str | Path, active_path: str | Path, filename: str,
                             expected_evidence_sha256: str, expected_active_sha256: str) -> dict[str, Any]:
    """Restore evidence while holding the same cross-process lock as journal writes."""
    journal = ActionInvocationJournal.__new__(ActionInvocationJournal)
    journal.path = Path(active_path)
    journal.lock_path = journal.path.with_name(journal.path.name + ".lock")
    journal._lock = threading.RLock()
    with journal._guard():
        return _restore_journal_evidence_unlocked(
            directory, active_path, filename,
            expected_evidence_sha256, expected_active_sha256,
        )


class UnavailableActionInvocationJournal:
    """Fail-closed sentinel used when the durable journal cannot be opened safely."""

    unavailable = True

    def __init__(
        self,
        category: str = "storage_unavailable",
        evidence: dict[str, Any] | None = None,
        recovery_artifacts: dict[str, Any] | None = None,
        candidate_artifacts: dict[str, Any] | None = None,
        backup_artifacts: dict[str, Any] | None = None,
        evidence_artifacts: dict[str, Any] | None = None,
    ) -> None:
        self.category = category if category in {"unsafe_or_invalid_document", "storage_unavailable"} else "storage_unavailable"
        self.evidence = dict(evidence or {"status": "not_attempted"})
        self.recovery_artifacts = dict(recovery_artifacts or {"status": "not_attempted", "count": 0, "items": [], "truncated": False})
        self.candidate_artifacts = dict(candidate_artifacts or {"status": "not_attempted", "count": 0, "items": [], "truncated": False})
        self.backup_artifacts = dict(backup_artifacts or {"status": "not_attempted", "count": 0, "items": [], "truncated": False})
        self.evidence_artifacts = dict(evidence_artifacts or {"status": "not_attempted", "count": 0, "items": [], "truncated": False})

    def record(self, job_id: str, action_id: str, queue_id: str, status: str) -> dict[str, Any]:
        raise OSError("Durable invocation journal is unavailable.")

    def acknowledge_interrupted(self, job_ids: list[str]) -> dict[str, Any]:
        raise OSError("Durable invocation journal is unavailable.")

    def interrupted_review_snapshot(self, *, page: int = 1, page_size: int = 50,
                                    cursor: str | None = None) -> dict[str, Any]:
        raise OSError("Durable invocation journal is unavailable.")

    def acknowledge_interrupted_references(self, references: list[str]) -> dict[str, Any]:
        raise OSError("Durable invocation journal is unavailable.")

    def snapshot(self) -> dict[str, Any]:
        return {
            "status": "unavailable",
            "category": self.category,
            "evidence": dict(self.evidence),
            "revision": None,
            "records": [],
            "retained": 0,
            "recovery": {
                "status": "unavailable",
                "category": self.category,
                "interrupted_count": 0,
                "interrupted_job_ids": [],
                "replayed": False,
                "orphaned_restore_temps": dict(self.recovery_artifacts),
                "orphaned_candidate_temps": dict(self.candidate_artifacts),
                "pre_restore_backups": dict(self.backup_artifacts),
                "unverified_evidence_files": dict(self.evidence_artifacts),
            },
        }