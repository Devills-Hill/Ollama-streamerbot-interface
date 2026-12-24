from __future__ import annotations

import threading
import unittest

from action_queue import ActionQueueScheduler


class JournalDegradedSynchronizationTests(unittest.TestCase):
    def test_worker_health_publication_waits_for_scheduler_condition(self):
        scheduler = ActionQueueScheduler(default_capacity=2, default_workers=1)
        entered = threading.Event()
        finished = threading.Event()

        def publish():
            entered.set()
            scheduler._mark_journal_degraded()
            finished.set()

        try:
            with scheduler._condition:
                thread = threading.Thread(target=publish)
                thread.start()
                self.assertTrue(entered.wait(1))
                self.assertFalse(finished.wait(0.05))
                self.assertFalse(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            self.assertTrue(finished.wait(1))
            thread.join(1)
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_degraded"])
            self.assertTrue(scheduler.lifecycle_snapshot()["invocation_journal_recovery_requires_restart"])
        finally:
            scheduler.shutdown(wait=True, timeout=2)
