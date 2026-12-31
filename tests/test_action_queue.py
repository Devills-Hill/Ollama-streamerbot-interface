from __future__ import annotations

import threading
import time
import unittest

from action_queue import (
    ActionQueueScheduler, QueueFullError, QueueSchedulerError,
)
from action_invocation_journal import UnavailableActionInvocationJournal


class ActionQueueSchedulerTests(unittest.TestCase):
    def test_job_snapshot_retains_bounded_provider_event_origin(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            scheduler.pause()
            job_id = scheduler.submit(
                "native-chat-action", lambda _cancel: None,
                source_event_type="channel.chat.message",
            )
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertEqual(job["source_event_type"], "channel.chat.message")
            for malformed in ([], {}, " " + "x" * 128):
                with self.subTest(source_event_type=malformed):
                    with self.assertRaises(ValueError):
                        scheduler.submit(
                            "invalid-origin", lambda _cancel: None,
                            source_event_type=malformed,
                        )
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_running_action_completion_wins_over_late_cooperative_cancel_request(self):
        started = threading.Event()
        release = threading.Event()
        side_effects = []

        def runner(cancellation):
            side_effects.append("external-effect-committed")
            started.set()
            self.assertTrue(release.wait(2))
            # This runner did not observe cancellation before completing its
            # already-committed side effect.
            return None

        job_id = self.scheduler.submit("late-cancel-race", runner)
        self.assertTrue(started.wait(1))
        self.assertTrue(self.scheduler.cancel(job_id))
        release.set()
        deadline = time.monotonic() + 1
        status = None
        while time.monotonic() < deadline:
            status = next(
                item["status"] for item in self.scheduler.snapshot(include_completed=True)["jobs"]
                if item["id"] == job_id
            )
            if status not in {"running", "finalizing", "pending"}:
                break
            time.sleep(0.01)
        self.assertEqual(side_effects, ["external-effect-committed"])
        self.assertEqual(status, "cancelled")


    def test_completion_outcome_is_fenced_before_cancel_can_be_accepted(self):
        class BlockingJournal:
            def __init__(self):
                self.terminal_entered = threading.Event()
                self.release_terminal = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "completed":
                    self.terminal_entered.set()
                    if not self.release_terminal.wait(2):
                        raise TimeoutError("test did not release terminal journal")

        journal = BlockingJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1,
                                         invocation_journal=journal)
        try:
            job_id = scheduler.submit("terminal-fence", lambda _cancel: "done")
            self.assertTrue(journal.terminal_entered.wait(1))
            self.assertFalse(scheduler.cancel(job_id))
            visible = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertEqual(visible["status"], "finalizing")
            journal.release_terminal.set()
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                visible = next(item for item in scheduler.snapshot(include_completed=True)["jobs"]
                               if item["id"] == job_id)
                if visible["status"] == "completed":
                    break
                time.sleep(0.01)
            self.assertEqual(visible["status"], "completed")
        finally:
            journal.release_terminal.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def setUp(self):
        self.scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)

    def tearDown(self):
        self.scheduler.shutdown(wait=True)

    def test_submit_rejects_noncanonical_action_ids_before_admission(self):
        invalid = (" leading", "trailing ", "bad\u0085id", "bad\u009fid", "bad\ud800id")
        for action_id in invalid:
            with self.subTest(action_id=repr(action_id)):
                with self.assertRaises(ValueError):
                    self.scheduler.submit(action_id, lambda _cancel: None)


    def test_idempotency_keys_reject_noncanonical_or_unencodable_text(self):
        for key in ("", " leading", "trailing ", "line" + chr(10) + "break",
                    "nul" + chr(0), "bad" + chr(0xD800), "bad" + chr(0x85), "bad" + chr(0x9f), "x" * 257, 123, ["key"]):
            with self.subTest(key=repr(key)):
                with self.assertRaises(ValueError):
                    self.scheduler.submit("invalid-key", lambda _cancel: None,
                                          idempotency_key=key)
        self.assertEqual(self.scheduler.lifecycle_snapshot()["pending_jobs"], 0)

    def test_idempotency_key_accepts_bounded_unicode_and_preserves_exact_value(self):
        key = "twitch:delivery:é-東京"
        self.scheduler.pause("default")
        job_id = self.scheduler.submit("unicode-key", lambda _cancel: None,
                                       idempotency_key=key)
        self.assertEqual(
            self.scheduler.submit("unicode-key", lambda _cancel: None,
                                  idempotency_key=key),
            job_id,
        )
        self.assertEqual(self.scheduler.lifecycle_snapshot()["pending_jobs"], 1)

    def test_queue_admission_rejects_non_finite_and_unrepresentable_timeouts(self):
        for timeout in (float("nan"), float("inf"), float("-inf"), -0.1, 30.1, True, "1", 10 ** 10000):
            with self.subTest(timeout_type=type(timeout).__name__):
                with self.assertRaises(ValueError):
                    self.scheduler.submit("invalid-timeout", lambda _cancel: None,
                                          block=True, timeout=timeout)
        self.assertEqual(self.scheduler.lifecycle_snapshot()["pending_jobs"], 0)

    def test_huge_integer_shutdown_timeout_is_rejected_before_stopping(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            with self.assertRaisesRegex(ValueError, "finite non-negative"):
                scheduler.shutdown(timeout=10 ** 10000)
            job_id = scheduler.submit("still-running", lambda cancel: None)
            deadline = time.monotonic() + 1
            job = None
            while time.monotonic() < deadline:
                job = next((item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id), None)
                if job and job["status"] in {"completed", "failed", "cancelled"}:
                    break
                time.sleep(0.01)
            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "completed")
        finally:
            scheduler.shutdown(wait=True)

    def test_one_percent_worker_share_limits_action_to_one_worker(self):
        scheduler = ActionQueueScheduler(default_capacity=16, default_workers=8)
        release = threading.Event()
        noisy_started = threading.Event()
        second_noisy_started = threading.Event()
        other_started = threading.Event()
        calls = []
        lock = threading.Lock()

        def noisy(cancel):
            with lock:
                calls.append("noisy")
                if len([item for item in calls if item == "noisy"]) == 1:
                    noisy_started.set()
                else:
                    second_noisy_started.set()
            release.wait(2)

        def other(cancel):
            other_started.set()
            release.wait(2)

        try:
            scheduler.configure("restricted", capacity=16, workers=8, action_capacity_percent=100, action_worker_percent=1)
            scheduler.pause("restricted")
            scheduler.submit("noisy", noisy, queue_id="restricted", allow_concurrent=True)
            scheduler.submit("noisy", noisy, queue_id="restricted", allow_concurrent=True)
            scheduler.submit("healthy", other, queue_id="restricted", allow_concurrent=True)
            scheduler.resume("restricted")
            self.assertTrue(noisy_started.wait(1))
            self.assertTrue(other_started.wait(1), "restricted action share consumed every worker")
            self.assertFalse(second_noisy_started.wait(0.1), "1% worker share incorrectly allowed two concurrent workers")
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=3)

    def test_successful_shutdown_retry_clears_previous_timeout_diagnostic(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        started = threading.Event()
        release = threading.Event()
        def blocked_runner(cancel):
            started.set()
            release.wait(2)
        scheduler.submit("blocking-action", blocked_runner)
        self.assertTrue(started.wait(1))
        try:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=0)
            self.assertTrue(scheduler.lifecycle_snapshot()["last_shutdown_wait_timed_out"])
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
            snapshot = scheduler.lifecycle_snapshot()
            self.assertFalse(snapshot["last_shutdown_wait_timed_out"])
            self.assertTrue(scheduler.is_stopped)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_worker_limit_error_reports_configured_maximum(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 8"):
            ActionQueueScheduler._validate_limits(1, 9)

    def test_shutdown_from_worker_does_not_attempt_to_join_itself(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        completed = threading.Event()
        errors = []

        def shutdown_from_worker(_cancel):
            try:
                scheduler.shutdown(wait=True, timeout=0.1)
                if scheduler.lifecycle_snapshot()["last_shutdown_wait_timed_out"]:
                    errors.append(AssertionError("worker-initiated shutdown was incorrectly reported as timed out"))
            except Exception as exc:
                errors.append(exc)
            finally:
                completed.set()

        try:
            scheduler.submit("self-shutdown", shutdown_from_worker)
            self.assertTrue(completed.wait(1.0))
            deadline = time.monotonic() + 1.0
            while time.monotonic() < deadline and not scheduler.is_stopped:
                time.sleep(0.01)
            self.assertEqual(errors, [])
            self.assertTrue(scheduler.is_stopped)
        finally:
            scheduler.shutdown(wait=True, timeout=1.0)

    def test_update_progress_rejects_non_finite_and_unrepresentable_timestamps(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started = threading.Event()
        release = threading.Event()

        def runner(_cancel):
            started.set()
            release.wait(2)

        base = {
            "step_id": "step-1",
            "step_type": "action",
            "step_name": "Example",
            "state": "running",
            "action_id": "progress-validation",
            "depth": 0,
            "step_started_at_monotonic": time.monotonic(),
        }
        try:
            job_id = scheduler.submit("progress-validation", runner)
            self.assertTrue(started.wait(1))
            self.assertTrue(scheduler.update_progress(job_id, base))
            for invalid_timestamp in (float("nan"), float("inf"), float("-inf"), 10 ** 10000, True,
                                     time.monotonic() + 3600):
                invalid = dict(base, step_started_at_monotonic=invalid_timestamp)
                self.assertFalse(scheduler.update_progress(job_id, invalid))
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertEqual(job["progress"]["step_started_at_monotonic"], base["step_started_at_monotonic"])
        finally:
            release.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_retry_failed_rejects_invalid_job_identifiers(self):
        for invalid_job_id in (None, "", [], {}, 123, "x" * 65):
            with self.subTest(job_id=repr(invalid_job_id)):
                with self.assertRaisesRegex(ValueError, "Job id must contain"):
                    self.scheduler.retry_failed(invalid_job_id, confirmed=True)

    def test_cancel_rejects_invalid_job_identifiers(self):
        for invalid_job_id in (None, "", [], {}, 123, "x" * 65):
            with self.subTest(job_id=repr(invalid_job_id)):
                self.assertFalse(self.scheduler.cancel(invalid_job_id))

    def test_update_progress_rejects_invalid_job_identifiers(self):
        progress = {
            "step_id": "step-1",
            "step_type": "action",
            "step_name": "Example",
            "state": "running",
            "action_id": "action-1",
            "depth": 0,
            "step_started_at_monotonic": time.monotonic(),
        }
        for invalid_job_id in (None, "", [], {}, 123, "x" * 65):
            with self.subTest(job_id=repr(invalid_job_id)):
                self.assertFalse(self.scheduler.update_progress(invalid_job_id, progress))

    def test_progress_rejects_overlength_action_id_with_matching_prefix(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started = threading.Event()
        release = threading.Event()

        def runner(_cancel):
            started.set()
            release.wait(2)

        progress = {
            "step_id": "step-1",
            "step_type": "action",
            "step_name": "Example",
            "state": "running",
            "action_id": "a" * 129,
            "depth": 0,
            "step_started_at_monotonic": time.monotonic(),
        }
        try:
            job_id = scheduler.submit("a" * 128, runner)
            self.assertTrue(started.wait(1))
            self.assertFalse(scheduler.update_progress(job_id, progress))
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertIsNone(job["progress"])
        finally:
            release.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_cancel_during_runner_exception_is_honoured(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        runner_started = threading.Event()
        release_runner = threading.Event()
        cancel_finished = threading.Event()
        cancel_results = []

        def failing_runner(_cancel):
            runner_started.set()
            release_runner.wait(2)
            raise RuntimeError("controlled runner failure")

        try:
            job_id = scheduler.submit("exception-cancel-race", failing_runner)
            self.assertTrue(runner_started.wait(1))

            def request_cancel():
                cancel_results.append(scheduler.cancel(job_id))
                cancel_finished.set()

            cancel_thread = threading.Thread(target=request_cancel)
            cancel_thread.start()
            self.assertTrue(cancel_finished.wait(1))
            self.assertEqual(cancel_results, [True])
            release_runner.set()
            cancel_thread.join(1)
            self.assertTrue(cancel_finished.is_set())

            deadline = time.monotonic() + 1
            job = None
            while time.monotonic() < deadline:
                job = next((item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id), None)
                if job and job["status"] == "cancelled":
                    break
                time.sleep(0.01)
            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "cancelled")
            self.assertIsNone(job["error"])
        finally:
            release_runner.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_cancel_during_result_status_extraction_is_honoured(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        status_reading = threading.Event()
        release_status = threading.Event()
        cancel_finished = threading.Event()
        cancel_results = []
        status_reads = []

        class Result:
            @property
            def status(self):
                status_reads.append("read")
                status_reading.set()
                release_status.wait(2)
                return type("Status", (), {"value": "completed"})()

        try:
            job_id = scheduler.submit("completion-race", lambda _cancel: Result())
            self.assertTrue(status_reading.wait(1))

            def request_cancel():
                cancel_results.append(scheduler.cancel(job_id))
                cancel_finished.set()

            cancel_thread = threading.Thread(target=request_cancel)
            cancel_thread.start()
            self.assertTrue(cancel_finished.wait(1))
            self.assertEqual(cancel_results, [True])
            release_status.set()
            cancel_thread.join(1)
            self.assertTrue(cancel_finished.is_set())
            deadline = time.monotonic() + 1
            job = None
            while time.monotonic() < deadline:
                job = next((item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id), None)
                if job and job["status"] == "cancelled":
                    break
                time.sleep(0.01)
            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "cancelled")
            self.assertEqual(status_reads, ["read"])
        finally:
            release_status.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_worker_initiated_shutdown_still_reports_other_worker_timeout(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=2)
        blocked_started = threading.Event()
        release_blocked = threading.Event()
        shutdown_completed = threading.Event()
        observed_timeout = []

        def blocked_runner(_cancel):
            blocked_started.set()
            release_blocked.wait(2)

        def shutdown_runner(_cancel):
            scheduler.shutdown(wait=True, timeout=0.05)
            observed_timeout.append(scheduler.lifecycle_snapshot()["last_shutdown_wait_timed_out"])
            shutdown_completed.set()

        try:
            scheduler.submit("blocked", blocked_runner)
            self.assertTrue(blocked_started.wait(1))
            scheduler.submit("self-shutdown", shutdown_runner)
            self.assertTrue(shutdown_completed.wait(1))
            self.assertEqual(observed_timeout, [True])
        finally:
            release_blocked.set()
            scheduler.shutdown(wait=True, timeout=2)
        self.assertFalse(scheduler.lifecycle_snapshot()["last_shutdown_wait_timed_out"])
        self.assertTrue(scheduler.is_stopped)

    def test_configure_many_applies_all_policies_atomically(self):
        self.scheduler.configure("alerts", capacity=8, workers=2)
        self.scheduler.configure_many([
            {"id":"default","capacity":20,"workers":2,"action_capacity_percent":40,"action_worker_percent":60},
            {"id":"alerts","capacity":30,"workers":3,"action_capacity_percent":35,"action_worker_percent":55},
        ])
        queues={item["id"]:item for item in self.scheduler.snapshot()["queues"]}
        self.assertEqual(queues["default"]["capacity"],20)
        self.assertEqual(queues["default"]["action_capacity_percent"],40)
        self.assertEqual(queues["alerts"]["capacity"],30)
        self.assertEqual(queues["alerts"]["action_worker_percent"],55)

    def test_configure_many_rejects_busy_queue_without_partial_changes(self):
        self.scheduler.configure("alerts", capacity=8, workers=2)
        self.scheduler.pause("default")
        self.scheduler.pause("alerts")
        self.scheduler.submit("busy", lambda cancel: None, queue_id="alerts")
        before={item["id"]:item for item in self.scheduler.snapshot()["queues"]}
        with self.assertRaises(QueueSchedulerError):
            self.scheduler.configure_many([
                {"id":"default","capacity":20,"workers":2,"action_capacity_percent":40,"action_worker_percent":60},
                {"id":"alerts","capacity":30,"workers":3,"action_capacity_percent":35,"action_worker_percent":55},
            ])
        after={item["id"]:item for item in self.scheduler.snapshot()["queues"]}
        self.assertEqual(after["default"]["capacity"],before["default"]["capacity"])
        self.assertEqual(after["default"]["action_capacity_percent"],before["default"]["action_capacity_percent"])
        self.assertEqual(after["alerts"]["capacity"],before["alerts"]["capacity"])

    def test_configure_many_validates_entire_batch_before_mutation(self):
        before=self.scheduler.snapshot()["queues"]
        with self.assertRaises(ValueError):
            self.scheduler.configure_many([
                {"id":"default","capacity":20,"workers":2,"action_capacity_percent":40,"action_worker_percent":60},
                {"id":"bad id","capacity":30,"workers":3,"action_capacity_percent":35,"action_worker_percent":55},
            ])
        self.assertEqual(self.scheduler.snapshot()["queues"],before)

    def test_submit_runs_and_records_completed_job(self):
        finished = threading.Event()
        job_id = self.scheduler.submit("action-a", lambda cancel: finished.set())
        self.assertTrue(finished.wait(2))
        snapshot = self.scheduler.snapshot(include_completed=True)
        job = next(item for item in snapshot["jobs"] if item["id"] == job_id)
        self.assertEqual(job["status"], "completed")
        self.assertEqual(snapshot["queues"][0]["running"], 0)

    def test_pause_holds_pending_jobs_until_resume(self):
        self.scheduler.pause()
        ran = threading.Event()
        job_id = self.scheduler.submit("action-a", lambda cancel: ran.set())
        time.sleep(0.05)
        self.assertFalse(ran.is_set())
        self.assertEqual(self.scheduler.snapshot()["jobs"][0]["status"], "pending")
        self.scheduler.resume()
        self.assertTrue(ran.wait(2))
        self.assertEqual(self.scheduler.snapshot(include_completed=True)["jobs"][0]["id"], job_id)

    def test_pending_job_can_be_cancelled(self):
        self.scheduler.pause()
        job_id = self.scheduler.submit("action-a", lambda cancel: self.fail("cancelled job ran"))
        self.assertTrue(self.scheduler.cancel(job_id))
        self.assertFalse(self.scheduler.cancel(job_id))
        self.assertEqual(self.scheduler.snapshot(include_completed=True)["jobs"][0]["status"], "cancelled")

    def test_running_job_receives_cancellation_signal(self):
        started = threading.Event()
        observed = threading.Event()
        def runner(cancel):
            started.set()
            cancel.wait(2)
            if cancel.is_set():
                observed.set()
        job_id = self.scheduler.submit("action-a", runner)
        self.assertTrue(started.wait(2))
        self.assertTrue(self.scheduler.cancel(job_id))
        self.assertTrue(observed.wait(2))

    def test_capacity_is_bounded_and_nonblocking_by_default(self):
        self.scheduler.configure("slow", capacity=1, workers=1)
        self.scheduler.pause("slow")
        self.scheduler.submit("action-a", lambda cancel: None, queue_id="slow")
        with self.assertRaises(QueueFullError):
            self.scheduler.submit("action-b", lambda cancel: None, queue_id="slow")

    def test_blocking_submission_observes_capacity_timeout(self):
        self.scheduler.configure("slow", capacity=1, workers=1)
        self.scheduler.pause("slow")
        self.scheduler.submit("action-a", lambda cancel: None, queue_id="slow")
        with self.assertRaises(QueueFullError):
            self.scheduler.submit("action-b", lambda cancel: None, queue_id="slow", block=True, timeout=0.01)

    def test_concurrent_queue_respects_worker_limit(self):
        self.scheduler.configure("parallel", capacity=8, workers=2, action_worker_percent=100)
        gate = threading.Event()
        two_started = threading.Event()
        lock = threading.Lock()
        count = [0]
        def runner(cancel):
            with lock:
                count[0] += 1
                if count[0] >= 2:
                    two_started.set()
            gate.wait(2)
        self.scheduler.submit("a", runner, queue_id="parallel")
        self.scheduler.submit("b", runner, queue_id="parallel")
        self.assertTrue(two_started.wait(2))
        self.assertEqual(next(q for q in self.scheduler.snapshot()["queues"] if q["id"]=="parallel")["running"], 2)
        gate.set()

    def test_same_action_is_serialized_unless_concurrent_is_enabled(self):
        self.scheduler.configure("parallel", capacity=8, workers=2, action_worker_percent=100)
        gate = threading.Event()
        started = []
        both_started = threading.Event()
        lock = threading.Lock()
        def runner(cancel):
            with lock:
                started.append(time.monotonic())
                if len(started) == 2:
                    both_started.set()
            gate.wait(2)
        self.scheduler.submit("same-action", runner, queue_id="parallel")
        self.scheduler.submit("same-action", runner, queue_id="parallel")
        time.sleep(0.05)
        self.assertEqual(len(started), 1)
        gate.set()
        deadline = time.monotonic() + 2
        while len(started) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(len(started), 2)

    def test_concurrent_action_flag_allows_same_action_to_overlap(self):
        self.scheduler.configure("parallel", capacity=8, workers=2, action_worker_percent=100)
        gate = threading.Event()
        both_started = threading.Event()
        count = [0]
        lock = threading.Lock()
        def runner(cancel):
            with lock:
                count[0] += 1
                if count[0] == 2:
                    both_started.set()
            gate.wait(2)
        self.scheduler.submit("same-action", runner, queue_id="parallel", allow_concurrent=True)
        self.scheduler.submit("same-action", runner, queue_id="parallel", allow_concurrent=True)
        self.assertTrue(both_started.wait(2))
        gate.set()

    def test_concurrent_shutdown_cannot_downgrade_cancellation_to_drain(self):
        class BlockingCancelJournal:
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "cancelled":
                    self.entered.set()
                    if not self.release.wait(2):
                        raise TimeoutError("test did not release cancellation journal")

        journal = BlockingCancelJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1,
                                         invocation_journal=journal)
        try:
            scheduler.pause("default")
            job_id = scheduler.submit("shutdown-mode", lambda _cancel: self.fail("cancelled job ran"))
            first = threading.Thread(target=lambda: scheduler.shutdown(cancel_pending=True, wait=False))
            first.start()
            self.assertTrue(journal.entered.wait(1))
            scheduler.shutdown(cancel_pending=False, wait=False)
            lifecycle = scheduler.lifecycle_snapshot()
            self.assertFalse(lifecycle["draining"])
            journal.release.set()
            first.join(2)
            self.assertFalse(first.is_alive())
            snapshot = scheduler.snapshot(include_completed=True)
            job = next(item for item in snapshot["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "cancelled")
        finally:
            journal.release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_graceful_shutdown_drains_pending_jobs(self):
        self.scheduler.pause()
        ran = []
        self.scheduler.submit("first", lambda cancel: ran.append("first"))
        self.scheduler.submit("second", lambda cancel: ran.append("second"))
        self.scheduler.shutdown(cancel_pending=False, wait=True, timeout=2)
        self.assertEqual(ran, ["first", "second"])
        self.assertTrue(self.scheduler.is_stopped)

    def test_shutdown_timeout_returns_without_waiting_for_non_cooperative_job(self):
        started = threading.Event()
        release = threading.Event()
        def stuck_runner(cancel):
            started.set()
            release.wait(2)
        self.scheduler.submit("stuck", stuck_runner)
        self.assertTrue(started.wait(2))
        self.scheduler.shutdown(cancel_pending=True, wait=True, timeout=0.01)
        self.assertFalse(self.scheduler.is_stopped)
        release.set()
        self.scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
        self.assertTrue(self.scheduler.is_stopped)

    def test_queue_reconfiguration_rejected_while_jobs_pending(self):
        self.scheduler.pause()
        self.scheduler.submit("action-a", lambda cancel: None)
        with self.assertRaises(QueueSchedulerError):
            self.scheduler.configure("default", capacity=10, workers=2)

    def test_invalid_queue_limits_and_unknown_queue_rejected(self):
        with self.assertRaises(ValueError):
            self.scheduler.configure("bad", capacity=0)
        with self.assertRaises(ValueError):
            self.scheduler.submit("a", lambda cancel: None, queue_id="missing")


class QueueDiagnosticTests(unittest.TestCase):
    def test_finalizing_action_reserves_its_queue_capacity(self):
        from action_queue import _Job, QueueFullError
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            with scheduler._condition:
                job = _Job("finalizing-job", "default", "shared-action",
                           lambda _cancel: None, time.monotonic())
                job.status = "finalizing"
                scheduler._jobs[job.job_id] = job
                scheduler._queues["default"].running.add(job.job_id)
            scheduler.pause("default")
            with self.assertRaises(QueueFullError):
                scheduler.submit("shared-action", lambda _cancel: None)
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True)

class QueueDiagnosticTests(unittest.TestCase):
    def test_terminal_native_outcomes_are_eligible_for_retention_pruning(self):
        from action_queue import MAX_RETAINED_JOB_RECORDS, _Job
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            with scheduler._condition:
                statuses = ("unsupported", "timed_out", "interrupted")
                for index in range(MAX_RETAINED_JOB_RECORDS):
                    job = _Job(str(index), "default", "action", lambda cancel: None, time.monotonic())
                    job.status = statuses[index % len(statuses)]
                    scheduler._jobs[job.job_id] = job
                scheduler._prune_job_records_locked()
                self.assertEqual(len(scheduler._jobs), MAX_RETAINED_JOB_RECORDS - 1)
                self.assertNotIn("0", scheduler._jobs)
        finally:
            scheduler.shutdown(wait=True)

    def test_active_job_snapshot_has_timing_fields(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            scheduler.pause()
            job_id = scheduler.submit("waiting", lambda cancel: None)
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertIsInstance(job["submitted_at_monotonic"], (int, float))
            self.assertIsNone(job["started_at_monotonic"])
        finally:
            scheduler.shutdown(wait=True)



class ActiveActionLookupTests(unittest.TestCase):
    def test_pending_and_running_jobs_are_reported_active(self):
        scheduler = ActionQueueScheduler()
        try:
            scheduler.pause("default")
            job_id = scheduler.submit("action-one", lambda cancellation: None)
            self.assertTrue(scheduler.is_action_active("action-one"))
            self.assertFalse(scheduler.is_action_active("action-two"))
            self.assertTrue(scheduler.cancel(job_id))
            self.assertFalse(scheduler.is_action_active("action-one"))
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True)


    def test_pause_clear_pending_retains_capacity_and_scheduler_lock_during_journal(self):
        class BlockingJournal:
            def __init__(self):
                self.cancel_entered = threading.Event()
                self.release_cancel = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "cancelled":
                    self.cancel_entered.set()
                    if not self.release_cancel.wait(2):
                        raise TimeoutError("test did not release cancellation journal")

        journal = BlockingJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1,
                                         invocation_journal=journal)
        try:
            # Keep the invocation pending so pause(clear_pending=True) owns its
            # cancellation/finalization path deterministically.
            scheduler.pause("default")
            job_id = scheduler.submit("pause-clear-action", lambda _cancel: None)
            pause_thread = threading.Thread(
                target=lambda: scheduler.pause("default", clear_pending=True)
            )
            pause_thread.start()
            self.assertTrue(journal.cancel_entered.wait(1))
            self.assertEqual(scheduler.snapshot()["queues"][0]["running"], 1)
            self.assertEqual(
                next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)["status"],
                "finalizing",
            )
            # A second observer must acquire the condition while journal I/O blocks.
            self.assertTrue(scheduler.is_action_active("pause-clear-action"))
            with self.assertRaises(QueueFullError):
                scheduler.submit("pause-clear-action", lambda _cancel: None)
            journal.release_cancel.set()
            pause_thread.join(2)
            self.assertFalse(pause_thread.is_alive())
            self.assertEqual(scheduler.snapshot()["queues"][0]["running"], 0)
        finally:
            journal.release_cancel.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_pending_cancel_retains_queue_capacity_until_journal_finishes(self):
        class BlockingJournal:
            def __init__(self):
                self.cancel_entered = threading.Event()
                self.release_cancel = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "cancelled":
                    self.cancel_entered.set()
                    if not self.release_cancel.wait(2):
                        raise TimeoutError("test did not release cancellation journal")

        journal = BlockingJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1,
                                         invocation_journal=journal)
        try:
            scheduler.pause("default")
            job_id = scheduler.submit("reserved-action", lambda _cancel: None)
            cancel_thread = threading.Thread(target=lambda: scheduler.cancel(job_id))
            cancel_thread.start()
            self.assertTrue(journal.cancel_entered.wait(1))
            self.assertEqual(scheduler.snapshot()["queues"][0]["running"], 1)
            with self.assertRaises(QueueFullError):
                scheduler.submit("reserved-action", lambda _cancel: None)
            journal.release_cancel.set()
            cancel_thread.join(2)
            self.assertFalse(cancel_thread.is_alive())
            self.assertEqual(scheduler.snapshot()["queues"][0]["running"], 0)
        finally:
            journal.release_cancel.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_shutdown_persists_pending_invocation_cancellation(self):
        import tempfile
        from pathlib import Path
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            scheduler = ActionQueueScheduler(invocation_journal=journal)
            scheduler.pause("default")
            job_id = scheduler.submit("shutdown-cancel", lambda cancel: self.fail("runner must not execute"))
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
            records = {item["job_id"]: item for item in journal.snapshot()["records"]}
            self.assertEqual(records[job_id]["status"], "cancelled")



    def test_cancel_during_durable_start_prevents_runner_side_effect(self):
        class BlockingJournal:
            def __init__(self):
                self.start_entered = threading.Event()
                self.release_start = threading.Event()
                self.states = []
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                self.states.append(status)
                if status == "running":
                    self.start_entered.set()
                    if not self.release_start.wait(2):
                        raise TimeoutError("test did not release journal start")
        journal = BlockingJournal()
        scheduler = ActionQueueScheduler(invocation_journal=journal)
        side_effect = threading.Event()
        try:
            job_id = scheduler.submit("cancel-before-run", lambda cancel: side_effect.set())
            self.assertTrue(journal.start_entered.wait(1))
            self.assertTrue(scheduler.cancel(job_id))
            journal.release_start.set()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                jobs = {job["id"]: job for job in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(job_id, {}).get("status") == "cancelled":
                    break
                time.sleep(0.01)
            self.assertEqual(jobs[job_id]["status"], "cancelled")
            self.assertFalse(side_effect.is_set())
            self.assertEqual(journal.states, ["pending", "running", "cancelled"])
        finally:
            journal.release_start.set()
            scheduler.shutdown(wait=True, timeout=2)



    def test_idempotency_lookup_rejects_unhashable_lifecycle_status(self):
        for invalid_status in ([], {}, ["completed"]):
            with self.subTest(status=invalid_status):
                class Journal:
                    def __init__(self):
                        self.record_calls = 0
                    def find_by_idempotency_key(self, key):
                        return {
                            "idempotency_key": key, "action_id": "first",
                            "queue_id": "default", "job_id": "job-1",
                            "status": invalid_status,
                        }
                    def record(self, *args, **kwargs):
                        self.record_calls += 1

                journal = Journal()
                scheduler = ActionQueueScheduler(invocation_journal=journal)
                try:
                    with self.assertRaisesRegex(OSError, "invalid idempotency record"):
                        scheduler.submit(
                            "first", lambda cancel: None,
                            idempotency_key="event-unhashable-status",
                        )
                    self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
                    self.assertEqual(journal.record_calls, 0)
                finally:
                    scheduler.shutdown(wait=True, timeout=2)

    def test_idempotency_lookup_rejects_mismatched_identity_and_invalid_lifecycle(self):
        malformed_records = [
            {
                "idempotency_key": "different-event", "action_id": "first",
                "queue_id": "default", "job_id": "job-1", "status": "completed",
            },
            {
                "idempotency_key": "event-malformed", "action_id": "first",
                "queue_id": "default", "job_id": "x" * 65, "status": "completed",
            },
            {
                "idempotency_key": "event-malformed", "action_id": "first",
                "queue_id": "default", "job_id": "job-1", "status": "unknown",
            },
        ]
        for record in malformed_records:
            with self.subTest(record=record):
                class Journal:
                    def __init__(self, value):
                        self.value = value
                        self.record_calls = 0
                    def find_by_idempotency_key(self, key):
                        return self.value
                    def record(self, *args, **kwargs):
                        self.record_calls += 1

                journal = Journal(record)
                scheduler = ActionQueueScheduler(invocation_journal=journal)
                try:
                    with self.assertRaisesRegex(OSError, "invalid idempotency record"):
                        scheduler.submit(
                            "first", lambda cancel: None,
                            idempotency_key="event-malformed",
                        )
                    self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
                    self.assertEqual(journal.record_calls, 0)
                finally:
                    scheduler.shutdown(wait=True, timeout=2)

    def test_malformed_idempotency_lookup_record_degrades_and_blocks_admission(self):
        class MalformedJournal:
            def __init__(self):
                self.lookup_calls = 0
                self.record_calls = 0
            def find_by_idempotency_key(self, key):
                self.lookup_calls += 1
                return ["not", "a", "journal", "record"]
            def record(self, *args, **kwargs):
                self.record_calls += 1

        journal = MalformedJournal()
        scheduler = ActionQueueScheduler(invocation_journal=journal)
        try:
            with self.assertRaisesRegex(OSError, "invalid idempotency record"):
                scheduler.submit(
                    "first", lambda cancel: None,
                    idempotency_key="event-malformed-lookup",
                )
            self.assertEqual(journal.lookup_calls, 1)
            self.assertEqual(journal.record_calls, 0)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            with self.assertRaisesRegex(OSError, "journal is degraded"):
                scheduler.submit("second", lambda cancel: None)
            self.assertEqual(journal.lookup_calls, 1)
            self.assertEqual(journal.record_calls, 0)
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_missing_idempotency_lookup_degrades_and_blocks_keyed_admission(self):
        class IncompleteJournal:
            def __init__(self):
                self.record_calls = 0
            def record(self, *args, **kwargs):
                self.record_calls += 1

        journal = IncompleteJournal()
        scheduler = ActionQueueScheduler(invocation_journal=journal)
        try:
            with self.assertRaisesRegex(OSError, "does not support idempotency lookup"):
                scheduler.submit(
                    "first", lambda cancel: None,
                    idempotency_key="event-missing-lookup",
                )
            self.assertEqual(journal.record_calls, 0)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            with self.assertRaisesRegex(OSError, "journal is degraded"):
                scheduler.submit("second", lambda cancel: None)
            self.assertEqual(journal.record_calls, 0)
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_idempotency_lookup_failure_degrades_and_blocks_admission(self):
        class LookupFailureJournal:
            def __init__(self):
                self.lookup_calls = 0
                self.record_calls = 0
            def find_by_idempotency_key(self, key):
                self.lookup_calls += 1
                raise OSError("durable dedupe lookup failed")
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                self.record_calls += 1

        journal = LookupFailureJournal()
        scheduler = ActionQueueScheduler(invocation_journal=journal)
        try:
            with self.assertRaisesRegex(OSError, "dedupe lookup failed"):
                scheduler.submit(
                    "first", lambda cancel: None,
                    idempotency_key="event-lookup-failure",
                )
            self.assertEqual(journal.lookup_calls, 1)
            self.assertEqual(journal.record_calls, 0)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            with self.assertRaisesRegex(OSError, "journal is degraded"):
                scheduler.submit("second", lambda cancel: None)
            self.assertEqual(journal.lookup_calls, 1)
            self.assertEqual(journal.record_calls, 0)
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_terminal_journal_failure_blocks_subsequent_admissions(self):
        class TerminalWriteFailureJournal:
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "completed":
                    raise OSError("terminal persistence failed")
        scheduler = ActionQueueScheduler(invocation_journal=TerminalWriteFailureJournal())
        first_ran = threading.Event()
        second_ran = threading.Event()
        try:
            first_id = scheduler.submit("first", lambda cancel: first_ran.set())
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                jobs = {item["id"]: item for item in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(first_id, {}).get("status") == "completed":
                    break
                time.sleep(0.01)
            self.assertTrue(first_ran.is_set())
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            with self.assertRaises(OSError):
                scheduler.submit("second", lambda cancel: second_ran.set())
            self.assertFalse(second_ran.is_set())
            self.assertEqual(scheduler.snapshot()["queues"][0]["pending"], 0)
        finally:
            scheduler.shutdown(wait=True, timeout=2)



if __name__ == "__main__":
    unittest.main()


class ActionExecutionOutcomeQueueStatusTests(unittest.TestCase):
    def test_queue_status_reflects_native_action_result(self):
        from types import SimpleNamespace
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        try:
            job_id = scheduler.submit(
                "action-failed",
                lambda cancel: SimpleNamespace(status=SimpleNamespace(value="failed")),
            )
            deadline = time.monotonic() + 2
            job = None
            while time.monotonic() < deadline:
                jobs = scheduler.snapshot(include_completed=True)["jobs"]
                job = next((item for item in jobs if item["id"] == job_id), None)
                if job and job["status"] != "running" and job["status"] != "pending":
                    break
                time.sleep(0.01)
            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "failed")
            self.assertEqual(job["error"], "Action execution did not complete successfully.")
        finally:
            scheduler.shutdown(wait=True)

    def test_queue_preserves_timeout_and_unsupported_outcomes(self):
        from types import SimpleNamespace
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        try:
            expected = ("timed_out", "unsupported", "not_enabled")
            ids = [
                scheduler.submit(
                    f"action-{status}",
                    lambda cancel, value=status: SimpleNamespace(status=SimpleNamespace(value=value)),
                )
                for status in expected
            ]
            deadline = time.monotonic() + 2
            found = {}
            while time.monotonic() < deadline:
                found = {item["id"]: item["status"] for item in scheduler.snapshot(include_completed=True)["jobs"]}
                if all(found.get(job_id) not in {"pending", "running", None} for job_id in ids):
                    break
                time.sleep(0.01)
            self.assertEqual(tuple(found[job_id] for job_id in ids), expected)
        finally:
            scheduler.shutdown(wait=True)

class LiveQueueProgressTests(unittest.TestCase):
    def test_progress_is_bounded_and_only_mutates_running_jobs(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            job_id = scheduler.submit("action", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            payload = {"step_id": "step-1", "step_type": "delay", "step_name": "Waiting", "state": "running",
                       "action_id": "action", "depth": 0, "step_started_at_monotonic": time.monotonic(),
                       "error": None}
            self.assertTrue(scheduler.update_progress(job_id, payload))
            failed_payload = {**payload, "state": "failed", "error": "Sub-action configuration is invalid."}
            self.assertTrue(scheduler.update_progress(job_id, failed_payload))
            oversized_error = {**failed_payload, "error": "x" * 500}
            self.assertTrue(scheduler.update_progress(job_id, oversized_error))
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertEqual(job["progress"]["step_id"], payload["step_id"])
            self.assertEqual(len(job["progress"]["error"]), 240)
            self.assertGreaterEqual(job["progress"]["step_elapsed_seconds"], 0)
            self.assertGreaterEqual(job["progress"]["update_age_seconds"], 0)
            self.assertGreaterEqual(job["elapsed_seconds"], 0)
            self.assertFalse(scheduler.update_progress(job_id, {**payload, "config": "secret"}))
            release.set()
        finally:
            release.set()
            scheduler.shutdown(wait=True)

    def test_progress_rejects_action_id_that_does_not_match_job(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            job_id = scheduler.submit("actual-action", lambda _cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            payload = {
                "step_id": "step-1",
                "step_type": "action",
                "step_name": "Example",
                "state": "running",
                "action_id": "different-action",
                "depth": 0,
                "step_started_at_monotonic": time.monotonic(),
            }
            self.assertFalse(scheduler.update_progress(job_id, payload))
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertIsNone(job["progress"])
        finally:
            release.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_progress_rejects_invalid_depth_and_clock(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            job_id = scheduler.submit("action", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            payload = {"step_id": "s", "step_type": "x", "step_name": "", "state": "running",
                       "action_id": "a", "depth": 99, "step_started_at_monotonic": time.monotonic()}
            self.assertFalse(scheduler.update_progress(job_id, payload))
        finally:
            release.set()
            scheduler.shutdown(wait=True)

class QueueShutdownLifecycleDiagnosticsTests(unittest.TestCase):
    def test_noncooperative_worker_is_reported_after_bounded_shutdown_timeout(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            job_id = scheduler.submit("slow-action", lambda cancel: (started.set(), release.wait(3)))
            self.assertTrue(started.wait(1))
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=0.01)
            lifecycle = scheduler.lifecycle_snapshot()
            self.assertTrue(lifecycle["stopping"])
            self.assertTrue(lifecycle["shutdown_incomplete"])
            self.assertTrue(lifecycle["last_shutdown_wait_timed_out"])
            self.assertEqual(lifecycle["running_jobs"], 1)
            self.assertGreater(lifecycle["workers_alive"], 0)
            job = next(item for item in scheduler.snapshot()["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "running")
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
        lifecycle = scheduler.lifecycle_snapshot()
        self.assertFalse(lifecycle["shutdown_incomplete"])
        self.assertEqual(lifecycle["workers_alive"], 0)
        self.assertFalse(lifecycle["last_shutdown_wait_timed_out"])

    def test_pending_jobs_are_cancelled_even_when_running_worker_times_out(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            running_id = scheduler.submit("running", lambda cancel: (started.set(), release.wait(3)))
            self.assertTrue(started.wait(1))
            scheduler.configure("paused", capacity=2, workers=1)
            scheduler.pause("paused")
            pending_id = scheduler.submit("pending", lambda cancel: None, queue_id="paused")
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=0.01)
            jobs = {item["id"]: item for item in scheduler.snapshot(include_completed=True)["jobs"]}
            self.assertEqual(jobs[running_id]["status"], "running")
            self.assertEqual(jobs[pending_id]["status"], "cancelled")
            self.assertEqual(scheduler.lifecycle_snapshot()["pending_jobs"], 0)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

class QueueFairSchedulingTests(unittest.TestCase):
    def test_repeated_action_submissions_do_not_starve_other_actions_in_same_queue(self):
        scheduler = ActionQueueScheduler(default_capacity=100, default_workers=8)
        started = {"noisy": 0, "other": 0}
        lock = threading.Lock()
        release = threading.Event()
        other_started = threading.Event()
        def runner(label):
            def run(cancel):
                with lock:
                    started[label] += 1
                    if label == "other":
                        other_started.set()
                release.wait(2)
            return run
        try:
            scheduler.pause("default")
            for _ in range(20):
                scheduler.submit("noisy-action", runner("noisy"), allow_concurrent=True)
            scheduler.submit("other-action", runner("other"), allow_concurrent=True)
            scheduler.resume("default")
            self.assertTrue(other_started.wait(1), "repeated submissions starved another action")
            with lock:
                self.assertLess(started["noisy"], 8)
                self.assertEqual(started["other"], 1)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=3)
    def test_busy_default_queue_does_not_starve_later_queue(self):
        scheduler = ActionQueueScheduler(default_capacity=100, default_workers=8)
        started = {"default": 0, "later": 0}
        lock = threading.Lock()
        release = threading.Event()
        later_started = threading.Event()
        def runner(label):
            def run(cancel):
                with lock:
                    started[label] += 1
                    if label == "later":
                        later_started.set()
                release.wait(2)
            return run
        try:
            scheduler.configure("later", capacity=100, workers=8)
            scheduler.pause("default")
            scheduler.pause("later")
            for _ in range(20):
                scheduler.submit("default-action", runner("default"), queue_id="default", allow_concurrent=True)
            scheduler.submit("later-action", runner("later"), queue_id="later", allow_concurrent=True)
            scheduler.resume("default")
            scheduler.resume("later")
            self.assertTrue(later_started.wait(1), "later queue was starved by the busy default queue")
            with lock:
                self.assertLess(started["default"], 8, "all workers were consumed by the first queue before later queue ran")
                self.assertEqual(started["later"], 1)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=3)


class QueueFailureIsolationTests(unittest.TestCase):
    def test_failed_timed_out_and_cancelled_jobs_do_not_poison_queue(self):
        from types import SimpleNamespace
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=1)
        completed = threading.Event()
        try:
            scheduler.pause()
            failed_id = scheduler.submit("failing-action", lambda cancel: (_ for _ in ()).throw(RuntimeError("boom")))
            timed_out_id = scheduler.submit("slow-action", lambda cancel: SimpleNamespace(status="timed_out"))
            cancelled_id = scheduler.submit("cancel-action", lambda cancel: None)
            good_id = scheduler.submit("healthy-action", lambda cancel: completed.set())
            self.assertTrue(scheduler.cancel(cancelled_id))
            scheduler.resume()
            self.assertTrue(completed.wait(2))
            # The runner signals from inside the callable, just before the
            # worker commits its terminal state. Wait for scheduler finalization
            # rather than treating the callable's event as a completion signal.
            deadline = time.monotonic() + 2
            jobs = {}
            while time.monotonic() < deadline:
                jobs = {
                    item["id"]: item
                    for item in scheduler.snapshot(include_completed=True)["jobs"]
                }
                if jobs.get(good_id, {}).get("status") == "completed":
                    break
                time.sleep(0.005)
            self.assertEqual(jobs[failed_id]["status"], "failed")
            self.assertEqual(jobs[timed_out_id]["status"], "timed_out")
            self.assertEqual(jobs[cancelled_id]["status"], "cancelled")
            self.assertEqual(jobs[good_id]["status"], "completed")
            self.assertEqual(scheduler.snapshot()["queues"][0]["running"], 0)
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_running_cancellation_releases_worker_for_unrelated_action(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=1)
        first_started, other_started = threading.Event(), threading.Event()
        def cooperative(cancel):
            first_started.set()
            cancel.wait(2)
        try:
            scheduler.pause()
            first_id = scheduler.submit("cancel-me", cooperative)
            other_id = scheduler.submit("unrelated", lambda cancel: other_started.set())
            scheduler.resume()
            self.assertTrue(first_started.wait(1))
            self.assertTrue(scheduler.cancel(first_id))
            self.assertTrue(other_started.wait(1), "unrelated job did not run after cancellation")
            jobs = {item["id"]: item for item in scheduler.snapshot(include_completed=True)["jobs"]}
            self.assertEqual(jobs[first_id]["status"], "cancelled")
            self.assertEqual(jobs[other_id]["status"], "completed")
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_action_queue_share_and_worker_share_limit_noisy_concurrent_action(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=4)
        release = threading.Event()
        noisy_started = []
        other_started = threading.Event()
        lock = threading.Lock()
        def noisy(cancel):
            with lock:
                noisy_started.append(True)
            release.wait(2)
        def other(cancel):
            other_started.set()
            release.wait(2)
        try:
            scheduler.pause()
            scheduler.submit("noisy", noisy, allow_concurrent=True)
            scheduler.submit("noisy", noisy, allow_concurrent=True)
            with self.assertRaises(QueueFullError):
                scheduler.submit("noisy", noisy, allow_concurrent=True)
            scheduler.submit("healthy", other, allow_concurrent=True)
            scheduler.resume()
            self.assertTrue(other_started.wait(1), "noisy action occupied every worker slot")
            with lock:
                self.assertLessEqual(len(noisy_started), 2)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=3)

class QueueShareConfigurationTests(unittest.TestCase):
    def test_per_action_capacity_and_worker_shares_are_configurable_and_visible(self):
        scheduler = ActionQueueScheduler(default_capacity=10, default_workers=4)
        try:
            scheduler.configure(
                "balanced", capacity=20, workers=8,
                action_capacity_percent=40, action_worker_percent=25,
            )
            queue = next(item for item in scheduler.snapshot()["queues"] if item["id"] == "balanced")
            self.assertEqual(queue["action_capacity_percent"], 40)
            self.assertEqual(queue["action_worker_percent"], 25)
            scheduler.pause("balanced")
            for _ in range(8):
                scheduler.submit("noisy", lambda cancel: None, queue_id="balanced", allow_concurrent=True)
            with self.assertRaises(QueueFullError):
                scheduler.submit("noisy", lambda cancel: None, queue_id="balanced", allow_concurrent=True)
            scheduler.resume("balanced")
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_share_percentages_reject_bool_zero_and_values_over_one_hundred(self):
        scheduler = ActionQueueScheduler()
        try:
            for field in ("action_capacity_percent", "action_worker_percent"):
                for value in (True, False, 0, 101, "50", 1.5):
                    kwargs = {field: value}
                    with self.subTest(field=field, value=value):
                        with self.assertRaises(ValueError):
                            scheduler.configure("invalid", **kwargs)
        finally:
            scheduler.shutdown(wait=True)

    def test_queue_share_policy_cannot_change_while_jobs_are_active(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            scheduler.submit("active", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            with self.assertRaises(QueueSchedulerError):
                scheduler.configure("default", capacity=8, workers=1, action_capacity_percent=50)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)


class ConfirmedFailureRetryTests(unittest.TestCase):
    def test_failed_job_can_be_retried_only_with_explicit_confirmation(self):
        from action_queue import QueueSchedulerError
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=1)
        calls = []
        try:
            def runner(cancel):
                calls.append(len(calls) + 1)
                if len(calls) == 1:
                    raise RuntimeError("first attempt failed")
            original_id = scheduler.submit(
                "retryable-action", runner, source_event_type="channel.chat.message",
            )
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                jobs = {job["id"]: job for job in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(original_id, {}).get("status") == "failed":
                    break
                time.sleep(0.01)
            self.assertEqual(jobs[original_id]["status"], "failed")
            with self.assertRaises(ValueError):
                scheduler.retry_failed(original_id)
            retry_id = scheduler.retry_failed(original_id, confirmed=True)
            self.assertNotEqual(retry_id, original_id)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                jobs = {job["id"]: job for job in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(retry_id, {}).get("status") == "completed":
                    break
                time.sleep(0.01)
            self.assertEqual(jobs[original_id]["status"], "failed")
            self.assertEqual(jobs[retry_id]["status"], "completed")
            self.assertEqual(jobs[retry_id]["source_event_type"], "channel.chat.message")
            self.assertEqual(calls, [1, 2])
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_running_cancelled_and_successful_jobs_cannot_be_retried(self):
        from action_queue import QueueSchedulerError
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=1)
        started, release = threading.Event(), threading.Event()
        try:
            running_id = scheduler.submit("running", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            with self.assertRaises(QueueSchedulerError):
                scheduler.retry_failed(running_id, confirmed=True)
            release.set()
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                running = {job["id"]: job for job in scheduler.snapshot(include_completed=True)["jobs"]}
                if running.get(running_id, {}).get("status") == "completed":
                    break
                time.sleep(0.01)
            with self.assertRaises(QueueSchedulerError):
                scheduler.retry_failed(running_id, confirmed=True)
        finally:
            release.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)


class DurableInvocationSchedulerIntegrationTests(unittest.TestCase):
    def test_shutdown_cancellation_overrides_late_success_in_durable_journal(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from action_invocation_journal import ActionInvocationJournal

        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            scheduler = ActionQueueScheduler(
                default_capacity=2, default_workers=1, invocation_journal=journal,
            )
            started = threading.Event()
            release = threading.Event()

            def runner(_cancel):
                started.set()
                release.wait(2)
                return SimpleNamespace(status="completed")

            try:
                job_id = scheduler.submit("shutdown-cancelled-action", runner)
                self.assertTrue(started.wait(1))
                scheduler.shutdown(cancel_pending=True, wait=False)
                self.assertTrue(scheduler._jobs[job_id].cancellation.is_set())
                release.set()

                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
                job = next(
                    item for item in scheduler.snapshot(include_completed=True)["jobs"]
                    if item["id"] == job_id
                )
                self.assertEqual(job["status"], "cancelled")
                records = {item["job_id"]: item for item in journal.snapshot()["records"]}
                self.assertEqual(records[job_id]["status"], "cancelled")
                self.assertTrue(scheduler.is_stopped)
            finally:
                release.set()
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_running_cancellation_overrides_success_result_in_durable_journal(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from action_invocation_journal import ActionInvocationJournal

        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            scheduler = ActionQueueScheduler(
                default_capacity=2, default_workers=1, invocation_journal=journal,
            )
            started = threading.Event()
            release = threading.Event()

            def runner(_cancel):
                started.set()
                release.wait(2)
                # Even a runner that returns success after cancellation must
                # not turn the accepted cancellation into a completed job.
                return SimpleNamespace(status="completed")

            try:
                job_id = scheduler.submit("cancelled-durable-action", runner)
                self.assertTrue(started.wait(1))
                self.assertTrue(scheduler.cancel(job_id))
                release.set()

                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next(
                        (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                         if item["id"] == job_id),
                        None,
                    )
                    if job and job["status"] in {"completed", "cancelled", "failed"}:
                        break
                    time.sleep(0.01)

                self.assertIsNotNone(job)
                self.assertEqual(job["status"], "cancelled")
                records = {item["job_id"]: item for item in journal.snapshot()["records"]}
                self.assertEqual(records[job_id]["status"], "cancelled")
            finally:
                release.set()
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_scheduler_persists_pending_running_and_terminal_states(self):
        import tempfile
        from pathlib import Path
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            scheduler = ActionQueueScheduler(invocation_journal=journal)
            finished = threading.Event()
            try:
                job_id = scheduler.submit("durable-action", lambda cancel: finished.set())
                self.assertTrue(finished.wait(2))
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    records = {r["job_id"]: r for r in journal.snapshot()["records"]}
                    if records.get(job_id, {}).get("status") == "completed":
                        break
                    time.sleep(0.01)
                self.assertEqual(records[job_id]["status"], "completed")
                self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_enabled"])
                self.assertFalse(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            finally:
                scheduler.shutdown(wait=True, timeout=2)

    def test_journal_start_failure_prevents_runner_side_effect(self):
        class BrokenJournal:
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "pending":
                    return
                if status == "running":
                    raise OSError("disk unavailable")
        scheduler = ActionQueueScheduler(invocation_journal=BrokenJournal())
        called = threading.Event()
        try:
            job_id = scheduler.submit("must-not-run", lambda cancel: called.set())
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                jobs = {j["id"]: j for j in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(job_id, {}).get("status") == "failed":
                    break
                time.sleep(0.01)
            self.assertFalse(called.is_set())
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
        finally:
            scheduler.shutdown(wait=True, timeout=2)


    def test_unavailable_journal_fails_closed_at_admission(self):
        from action_invocation_journal import UnavailableActionInvocationJournal
        scheduler = ActionQueueScheduler(invocation_journal=UnavailableActionInvocationJournal())
        called = threading.Event()
        try:
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            with self.assertRaises(OSError):
                scheduler.submit("must-not-enter-queue", lambda cancel: called.set())
            self.assertFalse(called.is_set())
            self.assertEqual(scheduler.snapshot()["queues"][0]["pending"], 0)
        finally:
            scheduler.shutdown(wait=True, timeout=2)


class GracefulDrainJournalTests(unittest.TestCase):
    def test_graceful_drain_does_not_cancel_running_invocations(self):
        import tempfile
        from pathlib import Path
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1, invocation_journal=journal)
            started, release = threading.Event(), threading.Event()
            observed_cancel_states = []
            def active_runner(cancel):
                started.set()
                release.wait(2)
                observed_cancel_states.append(cancel.is_set())
            def pending_runner(cancel):
                observed_cancel_states.append(cancel.is_set())
            try:
                running_id = scheduler.submit("running-drain", active_runner)
                self.assertTrue(started.wait(1))
                pending_id = scheduler.submit("pending-drain", pending_runner)
                scheduler.shutdown(cancel_pending=False, wait=False)
                self.assertFalse(scheduler._jobs[running_id].cancellation.is_set())
                release.set()
                scheduler.shutdown(cancel_pending=False, wait=True, timeout=2)
                self.assertEqual(observed_cancel_states, [False, False])
                records = {item["job_id"]: item for item in journal.snapshot()["records"]}
                self.assertEqual(records[running_id]["status"], "completed")
                self.assertEqual(records[pending_id]["status"], "completed")
                self.assertTrue(scheduler.is_stopped)
            finally:
                release.set()
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)


class JournalRecoveryRestartDiagnosticsTests(unittest.TestCase):
    def test_unavailable_journal_requires_scheduler_restart_for_recovery(self):
        scheduler = ActionQueueScheduler(invocation_journal=UnavailableActionInvocationJournal())
        try:
            snapshot = scheduler.lifecycle_snapshot()
            self.assertTrue(snapshot["invocation_journal_enabled"])
            self.assertTrue(snapshot["invocation_journal_degraded"])
            self.assertTrue(snapshot["invocation_journal_recovery_requires_restart"])
            with self.assertRaises(OSError):
                scheduler.submit("action-a", lambda cancel: None)
        finally:
            scheduler.shutdown(wait=True)

    def test_shutdown_attempts_every_pending_cancellation_after_journal_failures(self):
        class BatchCancellationFailingJournal:
            unavailable = False

            def __init__(self):
                self.records = []
                self.failed_cancellations = []

            def record(self, job_id, action_id, queue_id, status, **kwargs):
                self.records.append((job_id, action_id, queue_id, status))
                if status == "cancelled":
                    self.failed_cancellations.append(job_id)
                    raise OSError("batch cancellation journal write failed")
                return {"job_id": job_id, "status": status}

        journal = BatchCancellationFailingJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=5, default_workers=1, invocation_journal=journal,
        )
        running_started = threading.Event()
        release_running = threading.Event()
        pending_ids = []
        try:
            running_id = scheduler.submit(
                "batch-blocker",
                lambda _cancel: (running_started.set(), release_running.wait(2)),
            )
            self.assertTrue(running_started.wait(1))
            for index in range(3):
                pending_ids.append(scheduler.submit(
                    f"batch-pending-{index}",
                    lambda _cancel: self.fail(
                        "No queued invocation may run after cancellation shutdown."
                    ),
                ))

            scheduler.shutdown(cancel_pending=True, wait=False)

            self.assertEqual(journal.failed_cancellations, pending_ids)
            jobs = {
                item["id"]: item
                for item in scheduler.snapshot(include_completed=True)["jobs"]
            }
            self.assertEqual(
                [jobs[job_id]["status"] for job_id in pending_ids],
                ["cancelled", "cancelled", "cancelled"],
            )
            self.assertEqual(jobs[running_id]["status"], "running")
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            self.assertTrue(
                scheduler.lifecycle_snapshot()["invocation_journal_recovery_requires_restart"]
            )
            for job_id in pending_ids:
                self.assertEqual(
                    [status for recorded_id, _, _, status in journal.records
                     if recorded_id == job_id],
                    ["pending", "cancelled"],
                )
        finally:
            release_running.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_shutdown_pending_cancellation_journal_failure_marks_recovery_degraded(self):
        class PendingCancellationWriteFailingJournal:
            unavailable = False

            def __init__(self):
                self.records = []
                self.pending_cancel_attempted = threading.Event()

            def record(self, job_id, action_id, queue_id, status, **kwargs):
                self.records.append((job_id, action_id, queue_id, status))
                if status == "cancelled":
                    self.pending_cancel_attempted.set()
                    raise OSError("pending cancellation journal write failed")
                return {"job_id": job_id, "status": status}

        journal = PendingCancellationWriteFailingJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=4, default_workers=1, invocation_journal=journal,
        )
        running_started = threading.Event()
        release_running = threading.Event()
        try:
            running_id = scheduler.submit(
                "blocking-action",
                lambda _cancel: (running_started.set(), release_running.wait(2)),
            )
            self.assertTrue(running_started.wait(1))
            pending_id = scheduler.submit("pending-action", lambda _cancel: self.fail(
                "A pending invocation must never run after cancellation shutdown."
            ))

            scheduler.shutdown(cancel_pending=True, wait=False)
            self.assertTrue(journal.pending_cancel_attempted.wait(1))

            jobs = {
                item["id"]: item
                for item in scheduler.snapshot(include_completed=True)["jobs"]
            }
            self.assertEqual(jobs[pending_id]["status"], "cancelled")
            self.assertEqual(jobs[running_id]["status"], "running")
            lifecycle = scheduler.lifecycle_snapshot()
            self.assertTrue(lifecycle["invocation_journal_degraded"])
            self.assertTrue(lifecycle["invocation_journal_recovery_requires_restart"])
            self.assertEqual(
                [entry for entry in journal.records if entry[0] == pending_id],
                [
                    (pending_id, "pending-action", "default", "pending"),
                    (pending_id, "pending-action", "default", "cancelled"),
                ],
            )
        finally:
            release_running.set()
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_terminal_journal_write_failure_degrades_scheduler_and_blocks_new_work(self):
        class TerminalWriteFailingJournal:
            unavailable = False

            def __init__(self):
                self.records = []
                self.terminal_attempted = threading.Event()

            def record(self, job_id, action_id, queue_id, status, **kwargs):
                self.records.append((job_id, action_id, queue_id, status))
                if status in {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled"}:
                    self.terminal_attempted.set()
                    raise OSError("terminal journal write failed")
                return {"job_id": job_id, "status": status}

        journal = TerminalWriteFailingJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=2, default_workers=1, invocation_journal=journal,
        )
        ran = threading.Event()
        second_runner_ran = threading.Event()
        try:
            job_id = scheduler.submit("terminal-write-failure", lambda _cancel: ran.set())
            self.assertTrue(ran.wait(1))
            self.assertTrue(journal.terminal_attempted.wait(1))

            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                if scheduler.lifecycle_snapshot()["invocation_journal_degraded"]:
                    break
                time.sleep(0.01)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])

            deadline = time.monotonic() + 1
            job = None
            while time.monotonic() < deadline:
                job = next(
                    (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                     if item["id"] == job_id),
                    None,
                )
                if job and job["status"] == "completed":
                    break
                time.sleep(0.01)

            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "completed")
            lifecycle = scheduler.lifecycle_snapshot()
            self.assertTrue(lifecycle["invocation_journal_degraded"])
            self.assertTrue(lifecycle["invocation_journal_recovery_requires_restart"])
            with self.assertRaisesRegex(OSError, "journal is degraded"):
                scheduler.submit("must-remain-blocked", lambda _cancel: second_runner_ran.set())
            self.assertFalse(second_runner_ran.is_set())
            self.assertEqual(
                [status for _, _, _, status in journal.records],
                ["pending", "running", "completed"],
            )
        finally:
            scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_journal_recovery_restart_flag_is_sticky_after_write_failure(self):
        class FailingJournal:
            unavailable = False
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                raise OSError("write failed")
        scheduler = ActionQueueScheduler(invocation_journal=FailingJournal())
        try:
            with self.assertRaises(OSError):
                scheduler.submit("action-a", lambda cancel: None)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_recovery_requires_restart"])
        finally:
            scheduler.shutdown(wait=True)


class ShutdownCancellationJournalBoundaryTests(unittest.TestCase):
    def test_shutdown_publishes_pending_cancellation_after_journal(self):
        class BlockingShutdownJournal:
            unavailable = False
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()
                self.lock_was_free = False
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "cancelled":
                    # Check ownership by this shutdown thread, not global
                    # lock availability: the worker may briefly contend for it.
                    self.lock_was_free = not scheduler._condition._is_owned()
                    self.entered.set()
                    self.release.wait(2)
                return {"job_id": job_id, "status": status}

        journal = BlockingShutdownJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1, invocation_journal=journal)
        scheduler.pause()
        job_id = scheduler.submit("shutdown-cancel", lambda _cancel: self.fail("cancelled job ran"))
        outcome = []
        thread = threading.Thread(target=lambda: outcome.append(scheduler.shutdown(wait=False, timeout=1)))
        try:
            thread.start()
            self.assertTrue(journal.entered.wait(1))
            self.assertTrue(journal.lock_was_free)
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "finalizing")
            self.assertIsNone(job["finished_at_monotonic"])
            journal.release.set()
            thread.join(1)
            self.assertFalse(thread.is_alive())
            self.assertEqual(len(outcome), 1)
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "cancelled")
            self.assertIsInstance(job["finished_at_monotonic"], (int, float))
        finally:
            journal.release.set()
            scheduler.shutdown(wait=True, timeout=2)


class PendingCancellationJournalBoundaryTests(unittest.TestCase):
    def test_pending_cancel_is_finalizing_until_journal_commit(self):
        class BlockingCancelJournal:
            unavailable = False
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "cancelled":
                    self.entered.set()
                    self.release.wait(2)
                return {"job_id": job_id, "status": status}

        journal = BlockingCancelJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1, invocation_journal=journal)
        scheduler.pause()
        try:
            job_id = scheduler.submit("pending-cancel", lambda _cancel: self.fail("cancelled job ran"))
            outcome = []
            thread = threading.Thread(target=lambda: outcome.append(scheduler.cancel(job_id)))
            thread.start()
            self.assertTrue(journal.entered.wait(1))
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "finalizing")
            self.assertIsNone(job["finished_at_monotonic"])
            self.assertFalse(scheduler.cancel(job_id))
            with self.assertRaises(QueueSchedulerError):
                scheduler.configure("default", capacity=8, workers=2)
            with self.assertRaises(QueueSchedulerError):
                scheduler.configure_many([{
                    "id": "default", "capacity": 8, "workers": 2,
                    "action_capacity_percent": 25, "action_worker_percent": 50,
                }])
            journal.release.set()
            thread.join(1)
            self.assertFalse(thread.is_alive())
            self.assertEqual(outcome, [True])
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "cancelled")
            self.assertIsInstance(job["finished_at_monotonic"], (int, float))
        finally:
            journal.release.set()
            scheduler.shutdown(wait=True, timeout=2)


class QueueFinalizingConcurrencyTests(unittest.TestCase):
    def test_finalizing_concurrent_action_still_consumes_action_worker_slot(self):
        class BlockingTerminalJournal:
            unavailable = False
            def __init__(self):
                self.first_terminal = threading.Event()
                self.release_first = threading.Event()
                self.blocked_first_completion = False
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "completed" and not self.blocked_first_completion:
                    self.blocked_first_completion = True
                    self.first_terminal.set()
                    self.release_first.wait(2)
                return {"job_id": job_id, "status": status}

        journal = BlockingTerminalJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=4, default_workers=2, invocation_journal=journal,
        )
        # The test targets worker-slot accounting, not the default reserved
        # per-action capacity share.
        scheduler.configure(
            "default", capacity=4, workers=2,
            action_capacity_percent=100, action_worker_percent=50,
        )
        first_ran = threading.Event()
        second_ran = threading.Event()
        first_id = [None]
        try:
            first_id[0] = scheduler.submit(
                "shared-action", lambda _cancel: first_ran.set(), allow_concurrent=True,
            )
            self.assertTrue(first_ran.wait(1))
            self.assertTrue(journal.first_terminal.wait(1))
            second_id = scheduler.submit(
                "shared-action", lambda _cancel: second_ran.set(), allow_concurrent=True,
            )
            time.sleep(0.05)
            self.assertFalse(second_ran.is_set())
            journal.release_first.set()
            self.assertTrue(second_ran.wait(1))
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                jobs = {job["id"]: job for job in scheduler.snapshot(include_completed=True)["jobs"]}
                if jobs.get(second_id, {}).get("status") == "completed":
                    break
                time.sleep(0.005)
            self.assertEqual(jobs[first_id[0]]["status"], "completed")
            self.assertEqual(jobs[second_id]["status"], "completed")
        finally:
            journal.release_first.set()
            scheduler.shutdown(wait=True, timeout=2)


class QueueTerminalJournalBoundaryTests(unittest.TestCase):
    def test_terminal_status_is_not_published_before_journal_commit(self):
        class BlockingTerminalJournal:
            unavailable = False
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status == "completed":
                    self.entered.set()
                    self.release.wait(2)
                return {"job_id": job_id, "status": status}

        journal = BlockingTerminalJournal()
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1, invocation_journal=journal)
        ran = threading.Event()
        try:
            job_id = scheduler.submit("terminal-boundary", lambda _cancel: ran.set())
            self.assertTrue(ran.wait(1))
            self.assertTrue(journal.entered.wait(1))
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "finalizing")
            self.assertIsNone(job["finished_at_monotonic"])
            self.assertFalse(scheduler.cancel(job_id))
            journal.release.set()
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
                if job["status"] == "completed":
                    break
                time.sleep(0.005)
            self.assertEqual(job["status"], "completed")
            self.assertIsInstance(job["finished_at_monotonic"], (int, float))
        finally:
            journal.release.set()
            scheduler.shutdown(wait=True, timeout=2)


class QueueTerminalSnapshotConsistencyTests(unittest.TestCase):
    def test_terminal_job_snapshot_includes_finished_timestamp(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        completed = threading.Event()
        try:
            job_id = scheduler.submit("terminal-snapshot", lambda _cancel: completed.set())
            self.assertTrue(completed.wait(1))
            deadline = time.monotonic() + 1
            job = None
            while time.monotonic() < deadline:
                job = next(
                    (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                     if item["id"] == job_id),
                    None,
                )
                if job and job["status"] == "completed":
                    break
                time.sleep(0.005)
            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "completed")
            self.assertIsInstance(job["finished_at_monotonic"], (int, float))
            self.assertGreaterEqual(job["finished_at_monotonic"], job["started_at_monotonic"])
        finally:
            scheduler.shutdown(wait=True, timeout=2)


class QueueBulkControlTests(unittest.TestCase):
    def test_pause_and_resume_all_queues(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        try:
            scheduler.configure("secondary", capacity=4, workers=1)
            scheduler.pause("all")
            states = {item["id"]: item["paused"] for item in scheduler.snapshot()["queues"]}
            self.assertEqual(states, {"default": True, "secondary": True})
            scheduler.resume("all")
            states = {item["id"]: item["paused"] for item in scheduler.snapshot()["queues"]}
            self.assertEqual(states, {"default": False, "secondary": False})
        finally:
            scheduler.shutdown(wait=True)

    def test_clear_pending_cancels_only_selected_queue_and_preserves_running_jobs(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        started = threading.Event()
        release = threading.Event()
        try:
            scheduler.configure("secondary", capacity=4, workers=1)
            # Keep the secondary job queued so this test isolates bulk cancellation
            # rather than racing the independent secondary worker.
            scheduler.pause("secondary")
            running_id = scheduler.submit("running", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            pending_default = scheduler.submit("pending-default", lambda cancel: None)
            pending_secondary = scheduler.submit("pending-secondary", lambda cancel: None, queue_id="secondary")
            self.assertEqual(scheduler.clear_pending("secondary"), 1)
            statuses = {job["id"]: job["status"] for job in scheduler.snapshot(include_completed=True)["jobs"]}
            self.assertEqual(statuses[running_id], "running")
            self.assertEqual(statuses[pending_default], "pending")
            self.assertEqual(statuses[pending_secondary], "cancelled")
        finally:
            release.set()
            scheduler.shutdown(wait=True)

    def test_clear_all_cancels_pending_jobs_and_keeps_running_jobs(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        started = threading.Event()
        release = threading.Event()
        try:
            scheduler.submit("running", lambda cancel: (started.set(), release.wait(2)))
            self.assertTrue(started.wait(1))
            pending = scheduler.submit("pending", lambda cancel: None)
            self.assertEqual(scheduler.clear_pending("all"), 1)
            statuses = {job["id"]: job["status"] for job in scheduler.snapshot(include_completed=True)["jobs"]}
            self.assertEqual(statuses[pending], "cancelled")
            self.assertEqual(statuses[next(job["id"] for job in scheduler.snapshot(include_completed=True)["jobs"] if job["action_id"] == "running")], "running")
        finally:
            release.set()
            scheduler.shutdown(wait=True)


class ClearPendingJournalResponsivenessTests(unittest.TestCase):
    def test_clear_pending_does_not_hold_scheduler_lock_during_journal_io(self):
        class BlockingJournal:
            unavailable = False
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()
            def record(self, job_id, action_id, queue_id, status, **kwargs):
                if status != "cancelled":
                    return
                self.entered.set()
                if not self.release.wait(2):
                    raise TimeoutError("journal test synchronization timed out")

        journal = BlockingJournal()
        scheduler = ActionQueueScheduler(invocation_journal=journal)
        try:
            # Pause before submission so the worker cannot race the test setup.
            scheduler.pause()
            job_id = scheduler.submit("pending", lambda cancel: None)
            result = []
            clearer = threading.Thread(target=lambda: result.append(scheduler.clear_pending()))
            clearer.start()
            self.assertTrue(journal.entered.wait(1))
            # This read must complete while the durable cancellation write is blocked.
            snapshot = scheduler.snapshot(include_completed=True)
            status = next(job["status"] for job in snapshot["jobs"] if job["id"] == job_id)
            self.assertEqual(status, "finalizing")
            self.assertTrue(clearer.is_alive())
            journal.release.set()
            clearer.join(1)
            self.assertFalse(clearer.is_alive())
            self.assertEqual(result, [1])
            final = next(job["status"] for job in scheduler.snapshot(include_completed=True)["jobs"]
                         if job["id"] == job_id)
            self.assertEqual(final, "cancelled")
        finally:
            journal.release.set()
            scheduler.shutdown(wait=True)
