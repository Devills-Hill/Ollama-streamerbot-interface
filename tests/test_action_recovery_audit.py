import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import action_recovery_audit as audit


class RecoveryAuditStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "invocation-recovery-audit.jsonl"
        self.store = audit.RecoveryAuditStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_append_and_verify_hash_chain(self):
        first = self.store.append("native_action_invocation_repair_candidate_created",
                                  {"candidate_filename": "repair.candidate",
                                   "candidate_sha256": "a" * 64, "replayed": False})
        second = self.store.append("native_action_invocation_journal_restored",
                                   {"outcome": "installed_durability_confirmed", "replayed": False})
        snapshot = self.store.snapshot()
        self.assertEqual(snapshot["status"], "healthy")
        self.assertEqual(snapshot["retained"], 2)
        self.assertEqual(snapshot["records"][0]["hash"], first["hash"])
        self.assertEqual(snapshot["records"][1]["previous_hash"], first["hash"])
        self.assertEqual(snapshot["head"], second["hash"])
        self.assertFalse(snapshot["replayed"])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_tampering_is_detected_and_append_fails_closed(self):
        self.store.append("native_action_invocation_repair_candidate_created", {"outcome": "created"})
        data = self.path.read_text()
        self.path.write_text(data.replace("created", "altered"))
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.append("native_action_invocation_journal_restore_started", {})

    def test_partial_tail_is_detected_and_never_repaired(self):
        self.store.append("native_action_invocation_repair_candidate_created", {})
        original = self.path.read_bytes()
        self.path.write_bytes(original + b'{"partial":')
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.append("native_action_invocation_journal_restore_started", {})
        self.assertEqual(self.path.read_bytes(), original + b'{"partial":')

    def test_symlink_and_permissive_file_are_rejected(self):
        self.store.append("native_action_invocation_repair_candidate_created", {})
        self.path.chmod(0o644)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()
        self.path.unlink()
        target = Path(self.temp.name) / "target"
        target.write_text("")
        self.path.symlink_to(target)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()

    def test_metadata_is_allowlisted_and_digest_checked(self):
        with self.assertRaises(ValueError):
            self.store.append("native_action_invocation_journal_restored", {"secret": "no"})
        with self.assertRaises(ValueError):
            self.store.append("native_action_invocation_journal_restored", {"candidate_sha256": "bad"})
        with self.assertRaises(ValueError):
            self.store.append("native_action_invocation_journal_restored", {"replayed": True})
        self.assertFalse(self.path.exists())

    def test_oversized_file_is_rejected(self):
        self.path.write_bytes(b"x" * (audit.MAX_BYTES + 1))
        self.path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()

    def test_external_checkpoint_matches_current_chain_and_prefix(self):
        self.store.append("native_action_invocation_repair_candidate_created", {"outcome": "created"})
        checkpoint = self.store.export_checkpoint()
        current = self.store.verify_checkpoint(checkpoint)
        self.assertTrue(current["matched"])
        self.assertTrue(current["checkpoint_is_current"])
        self.store.append("native_action_invocation_journal_restore_started", {"outcome": "started"})
        prefix = self.store.verify_checkpoint(checkpoint)
        self.assertTrue(prefix["matched"])
        self.assertFalse(prefix["checkpoint_is_current"])
        self.assertEqual(prefix["current_sequence"], 2)

    def test_external_checkpoint_detects_truncation_and_tampering(self):
        self.store.append("native_action_invocation_repair_candidate_created", {"outcome": "created"})
        self.store.append("native_action_invocation_journal_restore_started", {"outcome": "started"})
        checkpoint = self.store.export_checkpoint()
        lines = self.path.read_bytes().splitlines(keepends=True)
        self.path.write_bytes(lines[0])
        result = self.store.verify_checkpoint(checkpoint)
        self.assertFalse(result["matched"])
        self.assertEqual(result["status"], "mismatch")
        self.path.write_bytes(b"".join(lines).replace(b"created", b"changed"))
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.verify_checkpoint(checkpoint)

    def test_external_checkpoint_rejects_modified_fingerprint_and_schema(self):
        self.store.append("native_action_invocation_repair_candidate_created", {})
        checkpoint = self.store.export_checkpoint()
        modified = dict(checkpoint)
        modified["head"] = "f" * 64
        with self.assertRaises(ValueError):
            self.store.verify_checkpoint(modified)
        modified = dict(checkpoint)
        modified["schema_version"] = True
        with self.assertRaises(ValueError):
            self.store.verify_checkpoint(modified)
        modified = dict(checkpoint)
        modified["created_at"] = "not-a-timestamp"
        unsigned = {key: modified[key] for key in ("schema_version", "sequence", "head", "created_at")}
        modified["checkpoint_id"] = hashlib.sha256(audit._canonical(unsigned)).hexdigest()
        with self.assertRaises(ValueError):
            self.store.verify_checkpoint(modified)

    def test_genesis_checkpoint_verifies_empty_audit(self):
        checkpoint = self.store.export_checkpoint()
        result = self.store.verify_checkpoint(checkpoint)
        self.assertTrue(result["matched"])
        self.assertTrue(result["checkpoint_is_current"])
        self.assertEqual(result["checkpoint_sequence"], 0)

    def test_initial_directory_sync_failure_leaves_writer_degraded(self):
        with patch.object(audit.os, "fsync", side_effect=[None, OSError("directory sync failed")]):
            with self.assertRaises(OSError):
                self.store.append("native_action_invocation_repair_candidate_created", {})
        snapshot = self.store.snapshot()
        self.assertEqual(snapshot["retained"], 1)
        self.assertEqual(snapshot["write_state"], "degraded")
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.append("native_action_invocation_journal_restore_started", {})

    def test_append_failure_does_not_mutate_existing_evidence(self):
        self.store.append("native_action_invocation_repair_candidate_created", {})
        before = self.path.read_bytes()
        with patch.object(audit.os, "fsync", side_effect=OSError("injected")):
            with self.assertRaises(OSError):
                self.store.append("native_action_invocation_journal_restore_started", {})
        # A failed fsync can leave a complete visible append or a partial tail.
        # Either outcome is surfaced honestly; the prior bytes must remain a prefix.
        after = self.path.read_bytes()
        self.assertTrue(after.startswith(before))
        if after.endswith(b"\n"):
            snapshot = self.store.snapshot()
            self.assertEqual(snapshot["retained"], 2)
            self.assertEqual(snapshot["write_state"], "degraded")
        else:
            with self.assertRaises(audit.RecoveryAuditIntegrityError):
                self.store.snapshot()
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.append("native_action_invocation_journal_restore_started", {})


if __name__ == "__main__":
    unittest.main()
