"""Regression coverage for durable command/redeem delivery claims."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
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

    @unittest.skipUnless(os.name == "posix", "POSIX advisory file locking")
    def test_cross_process_writer_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            owner = DurableDispatchDedupeStore(path)
            script = (
                "import sys\n"
                "from command_redeem_dedupe import DurableDispatchDedupeStore\n"
                "try:\n"
                "    DurableDispatchDedupeStore(sys.argv[1])\n"
                "    print('unexpected')\n"
                "except BlockingIOError:\n"
                "    print('locked')\n"
            )
            result = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=str(Path(__file__).resolve().parents[1]),
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "locked")
            self.assertTrue(owner.claim("owner-event"))

    @unittest.skipUnless(os.name == "posix", "POSIX file permission checks")
    def test_dedupe_store_rejects_permissive_or_symlink_data_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "dedupe.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 0, "fingerprints": []
            }))
            path.chmod(0o644)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(OSError):
                store.claim("event")
            path.unlink()
            target = root / "target.json"
            target.write_text(json.dumps({
                "schema_version": 1, "revision": 0, "fingerprints": []
            }))
            target.chmod(0o600)
            path.symlink_to(target)
            with self.assertRaises(OSError):
                store.claim("event")

    def test_retention_capacity_fails_closed_without_evicting_old_claims(self):
        from command_redeem_dedupe import DedupeCapacityError

        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json", max_entries=2)
            self.assertTrue(store.claim("one"))
            self.assertTrue(store.claim("two"))
            with self.assertRaises(DedupeCapacityError):
                store.claim("three")
            self.assertEqual(store.snapshot()["retained"], 2)
            self.assertFalse(store.claim("one"))
            self.assertFalse(store.claim("two"))
            with self.assertRaises(DedupeCapacityError):
                store.claim("three")

    def test_corrupt_store_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text(json.dumps({"schema_version": 1, "revision": 0, "fingerprints": ["bad"]}))
            path.chmod(0o600)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")

    def test_deeply_nested_json_store_fails_with_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text("[" * 1500 + "0" + "]" * 1500, encoding="utf-8")
            path.chmod(0o600)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")
            with self.assertRaises(ValueError):
                store.snapshot()

    def test_invalid_utf8_store_fails_with_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_bytes(b"\\xff")
            path.chmod(0o600)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")

    def test_boolean_schema_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text(json.dumps({
                "schema_version": True, "revision": 0, "fingerprints": []
            }))
            path.chmod(0o600)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")

    def test_revision_is_bounded_and_exhaustion_does_not_corrupt_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            store = DurableDispatchDedupeStore(path)
            path.write_text(json.dumps({
                "schema_version": 1, "revision": (1 << 63), "fingerprints": []
            }))
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                store.claim("overflow")

            fingerprint = store._fingerprint("already-claimed")
            path.write_text(json.dumps({
                "schema_version": 1, "revision": (1 << 63) - 1,
                "fingerprints": [fingerprint]
            }))
            with self.assertRaises(OverflowError):
                store.claim("new-claim")
            with self.assertRaises(OverflowError):
                store.release("already-claimed")
            persisted = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["revision"], (1 << 63) - 1)
            self.assertEqual(persisted["fingerprints"], [fingerprint])

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text(
                '{"schema_version":1,"schema_version":1,'
                '"revision":0,"fingerprints":[]}'
            )
            path.chmod(0o600)
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")

    def test_store_rejects_unknown_top_level_schema_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 0, "fingerprints": [],
                "unexpected_metadata": "must not be retained",
            }), encoding="utf-8")
            path.chmod(0o600)
            original = path.read_text(encoding="utf-8")
            store = DurableDispatchDedupeStore(path)
            with self.assertRaises(ValueError):
                store.claim("event")
            # Fail-closed parsing must not silently rewrite or discard the
            # malformed file; preserve it for operator inspection.
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_claim_and_release_reject_noncanonical_or_non_utf8_identities(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            invalid = (
                "", " leading", "trailing ", "control" + chr(10), "delete" + chr(127),
                "surrogate" + chr(0xD800), "x" * 257, None, 123,
            )
            for event_id in invalid:
                with self.subTest(event_id=repr(event_id)):
                    with self.assertRaises(ValueError):
                        store.claim(event_id)
                    with self.assertRaises(ValueError):
                        store.release(event_id)
            self.assertEqual(store.snapshot()["revision"], 0)

    def test_release_is_idempotent_when_claim_is_already_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            self.assertTrue(store.release("already-absent"))
            self.assertEqual(store.snapshot()["revision"], 0)
            self.assertTrue(store.claim("already-absent"))
            self.assertTrue(store.release("already-absent"))
            revision = store.snapshot()["revision"]
            self.assertTrue(store.release("already-absent"))
            self.assertEqual(store.snapshot()["revision"], revision)
            self.assertTrue(store.claim("already-absent"))

    def test_release_allows_retry_before_handler_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            self.assertTrue(store.claim("retryable"))
            self.assertTrue(store.release("retryable"))
            self.assertTrue(store.claim("retryable"))

    def test_write_closes_temporary_fd_when_permission_setup_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            store = DurableDispatchDedupeStore(path)
            real_mkstemp = tempfile.mkstemp
            captured = []

            def capture_fd(*args, **kwargs):
                fd, name = real_mkstemp(*args, **kwargs)
                captured.append(fd)
                return fd, name

            with patch("command_redeem_dedupe.tempfile.mkstemp", side_effect=capture_fd):
                with patch("command_redeem_dedupe.os.fchmod", side_effect=OSError("chmod failed")):
                    with self.assertRaises(OSError):
                        store.claim("fd-cleanup")
            self.assertEqual(len(captured), 1)
            with self.assertRaises(OSError):
                os.fstat(captured[0])
            self.assertFalse(path.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX directory fsync")
    def test_claim_after_directory_fsync_failure_observes_committed_rename(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            store = DurableDispatchDedupeStore(path)
            real_fsync = os.fsync
            calls = 0

            def fail_directory_sync(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("directory sync failed")
                return real_fsync(fd)

            with patch("command_redeem_dedupe.os.fsync", side_effect=fail_directory_sync):
                with self.assertRaises(OSError):
                    store.claim("uncertain-commit")

            # os.replace already published the claim. A retry must read it
            # rather than append a second claim or admit the delivery again.
            self.assertFalse(store.claim("uncertain-commit"))
            self.assertEqual(store.snapshot()["retained"], 1)


if __name__ == "__main__":
    unittest.main()
