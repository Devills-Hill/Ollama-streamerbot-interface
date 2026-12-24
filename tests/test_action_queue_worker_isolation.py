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
