"""Durable bounded admission claims for native command/redeem deliveries.

Only one-way SHA-256 fingerprints are persisted. Claims are written atomically
before queue admission, so a process restart cannot immediately replay a
recently admitted provider delivery. This is bounded suppression, not exactly-
once execution; expiry is controlled by the configured retention window.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import threading
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_RETENTION = 50000
MAX_RETENTION = 50000
MAX_BYTES = 8 * 1024 * 1024
MAX_REVISION = (1 << 63) - 1

_PROCESS_LOCKS: dict[str, dict[str, Any]] = {}
_PROCESS_LOCKS_GUARD = threading.RLock()


def _acquire_process_lock(path: Path) -> tuple[int, threading.RLock]:
    lock_path = path.with_name(path.name + ".lock")
    key = str(lock_path.absolute())
    with _PROCESS_LOCKS_GUARD:
        existing = _PROCESS_LOCKS.get(key)
        if existing is not None:
            return existing["fd"], existing["thread_lock"]
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        parent = lock_path.parent.lstat()
        if stat.S_ISLNK(parent.st_mode) or not stat.S_ISDIR(parent.st_mode):
            raise OSError("Durable deduplication directory is unsafe.")
        if os.name == "posix" and (
            parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) & 0o077
        ):
            raise OSError("Durable deduplication directory ownership or permissions are unsafe.")
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(lock_path, flags, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise OSError("Durable deduplication lock is not a regular file.")
            if os.name == "posix":
                if info.st_uid != os.geteuid() or info.st_nlink != 1:
                    raise OSError("Durable deduplication lock ownership or link count is unsafe.")
                if stat.S_IMODE(info.st_mode) & 0o077:
                    raise OSError("Durable deduplication lock permissions are too broad.")
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                import msvcrt
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except Exception:
            os.close(fd)
            raise
        thread_lock = threading.RLock()
        _PROCESS_LOCKS[key] = {"fd": fd, "thread_lock": thread_lock}
        return fd, thread_lock


class DedupeCapacityError(OverflowError):
    """Raised when retaining another claim would evict replay protection."""


class DurableDispatchDedupeStore:
    def __init__(self, path: str | Path, *, max_entries: int = DEFAULT_RETENTION) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or not 1 <= max_entries <= MAX_RETENTION:
            raise ValueError("Durable deduplication retention is outside the supported range.")
        self.path = Path(path)
        self.max_entries = max_entries
        self._process_lock_fd, self._lock = _acquire_process_lock(self.path)

    @staticmethod
    def _fingerprint(event_id: str) -> str:
        if (type(event_id) is not str or not event_id
                or len(event_id) > 256 or event_id != event_id.strip()
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in event_id)):
            raise ValueError("A canonical provider delivery identity is required.")
        return hashlib.sha256(event_id.encode("utf-8", errors="strict")).hexdigest()

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "revision": 0, "fingerprints": []}
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise OSError("Durable deduplication store is unsafe or oversized.")
            if os.name == "posix" and (
                info.st_uid != os.geteuid() or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) & 0o077
            ):
                raise OSError("Durable deduplication store ownership or permissions are unsafe.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw = stream.read(MAX_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_BYTES:
            raise ValueError("Durable deduplication store exceeds its size limit.")
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("Durable deduplication store contains duplicate keys.")
                result[key] = item
            return result

        try:
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicate_keys)
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
            # The persistence file is an untrusted recovery boundary. Invalid
            # UTF-8, malformed JSON, and adversarial nesting all represent the
            # same fail-closed condition; do not leak parser implementation
            # exceptions into claim/release callers.
            raise ValueError("Durable deduplication store is invalid.") from exc
        records = value.get("fingerprints") if isinstance(value, dict) else None
        if (not isinstance(value, dict)
                or set(value) != {"schema_version", "revision", "fingerprints"}
                or isinstance(value.get("schema_version"), bool)
                or not isinstance(value.get("schema_version"), int)
                or value.get("schema_version") != SCHEMA_VERSION
                or isinstance(value.get("revision"), bool) or not isinstance(value.get("revision"), int)
                or value["revision"] < 0 or value["revision"] > MAX_REVISION
                or not isinstance(records, list)
                or len(records) > self.max_entries
                or any(not isinstance(item, str) or len(item) != 64
                       or any(ch not in "0123456789abcdef" for ch in item) for item in records)
                or len(set(records)) != len(records)):
            raise ValueError("Durable deduplication store is invalid.")
        return value

    def _write(self, value: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        parent = self.path.parent.lstat()
        if stat.S_ISLNK(parent.st_mode) or not stat.S_ISDIR(parent.st_mode):
            raise OSError("Durable deduplication directory is unsafe.")
        if os.name == "posix" and (
            parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) & 0o077
        ):
            raise OSError("Durable deduplication directory ownership or permissions are unsafe.")
        encoded = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Durable deduplication store exceeds its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".command-redeem-dedupe-", suffix=".tmp",
                                         dir=str(self.path.parent))
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            stream = os.fdopen(fd, "wb")
            fd = -1  # Ownership transferred to the stream.
            with stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            # On POSIX, the claim is not considered durable until the
            # directory entry created by os.replace() has itself been synced.
            # Swallowing this error would report a successful claim even though
            # a crash could roll the rename back and permit a replay after restart.
            if os.name == "posix":
                directory_fd = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        except Exception:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def claim(self, event_id: str) -> bool:
        """Atomically persist a delivery claim; False means already retained."""
        fingerprint = self._fingerprint(event_id)
        with self._lock:
            document = self._read()
            records = document["fingerprints"]
            if fingerprint in records:
                return False
            if len(records) >= self.max_entries:
                # Never evict a still-retained provider delivery claim: doing
                # so would silently re-enable replay after a busy period.
                raise DedupeCapacityError(
                    "Durable deduplication retention is exhausted."
                )
            if document["revision"] >= MAX_REVISION:
                raise OverflowError("Durable deduplication revision is exhausted.")
            records.append(fingerprint)
            document["fingerprints"] = records
            document["revision"] += 1
            self._write(document)
            return True

    def release(self, event_id: str) -> bool:
        """Ensure a pre-handler claim is absent; repeated releases are idempotent."""
        fingerprint = self._fingerprint(event_id)
        with self._lock:
            document = self._read()
            records = document["fingerprints"]
            if fingerprint not in records:
                # A previous release may have committed its atomic rename but
                # failed while syncing the directory. Treat absence as the
                # desired state so callers can safely recover by retrying.
                return True
            if document["revision"] >= MAX_REVISION:
                raise OverflowError("Durable deduplication revision is exhausted.")
            document["fingerprints"] = [item for item in records if item != fingerprint]
            document["revision"] += 1
            self._write(document)
            return True

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            document = self._read()
            return {"revision": document["revision"], "retained": len(document["fingerprints"]),
                    "retention_limit": self.max_entries}