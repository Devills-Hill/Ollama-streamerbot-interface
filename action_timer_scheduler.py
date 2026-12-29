"""Bounded, runtime-owned scheduler for native timer.interval triggers."""
from __future__ import annotations

import logging
import math
import random
import threading
import time
from typing import Any, Callable, Mapping

from action_execution import ExecutionContext


class NativeActionTimerScheduler:
    """Poll saved definitions on one daemon thread; queue at most one tick per interval."""

    def __init__(self, definitions: Any, submit: Callable[..., str], *, active_check: Callable[[str], bool] | None = None, poll_seconds: float = 0.5):
        if not callable(getattr(definitions, "snapshot", None)) or not callable(submit):
            raise ValueError("Timer scheduler dependencies are invalid.")
        if isinstance(poll_seconds, bool) or not isinstance(poll_seconds, (int, float)) or not 0.1 <= poll_seconds <= 5:
            raise ValueError("Timer poll interval is out of bounds.")
        self.definitions = definitions
        self.submit = submit
        if active_check is not None and not callable(active_check):
            raise ValueError("Timer active-job check must be callable.")
        self.active_check = active_check
        self.poll_seconds = float(poll_seconds)
        self._lock = threading.RLock()
        self._tick_lock = threading.Lock()
        # Serializes final queue admission against stop/restart without holding
        # the diagnostics/state lock across integration callbacks.
        self._admission_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._deadlines: dict[tuple[str, str], float] = {}
        self._jitter_by_trigger: dict[tuple[str, str], float] = {}
        self._interval_by_trigger: dict[tuple[str, str], int] = {}
        self._safety_check: Callable[[], bool] | None = None
        self._last_error = ""
        self._skipped_overlaps = 0
        self._generation = 0

    def start(self, safety_check: Callable[[], bool]) -> None:
        if not callable(safety_check):
            raise ValueError("A timer runtime safety check is required.")
        with self._lock:
            if self._thread and self._thread.is_alive():
                if self._stop.is_set():
                    raise RuntimeError("Timer scheduler is still stopping; retry after its worker exits.")
                return
            self._generation += 1
            self._stop.clear()
            self._safety_check = safety_check
            self._deadlines.clear()
            self._jitter_by_trigger.clear()
            self._interval_by_trigger.clear()
            self._thread = threading.Thread(target=self._run, name="native-action-timers", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        failure_backoff = self.poll_seconds
        maximum_failure_backoff = 30.0
        while not self._stop.wait(self.poll_seconds):
            try:
                self._tick()
                failure_backoff = self.poll_seconds
            except Exception as exc:
                # Ordinary tick failures should not terminate the scheduler. Process-control
                # exceptions (SystemExit/KeyboardInterrupt) must escape and stop this worker.
                # Definition stores and other tick-level integrations can fail
                # before per-trigger isolation is possible. Keep the worker
                # alive, but avoid hammering a persistently failing dependency.
                with self._lock:
                    self._last_error = type(exc).__name__
                logging.getLogger("native_actions.timers").warning(
                    "Timer scheduler iteration failed (%s).", type(exc).__name__
                )
                if self._stop.wait(failure_backoff):
                    break
                failure_backoff = min(maximum_failure_backoff, failure_backoff * 2.0)

    @staticmethod
    def _jitter_for_interval(interval: int) -> float:
        """Return positive-only bounded jitter, capped at 10% or 30 seconds."""
        maximum = min(30.0, float(interval) * 0.10)
        return random.SystemRandom().uniform(0.0, maximum)

    @staticmethod
    def _trigger_is_current(snapshot: Any, action_id: str, trigger_id: str, interval: int) -> bool:
        """Confirm a due timer still matches the latest saved, enabled definition."""
        if not isinstance(snapshot, Mapping):
            return False
        actions = snapshot.get("actions")
        if not isinstance(actions, list):
            return False
        for action in actions:
            if not isinstance(action, Mapping) or action.get("id") != action_id:
                continue
            options = action.get("options", {})
            if action.get("enabled") is not True or not isinstance(options, Mapping) or options.get("enabled") is not True:
                return False
            triggers = action.get("triggers")
            if not isinstance(triggers, list):
                return False
            for trigger in triggers:
                if not isinstance(trigger, Mapping) or trigger.get("id") != trigger_id:
                    continue
                config = trigger.get("config", {})
                return (
                    trigger.get("type") == "timer.interval"
                    and trigger.get("enabled") is True
                    and isinstance(config, Mapping)
                    and isinstance(config.get("interval_seconds"), int)
                    and not isinstance(config.get("interval_seconds"), bool)
                    and config.get("interval_seconds") == interval
                )
            return False
        return False

    def _schedule_next(self, key: tuple[str, str], now: float, interval: int) -> None:
        jitter = self._jitter_for_interval(interval)
        self._jitter_by_trigger[key] = round(jitter, 3)
        self._interval_by_trigger[key] = interval
        self._deadlines[key] = now + interval + jitter

    def _tick(self) -> None:
        # Serialize timer iterations without holding the state lock across
        # definition reads, callbacks or queue submission.
        with self._tick_lock:
            with self._lock:
                if self._stop.is_set() or self._safety_check is None:
                    return
                safety = self._safety_check
                generation = self._generation
            snapshot = self.definitions.snapshot()
            now = time.monotonic()
            active: set[tuple[str, str]] = set()
            for action in snapshot.get("actions", []):
                if self._stop.is_set():
                    break
                if not isinstance(action, Mapping) or action.get("enabled") is not True:
                    continue
                options = action.get("options", {})
                if not isinstance(options, Mapping) or options.get("enabled") is not True:
                    continue
                action_id = action.get("id")
                for trigger in action.get("triggers", []):
                    if self._stop.is_set():
                        break
                    if not isinstance(trigger, Mapping) or trigger.get("type") != "timer.interval" or trigger.get("enabled") is not True:
                        continue
                    config = trigger.get("config", {})
                    if not isinstance(config, Mapping):
                        continue
                    trigger_id = trigger.get("id")
                    interval = config.get("interval_seconds")
                    if (not isinstance(action_id, str) or not isinstance(trigger_id, str)
                            or isinstance(interval, bool) or not isinstance(interval, int)
                            or not 5 <= interval <= 86400):
                        continue
                    key = (action_id, trigger_id)
                    active.add(key)
                    with self._lock:
                        due = self._deadlines.get(key)
                        scheduled_interval = self._interval_by_trigger.get(key)
                        if due is None or scheduled_interval != interval:
                            # Editing an interval on an existing trigger ID must
                            # never inherit a deadline calculated for its old
                            # cadence. Start a fresh full interval instead.
                            self._schedule_next(key, now, interval)
                            continue
                        if now < due:
                            continue
                    if self._stop.is_set():
                        break
                    try:
                        if safety() is not True:
                            with self._lock:
                                self._deadlines[key] = time.monotonic() + min(interval, 5)
                            continue
                    except BaseException as exc:
                        # Fatal callback failures must not leave a due trigger
                        # spinning at the poll rate; defer its next attempt.
                        with self._lock:
                            self._last_error = type(exc).__name__
                            self._deadlines[key] = time.monotonic() + min(interval, 5)
                        continue
                    if self._stop.is_set():
                        break
                    if self.active_check is not None:
                        try:
                            if self.active_check(action_id) is True:
                                with self._lock:
                                    self._skipped_overlaps += 1
                                    self._schedule_next(key, time.monotonic(), interval)
                                continue
                        except BaseException as exc:
                            with self._lock:
                                self._last_error = type(exc).__name__
                                self._deadlines[key] = time.monotonic() + min(interval, 5)
                            continue
                    if self._stop.is_set():
                        break
                    context = ExecutionContext(arguments={
                        "event_type": "timer.interval",
                        "matched_trigger_types": ["timer.interval"],
                        "trigger_id": trigger_id,
                    })
                    # The worker rechecks this stop-aware guard before any
                    # action side effect, even if shutdown races submission.
                    def timer_safety_check(base=safety, expected_generation=generation):
                        with self._lock:
                            current = expected_generation == self._generation and not self._stop.is_set()
                        if not current:
                            return False
                        try:
                            allowed = base() is True
                        except BaseException as exc:
                            # Safety callbacks are evaluated again by the
                            # execution worker. Any callback failure must deny
                            # the action rather than escape the guard.
                            with self._lock:
                                if expected_generation == self._generation and not self._stop.is_set():
                                    self._last_error = type(exc).__name__
                            return False
                        # The callback may block while shutdown or a restart
                        # occurs. Revalidate the generation after it returns;
                        # the pre-callback check alone is not a shutdown fence.
                        with self._lock:
                            still_current = expected_generation == self._generation and not self._stop.is_set()
                        return still_current and allowed
                    try:
                        # Stop/restart must not race the final admission check.
                        # Keep this lock separate from _lock so callbacks can
                        # still inspect scheduler diagnostics while submitting.
                        with self._admission_lock:
                            with self._lock:
                                admission_current = (
                                    generation == self._generation and not self._stop.is_set()
                                )
                            if admission_current:
                                # Definitions may have been edited after this tick's
                                # initial snapshot or while safety checks ran. Re-read
                                # immediately before admission so a disabled/deleted
                                # timer cannot enqueue from stale configuration.
                                latest = self.definitions.snapshot()
                                still_configured = self._trigger_is_current(
                                    latest, action_id, trigger_id, interval,
                                )
                                with self._lock:
                                    admission_current = (
                                        generation == self._generation and not self._stop.is_set()
                                    )
                                if admission_current and still_configured:
                                    self.submit(action_id, safety_check=timer_safety_check, context=context)
                    except BaseException as exc:
                        # Submission may have admitted the job before the
                        # integration raised. Treat the outcome as ambiguous:
                        # record it and do not retry this tick immediately.
                        with self._lock:
                            self._last_error = type(exc).__name__
                    with self._lock:
                        self._schedule_next(key, time.monotonic(), interval)
            with self._lock:
                if not self._stop.is_set():
                    self._deadlines = {key: value for key, value in self._deadlines.items() if key in active}
                    self._jitter_by_trigger = {key: value for key, value in self._jitter_by_trigger.items() if key in active}
                    self._interval_by_trigger = {key: value for key, value in self._interval_by_trigger.items() if key in active}

    def stop(self, *, timeout: float = 2.0) -> None:
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("Timer shutdown timeout must be a finite non-negative number.")
        if isinstance(timeout, float) and not math.isfinite(timeout):
            raise ValueError("Timer shutdown timeout must be a finite non-negative number.")
        if timeout < 0:
            raise ValueError("Timer shutdown timeout must be a finite non-negative number.")
        # Python integers are arbitrary precision and always finite. Avoid
        # converting them to float before applying the existing join clamp:
        # sufficiently large integers otherwise raise OverflowError.
        # Fence the final submit boundary before invalidating this generation.
        with self._admission_lock:
            with self._lock:
                thread = self._thread
                self._stop.set()
        if thread and thread is not threading.current_thread():
            thread.join(max(0.0, min(timeout, 5.0)))
        with self._lock:
            if thread is None or not thread.is_alive():
                self._thread = None
                self._deadlines.clear()
                self._jitter_by_trigger.clear()
                self._interval_by_trigger.clear()
                self._safety_check = None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            thread = self._thread
            running = bool(thread and thread.is_alive() and not self._stop.is_set())
            deadlines = dict(self._deadlines)
            jitters = dict(self._jitter_by_trigger)
            intervals = dict(self._interval_by_trigger)
            last_error = self._last_error
            skipped_overlaps = self._skipped_overlaps
        now = time.monotonic()
        triggers = []
        for (action_id, trigger_id), deadline in sorted(deadlines.items()):
            triggers.append({
                "action_id": action_id,
                "trigger_id": trigger_id,
                "next_fire_in_seconds": round(max(0.0, deadline - now), 2),
                "jitter_seconds": jitters.get((action_id, trigger_id), 0.0),
                "interval_seconds": intervals.get((action_id, trigger_id)),
            })
        return {
            "status": "running" if running else "stopped",
            "restart_policy": "full_interval_after_start",
            "missed_tick_policy": "skip_without_catch_up",
            "deadlines_persisted": False,
            "tracked_triggers": len(deadlines),
            "poll_seconds": self.poll_seconds,
            "last_error": last_error,
            "skipped_overlaps": skipped_overlaps,
            "next_fires": triggers[:200],
            "next_fires_truncated": len(triggers) > 200,
        }
