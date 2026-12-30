"""Durable application-owned subscription counter with explicit rollover semantics.

This is not a Twitch subscriber-count query and never infers totals from EventSub.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
import threading
from pathlib import Path
from typing import Any

MAX_COUNTER = 2_147_483_647
SCHEMA_VERSION = 1
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _integer(value: Any, label: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= MAX_COUNTER:
        raise ValueError(f"{label} must be an integer from {minimum} to {MAX_COUNTER}.")
    return value


def _scope(value: Any) -> str:
    """Validate a canonical provider/channel scope without aliasing identities."""
    if (type(value) is not str or not value or value != value.strip()
            or len(value) > 128
            or any(ord(character) < 32 or ord(character) == 127
                   or 0xD800 <= ord(character) <= 0xDFFF
                   for character in value)):
        raise ValueError("Counter scope must be canonical, non-empty bounded text.")
    return value


class SubCounterStore:
    """Atomic per-channel counters; count rolls over at a configured threshold."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        with _LOCKS_GUARD:
            self._thread_lock = _LOCKS.setdefault(str(self.path.absolute()), threading.RLock())

    def _locked(self):
        store = self
        class Guard:
            def __enter__(self):
                store.path.parent.mkdir(parents=True, exist_ok=True)
                parent = store.path.parent.lstat()
                if stat.S_ISLNK(parent.st_mode) or not stat.S_ISDIR(parent.st_mode):
                    raise OSError("Unsafe sub-counter directory.")
                store._thread_lock.acquire()
                try:
                    self.fd = os.open(store.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
                    info = os.fstat(self.fd)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        raise OSError("Unsafe sub-counter lock.")
                    if os.name == "posix":
                        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                            raise OSError("Unsafe sub-counter lock permissions.")
                        import fcntl
                        fcntl.flock(self.fd, fcntl.LOCK_EX)
                    else:
                        import msvcrt
                        os.lseek(self.fd, 0, os.SEEK_SET)
                        msvcrt.locking(self.fd, msvcrt.LK_LOCK, 1)
                    return self
                except BaseException:
                    if hasattr(self, "fd"):
                        os.close(self.fd)
                    store._thread_lock.release()
                    raise
            def __exit__(self, *_):
                try:
                    if os.name == "posix":
                        import fcntl
                        fcntl.flock(self.fd, fcntl.LOCK_UN)
                    else:
                        import msvcrt
                        os.lseek(self.fd, 0, os.SEEK_SET)
                        msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(self.fd)
                    store._thread_lock.release()
        return Guard()

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "channels": {}}
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4 * 1024 * 1024 or info.st_nlink != 1:
                raise OSError("Unsafe or oversized sub-counter file.")
            if os.name == "posix" and (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077):
                raise OSError("Unsafe sub-counter file permissions.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw = stream.read(4 * 1024 * 1024 + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        try:
            doc = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError("Sub-counter data is invalid.") from exc
        if not isinstance(doc, dict) or set(doc) != {"schema_version", "channels"} or doc["schema_version"] != SCHEMA_VERSION or not isinstance(doc["channels"], dict):
            raise ValueError("Sub-counter data is invalid.")
        if len(doc["channels"]) > 10000:
            raise ValueError("Sub-counter data exceeds the supported channel count.")
        for key, row in doc["channels"].items():
            try:
                canonical_key = _scope(key)
            except ValueError as exc:
                raise ValueError("Sub-counter channel identity is invalid.") from exc
            if canonical_key != key or type(row) is not dict or set(row) != {"count", "rollover", "rollover_count"}:
                raise ValueError("Sub-counter record is invalid.")
            _integer(row["count"], "Counter count")
            _integer(row["rollover"], "Counter rollover")
            _integer(row["rollover_count"], "Counter rollover count")
        return doc

    def _write(self, doc: dict[str, Any]) -> None:
        raw = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
        fd, temp = tempfile.mkstemp(prefix=".sub-counter-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
            directory = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            try:
                os.unlink(temp)
            except FileNotFoundError:
                pass

    @staticmethod
    def _empty() -> dict[str, int]:
        return {"count": 0, "rollover": 0, "rollover_count": 0}

    def get(self, channel_id: str) -> dict[str, int]:
        key = _scope(channel_id)
        with self._locked():
            row = self._read()["channels"].get(key, self._empty())
            return dict(row)

    def set_count(self, channel_id: str, count: int) -> dict[str, int]:
        key, value = _scope(channel_id), _integer(count, "Counter count")
        with self._locked():
            doc = self._read()
            row = dict(doc["channels"].get(key, self._empty()))
            row["count"] = value
            doc["channels"][key] = row
            self._write(doc)
            return dict(row)

    def reset(self, channel_id: str) -> dict[str, int]:
        """Explicitly reset one channel's counter and rollover history."""
        key = _scope(channel_id)
        with self._locked():
            doc = self._read()
            doc["channels"].pop(key, None)
            self._write(doc)
            return self._empty()

    def export_channel(self, channel_id: str) -> dict[str, Any]:
        """Return a versioned, portable single-channel backup envelope."""
        key = _scope(channel_id)
        with self._locked():
            row = dict(self._read()["channels"].get(key, self._empty()))
            return {"format": "localcast.sub-counter", "schema_version": SCHEMA_VERSION,
                    "channel_id": key, "counter": row}

    def import_channel(self, channel_id: str, snapshot: Any) -> dict[str, int]:
        """Validate and atomically replace one channel from a portable envelope."""
        key = _scope(channel_id)
        if type(snapshot) is not dict or set(snapshot) != {
            "format", "schema_version", "channel_id", "counter"
        }:
            raise ValueError("Sub-counter import envelope is invalid.")
        if (type(snapshot["format"]) is not str
                or snapshot["format"] != "localcast.sub-counter"
                or type(snapshot["schema_version"]) is not int
                or snapshot["schema_version"] != SCHEMA_VERSION):
            raise ValueError("Sub-counter import format or version is unsupported.")
        if _scope(snapshot["channel_id"]) != key:
            raise ValueError("Imported channel_id must match the selected channel.")
        row = snapshot["counter"]
        if type(row) is not dict or set(row) != {"count", "rollover", "rollover_count"}:
            raise ValueError("Imported counter record is invalid.")
        clean = {
            "count": _integer(row["count"], "Counter count"),
            "rollover": _integer(row["rollover"], "Counter rollover"),
            "rollover_count": _integer(row["rollover_count"], "Counter rollover count"),
        }
        with self._locked():
            doc = self._read()
            doc["channels"][key] = clean
            self._write(doc)
            return dict(clean)

    def increment_with_transition(self, channel_id: str, amount: int = 1, *, rollover_at: int = 0) -> tuple[dict[str, int], int]:
        key = _scope(channel_id)
        delta = _integer(amount, "Increment", minimum=1)
        threshold = _integer(rollover_at, "Rollover threshold")
        if threshold == 1:
            raise ValueError("Rollover threshold must be zero or at least two.")
        with self._locked():
            doc = self._read()
            row = dict(doc["channels"].get(key, self._empty()))
            total = row["count"] + delta
            # The stored count is bounded, but a single increment may cross
            # the rollover threshold and legitimately have an intermediate
            # total above MAX_COUNTER. Only the post-rollover remainder and
            # cumulative rollover count need to fit the persisted bounds.
            if not threshold and total > MAX_COUNTER:
                raise ValueError("Sub-counter would exceed the supported maximum.")
            crossed = 0
            if threshold:
                crossed = total // threshold - row["count"] // threshold
                if crossed:
                    row["rollover_count"] += crossed
                    row["rollover"] = total % threshold
                    row["count"] = total % threshold
                else:
                    row["count"] = total
            else:
                row["count"] = total
            if row["rollover_count"] > MAX_COUNTER:
                raise ValueError("Sub-counter rollover count would exceed the supported maximum.")
            doc["channels"][key] = row
            self._write(doc)
            return dict(row), crossed

    def increment(self, channel_id: str, amount: int = 1, *, rollover_at: int = 0) -> dict[str, int]:
        """Backward-compatible increment returning only the stored counter row."""
        row, _ = self.increment_with_transition(channel_id, amount, rollover_at=rollover_at)
        return row
