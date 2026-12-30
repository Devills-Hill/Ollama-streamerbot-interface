"""Durable, bounded and privacy-conscious native action execution history."""
from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from action_execution import ActionExecutionResult

HISTORY_SCHEMA_VERSION = 1
MAX_HISTORY_RECORDS = 500
MAX_HISTORY_BYTES = 8 * 1024 * 1024
MAX_STEPS_PER_RECORD = 500


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class ActionExecutionHistoryStore:
    """Atomic JSON history store; invocation arguments and variable values are never persisted."""

    def __init__(self, path: str | Path, *, max_records: int = MAX_HISTORY_RECORDS) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= MAX_HISTORY_RECORDS:
            raise ValueError("History retention must be between 1 and the supported maximum.")
        self.path = Path(path)
        self.max_records = max_records
        self._lock = threading.RLock()

    def _empty(self) -> dict[str, Any]:
        return {"schema_version": HISTORY_SCHEMA_VERSION, "revision": 0, "records": []}

    def _read(self) -> dict[str, Any]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return self._empty()
        if len(raw) > MAX_HISTORY_BYTES:
            raise ValueError("Execution history exceeds the maximum file size.")
        document = json.loads(raw.decode("utf-8"))
        if (not isinstance(document, dict) or document.get("schema_version") != HISTORY_SCHEMA_VERSION
                or isinstance(document.get("revision"), bool) or not isinstance(document.get("revision"), int)
                or document["revision"] < 0 or not isinstance(document.get("records"), list)
                or len(document["records"]) > self.max_records):
            raise ValueError("Execution history document is invalid.")
        for record in document["records"]:
            if not isinstance(record, dict) or not isinstance(record.get("id"), str):
                raise ValueError("Execution history record is invalid.")
        return document

    def _write(self, document: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_HISTORY_BYTES:
            raise ValueError("Execution history would exceed the maximum file size.")
        fd, temporary = tempfile.mkstemp(prefix=".action-history-", suffix=".tmp", dir=str(self.path.parent))
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            try:
                directory_fd = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                pass
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    @staticmethod
    def _record(result: ActionExecutionResult, completed: datetime) -> dict[str, Any]:
        duration = min(max(0.0, result.duration_seconds), 3600.0)
        started = completed - timedelta(seconds=duration)
        steps = []
        for step in result.steps[:MAX_STEPS_PER_RECORD]:
            offset_start = min(max(0.0, step.started_at - result.started_at), duration)
            offset_end = min(max(offset_start, step.finished_at - result.started_at), duration)
            step_start = started + timedelta(seconds=offset_start)
            step_end = started + timedelta(seconds=offset_end)
            steps.append({
                "step_id": str(step.step_id)[:128],
                "step_type": str(step.step_type)[:128],
                "status": step.status.value,
                "started_at": _iso(step_start),
                "finished_at": _iso(step_end),
                "duration_seconds": round(step.duration_seconds, 6),
                "error": str(step.error)[:256] if step.error else None,
            })
        return {
            "id": uuid.uuid4().hex,
            "action_id": str(result.action_id)[:128],
            "status": result.status.value,
            "started_at": _iso(started),
            "finished_at": _iso(completed),
            "duration_seconds": round(duration, 6),
            "step_count": len(steps),
            "steps": steps,
            "error": str(result.error)[:256] if result.error else None,
        }

    def storage_health(self) -> dict[str, Any]:
        """Read-only preflight of the history file and its containing filesystem."""
        with self._lock:
            try:
                parent = self.path.parent
                if parent.exists():
                    parent_info = parent.lstat()
                    if stat.S_ISLNK(parent_info.st_mode) or not stat.S_ISDIR(parent_info.st_mode):
                        return {"status": "degraded", "category": "unsafe_parent"}
                elif not parent.parent.exists():
                    return {"status": "degraded", "category": "parent_unavailable"}

                if self.path.is_symlink():
                    return {"status": "degraded", "category": "unsafe_file"}
                if self.path.exists():
                    info = self.path.stat()
                    if not stat.S_ISREG(info.st_mode):
                        return {"status": "degraded", "category": "unsafe_file"}
                    if info.st_size > MAX_HISTORY_BYTES:
                        return {"status": "degraded", "category": "file_too_large"}
                    if os.name == "posix" and info.st_mode & 0o077:
                        return {"status": "degraded", "category": "permissions"}
                    # Validate the existing document without changing it.
                    self._read()
                else:
                    if not parent.exists():
                        return {"status": "not_initialized", "category": None}
                    if not os.access(parent, os.W_OK | os.X_OK):
                        return {"status": "degraded", "category": "not_writable"}

                probe_path = parent if parent.exists() else parent.parent
                if not os.access(probe_path, os.W_OK | os.X_OK):
                    return {"status": "degraded", "category": "not_writable"}
                try:
                    usage = shutil.disk_usage(probe_path)
                except OSError:
                    return {"status": "degraded", "category": "filesystem_unavailable"}
                if usage.free < 1024 * 1024:
                    return {"status": "degraded", "category": "low_disk_space"}
                return {"status": "healthy" if self.path.exists() else "not_initialized", "category": None}
            except FileNotFoundError:
                return {"status": "degraded", "category": "parent_unavailable"}
            except PermissionError:
                return {"status": "degraded", "category": "permissions"}
            except (OSError, ValueError, UnicodeError, json.JSONDecodeError):
                return {"status": "degraded", "category": "invalid_or_unreadable"}

    def append(self, result: ActionExecutionResult) -> dict[str, Any]:
        if not isinstance(result, ActionExecutionResult):
            raise ValueError("A native action execution result is required.")
        record = self._record(result, _utc_now())
        with self._lock:
            document = self._read()
            if document["revision"] >= 2**63 - 1:
                raise OSError("Execution history revision is exhausted.")
            document["records"].append(record)
            document["records"] = document["records"][-self.max_records:]
            document["revision"] += 1
            self._write(document)
        return record

    def snapshot(self, *, limit: int | None = None) -> dict[str, Any]:
        # A store configured below the usual 100-record view size should still
        # support an ordinary snapshot() call. Explicit limits remain strict.
        if limit is None:
            limit = min(100, self.max_records)
        elif isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= self.max_records:
            raise ValueError("History limit is outside the supported range.")
        with self._lock:
            document = self._read()
            return {
                "revision": document["revision"],
                "records": list(reversed(document["records"][-limit:])),
                "retained": len(document["records"]),
                "retention_limit": self.max_records,
            }

    def clear(self, *, expected_revision: int) -> int:
        if isinstance(expected_revision, bool) or not isinstance(expected_revision, int) or expected_revision < 0:
            raise ValueError("A valid history revision is required.")
        with self._lock:
            document = self._read()
            if document["revision"] != expected_revision:
                raise RuntimeError("Execution history changed; refresh before clearing.")
            if document["revision"] >= 2**63 - 1:
                raise OSError("Execution history revision is exhausted.")
            document["records"] = []
            document["revision"] += 1
            self._write(document)
            return document["revision"]
