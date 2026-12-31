import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

from action_recovery_audit import RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery, RecoveryAuditStore, RecoveryAuditIntegrityError
from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
from coordinated_recovery import build_coordinated_recovery_preview, inspect_coordinated_recovery_transaction, preview_coordinated_recovery_resolution, finalize_coordinated_recovery_resolution, preview_coordinated_recovery_continuation, continue_coordinated_recovery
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


class CoordinatedRecoveryApplyTests(CoordinatedRecoveryPreviewTests):
    def test_apply_records_completed_transaction_without_replacing_healthy_stores(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        preview = self.preview(backup)
        audit_before = self.audit_path.read_bytes()
        result = __import__("coordinated_recovery").apply_coordinated_recovery(
            self.archive, self.checkpoint, backup, preview["preview_id"],
            confirmed=True, marker_path=marker, audit_store=self.audit,
            archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["atomic_across_files"])
        self.assertTrue(result["restart_required"])
        self.assertEqual(result["components"], {"audit_chain": "kept", "checkpoint_outbox": "kept"})
        self.assertEqual(self.audit_path.read_bytes(), audit_before)
        transaction = __import__("coordinated_recovery").read_coordinated_recovery_transaction(marker)
        self.assertEqual(transaction["status"], "completed")
        self.assertTrue(transaction["restart_required"])
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.audit.append("native_action_invocation_after_restore", {"outcome": "blocked"})

    def test_apply_rejects_stale_preview_before_writing_transaction_marker(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        preview = self.preview(backup)
        self.outbox.enqueue(self.checkpoint)
        with self.assertRaises(RecoveryAuditIntegrityError):
            __import__("coordinated_recovery").apply_coordinated_recovery(
                self.archive, self.checkpoint, backup, preview["preview_id"],
                confirmed=True, marker_path=marker, audit_store=self.audit,
                archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
            )
        self.assertFalse(marker.exists())

    def test_incomplete_transaction_marker_blocks_another_apply(self):
        from coordinated_recovery import _write_transaction_marker, apply_coordinated_recovery
        marker = self.root / "coordinated-recovery-transaction.json"
        now = datetime.now(timezone.utc).isoformat()
        _write_transaction_marker(marker, {
            "schema_version": 1, "transaction_id": "a" * 32, "preview_id": "b" * 64,
            "boot_id": __import__("coordinated_recovery")._PROCESS_BOOT_ID,
            "status": "applying", "started_at": now, "updated_at": now,
            "components": {"audit_chain": "installed", "checkpoint_outbox": "not_started"},
            "error_category": None,
        })
        backup = self.outbox.export_backup()
        preview = self.preview(backup)
        with self.assertRaises(RecoveryAuditIntegrityError):
            apply_coordinated_recovery(
                self.archive, self.checkpoint, backup, preview["preview_id"],
                confirmed=True, marker_path=marker, audit_store=self.audit,
                archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
            )
        self.assertEqual(__import__("coordinated_recovery").read_coordinated_recovery_transaction(marker)["status"], "applying")


class CoordinatedRecoveryNewerPendingTests(CoordinatedRecoveryPreviewTests):
    def test_newer_pending_checkpoint_is_verified_against_healthy_active_audit(self):
        self.audit.append("native_action_invocation_after_anchor", {"outcome": "completed"})
        newer = self.audit.export_checkpoint()
        self.outbox.enqueue(newer)
        backup = self.outbox.export_backup()
        result = self.preview(backup)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["plan"]["audit_chain"], "keep_existing")
        self.assertEqual(result["plan"]["pending_checkpoint_reconciliation"], "not_required")
        self.assertEqual(result["plan"]["trusted_sequence"], self.checkpoint["sequence"])

    def test_delivered_checkpoint_newer_than_anchor_is_rejected(self):
        self.audit.append("native_action_invocation_after_anchor", {"outcome": "completed"})
        newer = self.audit.export_checkpoint()
        self.outbox.enqueue(newer)
        claimed = self.outbox.claim_due()
        self.assertIsNotNone(claimed)
        self.outbox.finish_attempt(True)
        with self.assertRaises(RecoveryAuditIntegrityError):
            self.preview(self.outbox.export_backup())


class CoordinatedRecoveryMarkerTests(unittest.TestCase):
    def test_completed_marker_requires_restart_only_in_creating_process(self):
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "coordinated-recovery-transaction.json"
            now = datetime.now(timezone.utc).isoformat()
            _write_transaction_marker(marker, {
                "schema_version": 1, "transaction_id": "c" * 32, "preview_id": "d" * 64,
                "boot_id": __import__("coordinated_recovery")._PROCESS_BOOT_ID,
                "status": "completed", "started_at": now, "updated_at": now,
                "components": {"audit_chain": "kept", "checkpoint_outbox": "kept"},
                "error_category": None,
            })
            self.assertTrue(read_coordinated_recovery_transaction(marker)["restart_required"])
            document = json.loads(marker.read_text())
            document["boot_id"] = "e" * 32
            _write_transaction_marker(marker, document)
            self.assertFalse(read_coordinated_recovery_transaction(marker)["restart_required"])

    def test_corrupt_transaction_marker_fails_closed(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "coordinated-recovery-transaction.json"
            marker.write_text("{broken")
            marker.chmod(0o600)
            state = read_coordinated_recovery_transaction(marker)
            self.assertEqual(state["status"], "unavailable")
            self.assertTrue(state["restart_required"])


class CoordinatedRecoveryInspectionTests(CoordinatedRecoveryPreviewTests):
    def test_clear_transaction_inspection_is_read_only(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        audit_before = self.audit_path.read_bytes()
        outbox_before = self.outbox.snapshot()
        result = inspect_coordinated_recovery_transaction(
            marker, audit_store=self.audit, anchor_store=self.anchor, outbox=self.outbox
        )
        self.assertEqual(result["disposition"], "clear")
        self.assertEqual(result["components"]["audit_chain"]["current_verification"]["status"], "verified")
        self.assertEqual(result["components"]["trusted_anchor"]["current_verification"]["status"], "pinned")
        self.assertFalse(result["automatic_resume"])
        self.assertFalse(result["automatic_repair"])
        self.assertEqual(self.audit_path.read_bytes(), audit_before)
        self.assertEqual(self.outbox.snapshot(), outbox_before)

    def test_interrupted_transaction_inspection_never_guesses_component_completion(self):
        from coordinated_recovery import _write_transaction_marker, _PROCESS_BOOT_ID
        marker = self.root / "coordinated-recovery-transaction.json"
        now = datetime.now(timezone.utc).isoformat()
        _write_transaction_marker(marker, {
            "schema_version": 1, "transaction_id": "f" * 32, "preview_id": "a" * 64,
            "boot_id": _PROCESS_BOOT_ID, "status": "applying",
            "started_at": now, "updated_at": now,
            "components": {"audit_chain": "not_started", "checkpoint_outbox": "not_started"},
            "error_category": None,
        })
        result = inspect_coordinated_recovery_transaction(
            marker, audit_store=self.audit, anchor_store=self.anchor, outbox=self.outbox
        )
        self.assertEqual(result["disposition"], "operator_review_required")
        self.assertEqual(result["components"]["audit_chain"]["recorded_progress"], "not_started")
        self.assertEqual(result["components"]["audit_chain"]["current_verification"]["status"], "verified")
        self.assertFalse(result["automatic_resume"])
        self.assertFalse(result["automatic_repair"])
        self.assertFalse(result["replayed"])


class CoordinatedRecoveryResolutionTests(CoordinatedRecoveryPreviewTests):
    def _write_interrupted_marker(self, backup):
        from coordinated_recovery import _write_transaction_marker
        now = datetime.now(timezone.utc).isoformat()
        _write_transaction_marker(self.root / "coordinated-recovery-transaction.json", {
            "schema_version": 2,
            "transaction_id": "9" * 32,
            "preview_id": "8" * 64,
            "boot_id": "7" * 32,
            "status": "applying",
            "started_at": now,
            "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "keep_existing",
                "audit_active_sha256": __import__("hashlib").sha256(self.audit_path.read_bytes()).hexdigest(),
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "kept"},
            "error_category": "component_restore_failed",
        })

    def test_resolution_preview_and_finalize_only_when_both_targets_are_verified(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self._write_interrupted_marker(backup)
        preview = preview_coordinated_recovery_resolution(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(preview["status"], "ready")
        self.assertTrue(preview["can_finalize_without_replacement"])
        result = finalize_coordinated_recovery_resolution(
            self.archive, self.checkpoint, backup, preview["resolution_id"],
            confirmed=True, marker_path=marker, audit_store=self.audit,
            archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["replacements_performed"])
        self.assertTrue(result["restart_required"])
        self.assertEqual(__import__("coordinated_recovery").read_coordinated_recovery_transaction(marker)["components"],
                         {"audit_chain": "verified", "checkpoint_outbox": "verified"})

    def test_resolution_refuses_when_outbox_does_not_match_recorded_target(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self._write_interrupted_marker(backup)
        self.outbox.enqueue(self.checkpoint)
        preview = preview_coordinated_recovery_resolution(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(preview["status"], "blocked")
        self.assertFalse(preview["can_finalize_without_replacement"])
        with self.assertRaises(RecoveryAuditIntegrityError):
            finalize_coordinated_recovery_resolution(
                self.archive, self.checkpoint, backup, preview["resolution_id"],
                confirmed=True, marker_path=marker, audit_store=self.audit,
                archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
            )


    def test_continuation_repairs_only_outbox_when_audit_chain_is_exact(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self._write_interrupted_marker(backup)
        self.outbox.enqueue(self.checkpoint)
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(preview["status"], "ready")
        self.assertEqual(preview["repair_component"], "checkpoint_outbox")
        self.assertTrue(preview["components"]["audit_chain"]["matches_target"])
        result = continue_coordinated_recovery(
            self.archive, self.checkpoint, backup, preview["continuation_id"],
            confirmed=True, marker_path=marker, audit_store=self.audit,
            archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(result["status"], "component_installed")
        self.assertEqual(result["repaired_component"], "checkpoint_outbox")
        self.assertTrue(result["restart_required"])
        self.assertEqual(self.outbox.export_backup()["document_sha256"], backup["document_sha256"])
        state = __import__("coordinated_recovery").read_coordinated_recovery_transaction(marker)
        self.assertEqual(state["components"]["checkpoint_outbox"], "installed")
        self.assertEqual(state["components"]["audit_chain"], "kept")

    def test_continuation_refuses_when_both_components_need_repair(self):
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self._write_interrupted_marker(backup)
        self.outbox.enqueue(self.checkpoint)
        self.audit_path.write_text("{corrupt")
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(preview["status"], "blocked")
        self.assertIsNone(preview["repair_component"])
        self.assertFalse(preview["automatic_repair"])


    def test_continuation_restores_only_audit_when_outbox_already_matches(self):
        from coordinated_recovery import _write_transaction_marker
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self.audit_path.write_text("{corrupt")
        now = datetime.now(timezone.utc).isoformat()
        _write_transaction_marker(marker, {
            "schema_version": 2,
            "transaction_id": "6" * 32,
            "preview_id": "5" * 64,
            "boot_id": "4" * 32,
            "status": "applying",
            "started_at": now,
            "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "restore_from_archive",
                "audit_active_sha256": None,
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "not_started", "checkpoint_outbox": "kept"},
            "error_category": "component_restore_failed",
        })
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(preview["status"], "ready")
        self.assertEqual(preview["repair_component"], "audit_chain")
        result = continue_coordinated_recovery(
            self.archive, self.checkpoint, backup, preview["continuation_id"],
            confirmed=True, marker_path=marker, audit_store=self.audit,
            archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(result["repaired_component"], "audit_chain")
        self.assertTrue(self.audit.verify_checkpoint(self.checkpoint)["matched"])
        self.assertEqual(self.outbox.export_backup()["document_sha256"], backup["document_sha256"])


    def test_outbox_restore_failure_before_replacement_keeps_marker_and_component_unchanged(self):
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self.outbox.enqueue(self.checkpoint)
        now = datetime.now(timezone.utc).isoformat()
        document = {
            "schema_version": 2, "transaction_id": "7" * 32, "preview_id": "8" * 64,
            "boot_id": "9" * 32, "status": "applying", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "keep_existing",
                "audit_active_sha256": hashlib.sha256(self.audit_path.read_bytes()).hexdigest(),
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "not_started"},
            "error_category": "component_restore_failed",
        }
        _write_transaction_marker(marker, document)
        before = self.outbox.export_backup()["document_sha256"]
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        with patch.object(self.outbox, "restore_backup", side_effect=OSError("injected pre-replace failure")):
            with self.assertRaises(OSError):
                continue_coordinated_recovery(
                    self.archive, self.checkpoint, backup, preview["continuation_id"],
                    confirmed=True, marker_path=marker, audit_store=self.audit,
                    archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
                )
        self.assertEqual(self.outbox.export_backup()["document_sha256"], before)
        self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")

    def test_marker_write_failure_after_outbox_replacement_is_resolved_without_second_restore(self):
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self.outbox.enqueue(self.checkpoint)
        now = datetime.now(timezone.utc).isoformat()
        document = {
            "schema_version": 2, "transaction_id": "a" * 32, "preview_id": "b" * 64,
            "boot_id": "c" * 32, "status": "applying", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "keep_existing",
                "audit_active_sha256": hashlib.sha256(self.audit_path.read_bytes()).hexdigest(),
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "not_started"},
            "error_category": "component_restore_failed",
        }
        _write_transaction_marker(marker, document)
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        with patch("coordinated_recovery._write_transaction_marker", side_effect=OSError("injected marker fsync failure")):
            with self.assertRaises(OSError):
                continue_coordinated_recovery(
                    self.archive, self.checkpoint, backup, preview["continuation_id"],
                    confirmed=True, marker_path=marker, audit_store=self.audit,
                    archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
                )
        self.assertEqual(self.outbox.export_backup()["document_sha256"], backup["document_sha256"])
        self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")
        retry_preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(retry_preview["status"], "already_complete")
        self.assertIsNone(retry_preview["repair_component"])


    def test_marker_directory_sync_uncertainty_keeps_installed_component_for_fresh_process_verification(self):
        import coordinated_recovery as recovery_module
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self.outbox.enqueue(self.checkpoint)
        now = datetime.now(timezone.utc).isoformat()
        document = {
            "schema_version": 2, "transaction_id": "d" * 32, "preview_id": "e" * 64,
            "boot_id": "f" * 32, "status": "applying", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "keep_existing",
                "audit_active_sha256": hashlib.sha256(self.audit_path.read_bytes()).hexdigest(),
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "not_started"},
            "error_category": "component_restore_failed",
        }
        _write_transaction_marker(marker, document)
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        real_write = recovery_module._write_transaction_marker
        def publish_then_report_uncertain(path, updated):
            real_write(path, updated)
            raise OSError("injected post-publication directory sync uncertainty")
        with patch("coordinated_recovery._write_transaction_marker", side_effect=publish_then_report_uncertain):
            with self.assertRaises(OSError):
                continue_coordinated_recovery(
                    self.archive, self.checkpoint, backup, preview["continuation_id"],
                    confirmed=True, marker_path=marker, audit_store=self.audit,
                    archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
                )
        self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "installed")
        with patch.object(recovery_module, "_PROCESS_BOOT_ID", "1" * 32):
            after_restart = preview_coordinated_recovery_continuation(
                self.archive, self.checkpoint, backup, marker_path=marker,
                audit_store=self.audit, archive_recovery=self.audit_recovery,
                anchor_store=self.anchor, outbox=self.outbox,
            )
        self.assertEqual(after_restart["status"], "already_complete")
        self.assertIsNone(after_restart["repair_component"])


    def test_transaction_guard_is_reentrant_for_same_thread_and_marker(self):
        import threading
        from coordinated_recovery import _transaction_guard
        marker = self.root / "reentrant-transaction-marker.json"
        finished = threading.Event()
        errors = []

        def nested_guard():
            try:
                with _transaction_guard(marker):
                    with _transaction_guard(marker):
                        finished.set()
            except BaseException as error:
                errors.append(error)

        worker = threading.Thread(target=nested_guard, daemon=True)
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive(), "nested transaction guard deadlocked")
        self.assertTrue(finished.is_set())
        self.assertEqual(errors, [])

    @unittest.skipUnless(os.name == "posix", "tests POSIX flock contention semantics")
    def test_transaction_guard_still_serializes_distinct_threads(self):
        import threading
        from coordinated_recovery import _transaction_guard
        marker = self.root / "cross-thread-transaction-marker.json"
        first_entered = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        second_entered = threading.Event()
        errors = []

        def first_owner():
            try:
                with _transaction_guard(marker):
                    first_entered.set()
                    if not release_first.wait(2):
                        raise AssertionError("first transaction was not released")
            except BaseException as error:
                errors.append(error)

        def second_owner():
            try:
                second_started.set()
                with _transaction_guard(marker):
                    second_entered.set()
            except BaseException as error:
                errors.append(error)

        first = threading.Thread(target=first_owner, daemon=True)
        second = threading.Thread(target=second_owner, daemon=True)
        first.start()
        self.assertTrue(first_entered.wait(1))
        second.start()
        self.assertTrue(second_started.wait(1))
        self.assertFalse(second_entered.wait(0.1))
        release_first.set()
        first.join(timeout=2)
        second.join(timeout=2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertTrue(second_entered.is_set())
        self.assertEqual(errors, [])

    def test_transaction_guard_releases_outer_file_lock_after_nested_exception(self):
        import threading
        from coordinated_recovery import _transaction_guard
        marker = self.root / "nested-exception-transaction-marker.json"
        completed = threading.Event()
        errors = []

        def nested_failure_then_reacquire():
            try:
                try:
                    with _transaction_guard(marker):
                        with _transaction_guard(marker):
                            raise RuntimeError("injected nested transaction failure")
                except RuntimeError as error:
                    if str(error) != "injected nested transaction failure":
                        raise
                else:
                    raise AssertionError("nested failure did not propagate")
                # A later owner must be able to acquire the same process lock.
                with _transaction_guard(marker):
                    completed.set()
            except BaseException as error:
                errors.append(error)

        worker = threading.Thread(target=nested_failure_then_reacquire, daemon=True)
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive(), "nested exception leaked the transaction lock")
        self.assertTrue(completed.is_set())
        self.assertEqual(errors, [])

    def test_audit_replacement_marker_failure_is_detected_without_second_restore(self):
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        marker = self.root / "coordinated-recovery-transaction.json"
        backup = self.outbox.export_backup()
        self.audit_path.write_text("{corrupt")
        now = datetime.now(timezone.utc).isoformat()
        document = {
            "schema_version": 2, "transaction_id": "2" * 32, "preview_id": "3" * 64,
            "boot_id": "4" * 32, "status": "applying", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "restore_from_archive",
                "audit_active_sha256": None,
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "not_started", "checkpoint_outbox": "kept"},
            "error_category": "component_restore_failed",
        }
        _write_transaction_marker(marker, document)
        preview = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=self.audit, archive_recovery=self.audit_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        with patch("coordinated_recovery._write_transaction_marker", side_effect=OSError("injected marker publication failure")):
            with self.assertRaises(OSError):
                continue_coordinated_recovery(
                    self.archive, self.checkpoint, backup, preview["continuation_id"],
                    confirmed=True, marker_path=marker, audit_store=self.audit,
                    archive_recovery=self.audit_recovery, anchor_store=self.anchor, outbox=self.outbox,
                )
        self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["audit_chain"], "not_started")
        self.assertEqual(self.outbox.export_backup()["document_sha256"], backup["document_sha256"])
        restarted_audit = RecoveryAuditStore(self.audit_path)
        restarted_recovery = RecoveryAuditArchiveRecovery(self.audit_path, self.anchor)
        self.assertTrue(restarted_audit.verify_checkpoint(self.checkpoint)["matched"])
        after_restart = preview_coordinated_recovery_continuation(
            self.archive, self.checkpoint, backup, marker_path=marker,
            audit_store=restarted_audit, archive_recovery=restarted_recovery,
            anchor_store=self.anchor, outbox=self.outbox,
        )
        self.assertEqual(after_restart["status"], "already_complete")
        self.assertIsNone(after_restart["repair_component"])


    def test_transaction_marker_rejects_hard_linked_file(self):
        from coordinated_recovery import _write_transaction_marker, read_coordinated_recovery_transaction
        marker = self.root / "coordinated-recovery-transaction.json"
        now = datetime.now(timezone.utc).isoformat()
        document = {
            "schema_version": 2, "transaction_id": "a" * 32, "preview_id": "b" * 64,
            "boot_id": "c" * 32, "status": "completed", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": self.archive["archive_sha256"],
                "checkpoint_id": self.checkpoint["checkpoint_id"],
                "audit_action": "keep_existing", "audit_active_sha256": "d" * 64,
                "input_outbox_document_sha256": "e" * 64,
                "installed_outbox_document_sha256": "f" * 64,
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "kept"},
            "error_category": None,
        }
        _write_transaction_marker(marker, document)
        alias = self.root / "marker-hard-link"
        os.link(marker, alias)
        result = read_coordinated_recovery_transaction(marker)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["category"], "unsafe_or_oversized_marker")


    def test_coordinated_recovery_uses_private_process_lock_file(self):
        import stat
        import coordinated_recovery as recovery_module
        marker = self.root / "coordinated-recovery-transaction.json"
        with recovery_module._transaction_guard(marker):
            lock_path = marker.with_name(marker.name + ".lock")
            self.assertTrue(lock_path.exists())
            info = lock_path.lstat()
            self.assertTrue(stat.S_ISREG(info.st_mode))
            self.assertEqual(info.st_nlink, 1)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(info.st_mode), 0o600)
                self.assertEqual(info.st_uid, os.geteuid())
