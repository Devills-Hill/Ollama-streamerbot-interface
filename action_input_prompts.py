"""Bounded, in-memory operator prompt broker for Native Actions Get Input.

Prompt contents and responses are execution-local and are never persisted or logged.
A dashboard heartbeat lease makes a vanished operator fail closed rather than
leaving a queue worker blocked indefinitely.
"""
from __future__ import annotations

import math
import secrets
import threading
import time
from datetime import datetime, timezone
from typing import Any, Mapping

MAX_PENDING_PROMPTS = 32
MAX_PROMPT_TEXT = 500
MAX_RESPONSE_TEXT = 1000
MAX_CHOICES = 20
OPERATOR_LEASE_SECONDS = 8.0
INITIAL_OPERATOR_WAIT_SECONDS = 10.0


def _utc_after(seconds: float) -> str:
    return datetime.fromtimestamp(time.time() + seconds, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _validate_response(prompt: Mapping[str, Any], value: Any) -> Any:
    kind = prompt["input_type"]
    if kind == "text":
        if not isinstance(value, str) or len(value) > MAX_RESPONSE_TEXT:
            raise ValueError("Text response is invalid or too long.")
        if prompt["required"] and not value.strip():
            raise ValueError("A response is required.")
        return value
    if kind == "number":
        try:
            finite = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(float(value))
        except (OverflowError, TypeError, ValueError):
            finite = False
        if not finite:
            raise ValueError("A finite number response is required.")
        return value
    if kind == "boolean":
        if not isinstance(value, bool):
            raise ValueError("A true or false response is required.")
        return value
    if kind == "choice":
        if not isinstance(value, str) or value not in prompt["choices"]:
            raise ValueError("Choose one of the offered options.")
        return value
    raise ValueError("Unsupported prompt input type.")


class InputPromptBroker:
    """Coordinates bounded prompt requests between action workers and the dashboard."""

    def __init__(self, *, max_pending: int = MAX_PENDING_PROMPTS) -> None:
        if isinstance(max_pending, bool) or not isinstance(max_pending, int) or not 1 <= max_pending <= MAX_PENDING_PROMPTS:
            raise ValueError("Prompt capacity is outside the supported bound.")
        self.max_pending = max_pending
        self._condition = threading.Condition(threading.RLock())
        self._prompts: dict[str, dict[str, Any]] = {}
        self._operator_last_seen: float | None = None

    def _expire_pending_locked(self, now: float) -> None:
        for item in self._prompts.values():
            if item["status"] == "pending" and now >= item["expires_monotonic"]:
                item["status"] = "timed_out"
        self._condition.notify_all()

    def list_pending(self) -> dict[str, Any]:
        now = time.monotonic()
        with self._condition:
            self._expire_pending_locked(now)
            self._operator_last_seen = now
            pending = []
            for item in self._prompts.values():
                if item["status"] != "pending":
                    continue
                pending.append({
                    "prompt_id": item["prompt_id"],
                    "prompt": item["prompt"],
                    "input_type": item["input_type"],
                    "placeholder": item["placeholder"],
                    "required": item["required"],
                    "choices": list(item["choices"]),
                    "expires_at": item["expires_at"],
                })
            pending.sort(key=lambda item: self._prompts[item["prompt_id"]]["created_monotonic"])
            return {"prompts": pending, "operator_connected": True}

    def respond(self, prompt_id: str, value: Any) -> None:
        if not isinstance(prompt_id, str) or not prompt_id or len(prompt_id) > 64:
            raise ValueError("Prompt identifier is invalid.")
        with self._condition:
            item = self._prompts.get(prompt_id)
            if item is None or item["status"] != "pending":
                raise KeyError("Prompt is no longer pending.")
            if time.monotonic() >= item["expires_monotonic"]:
                item["status"] = "timed_out"
                self._condition.notify_all()
                raise KeyError("Prompt has expired.")
            if self._operator_last_seen is None or time.monotonic() - self._operator_last_seen > OPERATOR_LEASE_SECONDS:
                raise PermissionError("The operator prompt session is no longer active.")
            item["value"] = _validate_response(item, value)
            item["status"] = "answered"
            self._condition.notify_all()

    def cancel(self, prompt_id: str) -> None:
        if not isinstance(prompt_id, str) or not prompt_id or len(prompt_id) > 64:
            raise ValueError("Prompt identifier is invalid.")
        with self._condition:
            item = self._prompts.get(prompt_id)
            if item is None or item["status"] != "pending":
                raise KeyError("Prompt is no longer pending.")
            if time.monotonic() >= item["expires_monotonic"]:
                item["status"] = "timed_out"
                self._condition.notify_all()
                raise KeyError("Prompt has expired.")
            item["status"] = "dismissed"
            self._condition.notify_all()

    def cancel_all(self) -> None:
        with self._condition:
            for item in self._prompts.values():
                if item["status"] == "pending":
                    item["status"] = "cancelled"
            self._condition.notify_all()

    def request(
        self,
        *,
        prompt: str,
        input_type: str,
        placeholder: str = "",
        required: bool = True,
        choices: tuple[str, ...] | list[str] = (),
        timeout_seconds: int = 30,
        cancellation: threading.Event,
        execution_deadline: float,
    ) -> dict[str, Any]:
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_TEXT:
            raise ValueError("Prompt text is invalid.")
        if not isinstance(input_type, str) or input_type not in {"text", "number", "boolean", "choice"}:
            raise ValueError("Prompt input type is unsupported.")
        if not isinstance(placeholder, str) or len(placeholder) > 120:
            raise ValueError("Prompt placeholder is invalid.")
        if not isinstance(required, bool):
            raise ValueError("Prompt required flag must be boolean.")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 60:
            raise ValueError("Prompt timeout must be from 1 to 60 seconds.")
        if not isinstance(choices, (list, tuple)) or len(choices) > MAX_CHOICES:
            raise ValueError("Prompt choices are invalid.")
        normalized_choices = tuple(choices)
        if input_type == "choice":
            if not normalized_choices or any(not isinstance(choice, str) or not choice.strip() or len(choice) > 100 for choice in normalized_choices):
                raise ValueError("Choice prompts require 1 to 20 bounded options.")
            if len(set(normalized_choices)) != len(normalized_choices):
                raise ValueError("Prompt choices must be unique.")
        elif normalized_choices:
            raise ValueError("Choices are only valid for choice prompts.")
        if not isinstance(cancellation, threading.Event):
            raise ValueError("Prompt cancellation signal is invalid.")
        try:
            valid_deadline = (not isinstance(execution_deadline, bool)
                              and isinstance(execution_deadline, (int, float))
                              and math.isfinite(float(execution_deadline)))
            deadline_value = float(execution_deadline) if valid_deadline else 0.0
        except (OverflowError, TypeError, ValueError):
            valid_deadline, deadline_value = False, 0.0
        if not valid_deadline:
            raise ValueError("Prompt execution deadline is invalid.")

        now = time.monotonic()
        expires = min(now + timeout_seconds, deadline_value)
        if expires <= now:
            return {"status": "timed_out", "value": None}
        prompt_id = secrets.token_urlsafe(24)
        item = {
            "prompt_id": prompt_id, "prompt": prompt.strip(), "input_type": input_type,
            "placeholder": placeholder, "required": required,
            "choices": normalized_choices, "expires_at": _utc_after(expires - now),
            "status": "pending", "value": None, "created_monotonic": now,
            "operator_wait_deadline": min(expires, now + INITIAL_OPERATOR_WAIT_SECONDS),
            "expires_monotonic": expires,
        }
        with self._condition:
            self._expire_pending_locked(now)
            if sum(item["status"] == "pending" for item in self._prompts.values()) >= self.max_pending:
                return {"status": "capacity", "value": None}
            self._prompts[prompt_id] = item
            self._condition.notify_all()

        try:
            with self._condition:
                while item["status"] == "pending":
                    current = time.monotonic()
                    if cancellation.is_set():
                        item["status"] = "cancelled"
                        break
                    if current >= expires:
                        item["status"] = "timed_out"
                        break
                    if self._operator_last_seen is None:
                        if current >= item["operator_wait_deadline"]:
                            item["status"] = "operator_disconnected"
                            break
                    elif current - self._operator_last_seen > OPERATOR_LEASE_SECONDS:
                        item["status"] = "operator_disconnected"
                        break
                    self._condition.wait(min(0.25, max(0.01, expires - current)))
                return {"status": item["status"], "value": item["value"]}
        finally:
            with self._condition:
                self._prompts.pop(prompt_id, None)
                self._condition.notify_all()
