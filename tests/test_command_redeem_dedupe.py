"""Regression coverage for durable command/redeem delivery claims."""
import json
import tempfile
import threading
import unittest
from pathlib import Path

from command_redeem_dedupe import DurableDispatchDedupeStore


class DurableDispatchDedupeStoreTests(unittest.TestCase):
    def test_claim_survives_store_recreation_without_persisting_raw_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            first = DurableDispatchDedupeStore(path)
            self.assertTrue(first.claim("private-event-id"))
            second = DurableDispatchDedupeStore(path)
            self.assertFalse(second.claim("private-event-id"))
            self.assertTrue(second.claim("different-event-id"))
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("private-event-id", raw)
            self.assertEqual(second.snapshot()["retained"], 2)

    def test_concurrent_claims_admit_only_one_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            barrier = threading.Barrier(8)
            results = []
            lock = threading.Lock()

            def claim():
                barrier.wait()
                result = store.claim("same-delivery")
                with lock:
                    results.append(result)

            workers = [threading.Thread(target=claim) for _ in range(8)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(3)
            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(results.count(True), 1)
            self.assertEqual(results.count(False), 7)

    def test_retention_is_bounded_and_oldest_claim_expires(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json", max_entries=2)
            self.assertTrue(store.claim("one"))
            self.assertTrue(store.claim("two"))
            self.assertTrue(store.claim("three"))
            self.assertEqual(store.snapshot()["retained"], 2)
            self.assertTrue(store.claim("one"))

    def test_corrupt_store_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text(json.dumps({"schema_version": 1, "revision": 0, "fingerprints": ["bad"]}))
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")

    def test_release_allows_retry_before_handler_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            self.assertTrue(store.claim("retryable"))
            self.assertTrue(store.release("retryable"))
            self.assertTrue(store.claim("retryable"))


if __name__ == "__main__":
    unittest.main()
