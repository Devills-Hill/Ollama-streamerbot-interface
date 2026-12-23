"""Tests for durable recovery checkpoint outbox."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from recovery_checkpoint_outbox import RecoveryCheckpointOutbox

CHECKPOINT = {
    "schema_version": 1, "sequence": 2, "head": "a" * 64,
    "created_at": "2026-12-23T12:00:00+00:00", "checkpoint_id": "b" * 64,
}


class RecoveryCheckpointOutboxTests(unittest.TestCase):
    def test_persists_pending_checkpoint_across_restart_and_delivers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            box = RecoveryCheckpointOutbox(path)
            self.assertTrue(box.enqueue(CHECKPOINT))
            restarted = RecoveryCheckpointOutbox(path)
            self.assertEqual(restarted.claim_due()["sequence"], 2)
            restarted.finish_attempt(True)
            final = RecoveryCheckpointOutbox(path).snapshot()
            self.assertIsNone(final["pending"])
            self.assertEqual(final["history"][0]["state"], "delivered")

    def test_failure_uses_bounded_exponential_backoff(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "timeout", now=datetime(2026, 12, 23, tzinfo=timezone.utc))
            pending = box.snapshot()["pending"]
            self.assertEqual(pending["attempts"], 1)
            self.assertEqual(pending["last_error_category"], "timeout")
            self.assertEqual(pending["next_attempt_at"], "2026-12-23T00:00:05+00:00")

    def test_newer_checkpoint_supersedes_pending_but_not_delivered_history(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            newer = dict(CHECKPOINT, sequence=3, head="c" * 64, checkpoint_id="d" * 64)
            self.assertTrue(box.enqueue(newer))
            self.assertEqual(box.snapshot()["pending"]["checkpoint"]["sequence"], 3)

    def test_attempt_limit_moves_item_to_exhausted_history(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "network_error")
            self.assertIsNone(box.snapshot()["pending"])
            self.assertEqual(box.snapshot()["history"][0]["state"], "exhausted")

    def test_rejects_symlink_and_corrupt_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            target = Path(directory) / "target"
            target.write_text("{}")
            path.symlink_to(target)
            with self.assertRaises(OSError):
                RecoveryCheckpointOutbox(path)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            path.write_text("{}")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                RecoveryCheckpointOutbox(path)


    def test_newer_checkpoint_survives_older_inflight_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            in_flight = box.claim_due()
            newer = dict(CHECKPOINT, sequence=3, head="c" * 64, checkpoint_id="d" * 64)
            box.enqueue(newer)
            box.finish_attempt(True)
            snapshot = box.snapshot()
            self.assertEqual(snapshot["pending"]["checkpoint"]["checkpoint_id"], newer["checkpoint_id"])
            self.assertEqual(snapshot["history"][0]["checkpoint"]["checkpoint_id"], in_flight["checkpoint_id"])


    def test_operator_can_requeue_exhausted_checkpoint_only_with_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "network_error")
            with self.assertRaises(ValueError):
                box.requeue_exhausted(CHECKPOINT["checkpoint_id"], confirmed=False)
            result = box.requeue_exhausted(CHECKPOINT["checkpoint_id"], confirmed=True)
            self.assertTrue(result["queued"])
            self.assertEqual(box.snapshot()["pending"]["attempts"], 0)

    def test_corrupt_outbox_sentinel_refuses_writes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error")
        self.assertEqual(sentinel.snapshot()["status"], "unavailable")
        with self.assertRaises(OSError):
            sentinel.enqueue(CHECKPOINT)


if __name__ == "__main__":
    unittest.main()
