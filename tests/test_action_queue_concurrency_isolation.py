from __future__ import annotations

import threading
import time
import unittest

from action_queue import ActionQueueScheduler


class ActionConcurrencyIsolationTests(unittest.TestCase):
    def _wait_for_status(self, scheduler, job_id, status, timeout=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = next(
                (item for item in scheduler.snapshot(include_completed=True)["jobs"]
                 if item["id"] == job_id),
                None,
            )
            if job is not None and job["status"] == status:
                return job
            time.sleep(0.01)
        self.fail(f"job {job_id} did not reach {status!r}")

    def test_serial_invocation_waits_for_concurrent_invocation(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=3)
        concurrent_started = threading.Event()
        release_concurrent = threading.Event()
        serial_started = threading.Event()

        def concurrent_runner(_cancel):
            concurrent_started.set()
            release_concurrent.wait(2)

        try:
            concurrent_id = scheduler.submit(
                "same-action", concurrent_runner, allow_concurrent=True,
            )
            self.assertTrue(concurrent_started.wait(1))
            serial_id = scheduler.submit(
                "same-action", lambda _cancel: serial_started.set(),
            )

            time.sleep(0.1)
            self.assertFalse(serial_started.is_set())
            self.assertEqual(
                next(item for item in scheduler.snapshot()["jobs"]
                     if item["id"] == serial_id)["status"],
                "pending",
            )

            release_concurrent.set()
            self.assertTrue(serial_started.wait(1))
            self._wait_for_status(scheduler, concurrent_id, "completed")
            self._wait_for_status(scheduler, serial_id, "completed")
        finally:
            release_concurrent.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_concurrent_invocation_waits_for_serial_invocation_across_queues(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=2)
        scheduler.configure("secondary", capacity=8, workers=2, action_worker_percent=100)
        serial_started = threading.Event()
        release_serial = threading.Event()
        concurrent_started = threading.Event()

        def serial_runner(_cancel):
            serial_started.set()
            release_serial.wait(2)

        try:
            serial_id = scheduler.submit("same-action", serial_runner)
            self.assertTrue(serial_started.wait(1))
            concurrent_id = scheduler.submit(
                "same-action",
                lambda _cancel: concurrent_started.set(),
                queue_id="secondary",
                allow_concurrent=True,
            )

            time.sleep(0.1)
            self.assertFalse(concurrent_started.is_set())
            self.assertEqual(
                next(item for item in scheduler.snapshot()["jobs"]
                     if item["id"] == concurrent_id)["status"],
                "pending",
            )

            release_serial.set()
            self.assertTrue(concurrent_started.wait(1))
            self._wait_for_status(scheduler, serial_id, "completed")
            self._wait_for_status(scheduler, concurrent_id, "completed")
        finally:
            release_serial.set()
            scheduler.shutdown(wait=True, timeout=2)

    def test_serial_invocation_waits_for_concurrent_invocation_across_queues(self):
        scheduler = ActionQueueScheduler(default_capacity=8, default_workers=2)
        scheduler.configure("secondary", capacity=8, workers=2, action_worker_percent=100)
        concurrent_started = threading.Event()
        release_concurrent = threading.Event()
        serial_started = threading.Event()

        def concurrent_runner(_cancel):
            concurrent_started.set()
            release_concurrent.wait(2)

        try:
            concurrent_id = scheduler.submit(
                "same-action", concurrent_runner, allow_concurrent=True,
            )
            self.assertTrue(concurrent_started.wait(1))
            serial_id = scheduler.submit(
                "same-action",
                lambda _cancel: serial_started.set(),
                queue_id="secondary",
            )

            time.sleep(0.1)
            self.assertFalse(serial_started.is_set())
            self.assertEqual(
                next(item for item in scheduler.snapshot()["jobs"]
                     if item["id"] == serial_id)["status"],
                "pending",
            )

            release_concurrent.set()
            self.assertTrue(serial_started.wait(1))
            self._wait_for_status(scheduler, concurrent_id, "completed")
            self._wait_for_status(scheduler, serial_id, "completed")
        finally:
            release_concurrent.set()
            scheduler.shutdown(wait=True, timeout=2)


if __name__ == "__main__":
    unittest.main()
