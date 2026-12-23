"""Durable, non-replaying journal for native action queue invocations.

A process restart never requeues work. Pending/running records from a prior
process are classified as interrupted/unknown because side effects may have
occurred before the crash became observable.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MAX_RECORDS = 5000
MAX_BYTES = 4 * 1024 * 1024
TERMINAL = {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled", "interrupted"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ActionInvocationJournal:
    """Atomic bounded state journal. Stores metadata only, never arguments or configs."""

    def __init__(self, path: str | Path, *, max_records: int = MAX_RECORDS) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= MAX_RECORDS:
            raise ValueError("Journal retention is outside the supported range.")
        self.path = Path(path)
        self.max_records = max_records
        self._lock = threading.RLock()
        self._recovery = self.reconcile_startup()
        self._recovery["initialization_complete"] = True
        self._recovery["initialized_at"] = _now()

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
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Unsafe invocation journal file.")
            if os.name == "posix" and info.st_mode & 0o077:
                raise PermissionError("Invocation journal permissions are too broad.")
            if info.st_size > MAX_BYTES:
                raise ValueError("Invocation journal exceeds its size limit.")
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                fd = -1
                doc = json.load(stream)
        finally:
            if fd >= 0:
                os.close(fd)
        if (not isinstance(doc, dict) or doc.get("schema_version") != SCHEMA_VERSION
                or isinstance(doc.get("revision"), bool) or not isinstance(doc.get("revision"), int)
                or doc["revision"] < 0 or not isinstance(doc.get("records"), list)
                or len(doc["records"]) > self.max_records):
            raise ValueError("Invocation journal schema is invalid.")
        for item in doc["records"]:
            if (not isinstance(item, dict) or not isinstance(item.get("job_id"), str)
                    or not isinstance(item.get("action_id"), str)
                    or not isinstance(item.get("queue_id"), str)
                    or not isinstance(item.get("status"), str)
                    or item.get("status") not in {"pending", "running"} | TERMINAL
                    or ("acknowledged_at" in item and not isinstance(item.get("acknowledged_at"), str))):
                raise ValueError("Invocation journal record is invalid.")
        return doc

    def _write(self, doc: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(doc, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Invocation journal exceeds its size limit.")
        fd, temp = tempfile.mkstemp(prefix=".action-invocations-", suffix=".tmp", dir=str(self.path.parent))
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
            if os.name == "posix":
                parent_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                parent_fd = os.open(self.path.parent, parent_flags)
                try:
                    # Treat directory-entry durability as part of the commit.
                    # If this fails after replace, callers conservatively treat
                    # the write as uncertain and must not start new side effects.
                    os.fsync(parent_fd)
                finally:
                    os.close(parent_fd)
        except Exception:
            try:
                os.unlink(temp)
            except OSError:
                pass
            raise

    def _trim_terminal_records(self, records: list[dict[str, Any]], *, incoming: int = 0) -> list[dict[str, Any]]:
        """Retain active invocations preferentially; never prune pending/running work."""
        result = list(records)
        excess = len(result) + incoming - self.max_records
        if excess <= 0:
            return result
        kept = []
        for item in result:
            if excess > 0 and item.get("status") in TERMINAL:
                excess -= 1
                continue
            kept.append(item)
        if excess > 0:
            raise ValueError("Invocation journal is full of active records; refusing new invocation.")
        return kept

    def record(self, job_id: str, action_id: str, queue_id: str, status: str) -> dict[str, Any]:
        if (not isinstance(job_id, str) or not 1 <= len(job_id) <= 64
                or not isinstance(action_id, str) or not 1 <= len(action_id) <= 128
                or not isinstance(queue_id, str) or not 1 <= len(queue_id) <= 64
                or not isinstance(status, str) or status not in {"pending", "running"} | TERMINAL):
            raise ValueError("Invalid invocation journal transition.")
        with self._lock:
            doc = self._read()
            existing = next((r for r in doc["records"] if r["job_id"] == job_id), None)
            now = _now()
            if existing is None:
                if status != "pending":
                    raise ValueError("A journal invocation must be created as pending.")
                doc["records"] = self._trim_terminal_records(doc["records"], incoming=1)
                existing = {"job_id": job_id, "action_id": action_id, "queue_id": queue_id,
                            "status": status, "created_at": now, "updated_at": now}
                doc["records"].append(existing)
            else:
                if existing["action_id"] != action_id or existing["queue_id"] != queue_id:
                    raise ValueError("Invocation identity cannot change.")
                if existing["status"] in TERMINAL:
                    raise ValueError("Terminal invocation records are immutable.")
                allowed = {"pending": {"running", "failed", "cancelled", "interrupted"},
                           "running": TERMINAL}
                if status not in allowed.get(existing["status"], set()):
                    raise ValueError("Invalid invocation state transition.")
                existing["status"] = status
                existing["updated_at"] = now
            doc["revision"] += 1
            self._write(doc)
            return dict(existing)

    def reconcile_startup(self) -> dict[str, Any]:
        """Mark prior pending/running work interrupted; never replay it."""
        with self._lock:
            doc = self._read()
            interrupted = []
            now = _now()
            for item in doc["records"]:
                if item["status"] in {"pending", "running"}:
                    item["status"] = "interrupted"
                    item["updated_at"] = now
                    interrupted.append(item["job_id"])
            if interrupted:
                doc["revision"] += 1
                self._write(doc)
            return {"status": "recovered" if interrupted else "clear",
                    "interrupted_count": len(interrupted), "interrupted_job_ids": interrupted,
                    "replayed": False}

    def acknowledge_interrupted(self, job_ids: list[str]) -> dict[str, Any]:
        """Record operator review without changing status or replaying an invocation."""
        if not isinstance(job_ids, list) or not 1 <= len(job_ids) <= 100:
            raise ValueError("Select between 1 and 100 interrupted invocations.")
        if any(not isinstance(job_id, str) or not 1 <= len(job_id) <= 64 for job_id in job_ids):
            raise ValueError("Invocation identifiers are invalid.")
        if len(set(job_ids)) != len(job_ids):
            raise ValueError("Invocation identifiers must be unique.")
        with self._lock:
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
                    item["acknowledged_at"] = now
                    changed = True
            if changed:
                doc["revision"] += 1
                self._write(doc)
            return {"acknowledged": [item["job_id"] for item in selected],
                    "revision": doc["revision"], "replayed": False}

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            doc = self._read()
            return {"status": "healthy", "revision": doc["revision"], "records": [dict(r) for r in doc["records"]],
                    "retained": len(doc["records"]), "recovery": dict(self._recovery)}


def preserve_corrupt_journal_evidence(path: str | Path) -> dict[str, Any]:
    """Copy a bounded regular journal file to a private, exclusive evidence file.

    The source is never renamed, truncated, repaired or deleted. Symlinks,
    non-regular files and oversized files are deliberately not followed/copied.
    """
    source = Path(path)
    quarantine = source.parent / "journal-recovery"
    destination = None
    try:
        quarantine.mkdir(mode=0o700, parents=True, exist_ok=True)
        directory_info = os.stat(quarantine, follow_symlinks=False)
        if not stat.S_ISDIR(directory_info.st_mode) or (os.name == "posix" and directory_info.st_mode & 0o077):
            raise PermissionError("Evidence directory is not private.")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        source_fd = os.open(source, flags)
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
            if (after.st_ino, after.st_size, after.st_mtime_ns) != (info.st_ino, info.st_size, info.st_mtime_ns):
                raise OSError("Source changed during evidence preservation.")
            payload = b"".join(chunks)
            if len(payload) != info.st_size or len(payload) > MAX_BYTES:
                raise ValueError("Source size changed or exceeds the evidence limit.")
        finally:
            os.close(source_fd)

        name = f"native_action_invocations-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex}.evidence"
        destination = quarantine / name
        destination_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        destination_fd = os.open(destination, destination_flags, 0o600)
        try:
            view = memoryview(payload)
            while view:
                written = os.write(destination_fd, view)
                if written <= 0:
                    raise OSError("Evidence copy did not complete.")
                view = view[written:]
            os.fsync(destination_fd)
        finally:
            os.close(destination_fd)
        if os.name == "posix":
            directory_fd = os.open(quarantine, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        return {
            "status": "preserved",
            "filename": name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "source_unchanged": True,
        }
    except Exception as exc:
        if destination is not None:
            try:
                destination.unlink()
            except OSError:
                pass
        # Return only a bounded category; never leak paths, file contents or OS details.
        category = "source_unsafe" if isinstance(exc, (ValueError, PermissionError)) else "preservation_failed"
        return {"status": "not_preserved", "category": category, "source_unchanged": True}


class UnavailableActionInvocationJournal:
    """Fail-closed sentinel used when the durable journal cannot be opened safely."""

    unavailable = True

    def __init__(self, category: str = "storage_unavailable", evidence: dict[str, Any] | None = None) -> None:
        self.category = category if category in {"unsafe_or_invalid_document", "storage_unavailable"} else "storage_unavailable"
        self.evidence = dict(evidence or {"status": "not_attempted"})

    def record(self, job_id: str, action_id: str, queue_id: str, status: str) -> dict[str, Any]:
        raise OSError("Durable invocation journal is unavailable.")

    def acknowledge_interrupted(self, job_ids: list[str]) -> dict[str, Any]:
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
            },
        }
