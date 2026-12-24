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
            self.assertEqual(failed["error"], "Action execution failed.")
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

            def record(self, job_id, action_id, queue_id, state):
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
