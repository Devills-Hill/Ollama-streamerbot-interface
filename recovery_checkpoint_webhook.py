"""Authenticated HTTPS delivery for externally retained invocation-audit checkpoints."""
from __future__ import annotations

import hashlib
import hmac
import hmac
import json
import re
import threading
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

MAX_CHECKPOINT_BYTES = 2048
TIMEOUT = (3.0, 5.0)


def _canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class CheckpointWebhookPublisher:
    """Deliver verified chain-head checkpoints to an operator-configured HTTPS receiver."""

    def __init__(self, url: str = "", secret: str = ""):
        self._lock = threading.RLock()
        self._url = self._validate_url(url) if url else ""
        self._secret = secret.encode("utf-8") if secret else b""
        if bool(self._url) != bool(self._secret):
            raise ValueError("Both checkpoint webhook URL and secret must be configured together.")
        if self._secret and len(self._secret) < 32:
            raise ValueError("Checkpoint webhook secret must contain at least 32 UTF-8 bytes.")
        self._state = {
            "configured": bool(self._url),
            "delivery_state": "not_configured" if not self._url else "never_attempted",
            "attempts": 0,
            "last_attempt_at": None,
            "last_success_at": None,
            "last_sequence": None,
            "last_checkpoint_id": None,
            "last_error_category": None,
        }

    @staticmethod
    def _validate_url(value: str) -> str:
        if not isinstance(value, str) or not 1 <= len(value) <= 2048:
            raise ValueError("Checkpoint webhook URL is invalid.")
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.fragment or parsed.hostname.endswith(".") or any(ch.isspace() for ch in value)):
            raise ValueError("Checkpoint webhook must be an HTTPS URL without user information or fragments.")
        try:
            if parsed.port is not None and not 1 <= parsed.port <= 65535:
                raise ValueError
        except ValueError as exc:
            raise ValueError("Checkpoint webhook port is invalid.") from exc
        if not re.fullmatch(r"[A-Za-z0-9.-]+", parsed.hostname):
            raise ValueError("Checkpoint webhook hostname is invalid.")
        return value

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._state)

    def publish(self, checkpoint: dict) -> dict:
        if not self._url:
            return self.snapshot()
        if not isinstance(checkpoint, dict) or set(checkpoint) != {
            "schema_version", "sequence", "head", "created_at", "checkpoint_id"
        }:
            raise ValueError("Checkpoint document is invalid.")
        sequence = checkpoint["sequence"]
        checkpoint_id = checkpoint["checkpoint_id"]
        if (type(checkpoint["schema_version"]) is not int or checkpoint["schema_version"] != 1
                or type(sequence) is not int or sequence < 0 or sequence > MAX_CHECKPOINT_SEQUENCE):
            raise ValueError("Checkpoint schema or sequence is invalid.")
        if not isinstance(checkpoint["head"], str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint["head"]):
            raise ValueError("Checkpoint head is invalid.")
        if not isinstance(checkpoint_id, str) or not re.fullmatch(r"[0-9a-f]{64}", checkpoint_id):
            raise ValueError("Checkpoint identifier is invalid.")
        if not isinstance(checkpoint["created_at"], str) or not 1 <= len(checkpoint["created_at"]) <= 64:
            raise ValueError("Checkpoint timestamp is invalid.")
        try:
            created_at = datetime.fromisoformat(checkpoint["created_at"].replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Checkpoint timestamp is invalid.") from exc
        if created_at.tzinfo is None or created_at.utcoffset() is None:
            raise ValueError("Checkpoint timestamp must include a timezone.")
        unsigned = {key: checkpoint[key] for key in ("schema_version", "sequence", "head", "created_at")}
        expected_id = hashlib.sha256(_canonical(unsigned)).hexdigest()
        if not hmac.compare_digest(checkpoint_id, expected_id):
            raise ValueError("Checkpoint identifier does not match its contents.")
        payload = _canonical({"schema": "native-invocation-audit-checkpoint/v1", "checkpoint": checkpoint})
        if len(payload) > MAX_CHECKPOINT_BYTES:
            raise ValueError("Checkpoint webhook payload exceeds its size limit.")
        signature = hmac.new(self._secret, payload, hashlib.sha256).hexdigest()
        attempted_at = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._state.update({
                "delivery_state": "delivering",
                "attempts": self._state["attempts"] + 1,
                "last_attempt_at": attempted_at,
                "last_error_category": None,
            })
        try:
            response = requests.post(
                self._url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "X-Invocation-Checkpoint-Signature": "sha256=" + signature,
                    "X-Invocation-Checkpoint-Schema": "native-invocation-audit-checkpoint/v1",
                    "Idempotency-Key": checkpoint_id,
                },
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
            )
            try:
                status_code = response.status_code
                acknowledgement = response.headers.get("X-Invocation-Checkpoint-Ack")
            finally:
                response.close()
            if status_code < 200 or status_code >= 300:
                category = "redirect_rejected" if 300 <= status_code < 400 else (
                    "receiver_rejected" if 400 <= status_code < 500 else "receiver_unavailable"
                )
                with self._lock:
                    self._state.update({"delivery_state": "failed", "last_error_category": category})
                return self.snapshot()
            if acknowledgement is None:
                with self._lock:
                    self._state.update({"delivery_state": "failed", "last_error_category": "acknowledgement_missing"})
                return self.snapshot()
            if not hmac.compare_digest(str(acknowledgement), checkpoint_id):
                with self._lock:
                    self._state.update({"delivery_state": "failed", "last_error_category": "acknowledgement_mismatch"})
                return self.snapshot()
        except requests.Timeout:
            with self._lock:
                self._state.update({"delivery_state": "failed", "last_error_category": "timeout"})
            return self.snapshot()
        except requests.RequestException:
            with self._lock:
                self._state.update({"delivery_state": "failed", "last_error_category": "network_error"})
            return self.snapshot()
        with self._lock:
            self._state.update({
                "delivery_state": "delivered",
                "last_success_at": datetime.now(timezone.utc).isoformat(),
                "last_sequence": checkpoint.get("sequence"),
                "last_checkpoint_id": checkpoint.get("checkpoint_id"),
                "last_error_category": None,
            })
        return self.snapshot()
