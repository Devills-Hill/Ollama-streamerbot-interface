"""Durable, bounded outbox for external invocation-audit checkpoints."""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_HISTORY = 100
MAX_ATTEMPTS = 12
BASE_BACKOFF_SECONDS = 5
MAX_BACKOFF_SECONDS = 3600


def _utcnow():
    return datetime.now(timezone.utc)


def _parse_time(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("Invalid outbox timestamp.")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Outbox timestamp must include a timezone.")
    return parsed.astimezone(timezone.utc)


def _validate_checkpoint(value):
    if not isinstance(value, dict) or set(value) != {"schema_version", "sequence", "head", "created_at", "checkpoint_id"}:
        raise ValueError("Invalid checkpoint document.")
    if value["schema_version"] != 1 or isinstance(value["schema_version"], bool):
        raise ValueError("Unsupported checkpoint schema.")
    if not isinstance(value["sequence"], int) or isinstance(value["sequence"], bool) or value["sequence"] < 0:
        raise ValueError("Invalid checkpoint sequence.")
    for key in ("head", "checkpoint_id"):
        if not isinstance(value[key], str) or not re.fullmatch(r"[0-9a-f]{64}", value[key]):
            raise ValueError("Invalid checkpoint fingerprint.")
    _parse_time(value["created_at"])
    return dict(value)


class RecoveryCheckpointOutbox:
    """Persist the newest checkpoint and bounded delivery-attempt history."""

    def __init__(self, path, max_attempts=MAX_ATTEMPTS):
        self.path = Path(path)
        self.max_attempts = max(1, min(int(max_attempts), 100))
        self._lock = threading.RLock()
        self._inflight = False
        self._inflight_checkpoint_id = None
        self._inflight_entry = None
        self._document = self._load()

    @staticmethod
    def _empty():
        return {"schema_version": 1, "revision": 0, "pending": None, "history": []}

    def _load(self):
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self.path, flags)
        except FileNotFoundError:
            return self._empty()
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValueError("Outbox file is unsafe or oversized.")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise ValueError("Outbox permissions are too broad.")
            with os.fdopen(fd, "rb") as handle:
                fd = -1
                raw = handle.read(MAX_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_BYTES:
            raise ValueError("Outbox file is oversized.")
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict) or set(doc) != {"schema_version", "revision", "pending", "history"}:
            raise ValueError("Outbox schema is invalid.")
        if doc["schema_version"] != 1 or isinstance(doc["schema_version"], bool):
            raise ValueError("Outbox schema version is unsupported.")
        if not isinstance(doc["revision"], int) or isinstance(doc["revision"], bool) or doc["revision"] < 0:
            raise ValueError("Outbox revision is invalid.")
        if not isinstance(doc["history"], list) or len(doc["history"]) > MAX_HISTORY:
            raise ValueError("Outbox history is invalid.")
        if doc["pending"] is not None:
            self._validate_entry(doc["pending"])
            if doc["pending"]["state"] != "pending":
                raise ValueError("Active outbox entry must be pending.")
        for entry in doc["history"]:
            self._validate_entry(entry)
            if entry["state"] == "pending":
                raise ValueError("Outbox history cannot contain pending entries.")
        return doc

    @staticmethod
    def _validate_entry(entry):
        if not isinstance(entry, dict) or set(entry) != {"checkpoint", "attempts", "next_attempt_at", "state", "last_error_category", "updated_at"}:
            raise ValueError("Outbox entry schema is invalid.")
        _validate_checkpoint(entry["checkpoint"])
        if not isinstance(entry["attempts"], int) or isinstance(entry["attempts"], bool) or not 0 <= entry["attempts"] <= 100000:
            raise ValueError("Outbox attempt count is invalid.")
        _parse_time(entry["next_attempt_at"])
        _parse_time(entry["updated_at"])
        if entry["state"] not in {"pending", "delivered", "exhausted"}:
            raise ValueError("Outbox state is invalid.")
        if entry["state"] == "pending" and entry["attempts"] >= MAX_ATTEMPTS:
            raise ValueError("Pending outbox item exceeded the global attempt bound.")
        if entry["last_error_category"] is not None and entry["last_error_category"] not in {
            "timeout", "network_error", "receiver_rejected", "receiver_unavailable", "redirect_rejected", "storage_error", "unknown"
        }:
            raise ValueError("Outbox error category is invalid.")

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = (json.dumps(self._document, sort_keys=True, separators=(",", ":")) + "\n").encode()
        if len(payload) > MAX_BYTES:
            raise ValueError("Outbox capacity exceeded.")
        fd, temp_name = tempfile.mkstemp(prefix=".recovery-checkpoint-outbox-", dir=str(self.path.parent))
        try:
            if os.name == "posix":
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                fd = -1
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
            if os.name == "posix":
                dfd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
                try:
                    os.fsync(dfd)
                finally:
                    os.close(dfd)
        finally:
            if fd >= 0:
                os.close(fd)
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass

    def enqueue(self, checkpoint):
        checkpoint = _validate_checkpoint(checkpoint)
        with self._lock:
            pending = self._document["pending"]
            if pending and pending["checkpoint"]["sequence"] >= checkpoint["sequence"]:
                return False
            if any(
                item["checkpoint"]["sequence"] == checkpoint["sequence"]
                and item["checkpoint"]["head"] == checkpoint["head"]
                and item["state"] == "delivered"
                for item in self._document["history"]
            ):
                return False
            now = _utcnow().isoformat()
            self._document["pending"] = {
                "checkpoint": checkpoint, "attempts": 0, "next_attempt_at": now,
                "state": "pending", "last_error_category": None, "updated_at": now,
            }
            self._document["revision"] += 1
            self._save()
            return True

    def claim_due(self, now=None):
        with self._lock:
            if self._inflight:
                return None
            entry = self._document["pending"]
            if entry is None or entry["state"] != "pending":
                return None
            if _parse_time(entry["next_attempt_at"]) > (now or _utcnow()):
                return None
            self._inflight = True
            self._inflight_checkpoint_id = entry["checkpoint"]["checkpoint_id"]
            self._inflight_entry = dict(entry)
            return dict(entry["checkpoint"])

    def finish_attempt(self, success, error_category=None, now=None):
        with self._lock:
            if not self._inflight or self._inflight_entry is None:
                raise RuntimeError("No checkpoint delivery is in flight.")
            entry = dict(self._inflight_entry)
            inflight_id = self._inflight_checkpoint_id
            self._inflight = False
            self._inflight_checkpoint_id = None
            self._inflight_entry = None
            entry["attempts"] += 1
            current = now or _utcnow()
            entry["updated_at"] = current.astimezone(timezone.utc).isoformat()
            entry["last_error_category"] = None if success else (
                error_category if error_category in {"timeout", "network_error", "receiver_rejected", "receiver_unavailable", "redirect_rejected", "storage_error"} else "unknown"
            )
            if success:
                entry["state"] = "delivered"
            elif entry["attempts"] >= self.max_attempts:
                entry["state"] = "exhausted"
            else:
                entry["state"] = "pending"
                delay = min(MAX_BACKOFF_SECONDS, BASE_BACKOFF_SECONDS * (2 ** min(entry["attempts"] - 1, 10)))
                entry["next_attempt_at"] = (current + timedelta(seconds=delay)).astimezone(timezone.utc).isoformat()

            pending = self._document["pending"]
            if pending is not None and pending["checkpoint"]["checkpoint_id"] == inflight_id:
                self._document["pending"] = None if entry["state"] in {"delivered", "exhausted"} else entry
            elif entry["state"] in {"delivered", "exhausted"}:
                self._document["history"].append(entry)
                self._document["history"] = self._document["history"][-MAX_HISTORY:]
            # A newer pending checkpoint is never overwritten by an older
            # in-flight attempt completing out of order.
            self._document["revision"] += 1
            self._save()


    def requeue_exhausted(self, checkpoint_id, confirmed=False):
        if confirmed is not True:
            raise ValueError("Explicit operator confirmation is required.")
        if not isinstance(checkpoint_id, str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint_id):
            raise ValueError("Checkpoint identifier is invalid.")
        with self._lock:
            if self._document["pending"] is not None:
                raise RuntimeError("A checkpoint is already pending.")
            match = next((item for item in reversed(self._document["history"])
                          if item["checkpoint"]["checkpoint_id"] == checkpoint_id and item["state"] == "exhausted"), None)
            if match is None:
                raise ValueError("No matching exhausted checkpoint was found.")
            if any(
                item["checkpoint"]["checkpoint_id"] == checkpoint_id and item["state"] == "delivered"
                for item in self._document["history"]
            ):
                raise ValueError("This checkpoint has already been delivered.")
            now = _utcnow().isoformat()
            self._document["pending"] = {
                "checkpoint": dict(match["checkpoint"]), "attempts": 0,
                "next_attempt_at": now, "state": "pending",
                "last_error_category": None, "updated_at": now,
            }
            self._document["revision"] += 1
            self._save()
            return {"queued": True, "checkpoint_id": checkpoint_id, "sequence": match["checkpoint"]["sequence"]}

    def snapshot(self):
        with self._lock:
            pending = self._document["pending"]
            return {
                "status": "healthy",
                "revision": self._document["revision"],
                "pending": dict(pending) if pending else None,
                "history": [dict(item) for item in self._document["history"][-20:]],
                "history_retained": len(self._document["history"]),
                "max_attempts": self.max_attempts,
                "in_flight": self._inflight,
            }

 
class UnavailableRecoveryCheckpointOutbox:
    """Fail-closed sentinel that keeps dashboard diagnostics available."""

    def __init__(self, category):
        self.category = category if category in {"storage_unavailable", "integrity_or_schema_error"} else "unavailable"

    def enqueue(self, checkpoint):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def claim_due(self, now=None):
        return None

    def finish_attempt(self, success, error_category=None, now=None):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def requeue_exhausted(self, checkpoint_id, confirmed=False):
        raise OSError("Recovery checkpoint outbox is unavailable.")

    def snapshot(self):
        return {
            "status": "unavailable",
            "category": self.category,
            "revision": None,
            "pending": None,
            "history": [],
            "history_retained": 0,
            "max_attempts": MAX_ATTEMPTS,
            "in_flight": False,
        }
