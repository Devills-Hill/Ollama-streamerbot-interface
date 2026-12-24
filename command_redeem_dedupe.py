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
import tempfile
import threading
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_RETENTION = 50000
MAX_RETENTION = 50000
MAX_BYTES = 8 * 1024 * 1024


class DurableDispatchDedupeStore:
    def __init__(self, path: str | Path, *, max_entries: int = DEFAULT_RETENTION) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or not 1 <= max_entries <= MAX_RETENTION:
            raise ValueError("Durable deduplication retention is outside the supported range.")
        self.path = Path(path)
        self.max_entries = max_entries
        self._lock = threading.RLock()

    @staticmethod
    def _fingerprint(event_id: str) -> str:
        if (not isinstance(event_id, str) or not event_id.strip()
                or len(event_id) > 256 or any(ord(char) < 32 for char in event_id)):
            raise ValueError("A valid provider delivery identity is required.")
        return hashlib.sha256(event_id.strip().encode("utf-8")).hexdigest()

    def _read(self) -> dict[str, Any]:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "revision": 0, "fingerprints": []}
        if len(raw) > MAX_BYTES:
            raise ValueError("Durable deduplication store exceeds its size limit.")
        value = json.loads(raw.decode("utf-8"))
        records = value.get("fingerprints") if isinstance(value, dict) else None
        if (not isinstance(value, dict) or value.get("schema_version") != SCHEMA_VERSION
                or isinstance(value.get("revision"), bool) or not isinstance(value.get("revision"), int)
                or value["revision"] < 0 or not isinstance(records, list)
                or len(records) > self.max_entries
                or any(not isinstance(item, str) or len(item) != 64
                       or any(ch not in "0123456789abcdef" for ch in item) for item in records)
                or len(set(records)) != len(records)):
            raise ValueError("Durable deduplication store is invalid.")
        return value

    def _write(self, value: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Durable deduplication store exceeds its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".command-redeem-dedupe-", suffix=".tmp",
                                         dir=str(self.path.parent))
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

    def claim(self, event_id: str) -> bool:
        """Atomically persist a delivery claim; False means already retained."""
        fingerprint = self._fingerprint(event_id)
        with self._lock:
            document = self._read()
            records = document["fingerprints"]
            if fingerprint in records:
                return False
            records.append(fingerprint)
            document["fingerprints"] = records[-self.max_entries:]
            document["revision"] += 1
            self._write(document)
            return True

    def release(self, event_id: str) -> bool:
        """Remove a claim only when queue admission failed before handler work."""
        fingerprint = self._fingerprint(event_id)
        with self._lock:
            document = self._read()
            records = document["fingerprints"]
            if fingerprint not in records:
                return False
            document["fingerprints"] = [item for item in records if item != fingerprint]
            document["revision"] += 1
            self._write(document)
            return True

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            document = self._read()
            return {"revision": document["revision"], "retained": len(document["fingerprints"]),
                    "retention_limit": self.max_entries}
