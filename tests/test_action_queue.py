from __future__ import annotations

import threading
import time
import unittest

from action_queue import (
    ActionQueueScheduler, QueueFullError, QueueSchedulerError,
)


class ActionQueueSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.scheduler = ActionQueueScheduler(default_capacity=4, default_workers=1)

    def tearDown(self):
        self.scheduler.shutdown(wait=True)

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
        self.scheduler.configure("parallel", capacity=8, workers=2)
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


if __name__ == "__main__":
    unittest.main()
