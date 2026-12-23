"""Bounded privacy-conscious audit trail for native moderation attempts."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_RECORDS = 500
MAX_BYTES = 2 * 1024 * 1024
_ALLOWED_OPERATIONS = {"timeout", "ban", "unban"}


class ModerationAuditStore:
    """Persist moderation metadata without plaintext user IDs, reasons or tokens."""

    def __init__(self, path: str | Path, *, max_records: int = MAX_RECORDS) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or not 1 <= max_records <= MAX_RECORDS:
            raise ValueError("Invalid moderation audit retention.")
        self.path = Path(path)
        self.max_records = max_records
        self._lock = threading.RLock()

    def _read(self) -> dict[str, Any]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "records": []}
        if len(raw) > MAX_BYTES:
            raise ValueError("Moderation audit exceeds size limit.")
        doc = json.loads(raw.decode("utf-8"))
        if (not isinstance(doc, dict) or doc.get("schema_version") != 1
                or isinstance(doc.get("revision"), bool) or not isinstance(doc.get("revision"), int)
                or doc["revision"] < 0 or not isinstance(doc.get("records"), list)
                or len(doc["records"]) > self.max_records):
            raise ValueError("Moderation audit document is invalid.")
        return doc

    def _write(self, doc: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(raw) > MAX_BYTES:
            raise ValueError("Moderation audit exceeds size limit.")
        fd, tmp = tempfile.mkstemp(prefix=".moderation-audit-", suffix=".tmp", dir=str(self.path.parent))
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, self.path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def append(self, operation: str, target_user_id: str, status: str) -> dict[str, Any]:
        if operation not in _ALLOWED_OPERATIONS:
            raise ValueError("Unsupported moderation audit operation.")
        if not isinstance(target_user_id, str) or not target_user_id.strip() or len(target_user_id) > 256:
            raise ValueError("Invalid moderation audit target.")
        if status not in {"sent", "rejected", "retryable_failure", "permanent_failure", "unknown"}:
            raise ValueError("Invalid moderation audit result.")
        record = {
            "id": uuid.uuid4().hex,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "operation": operation,
            "target_fingerprint": hashlib.sha256(target_user_id.encode("utf-8")).hexdigest()[:16],
            "status": status,
        }
        with self._lock:
            doc = self._read()
            doc["records"].append(record)
            doc["records"] = doc["records"][-self.max_records:]
            doc["revision"] += 1
            self._write(doc)
        return record

    def snapshot(self, *, limit: int = 100) -> dict[str, Any]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= self.max_records:
            raise ValueError("Moderation audit limit is out of range.")
        with self._lock:
            doc = self._read()
            return {"revision": doc["revision"], "records": list(reversed(doc["records"][-limit:])),
                    "retained": len(doc["records"]), "retention_limit": self.max_records}
