"""Durable, bounded and privacy-safe Commands & Redeems dispatch history."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MAX_RECORDS = 2000
MAX_BYTES = 2 * 1024 * 1024
MAX_REVISION = (1 << 63) - 1
_ALLOWED_OUTCOMES = {"admitted", "dispatched_to_handler", "output_blocked", "suppressed", "handler_failed",
                     "rng_failed", "rng_unavailable", "reservation_lost", "durable_dedupe_release_failed", "queue_full",
                     "duplicate", "invalid_profile", "unmatched_or_ambiguous"}


class CommandRedeemHistoryStore:
    """Persist status transitions only; never persist chat text, usernames or raw IDs."""

    def __init__(self, path: str | Path, *, max_records: int = MAX_RECORDS) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= MAX_RECORDS:
            raise ValueError("History retention is outside the supported range.")
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.max_records = max_records
        self._max_records_cap = max_records
        self._lock = threading.RLock()

    @contextmanager
    def _guard(self):
        """Serialize history read/modify/write transactions across processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        parent_info = self.path.parent.lstat()
        if stat.S_ISLNK(parent_info.st_mode) or not stat.S_ISDIR(parent_info.st_mode):
            raise OSError("Unsafe command/redeem history directory.")
        if os.name == "posix" and (
            parent_info.st_uid != os.geteuid() or stat.S_IMODE(parent_info.st_mode) & 0o077
        ):
            raise OSError("Command/redeem history directory ownership or permissions are unsafe.")
        with self._lock:
            fd = os.open(
                self.lock_path,
                os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe command/redeem history lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Command/redeem history lock permissions are unsafe.")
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
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "revision": 0, "retention_limit": self.max_records, "records": []}
        except OSError as exc:
            raise ValueError("Command/redeem history cannot be opened safely.") from exc
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
                raise ValueError("Command/redeem history file is unsafe or oversized.")
            if os.name == "posix" and (
                info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077
            ):
                raise ValueError("Command/redeem history file ownership or permissions are unsafe.")
            chunks = []
            remaining = MAX_BYTES + 1
            while remaining:
                chunk = os.read(fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            if len(raw) > MAX_BYTES:
                raise ValueError("Command/redeem history exceeds the maximum size.")
        finally:
            os.close(fd)
        def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, item in pairs:
                if key in result:
                    raise ValueError("Command/redeem history contains duplicate JSON keys.")
                result[key] = item
            return result

        try:
            value = json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicate_keys)
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
            # History is a persisted recovery/diagnostics boundary. Treat
            # malformed encoding and adversarial nesting as corrupt data,
            # rather than exposing parser-specific exceptions to callers.
            raise ValueError("Command/redeem history is invalid.") from exc
        retention_limit = value.get("retention_limit", self.max_records) if isinstance(value, dict) else None
        if (type(value) is not dict
                or set(value) != {"schema_version", "revision", "retention_limit", "records"}
                or type(value.get("schema_version")) is not int
                or value.get("schema_version") != SCHEMA_VERSION
                or type(value.get("revision")) is not int or not 0 <= value["revision"] <= MAX_REVISION
                or type(retention_limit) is not int
                or not 1 <= retention_limit <= self._max_records_cap
                or type(value.get("records")) is not list
                or len(value["records"]) > retention_limit):
            raise ValueError("Command/redeem history is invalid.")
        for item in value["records"]:
            if (type(item) is not dict
                    or set(item) != {"kind", "profile_id", "event_fingerprint", "outcome", "occurred_at"}):
                raise ValueError("Command/redeem history record is invalid.")
            kind = item.get("kind")
            profile_id = item.get("profile_id")
            outcome = item.get("outcome")
            fingerprint = item.get("event_fingerprint")
            occurred_at = item.get("occurred_at")
            if (type(kind) is not str or kind not in {"command", "redeem"}
                    or type(profile_id) is not str or not profile_id or len(profile_id) > 200
                    or profile_id != profile_id.strip()
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in profile_id)
                    or type(outcome) is not str or outcome not in _ALLOWED_OUTCOMES
                    or type(fingerprint) is not str or len(fingerprint) != 24
                    or any(char not in "0123456789abcdef" for char in fingerprint)
                    or type(occurred_at) is not str or not occurred_at or len(occurred_at) > 64
                    or any(ord(char) < 32 or ord(char) == 127
                           or 0xD800 <= ord(char) <= 0xDFFF for char in occurred_at)):
                raise ValueError("Command/redeem history record is invalid.")
        # Apply restored configuration only after the complete document has
        # passed validation; malformed later records must not partially mutate
        # the live store's retention setting.
        self.max_records = retention_limit
        value["retention_limit"] = retention_limit
        return value

    def _write(self, value: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Command/redeem history would exceed the maximum size.")
        fd, temporary = tempfile.mkstemp(prefix=".command-redeem-history-", suffix=".tmp", dir=str(self.path.parent))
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
            # Do not report a durable history mutation until the directory
            # entry itself is synced; a crash could otherwise roll back rename.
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

    def append(self, profile: Any, event_id: Any, outcome: str) -> dict[str, Any]:
        if (type(profile) is not dict or type(profile.get("kind")) is not str
                or profile.get("kind") not in {"command", "redeem"}
                or type(profile.get("id")) is not str or not profile["id"]
                or len(profile["id"]) > 200 or profile["id"] != profile["id"].strip()
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in profile["id"])
                or type(event_id) is not str or not event_id or len(event_id) > 256
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF for char in event_id)
                or type(outcome) is not str or outcome not in _ALLOWED_OUTCOMES):
            raise ValueError("A valid profile, event identity and outcome are required.")
        record = {
            "kind": profile["kind"], "profile_id": profile["id"][:200],
            "event_fingerprint": hashlib.sha256(event_id.encode("utf-8")).hexdigest()[:24],
            "outcome": outcome,
            "occurred_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        }
        with self._guard():
            document = self._read()
            if document["revision"] >= MAX_REVISION:
                raise OverflowError("Command/redeem history revision is exhausted.")
            document["records"].append(record)
            document["records"] = document["records"][-self.max_records:]
            document["retention_limit"] = self.max_records
            document["revision"] += 1
            self._write(document)
        return record

    def snapshot(self, *, profile_id: str | None = None, limit: int = 100,
                 offset: int = 0, outcome: str | None = None) -> dict[str, Any]:
        # Page size and offset are query bounds, not retention settings.
        # A caller may request the normal 100-record page even when retention
        # is configured below 100; the persisted record set naturally bounds
        # the number of results returned.
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RECORDS:
            raise ValueError("History limit is outside the supported range.")
        if isinstance(offset, bool) or not isinstance(offset, int) or not 0 <= offset <= MAX_RECORDS:
            raise ValueError("History offset is outside the supported range.")
        if profile_id is not None and (type(profile_id) is not str or len(profile_id) > 200):
            raise ValueError("Profile identity is invalid.")
        if outcome is not None and (type(outcome) is not str or outcome not in _ALLOWED_OUTCOMES):
            raise ValueError("History outcome is invalid.")
        with self._guard():
            document = self._read()
            records = document["records"]
            if profile_id is not None:
                records = [item for item in records if item["profile_id"] == profile_id]
            if outcome is not None:
                records = [item for item in records if item["outcome"] == outcome]
            newest_first = list(reversed(records))
            page = newest_first[offset:offset + limit]
            return {"revision": document["revision"], "records": page,
                    "retained": len(document["records"]), "matching": len(records),
                    "offset": offset, "limit": limit, "has_more": offset + len(page) < len(records),
                    "retention_limit": self.max_records}

    def set_retention(self, limit: int, *, expected_revision: int) -> dict[str, Any]:
        if (isinstance(limit, bool) or not isinstance(limit, int)
                or not 1 <= limit <= self._max_records_cap
                or isinstance(expected_revision, bool) or not isinstance(expected_revision, int)
                or expected_revision < 0):
            raise ValueError("History retention settings are invalid.")
        with self._guard():
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("History changed; refresh before changing retention.")
            removed = max(0, len(document["records"]) - limit)
            document["records"] = document["records"][-limit:]
            if document["revision"] >= MAX_REVISION:
                raise OverflowError("Command/redeem history revision is exhausted.")
            document["retention_limit"] = limit
            document["revision"] += 1
            self._write(document)
            # Publish the live setting only after persistence reports success.
            self.max_records = limit
            return {"revision": document["revision"], "retention_limit": limit,
                    "removed": removed, "retained": len(document["records"])}

    def delete(self, *, profile_id: str | None = None,
               expected_revision: int | None = None) -> dict[str, Any]:
        if profile_id is not None and (type(profile_id) is not str or not profile_id or len(profile_id) > 200):
            raise ValueError("Profile identity is invalid.")
        if (expected_revision is not None and
                (isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0)):
            raise ValueError("History revision is invalid.")
        with self._guard():
            document = self._read()
            if expected_revision is not None and document["revision"] != expected_revision:
                raise RuntimeError("History changed; refresh before deleting records.")
            before = len(document["records"])
            if profile_id is None:
                document["records"] = []
            else:
                document["records"] = [item for item in document["records"]
                                       if item["profile_id"] != profile_id]
            removed = before - len(document["records"])
            if removed:
                if document["revision"] >= MAX_REVISION:
                    raise OverflowError("Command/redeem history revision is exhausted.")
                document["revision"] += 1
                self._write(document)
            return {"revision": document["revision"], "removed": removed,
                    "retained": len(document["records"]), "retention_limit": self.max_records}
