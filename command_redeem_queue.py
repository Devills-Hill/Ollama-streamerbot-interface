"""Bounded asynchronous handoff primitives for typed command/redeem dispatch.

No Streamer.bot subscription or output transport is attached here. Callers must
supply a verified provider delivery ID; the documented Command.Triggered `id`
field is not assumed to be one. This module is safe to exercise independently.
"""
from __future__ import annotations

import copy
import math
import queue
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class DispatchEnvelope:
    provider_event_id: str
    profile: dict[str, Any]
    context: dict[str, Any]


def _bounded_timeout(timeout: float) -> float:
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or timeout < 0 or (isinstance(timeout, float) and not math.isfinite(timeout))):
        raise ValueError("timeout must be a finite non-negative number.")
    return float(min(timeout, 60.0))


class BoundedDispatchQueue:
    """Non-blocking producer queue with bounded, in-memory duplicate suppression."""

    def __init__(self, *, maxsize: int = 128, dedupe_entries: int = 5000):
        if isinstance(maxsize, bool) or not isinstance(maxsize, int) or not 1 <= maxsize <= 4096:
            raise ValueError("maxsize must be between 1 and 4096.")
        if isinstance(dedupe_entries, bool) or not isinstance(dedupe_entries, int) or not 1 <= dedupe_entries <= 50000:
            raise ValueError("dedupe_entries must be between 1 and 50000.")
        self._queue: queue.Queue[DispatchEnvelope] = queue.Queue(maxsize=maxsize)
        self._dedupe_entries = dedupe_entries
        self._seen: dict[str, None] = {}
        self._pending: set[str] = set()
        self._lock = threading.Lock()
        # Guarded by queue.mutex: a profile may have only one claimed envelope.
        self._active_profile_keys: set[Any] = set()
        self._dropped = 0

    @property
    def capacity(self) -> int:
        return self._queue.maxsize

    @property
    def dropped(self) -> int:
        with self._lock:
            return self._dropped

    @property
    def size(self) -> int:
        return self._queue.qsize()

    def wait_for_capacity(self, *, timeout: float = 0.25) -> bool:
        """Wait briefly for a consumer to free one bounded queue slot."""
        timeout = _bounded_timeout(timeout)
        deadline = time.monotonic() + timeout
        with self._queue.not_full:
            while self._queue._qsize() >= self._queue.maxsize:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._queue.not_full.wait(remaining)
            return True

    def submit(self, provider_event_id: str, profile: dict[str, Any],
               context: dict[str, Any]) -> tuple[bool, str]:
        """Never block the WebSocket reader; unknown IDs and full queues fail closed."""
        if (type(provider_event_id) is not str or not provider_event_id
                or len(provider_event_id) > 256
                or provider_event_id != provider_event_id.strip()
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF
                       for char in provider_event_id)):
            return False, "provider_event_id_required"
        if not isinstance(profile, dict) or not isinstance(context, dict):
            return False, "invalid_envelope"
        # Preserve the provider's canonical identity byte-for-byte. Trimming
        # here could merge distinct malformed IDs or make release_event_id()
        # address a different key from the one actually admitted.
        event_id = provider_event_id
        with self._lock:
            if event_id in self._seen or event_id in self._pending:
                return False, "duplicate"
            # Snapshot caller-owned payloads before recording the delivery ID.
            # Custom mapping values can implement a failing __deepcopy__; treat
            # that as a rejected envelope so the producer (and durable dedupe
            # layer) can safely retry instead of leaking an exception/claim.
            try:
                envelope = DispatchEnvelope(
                    event_id, copy.deepcopy(profile), copy.deepcopy(context)
                )
            except BaseException:
                # Deep-copying caller-owned payloads is a pre-admission
                # boundary. Even process-control exceptions must reject the
                # envelope here, before queue state or dedupe ownership changes.
                return False, "invalid_envelope"
            try:
                self._queue.put_nowait(envelope)
            except queue.Full:
                self._dropped += 1
                return False, "queue_full"
            self._seen[event_id] = None
            self._pending.add(event_id)
            self._prune_seen_locked()
            return True, "queued"

    def _prune_seen_locked(self) -> None:
        while len(self._seen) > self._dedupe_entries:
            oldest = next((key for key in self._seen if key not in self._pending), None)
            if oldest is None:
                break
            self._seen.pop(oldest, None)

    def release_event_id(self, provider_event_id: str) -> bool:
        """Allow a transiently failed delivery to be submitted again."""
        if (type(provider_event_id) is not str or not provider_event_id
                or len(provider_event_id) > 256
                or provider_event_id != provider_event_id.strip()
                or any(ord(char) < 32 or ord(char) == 127
                       or 0xD800 <= ord(char) <= 0xDFFF
                       for char in provider_event_id)):
            return False
        with self._lock:
            if provider_event_id not in self._seen:
                # The bounded historical cache may already have evicted a
                # completed delivery. Absence is the desired released state.
                return True
            if provider_event_id in self._pending:
                return False
            del self._seen[provider_event_id]
            return True

    def process_one_available(self, processor: Callable[[DispatchEnvelope], Any], *,
                              profile_key: Callable[[DispatchEnvelope], Any],
                              timeout: float = 0.0) -> tuple[bool, Any]:
        """Process the oldest envelope whose profile is not already active.

        Scanning and claiming happen under queue.mutex, so workers never block
        while holding a dequeued same-profile event. This preserves FIFO order
        within each profile while allowing unrelated profiles to use the pool.
        """
        if not callable(processor) or not callable(profile_key):
            raise ValueError("processor and profile_key must be callable.")
        timeout = _bounded_timeout(timeout)
        deadline = time.monotonic() + timeout
        envelope = None
        claimed_key = None
        with self._queue.not_empty:
            while envelope is None:
                for index, candidate in enumerate(self._queue.queue):
                    try:
                        candidate_key = profile_key(candidate)
                        hash(candidate_key)
                    except Exception:
                        # Invalid scheduler identity must not wedge the queue;
                        # give this envelope a unique claim for this attempt.
                        candidate_key = ("invalid-profile-key", id(candidate))
                    if candidate_key in self._active_profile_keys:
                        continue
                    del self._queue.queue[index]
                    self._active_profile_keys.add(candidate_key)
                    envelope, claimed_key = candidate, candidate_key
                    self._queue.not_full.notify()
                    break
                if envelope is not None:
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False, None
                self._queue.not_empty.wait(remaining)
        try:
            try:
                return True, processor(envelope)
            except Exception:
                return True, None
        finally:
            with self._queue.not_empty:
                self._active_profile_keys.discard(claimed_key)
                self._queue.not_empty.notify_all()
            with self._lock:
                self._pending.discard(envelope.provider_event_id)
                self._prune_seen_locked()
            self._queue.task_done()

    def run_one(self, handler: Callable[[DispatchEnvelope], Any], *, timeout: float = 0.0) -> bool:
        """Process one item on a worker thread; handler failures do not kill the worker."""
        if not callable(handler):
            raise ValueError("handler must be callable.")
        timeout = _bounded_timeout(timeout)
        try:
            envelope = self._queue.get(timeout=timeout)
        except queue.Empty:
            return False
        succeeded = False
        try:
            handler(envelope)
            succeeded = True
            return True
        except BaseException:
            # Isolate even process-control exceptions from an untrusted handler;
            # the worker owns queue cleanup and must remain available.
            return False
        finally:
            with self._lock:
                self._pending.discard(envelope.provider_event_id)
                if not succeeded:
                    self._seen.pop(envelope.provider_event_id, None)
                self._prune_seen_locked()
            self._queue.task_done()

    def process_one(self, processor: Callable[[DispatchEnvelope], Any], *,
                    timeout: float = 0.0) -> tuple[bool, Any]:
        """Run one consumer callback and always acknowledge the queue task."""
        if not callable(processor):
            raise ValueError("processor must be callable.")
        timeout = _bounded_timeout(timeout)
        try:
            envelope = self._queue.get(timeout=timeout)
        except queue.Empty:
            return False, None
        try:
            try:
                return True, processor(envelope)
            except Exception:
                # Ordinary processor failures are represented as an empty result;
                # process-control exceptions propagate after queue bookkeeping.
                return True, None
        finally:
            with self._lock:
                self._pending.discard(envelope.provider_event_id)
                self._prune_seen_locked()
            self._queue.task_done()
