"""Bounded in-process local signal broker for native action workflows."""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from typing import Any, Mapping

MAX_SIGNAL_NAME = 128
MAX_SIGNAL_PAYLOAD_BYTES = 8_192
MAX_QUEUED_SIGNALS = 1_000
MAX_PER_SIGNAL = 100
MAX_SIGNAL_TTL_SECONDS = 30.0
MAX_WAIT_SECONDS = 30.0


class LocalSignalBroker:
    """FIFO, process-local signal handoff with bounded retention and cancellation."""

    def __init__(self, *, max_queued: int = MAX_QUEUED_SIGNALS,
                 per_signal: int = MAX_PER_SIGNAL,
                 ttl_seconds: float = MAX_SIGNAL_TTL_SECONDS) -> None:
        if (isinstance(max_queued, bool) or not isinstance(max_queued, int) or not 1 <= max_queued <= MAX_QUEUED_SIGNALS
                or isinstance(per_signal, bool) or not isinstance(per_signal, int) or not 1 <= per_signal <= MAX_PER_SIGNAL
                or isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, (int, float))
                or not 0 < float(ttl_seconds) <= MAX_SIGNAL_TTL_SECONDS):
            raise ValueError("Local signal broker limits are invalid.")
        self._max_queued = max_queued
        self._per_signal = per_signal
        self._ttl = float(ttl_seconds)
        self._queues: dict[str, deque[tuple[float, dict[str, Any]]]] = {}
        self._queued = 0
        self._waiters: dict[str, int] = {}
        self._condition = threading.Condition(threading.RLock())

    @staticmethod
    def _name(name: Any) -> str:
        if (not isinstance(name, str) or not name.strip() or len(name) > MAX_SIGNAL_NAME
                or any(ord(char) < 32 or ord(char) == 127 for char in name)):
            raise ValueError("Signal name must be bounded non-empty text.")
        return name.strip()

    @staticmethod
    def _payload(payload: Any) -> dict[str, Any]:
        if payload is None:
            payload = {}
        if not isinstance(payload, Mapping):
            raise ValueError("Signal payload must be an object.")
        try:
            encoded = json.dumps(dict(payload), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > MAX_SIGNAL_PAYLOAD_BYTES:
                raise ValueError
            value = json.loads(encoded)
        except (TypeError, ValueError, UnicodeError):
            raise ValueError("Signal payload must be bounded JSON data.") from None
        return value

    def _prune_locked(self, now: float) -> None:
        for name in tuple(self._queues):
            queue = self._queues[name]
            while queue and now - queue[0][0] >= self._ttl:
                queue.popleft()
                self._queued -= 1
            if not queue:
                self._queues.pop(name, None)

    def send(self, name: Any, payload: Any = None, *, queue_if_unmatched: bool = True) -> bool:
        signal_name = self._name(name)
        value = self._payload(payload)
        if not isinstance(queue_if_unmatched, bool):
            raise ValueError("Queue-unmatched option must be boolean.")
        with self._condition:
            now = time.monotonic()
            self._prune_locked(now)
            queue = self._queues.get(signal_name)
            if not queue_if_unmatched and self._waiters.get(signal_name, 0) <= 0:
                return False
            if self._queued >= self._max_queued or (queue is not None and len(queue) >= self._per_signal):
                return False
            self._queues.setdefault(signal_name, deque()).append((now, value))
            self._queued += 1
            self._condition.notify_all()
            return True

    def wait(self, name: Any, timeout_seconds: Any, cancellation: threading.Event,
             *, overwrite_variables: bool = True) -> dict[str, Any] | None:
        signal_name = self._name(name)
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not 0 < float(timeout_seconds) <= MAX_WAIT_SECONDS
                or not isinstance(cancellation, threading.Event)
                or not isinstance(overwrite_variables, bool)):
            raise ValueError("Signal wait configuration is invalid.")
        deadline = time.monotonic() + float(timeout_seconds)
        with self._condition:
            self._waiters[signal_name] = self._waiters.get(signal_name, 0) + 1
            try:
                while True:
                    now = time.monotonic()
                    self._prune_locked(now)
                    queue = self._queues.get(signal_name)
                    if queue:
                        _, payload = queue.popleft()
                        self._queued -= 1
                        if not queue:
                            self._queues.pop(signal_name, None)
                        return dict(payload)
                    if cancellation.is_set():
                        return None
                    remaining = deadline - now
                    if remaining <= 0:
                        return None
                    self._condition.wait(min(remaining, 0.1))
            finally:
                remaining_waiters = self._waiters.get(signal_name, 1) - 1
                if remaining_waiters > 0:
                    self._waiters[signal_name] = remaining_waiters
                else:
                    self._waiters.pop(signal_name, None)

    def clear(self) -> None:
        with self._condition:
            self._queues.clear()
            self._queued = 0
            self._condition.notify_all()

    def snapshot(self) -> dict[str, int]:
        with self._condition:
            self._prune_locked(time.monotonic())
            return {"queued": self._queued, "signals": len(self._queues),
                    "capacity": self._max_queued, "per_signal_capacity": self._per_signal}
