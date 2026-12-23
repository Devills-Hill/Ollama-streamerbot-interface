import hashlib
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from action_recovery_audit import RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery, RecoveryAuditStore, RecoveryAuditIntegrityError
from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
from coordinated_recovery import build_coordinated_recovery_preview
from action_recovery_audit import _canonical


class CoordinatedRecoveryPreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.audit_path = self.root / "invocation-recovery-audit.jsonl"
        self.anchor_path = self.root / "recovery-audit-checkpoint-anchor.json"
        self.outbox_path = self.root / "recovery-checkpoint-outbox.json"
        self.audit = RecoveryAuditStore(self.audit_path)
        self.audit.append("native_action_invocation_test", {"outcome": "completed"})
        self.checkpoint = self.audit.export_checkpoint()
        self.archive = self.audit.export_archive(self.checkpoint)
        self.anchor = RecoveryAuditAnchorStore(self.anchor_path)
        self.anchor.pin(self.checkpoint, self.audit)
        self.audit_recovery = RecoveryAuditArchiveRecovery(self.audit_path, self.anchor)
        self.outbox = RecoveryCheckpointOutbox(self.outbox_path)

    def tearDown(self):
        self.temp.cleanup()

    def preview(self, backup=None, checkpoint=None, archive=None):
        if backup is None:
            backup = self.outbox.export_backup()
        return build_coordinated_recovery_preview(
            archive or self.archive,
            checkpoint or self.checkpoint,
            backup,
            audit_store=self.audit,
            archive_recovery=self.audit_recovery,
            anchor_store=self.anchor,
            outbox=self.outbox,
        )

    def test_preview_validates_all_three_stores_and_produces_read_only_plan(self):
        self.outbox.enqueue(self.checkpoint)
        backup = self.outbox.export_backup()
        before = self.outbox.snapshot()
        result = self.preview(backup)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["plan"]["audit_chain"], "keep_existing")
        self.assertEqual(result["plan"]["trusted_anchor"], "keep_existing_verified")
        self.assertEqual(result["plan"]["pending_checkpoint_reconciliation"], "mark_delivered_without_resend")
        self.assertEqual(result["plan"]["checkpoint_entries_verified"], 1)
        self.assertFalse(result["replayed"])
        self.assertTrue(result["restart_required"])
        self.assertEqual(self.outbox.snapshot()["revision"], before["revision"])
        self.assertIsNotNone(self.outbox.snapshot()["pending"])

    def test_preview_rejects_checkpoint_not_matching_pinned_anchor(self):
        wrong = dict(self.checkpoint)
        wrong["head"] = "f" * 64
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.preview(checkpoint=wrong)

    def test_preview_rejects_outbox_checkpoint_not_in_archive(self):
        later_unsigned = {
            "schema_version": 1,
            "sequence": self.checkpoint["sequence"] + 1,
            "head": "e" * 64,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        later = {**later_unsigned, "checkpoint_id": hashlib.sha256(_canonical(later_unsigned)).hexdigest()}
        self.outbox.enqueue(later)
        backup = self.outbox.export_backup()
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.preview(backup)

    def test_preview_rejects_inflight_outbox_delivery(self):
        self.outbox.enqueue(self.checkpoint)
        self.assertIsNotNone(self.outbox.claim_due())
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.preview(self.outbox.export_backup())

    def test_preview_rejects_archive_tampering(self):
        tampered = dict(self.archive)
        tampered["head"] = "a" * 64
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.preview(archive=tampered)


if __name__ == "__main__":
    unittest.main()
