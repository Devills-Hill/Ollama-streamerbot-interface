"""Bounded privacy-conscious audit trail for native moderation attempts."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import stat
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

    def _fingerprint_key(self) -> bytes:
        """Load or create a private per-installation key used to prevent offline ID guessing."""
        key_path = self.path.with_name(self.path.name + ".key")
        key_path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(key_path, flags)
        except FileNotFoundError:
            key = secrets.token_bytes(32)
            create_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            try:
                fd = os.open(key_path, create_flags, 0o600)
            except FileExistsError:
                return self._fingerprint_key()
            try:
                if hasattr(os, "fchmod"):
                    os.fchmod(fd, 0o600)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(key)
                    stream.flush()
                    os.fsync(stream.fileno())
                return key
            except Exception:
                try:
                    os.unlink(key_path)
                except OSError:
                    pass
                raise
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_size != 32
                    or (hasattr(os, "getuid") and info.st_mode & 0o077)):
                raise ValueError("Moderation audit fingerprint key is invalid.")
            with os.fdopen(fd, "rb") as stream:
                key = stream.read(33)
            if len(key) != 32:
                raise ValueError("Moderation audit fingerprint key is invalid.")
            return key
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise

    def _read(self) -> dict[str, Any]:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            return {"schema_version": 1, "revision": 0, "records": []}
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES
                    or (hasattr(os, "getuid") and info.st_mode & 0o077)):
                raise ValueError("Moderation audit file is unsafe or exceeds its size limit.")
            with os.fdopen(fd, "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            raise
        if len(raw) > MAX_BYTES:
            raise ValueError("Moderation audit exceeds size limit.")
        doc = json.loads(raw.decode("utf-8"))
        if (not isinstance(doc, dict) or isinstance(doc.get("schema_version"), bool)
                or doc.get("schema_version") != 1
                or isinstance(doc.get("revision"), bool) or not isinstance(doc.get("revision"), int)
                or doc["revision"] < 0 or not isinstance(doc.get("records"), list)
                or len(doc["records"]) > self.max_records):
            raise ValueError("Moderation audit document is invalid.")
        required = {"id", "timestamp", "operation", "target_fingerprint", "status"}
        for record in doc["records"]:
            if (not isinstance(record, dict) or set(record) not in (required, required | {"fingerprint_scheme"})
                    or not isinstance(record["id"], str) or len(record["id"]) != 32
                    or any(ch not in "0123456789abcdef" for ch in record["id"])
                    or not isinstance(record["timestamp"], str) or len(record["timestamp"]) > 40
                    or not isinstance(record["operation"], str)
                    or record["operation"] not in _ALLOWED_OPERATIONS
                    or not isinstance(record["target_fingerprint"], str)
                    or len(record["target_fingerprint"]) != 16
                    or any(ch not in "0123456789abcdef" for ch in record["target_fingerprint"])
                    or not isinstance(record["status"], str)
                    or record["status"] not in {"sent", "rejected", "retryable_failure", "permanent_failure", "unknown"}
                    or ("fingerprint_scheme" in record and record["fingerprint_scheme"] != "hmac-sha256-v1")):
                raise ValueError("Moderation audit record is invalid.")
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
        if not isinstance(operation, str) or operation not in _ALLOWED_OPERATIONS:
            raise ValueError("Unsupported moderation audit operation.")
        if not isinstance(target_user_id, str) or not target_user_id.strip() or len(target_user_id) > 256:
            raise ValueError("Invalid moderation audit target.")
        allowed_statuses = {"sent", "rejected", "retryable_failure", "permanent_failure", "unknown"}
        if not isinstance(status, str) or status not in allowed_statuses:
            raise ValueError("Invalid moderation audit result.")
        with self._lock:
            fingerprint = hmac.new(
                self._fingerprint_key(), target_user_id.encode("utf-8"), hashlib.sha256
            ).hexdigest()[:16]
            record = {
                "id": uuid.uuid4().hex,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "operation": operation,
                "target_fingerprint": fingerprint,
                "fingerprint_scheme": "hmac-sha256-v1",
                "status": status,
            }
            doc = self._read()
            if doc["revision"] >= 2**63 - 1:
                raise OSError("Moderation audit revision is exhausted.")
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
