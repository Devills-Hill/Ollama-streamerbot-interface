"""Bounded in-process scheduler for native action invocations.

Queue scheduling is independent of action sequence execution. Jobs are callables
provided by a trusted runtime service; this module exposes no HTTP or provider
side effects and never evaluates action definitions itself.
"""
from __future__ import annotations

import math
import threading
import time
import unicodedata
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

MAX_QUEUES = 32
MAX_QUEUE_CAPACITY = 1000
MAX_QUEUE_WORKERS = 8
MAX_RETAINED_JOB_RECORDS = 2000
MAX_JOB_ID_LENGTH = 64
DEFAULT_QUEUE_ID = "default"


class QueueSchedulerError(RuntimeError):
    pass


class QueueFullError(QueueSchedulerError):
    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = bool(retryable)


class QueueStoppedError(QueueSchedulerError):
    pass


@dataclass
class _Job:
    job_id: str
    queue_id: str
    action_id: str
    runner: Callable[[threading.Event], Any]
    submitted_at: float
    cancellation: threading.Event = field(default_factory=threading.Event)
    status: str = "pending"
    started_at: float | None = None
    finished_at: float | None = None
    result: Any = None
    error: str | None = None
    allow_concurrent: bool = False
    progress: dict[str, Any] | None = None
    progress_updated_at: float | None = None
    source_event_type: str | None = None


@dataclass
class _Queue:
    queue_id: str
    capacity: int
    workers: int
    action_capacity_percent: int = 25
    action_worker_percent: int = 50
    paused: bool = False
    blocking: bool = False
    pending: deque[str] = field(default_factory=deque)
    running: set[str] = field(default_factory=set)


class ActionQueueScheduler:
    """Bounded queue scheduler with explicit pause, resume and cancellation."""

    def __init__(self, *, default_capacity: int = 100, default_workers: int = 1, invocation_journal: Any | None = None) -> None:
        self._validate_limits(default_capacity, default_workers)
        self._invocation_journal = invocation_journal
        self._journal_degraded = bool(getattr(invocation_journal, "unavailable", False))
        self._condition = threading.Condition(threading.RLock())
        self._queues: dict[str, _Queue] = {
            DEFAULT_QUEUE_ID: _Queue(DEFAULT_QUEUE_ID, default_capacity, default_workers)
        }
        # Rotate queue priority so busy early queues cannot monopolize workers.
        self._queue_order: deque[str] = deque([DEFAULT_QUEUE_ID])
        self._jobs: dict[str, _Job] = {}
        # Fast lookup for live jobs; the invocation journal is authoritative across
        # process restarts and retains keyed admission tombstones after jobs are pruned.
        self._idempotency_keys: dict[str, str] = {}
        self._stopping = False
        self._drain_on_shutdown = False
        self._shutdown_wait_timed_out = False
        self._active_serial_actions: set[str] = set()
        self._last_scheduled_action: dict[str, str] = {}
        self._workers = [
            threading.Thread(target=self._worker, name=f"native-action-queue-{index}", daemon=True)
            for index in range(MAX_QUEUE_WORKERS)
        ]
        for worker in self._workers:
            worker.start()

    def _mark_journal_degraded(self) -> None:
        """Publish journal failure under the same lock used by admission and health reads."""
        with self._condition:
            self._journal_degraded = True

    @staticmethod
    def _validate_limits(capacity: int, workers: int) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int) or not 1 <= capacity <= MAX_QUEUE_CAPACITY:
            raise ValueError("Queue capacity must be between 1 and 1000.")
        if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= MAX_QUEUE_WORKERS:
            raise ValueError("Queue worker count must be between 1 and 8.")

    @staticmethod
    def _validate_share_percent(value: int, label: str) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
            raise ValueError(f"{label} must be an integer between 1 and 100.")

    @staticmethod
    def _validate_idempotency_key(value: Any) -> str:
        """Validate an opaque key before it reaches in-memory or durable indexes."""
        if (type(value) is not str or not 1 <= len(value) <= 256
                or value != value.strip()
                or any(unicodedata.category(char) == "Cc"
                       or 0xD800 <= ord(char) <= 0xDFFF for char in value)):
            raise ValueError("Queue idempotency key must be canonical, bounded text.")
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise ValueError("Queue idempotency key must be valid UTF-8 text.") from None
        return value

    @staticmethod
    def _validate_queue_id(queue_id: str) -> str:
        if not isinstance(queue_id, str) or not queue_id or len(queue_id) > 64 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for ch in queue_id):
            raise ValueError("Queue id must contain 1-64 safe characters.")
        return queue_id

    def configure(
        self, queue_id: str, *, capacity: int = 100, workers: int = 1,
        action_capacity_percent: int = 25, action_worker_percent: int = 50,
    ) -> None:
        queue_id = self._validate_queue_id(queue_id)
        self._validate_limits(capacity, workers)
        self._validate_share_percent(action_capacity_percent, "Action capacity percentage")
        self._validate_share_percent(action_worker_percent, "Action worker percentage")
        with self._condition:
            if queue_id not in self._queues and len(self._queues) >= MAX_QUEUES:
                raise ValueError("Maximum number of queues reached.")
            current = self._queues.get(queue_id)
            if current is None:
                self._queue_order.append(queue_id)
            if current and (current.pending or current.running):
                raise QueueSchedulerError("Cannot reconfigure a queue while it has active jobs.")
            paused = current.paused if current else False
            blocking = current.blocking if current else False
            self._queues[queue_id] = _Queue(
                queue_id, capacity, workers, action_capacity_percent,
                action_worker_percent, paused, blocking,
            )
            self._condition.notify_all()

    def configure_many(self, policies: list[dict[str, Any]]) -> None:
        """Atomically apply a validated set of saved queue policies.

        All affected queues must be idle. Validation and the idle check happen
        before any mutation while holding the scheduler condition lock, so a
        worker cannot start a job between the check and the complete update.
        """
        if not isinstance(policies, list) or len(policies) > MAX_QUEUES:
            raise ValueError("Queue policy batch is invalid.")
        normalized = []
        seen = set()
        for policy in policies:
            if not isinstance(policy, dict) or set(policy) != {
                "id", "capacity", "workers", "action_capacity_percent", "action_worker_percent"
            }:
                raise ValueError("Queue policy entry is invalid.")
            queue_id = self._validate_queue_id(policy["id"])
            self._validate_limits(policy["capacity"], policy["workers"])
            self._validate_share_percent(policy["action_capacity_percent"], "Action capacity percentage")
            self._validate_share_percent(policy["action_worker_percent"], "Action worker percentage")
            if queue_id in seen:
                raise ValueError("Queue policy identifiers must be unique.")
            seen.add(queue_id)
            normalized.append((queue_id, policy["capacity"], policy["workers"],
                               policy["action_capacity_percent"], policy["action_worker_percent"]))
        with self._condition:
            new_ids = [item[0] for item in normalized if item[0] not in self._queues]
            if len(self._queues) + len(new_ids) > MAX_QUEUES:
                raise ValueError("Maximum number of queues reached.")
            for queue_id, *_ in normalized:
                current = self._queues.get(queue_id)
                if current and (current.pending or current.running):
                    raise QueueSchedulerError("Cannot reconcile queue policies while affected queues have active jobs.")
            for queue_id, capacity, workers, capacity_share, worker_share in normalized:
                current = self._queues.get(queue_id)
                if current is None:
                    self._queue_order.append(queue_id)
                paused = current.paused if current else False
                blocking = current.blocking if current else False
                self._queues[queue_id] = _Queue(
                    queue_id, capacity, workers, capacity_share, worker_share, paused, blocking,
                )
            self._condition.notify_all()

    def submit(
        self,
        action_id: str,
        runner: Callable[[threading.Event], Any],
        *,
        queue_id: str = DEFAULT_QUEUE_ID,
        block: bool = False,
        timeout: float | None = None,
        allow_concurrent: bool = False,
        idempotency_key: str | None = None,
        source_event_type: str | None = None,
    ) -> str:
        queue_id = self._validate_queue_id(queue_id)
        if (type(action_id) is not str or not 1 <= len(action_id) <= 128
                or action_id != action_id.strip()
                or any(unicodedata.category(char) == "Cc"
                       or 0xD800 <= ord(char) <= 0xDFFF for char in action_id)):
            raise ValueError("Action id must be canonical, bounded text without control characters.")
        try:
            action_id.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise ValueError("Action id must be valid UTF-8 text.") from None
        if not callable(runner):
            raise ValueError("A trusted execution runner is required.")
        if not isinstance(block, bool) or not isinstance(allow_concurrent, bool):
            raise ValueError("Queue flags must be booleans.")
        if idempotency_key is not None:
            idempotency_key = self._validate_idempotency_key(idempotency_key)
        if (source_event_type is not None and
                (type(source_event_type) is not str or not 1 <= len(source_event_type) <= 128
                 or source_event_type != source_event_type.strip())):
            raise ValueError("Source event type must be bounded canonical text.")
        if timeout is None:
            numeric_timeout = None
        else:
            if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
                raise ValueError("Queue wait timeout must be a finite number between 0 and 30 seconds.")
            try:
                numeric_timeout = float(timeout)
            except (OverflowError, TypeError, ValueError):
                raise ValueError("Queue wait timeout must be a finite number between 0 and 30 seconds.") from None
            if not math.isfinite(numeric_timeout) or not 0 <= numeric_timeout <= 30:
                raise ValueError("Queue wait timeout must be a finite number between 0 and 30 seconds.")
        deadline = None if numeric_timeout is None else time.monotonic() + numeric_timeout
        with self._condition:
            if self._stopping:
                raise QueueStoppedError("Queue scheduler is stopping.")
            if self._invocation_journal is not None and self._journal_degraded:
                raise OSError("Durable invocation journal is degraded; new actions are blocked.")
            if queue_id not in self._queues:
                raise ValueError("Unknown queue.")
            if idempotency_key is not None:
                existing_id = self._idempotency_keys.get(idempotency_key)
                existing = self._jobs.get(existing_id) if existing_id else None
                if existing is not None:
                    if existing.action_id != action_id or existing.queue_id != queue_id:
                        raise QueueSchedulerError("Idempotency key is already bound to a different invocation.")
                    return existing.job_id
                if existing_id is not None:
                    self._idempotency_keys.pop(idempotency_key, None)
                if self._invocation_journal is not None:
                    lookup = getattr(self._invocation_journal, "find_by_idempotency_key", None)
                    if not callable(lookup):
                        self._journal_degraded = True
                        raise OSError(
                            "Durable invocation journal does not support idempotency lookup; "
                            "keyed admission is blocked."
                        )
                    try:
                        retained = lookup(idempotency_key)
                    except BaseException:
                        # A failed durable dedupe lookup leaves admission
                        # ambiguous just like a failed journal write.
                        self._journal_degraded = True
                        raise
                    if retained is not None:
                        if (not isinstance(retained, dict)
                                or retained.get("idempotency_key") != idempotency_key
                                or not isinstance(retained.get("action_id"), str)
                                or not isinstance(retained.get("queue_id"), str)
                                or not isinstance(retained.get("job_id"), str)
                                or not retained.get("job_id")
                                or len(retained["job_id"]) > MAX_JOB_ID_LENGTH
                                or not isinstance(retained.get("status"), str)
                                or retained["status"] not in {
                                    "pending", "running", "completed", "failed",
                                    "cancelled", "timed_out", "unsupported",
                                    "not_enabled", "interrupted",
                                }):
                            self._journal_degraded = True
                            raise OSError(
                                "Durable invocation journal returned an invalid idempotency record; "
                                "keyed admission is blocked."
                            )
                        if retained["action_id"] != action_id or retained["queue_id"] != queue_id:
                            raise QueueSchedulerError("Idempotency key is already bound to a different invocation.")
                        # A journal record is a durable admission tombstone. Never silently replay an ambiguous outcome.
                        raise QueueSchedulerError(
                            "This event was already durably admitted or has an ambiguous prior outcome; "
                            "automatic replay is blocked."
                        )
            queue = self._queues[queue_id]
            while True:
                queue_load = len(queue.pending) + len(queue.running)
                action_load = sum(
                    1 for job_id in (*queue.pending, *queue.running)
                    if (job := self._jobs.get(job_id)) is not None
                    and job.action_id == action_id
                    and job.status in {"pending", "running", "finalizing"}
                )
                action_capacity = max(1, (queue.capacity * queue.action_capacity_percent + 99) // 100)
                if queue_load < queue.capacity and action_load < action_capacity:
                    break
                if not block:
                    if action_load >= action_capacity:
                        raise QueueFullError("Action has reached its reserved queue share.")
                    raise QueueFullError("Queue is full.")
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    raise QueueFullError("Timed out waiting for queue capacity.")
                self._condition.wait(remaining)
                if self._stopping:
                    raise QueueStoppedError("Queue scheduler is stopping.")
            self._prune_job_records_locked()
            job_id = uuid.uuid4().hex
            job = _Job(
                job_id, queue_id, action_id, runner, time.monotonic(),
                allow_concurrent=allow_concurrent, source_event_type=source_event_type,
            )
            if self._invocation_journal is not None:
                # Persist admission before making the job visible to a worker.
                try:
                    self._invocation_journal.record(job_id, action_id, queue_id, "pending", idempotency_key=idempotency_key)
                except BaseException:
                    # Even a process-control exception may follow a partial or
                    # ambiguous durable admission write; block future submissions.
                    self._journal_degraded = True
                    raise
            self._jobs[job_id] = job
            if idempotency_key is not None:
                self._idempotency_keys[idempotency_key] = job_id
            queue.pending.append(job_id)
            self._condition.notify_all()
            return job_id

    def _prune_job_records_locked(self) -> None:
        excess = len(self._jobs) - MAX_RETAINED_JOB_RECORDS + 1
        if excess <= 0:
            return
        for job_id, job in tuple(self._jobs.items()):
            if excess <= 0:
                break
            if job.status in {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled", "interrupted"}:
                self._jobs.pop(job_id, None)
                for key, mapped_id in tuple(self._idempotency_keys.items()):
                    if mapped_id == job_id:
                        self._idempotency_keys.pop(key, None)
                excess -= 1
        if excess > 0:
            raise QueueFullError(
                "Scheduler job history is full; wait for active jobs to finish.",
                retryable=False,
            )

    def _take_next_job_locked(self, queue: _Queue) -> _Job | None:
        eligible: list[tuple[str, _Job]] = []
        for job_id in queue.pending:
            job = self._jobs.get(job_id)
            if job is None or job.status != "pending":
                continue
            # Concurrency policy is action-wide, not queue-local: the same
            # action may be submitted through multiple named queues. Count every
            # active invocation so a serial run never overlaps a concurrent run,
            # and concurrent runs never overlap an active serial run.
            active_for_action = sum(
                1 for running in self._jobs.values()
                if running.action_id == job.action_id and running.status in {"running", "finalizing"}
            )
            configured_worker_limit = (queue.workers * queue.action_worker_percent + 99) // 100
            action_worker_limit = min(queue.workers, max(1, configured_worker_limit))
            if not job.allow_concurrent and active_for_action:
                continue
            if job.allow_concurrent and (
                job.action_id in self._active_serial_actions
                or active_for_action >= action_worker_limit
            ):
                continue
            eligible.append((job_id, job))
        if not eligible:
            return None
        previous_action = self._last_scheduled_action.get(queue.queue_id)
        # Prefer the next different action while preserving FIFO order within
        # each action. A single producer cannot monopolize every worker slot.
        selected_id, selected_job = next(
            ((job_id, job) for job_id, job in eligible if job.action_id != previous_action),
            eligible[0],
        )
        queue.pending = deque(job_id for job_id in queue.pending if job_id != selected_id)
        self._last_scheduled_action[queue.queue_id] = selected_job.action_id
        selected_job.status = "running"
        selected_job.started_at = time.monotonic()
        queue.running.add(selected_job.job_id)
        if not selected_job.allow_concurrent:
            self._active_serial_actions.add(selected_job.action_id)
        return selected_job
    def _worker(self) -> None:
        while True:
            with self._condition:
                selected: tuple[_Queue, _Job] | None = None
                while selected is None:
                    if self._stopping and (not self._drain_on_shutdown or not any(queue.pending for queue in self._queues.values())):
                        return
                    # Advance the starting queue once per worker selection.
                    # Scanning all queues must not reset priority to insertion order.
                    self._queue_order.rotate(-1)
                    for queue_id in tuple(self._queue_order):
                        queue = self._queues.get(queue_id)
                        if queue is None or queue.paused or (queue.blocking and queue.running) or len(queue.running) >= queue.workers or not queue.pending:
                            continue
                        job = self._take_next_job_locked(queue)
                        if job is not None:
                            selected = (queue, job)
                        if selected is not None:
                            break
                    if selected is None:
                        self._condition.wait()
            queue, job = selected
            execution_status = None
            cancelled_before_start = False
            try:
                if self._invocation_journal is not None:
                    # A failed durable start transition must prevent all side effects.
                    try:
                        self._invocation_journal.record(job.job_id, job.action_id, job.queue_id, "running")
                    except BaseException:
                        self._mark_journal_degraded()
                        raise
                # Cancellation may arrive while the durable running transition is
                # being committed. Recheck immediately before entering trusted code.
                with self._condition:
                    cancelled_before_start = job.cancellation.is_set()
                if not cancelled_before_start:
                    job.result = job.runner(job.cancellation)
                    result_status = getattr(job.result, "status", None)
                    execution_status = getattr(result_status, "value", result_status)
            except BaseException:
                # Isolate failures raised by trusted runners, including process-control
                # exceptions, so one invocation cannot strand later queue work.
                execution_status = "failed"
            # Select the terminal outcome and reserve the finalizing state in one
            # critical section. Otherwise cancel() can acknowledge cancellation in
            # the gap after a completed outcome was selected but before it is fenced.
            with self._condition:
                # A cancellation accepted while the job is still running wins
                # over the runner's result, including exceptions and result-status
                # extraction. Once this lock reserves finalizing, cancel() can no
                # longer be accepted and the selected outcome is fenced.
                if cancelled_before_start or job.cancellation.is_set():
                    terminal_status = "cancelled"
                elif execution_status in {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled"}:
                    terminal_status = execution_status
                else:
                    terminal_status = "completed"
                terminal_error = (
                    "Action execution did not complete successfully."
                    if terminal_status not in {"completed", "cancelled"} else None
                )
                job.status = "finalizing"
                job.error = terminal_error
            if self._invocation_journal is not None:
                try:
                    self._invocation_journal.record(
                        job.job_id, job.action_id, job.queue_id, terminal_status,
                    )
                except BaseException:
                    # Keep the actual execution outcome but block new durable work.
                    self._mark_journal_degraded()
            with self._condition:
                job.status = terminal_status
                job.finished_at = time.monotonic()
                queue.running.discard(job.job_id)
                if not job.allow_concurrent:
                    self._active_serial_actions.discard(job.action_id)
                self._condition.notify_all()

    def update_progress(self, job_id: str, progress: dict[str, Any] | None) -> bool:
        if not isinstance(job_id, str) or not job_id or len(job_id) > MAX_JOB_ID_LENGTH:
            return False
        if not isinstance(progress, dict):
            return False
        required = {"step_id", "step_type", "step_name", "state", "action_id", "depth", "step_started_at_monotonic"}
        allowed = required | {"error"}
        string_fields = ("step_id", "step_type", "step_name", "state", "action_id")
        if (not required.issubset(progress) or not set(progress).issubset(allowed)
                or ("error" in progress and progress["error"] is not None
                    and not isinstance(progress["error"], str))
                or any(not isinstance(progress.get(key), str) for key in string_fields)
                or isinstance(progress.get("depth"), bool) or not isinstance(progress.get("depth"), int)
                or not 0 <= progress["depth"] <= 12
                or isinstance(progress.get("step_started_at_monotonic"), bool)
                or not isinstance(progress.get("step_started_at_monotonic"), (int, float))):
            return False
        try:
            step_started_at = float(progress["step_started_at_monotonic"])
        except (OverflowError, TypeError, ValueError):
            return False
        if not math.isfinite(step_started_at):
            return False
        bounded = {key: progress[key][:limit] for key, limit in
                   (("step_id", 128), ("step_type", 64), ("step_name", 100), ("state", 32), ("action_id", 128))}
        bounded["depth"] = progress["depth"]
        bounded["step_started_at_monotonic"] = step_started_at
        if "error" in progress:
            bounded["error"] = progress["error"][:240] if isinstance(progress["error"], str) else None
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None or job.status != "running" or progress["action_id"] != job.action_id:
                return False
            now = time.monotonic()
            if step_started_at > now:
                return False
            job.progress = bounded
            job.progress_updated_at = now
            self._condition.notify_all()
            return True

    def set_blocking_state(self, queue_id: str, state: str) -> bool:
        """Set a queue's single-flight blocking policy without interrupting running work."""
        validated = self._validate_queue_id(queue_id)
        if state not in {"Enabled", "Disabled", "Toggle"}:
            raise ValueError("Queue blocking state must be Enabled, Disabled or Toggle.")
        with self._condition:
            queue = self._queues.get(validated)
            if queue is None:
                raise ValueError("Unknown queue.")
            enabled = not queue.blocking if state == "Toggle" else state == "Enabled"
            queue.blocking = enabled
            self._condition.notify_all()
            return enabled

    def pause(self, queue_id: str = DEFAULT_QUEUE_ID, *, clear_pending: bool = False) -> int:
        """Pause admission atomically, optionally cancelling all pending jobs.

        The pause flag and pending dequeue share the scheduler condition lock,
        so no worker can claim another pending job between those operations.
        Durable cancellation is finalized outside the lock.
        """
        if type(clear_pending) is not bool:
            raise TypeError("clear_pending must be a boolean.")
        cancelled_jobs: list[_Job] = []
        with self._condition:
            validated = self._validate_queue_id(queue_id)
            if validated == "all":
                targets = tuple(self._queues.values())
            else:
                queue = self._queues.get(validated)
                if queue is None:
                    raise ValueError("Unknown queue.")
                targets = (queue,)
            for queue in targets:
                queue.paused = True
            if clear_pending:
                for queue in targets:
                    while queue.pending:
                        job_id = queue.pending.popleft()
                        job = self._jobs.get(job_id)
                        if job is None or job.status != "pending":
                            continue
                        job.cancellation.set()
                        job.status = "finalizing"
                        queue.running.add(job_id)
                        cancelled_jobs.append(job)
            self._condition.notify_all()

        for job in cancelled_jobs:
            if self._invocation_journal is not None:
                try:
                    self._invocation_journal.record(
                        job.job_id, job.action_id, job.queue_id, "cancelled",
                    )
                except BaseException:
                    self._mark_journal_degraded()
            with self._condition:
                job.status = "cancelled"
                job.finished_at = time.monotonic()
                self._queues[job.queue_id].running.discard(job.job_id)
                self._condition.notify_all()
        return len(cancelled_jobs)

    def resume(self, queue_id: str = DEFAULT_QUEUE_ID) -> None:
        with self._condition:
            validated = self._validate_queue_id(queue_id)
            if validated == "all":
                targets = tuple(self._queues.values())
            else:
                queue = self._queues.get(validated)
                if queue is None:
                    raise ValueError("Unknown queue.")
                targets = (queue,)
            for queue in targets:
                queue.paused = False
            self._condition.notify_all()

    def clear_pending(self, queue_id: str = DEFAULT_QUEUE_ID) -> int:
        """Cancel pending jobs in one queue or every queue; running jobs are untouched."""
        cancelled_jobs: list[_Job] = []
        with self._condition:
            validated = self._validate_queue_id(queue_id)
            if validated == "all":
                targets = tuple(self._queues.values())
            else:
                queue = self._queues.get(validated)
                if queue is None:
                    raise ValueError("Unknown queue.")
                targets = (queue,)
            for queue in targets:
                while queue.pending:
                    job_id = queue.pending.popleft()
                    job = self._jobs.get(job_id)
                    if job is None or job.status != "pending":
                        continue
                    job.cancellation.set()
                    # Reserve the terminal transition before journal I/O so a
                    # worker/cancel request cannot race this pending cancellation.
                    job.status = "finalizing"
                    # Retain a queue slot until durable cancellation is published.
                    queue.running.add(job_id)
                    cancelled_jobs.append(job)
            self._condition.notify_all()

        # Journal operations can block on disk. Keep them outside the scheduler
        # condition so snapshots, cancellation and unrelated queue admission stay responsive.
        for job in cancelled_jobs:
            if self._invocation_journal is not None:
                try:
                    self._invocation_journal.record(
                        job.job_id, job.action_id, job.queue_id, "cancelled",
                    )
                except BaseException:
                    self._mark_journal_degraded()
            with self._condition:
                job.status = "cancelled"
                job.finished_at = time.monotonic()
                self._queues[job.queue_id].running.discard(job.job_id)
                self._condition.notify_all()
        return len(cancelled_jobs)

    def retry_failed(self, job_id: str, *, confirmed: bool = False) -> str:
        """Create a fresh job from a failed/timed-out invocation after explicit operator confirmation.

        This is deliberately never automatic: a failed runner may have completed an
        external side effect before reporting failure, so retrying can duplicate it.
        The original job record is retained and the retry receives a new job ID.
        """
        if not isinstance(job_id, str) or not job_id or len(job_id) > MAX_JOB_ID_LENGTH:
            raise ValueError("Job id must contain 1-64 characters.")
        if confirmed is not True:
            raise ValueError("Explicit confirmation is required before retrying an action.")
        with self._condition:
            original = self._jobs.get(job_id)
            if original is None:
                raise QueueSchedulerError("The original job is no longer available.")
            if original.status not in {"failed", "timed_out"}:
                raise QueueSchedulerError("Only failed or timed-out jobs can be retried.")
            if original.cancellation.is_set():
                raise QueueSchedulerError("Cancelled jobs cannot be retried through failure recovery.")
            action_id = original.action_id
            queue_id = original.queue_id
            runner = original.runner
            allow_concurrent = original.allow_concurrent
            source_event_type = original.source_event_type
        # submit() rechecks scheduler state, queue capacity and per-action shares.
        return self.submit(
            action_id, runner, queue_id=queue_id, allow_concurrent=allow_concurrent,
            source_event_type=source_event_type,
        )

    def cancel(self, job_id: str) -> bool:
        if not isinstance(job_id, str) or not job_id or len(job_id) > MAX_JOB_ID_LENGTH:
            return False
        with self._condition:
            job = self._jobs.get(job_id)
            if job is None:
                return False
            if job.status == "pending":
                queue = self._queues[job.queue_id]
                try:
                    queue.pending.remove(job_id)
                except ValueError:
                    return False
                job.cancellation.set()
                # Claim the terminal transition before durable I/O. The job
                # remains visible/active until its cancellation record commits.
                job.status = "finalizing"
                queue.running.add(job_id)
                self._condition.notify_all()
                pending_cancel = True
            elif job.status == "running":
                job.cancellation.set()
                self._condition.notify_all()
                return True
            else:
                return False
        if pending_cancel and self._invocation_journal is not None:
            try:
                self._invocation_journal.record(
                    job.job_id, job.action_id, job.queue_id, "cancelled",
                )
            except BaseException:
                # The in-memory cancellation is authoritative for this process,
                # but persistence is uncertain; block later durable admissions.
                self._mark_journal_degraded()
        with self._condition:
            job.status = "cancelled"
            job.finished_at = time.monotonic()
            self._queues[job.queue_id].running.discard(job.job_id)
            self._condition.notify_all()
        return True

    def is_action_active(self, action_id: str) -> bool:
        if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
            return False
        with self._condition:
            return any(job.action_id == action_id and job.status in {"pending", "running", "finalizing"}
                       for job in self._jobs.values())

    def snapshot(self, *, include_completed: bool = False) -> dict[str, Any]:
        with self._condition:
            queues = []
            for queue in sorted(self._queues.values(), key=lambda item: item.queue_id):
                queues.append({
                    "id": queue.queue_id,
                    "capacity": queue.capacity,
                    "workers": queue.workers,
                    "action_capacity_percent": queue.action_capacity_percent,
                    "action_worker_percent": queue.action_worker_percent,
                    "paused": queue.paused,
                    "blocking": queue.blocking,
                    "pending": len(queue.pending),
                    "running": len(queue.running),
                })
            jobs = []
            for job in self._jobs.values():
                if job.status in {"pending", "running", "finalizing"} or include_completed:
                    now = time.monotonic()
                    progress = dict(job.progress) if job.progress is not None else None
                    if progress is not None:
                        progress["step_elapsed_seconds"] = round(max(0.0, now - progress["step_started_at_monotonic"]), 3)
                        progress["update_age_seconds"] = round(max(0.0, now - (job.progress_updated_at or now)), 3)
                    jobs.append({
                        "id": job.job_id,
                        "queue_id": job.queue_id,
                        "action_id": job.action_id,
                        "source_event_type": job.source_event_type,
                        "status": job.status,
                        "submitted_at_monotonic": job.submitted_at,
                        "started_at_monotonic": job.started_at,
                        "finished_at_monotonic": job.finished_at,
                        "error": job.error,
                        "progress": progress,
                        "elapsed_seconds": round(max(0.0, now - job.started_at), 3) if job.started_at is not None and job.status == "running" else None,
                    })
            jobs.sort(key=lambda item: item["submitted_at_monotonic"])
            return {"queues": queues, "jobs": jobs}

    def lifecycle_snapshot(self) -> dict[str, Any]:
        with self._condition:
            alive = sum(1 for worker in self._workers if worker.is_alive())
            pending = sum(len(queue.pending) for queue in self._queues.values())
            running = sum(len(queue.running) for queue in self._queues.values())
            return {
                "stopping": self._stopping,
                "draining": self._stopping and self._drain_on_shutdown,
                "workers_alive": alive,
                "workers_expected": len(self._workers),
                "pending_jobs": pending,
                "running_jobs": running,
                "shutdown_incomplete": self._stopping and alive > 0,
                "last_shutdown_wait_timed_out": self._shutdown_wait_timed_out,
                "invocation_journal_enabled": self._invocation_journal is not None,
                "invocation_journal_degraded": self._journal_degraded,
                "invocation_journal_recovery_requires_restart": self._journal_degraded,
            }

    @property
    def is_stopped(self) -> bool:
        with self._condition:
            return self._stopping and not any(worker.is_alive() for worker in self._workers)

    def shutdown(self, *, cancel_pending: bool = True, wait: bool = True, timeout: float = 5.0) -> None:
        if not isinstance(cancel_pending, bool) or not isinstance(wait, bool):
            raise ValueError("Shutdown flags must be booleans.")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("Shutdown timeout must be a finite non-negative number.")
        try:
            numeric_timeout = float(timeout)
        except (OverflowError, TypeError, ValueError):
            raise ValueError("Shutdown timeout must be a finite non-negative number.") from None
        if not math.isfinite(numeric_timeout) or numeric_timeout < 0:
            raise ValueError("Shutdown timeout must be a finite non-negative number.")
        cancelled_jobs: list[_Job] = []
        with self._condition:
            if wait:
                self._shutdown_wait_timed_out = False
            was_stopping = self._stopping
            self._stopping = True
            if not was_stopping:
                self._drain_on_shutdown = not cancel_pending
            elif cancel_pending:
                # Shutdown is monotonic: cancellation may escalate a graceful
                # drain, but a later graceful caller cannot undo cancellation.
                self._drain_on_shutdown = False
            for queue in self._queues.values():
                if not cancel_pending:
                    queue.paused = False
                if cancel_pending:
                    while queue.pending:
                        job_id = queue.pending.popleft()
                        job = self._jobs.get(job_id)
                        if job and job.status == "pending":
                            job.cancellation.set()
                            # Keep cancellation visible as an in-progress durable
                            # transition until its journal record has been written.
                            job.status = "finalizing"
                            queue.running.add(job_id)
                            cancelled_jobs.append(job)
                if cancel_pending:
                    for job_id in tuple(queue.running):
                        job = self._jobs.get(job_id)
                        if job:
                            job.cancellation.set()
            self._condition.notify_all()
        # Never call the journal while holding the scheduler condition: journal
        # I/O can block, and queue observers/cancellation must remain responsive.
        for job in cancelled_jobs:
            if self._invocation_journal is not None:
                try:
                    self._invocation_journal.record(
                        job.job_id, job.action_id, job.queue_id, "cancelled",
                    )
                except BaseException:
                    self._mark_journal_degraded()
            with self._condition:
                job.status = "cancelled"
                job.finished_at = time.monotonic()
                self._queues[job.queue_id].running.discard(job.job_id)
                self._condition.notify_all()
        if wait:
            deadline = time.monotonic() + min(numeric_timeout, 30.0)
            current_thread = threading.current_thread()
            for worker in self._workers:
                # A job may request shutdown from its own worker. Joining the
                # current thread raises RuntimeError; let it return naturally.
                if worker is current_thread:
                    continue
                worker.join(max(0.0, deadline - time.monotonic()))
            with self._condition:
                # The calling worker cannot join itself and is expected to
                # return naturally after this callback completes. Do not report
                # that intentional self-exclusion as a shutdown timeout.
                if any(worker is not current_thread and worker.is_alive() for worker in self._workers):
                    self._shutdown_wait_timed_out = True
                self._condition.notify_all()

