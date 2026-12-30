from __future__ import annotations

import time
import threading
import unittest

from action_queue import ActionQueueScheduler


class QueueWorkerIsolationTests(unittest.TestCase):
    def test_base_exception_from_runner_does_not_kill_worker_or_strand_jobs(self):
        scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)
        completed = threading.Event()

        def terminate_worker(_cancel):
            raise SystemExit("runner attempted to terminate its worker")

        try:
            failed_id = scheduler.submit("fatal-runner", terminate_worker)
            deadline = time.monotonic() + 2
            failed = None
            while time.monotonic() < deadline:
                failed = next(
                    (job for job in scheduler.snapshot(include_completed=True)["jobs"]
                     if job["id"] == failed_id),
                    None,
                )
                if failed is not None and failed["status"] == "failed":
                    break
                time.sleep(0.01)

            self.assertIsNotNone(failed)
            self.assertEqual(failed["status"], "failed")
            self.assertEqual(failed["error"], "Action execution did not complete successfully.")
            self.assertEqual(scheduler.lifecycle_snapshot()["workers_alive"], 8)

            next_id = scheduler.submit("after-fatal-runner", lambda _cancel: completed.set())
            self.assertTrue(completed.wait(2))
            next_job = next(
                job for job in scheduler.snapshot(include_completed=True)["jobs"]
                if job["id"] == next_id
            )
            self.assertEqual(next_job["status"], "completed")
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_base_exception_persists_failed_terminal_transition(self):
        class RecordingJournal:
            unavailable = False

            def __init__(self):
                self.states = []

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                self.states.append(state)

        journal = RecordingJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=2,
            default_workers=1,
            invocation_journal=journal,
        )
        failed_id = None
        try:
            def terminate(_cancel):
                raise SystemExit("controlled worker termination")

            failed_id = scheduler.submit("fatal-durable-runner", terminate)
            deadline = time.monotonic() + 2
            job = None
            while time.monotonic() < deadline:
                job = next(
                    (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                     if item["id"] == failed_id),
                    None,
                )
                if job is not None and job["status"] == "failed":
                    break
                time.sleep(0.01)

            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "failed")
            self.assertEqual(journal.states, ["pending", "running", "failed"])
            self.assertFalse(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_fatal_terminal_journal_error_does_not_strand_worker(self):
        class FatalTerminalJournal:
            unavailable = False

            def __init__(self):
                self.states = []

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                self.states.append(state)
                if state == "failed":
                    raise SystemExit("journal backend terminated during terminal write")

        journal = FatalTerminalJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=3,
            default_workers=1,
            invocation_journal=journal,
        )
        completed = threading.Event()
        try:
            # Queue both jobs before the first terminal journal failure degrades
            # admission; already-admitted work must still be drained safely.
            scheduler.pause()
            failed_id = scheduler.submit(
                "journal-fatal-terminal",
                lambda _cancel: (_ for _ in ()).throw(RuntimeError("controlled failure")),
            )
            next_id = scheduler.submit("already-admitted-after-failure", lambda _cancel: completed.set())
            scheduler.resume()
            deadline = time.monotonic() + 2
            failed = None
            while time.monotonic() < deadline:
                failed = next(
                    (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                     if item["id"] == failed_id),
                    None,
                )
                if failed is not None and failed["status"] == "failed":
                    break
                time.sleep(0.01)

            self.assertIsNotNone(failed)
            self.assertEqual(failed["status"], "failed")
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            self.assertEqual(scheduler.lifecycle_snapshot()["workers_alive"], 8)

            self.assertTrue(completed.wait(2))
            next_job = next(
                item for item in scheduler.snapshot(include_completed=True)["jobs"]
                if item["id"] == next_id
            )
            self.assertEqual(next_job["status"], "completed")
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_fatal_running_journal_error_blocks_side_effects_and_admission(self):
        class FatalStartJournal:
            unavailable = False

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                if state == "running":
                    raise SystemExit("journal backend terminated during start write")

        journal = FatalStartJournal()
        scheduler = ActionQueueScheduler(
            default_capacity=2,
            default_workers=1,
            invocation_journal=journal,
        )
        invoked = threading.Event()
        try:
            job_id = scheduler.submit(
                "fatal-start-journal",
                lambda _cancel: invoked.set(),
            )
            deadline = time.monotonic() + 2
            job = None
            while time.monotonic() < deadline:
                job = next(
                    (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                     if item["id"] == job_id),
                    None,
                )
                if job is not None and job["status"] == "failed":
                    break
                time.sleep(0.01)

            self.assertIsNotNone(job)
            self.assertEqual(job["status"], "failed")
            self.assertFalse(invoked.is_set())
            health = scheduler.lifecycle_snapshot()
            self.assertTrue(health["invocation_journal_degraded"])
            self.assertEqual(health["workers_alive"], 8)
            with self.assertRaises(Exception):
                scheduler.submit("must-remain-blocked", lambda _cancel: None)
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_fatal_pending_journal_error_degrades_admission(self):
        class FatalPendingJournal:
            unavailable = False

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                if state == "pending":
                    raise SystemExit("journal backend terminated during admission write")

        scheduler = ActionQueueScheduler(
            default_capacity=2,
            default_workers=1,
            invocation_journal=FatalPendingJournal(),
        )
        invoked = threading.Event()
        try:
            with self.assertRaises(SystemExit):
                scheduler.submit("fatal-pending-journal", lambda _cancel: invoked.set())

            health = scheduler.lifecycle_snapshot()
            self.assertTrue(health["invocation_journal_degraded"])
            self.assertEqual(health["workers_alive"], 8)
            self.assertFalse(invoked.is_set())
            with self.assertRaises(OSError):
                scheduler.submit("blocked-after-fatal-admission", lambda _cancel: invoked.set())
            self.assertFalse(invoked.is_set())
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_fatal_pending_cancel_journal_error_degrades_scheduler(self):
        class FatalCancelJournal:
            unavailable = False

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                if state == "cancelled":
                    raise SystemExit("journal backend terminated during cancel write")

        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1, invocation_journal=FatalCancelJournal())
        invoked = threading.Event()
        try:
            scheduler.pause()
            job_id = scheduler.submit("fatal-cancel-journal", lambda _cancel: invoked.set())
            self.assertTrue(scheduler.cancel(job_id))
            self.assertFalse(invoked.is_set())
            health = scheduler.lifecycle_snapshot()
            self.assertTrue(health["invocation_journal_degraded"])
            job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
            self.assertEqual(job["status"], "cancelled")
            with self.assertRaises(OSError):
                scheduler.submit("blocked-after-cancel-write", lambda _cancel: None)
        finally:
            scheduler.shutdown(wait=True, timeout=2)

    def test_fatal_shutdown_cancel_journal_error_does_not_abort_cleanup(self):
        class FatalShutdownJournal:
            unavailable = False

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                if state == "cancelled":
                    raise SystemExit("journal backend terminated during shutdown write")

        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1, invocation_journal=FatalShutdownJournal())
        invoked = threading.Event()
        scheduler.pause()
        job_id = scheduler.submit("fatal-shutdown-journal", lambda _cancel: invoked.set())
        scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)
        self.assertFalse(invoked.is_set())
        health = scheduler.lifecycle_snapshot()
        self.assertTrue(health["invocation_journal_degraded"])
        self.assertEqual(health["pending_jobs"], 0)
        self.assertEqual(health["running_jobs"], 0)
        job = next(item for item in scheduler.snapshot(include_completed=True)["jobs"] if item["id"] == job_id)
        self.assertEqual(job["status"], "cancelled")

    def test_unavailable_journal_at_startup_requires_restart_and_blocks_admission(self):
        class UnavailableJournal:
            unavailable = True

            def record(self, job_id, action_id, queue_id, state, *, idempotency_key=None):
                raise AssertionError("unavailable journal must never receive writes")

        scheduler = ActionQueueScheduler(
            default_capacity=2,
            default_workers=1,
            invocation_journal=UnavailableJournal(),
        )
        try:
            health = scheduler.lifecycle_snapshot()
            self.assertTrue(health["invocation_journal_enabled"])
            self.assertTrue(health["invocation_journal_degraded"])
            self.assertTrue(health["invocation_journal_recovery_requires_restart"])
            self.assertEqual(health["workers_alive"], 8)
            with self.assertRaises(OSError):
                scheduler.submit("must-wait-for-journal-restart", lambda _cancel: None)
            self.assertEqual(scheduler.snapshot(include_completed=True)["jobs"], [])
        finally:
            scheduler.shutdown(wait=True, timeout=2)
