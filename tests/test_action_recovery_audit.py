from concurrent.futures import ThreadPoolExecutor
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

    def test_deeply_nested_audit_record_is_reported_as_integrity_error(self):
        self.path.write_bytes(b'["' + b'[' * 2000 + b'0' + b']' * 2000 + b'"]\\n')
        self.path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.store.snapshot()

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

    def test_independent_store_instances_serialize_concurrent_appends(self):
        stores = [
            audit.RecoveryAuditStore(self.path)
            for _ in range(8)
        ]

        def append_batch(index):
            store = stores[index]
            for offset in range(20):
                store.append(
                    "native_action_invocation_concurrent_append",
                    {"outcome": f"worker-{index}-{offset}"},
                )

        with ThreadPoolExecutor(max_workers=len(stores)) as executor:
            list(executor.map(append_batch, range(len(stores))))

        snapshot = audit.RecoveryAuditStore(self.path).snapshot(limit=100)
        self.assertEqual(snapshot["status"], "healthy")
        self.assertEqual(snapshot["retained"], 160)
        self.assertEqual(
            [record["sequence"] for record in snapshot["records"]],
            list(range(61, 161)),
        )
        self.assertEqual(snapshot["records"][-1]["hash"], snapshot["head"])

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


class RecoveryAuditAnchorStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.audit_path = self.root / "audit.jsonl"
        self.anchor_path = self.root / "recovery-audit-checkpoint-anchor.json"
        self.audit_store = audit.RecoveryAuditStore(self.audit_path)
        self.anchor = audit.RecoveryAuditAnchorStore(self.anchor_path)

    def tearDown(self):
        self.temp.cleanup()

    def test_pin_persists_checkpoint_and_verifies_after_restart(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        checkpoint = self.audit_store.export_checkpoint()
        pinned = self.anchor.pin(checkpoint, self.audit_store)
        self.assertEqual(pinned["status"], "pinned")
        self.assertEqual(pinned["sequence"], 1)
        self.assertEqual(self.anchor_path.stat().st_mode & 0o777, 0o600)
        reopened = audit.RecoveryAuditAnchorStore(self.anchor_path)
        self.assertEqual(reopened.verify(self.audit_store)["status"], "verified")

    def test_anchor_detects_audit_restore_behind_pinned_checkpoint(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        checkpoint = self.audit_store.export_checkpoint()
        self.anchor.pin(checkpoint, self.audit_store)
        restored_older_chain = audit.RecoveryAuditStore(self.root / "restored-audit.jsonl")
        result = self.anchor.verify(restored_older_chain)
        self.assertEqual(result["status"], "mismatch")
        self.assertFalse(result["matched"])

    def test_anchor_never_moves_backwards_or_forks(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        first = self.audit_store.export_checkpoint()
        self.anchor.pin(first, self.audit_store)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.anchor.pin({
                **first, "sequence": 0, "head": audit.GENESIS,
                "checkpoint_id": hashlib.sha256(audit._canonical({
                    "schema_version": 1, "sequence": 0, "head": audit.GENESIS,
                    "created_at": first["created_at"],
                })).hexdigest(),
            }, self.audit_store)
        self.audit_store.append("native_action_invocation_recovery_test_next", {})
        second = self.audit_store.export_checkpoint()
        self.anchor.pin(second, self.audit_store)
        self.assertEqual(self.anchor.snapshot()["sequence"], 2)

    def test_anchor_rejects_same_sequence_chain_fork(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        original = self.audit_store.export_checkpoint()
        self.anchor.pin(original, self.audit_store)
        fork_store = audit.RecoveryAuditStore(self.root / "fork.jsonl")
        fork_store.append("native_action_invocation_different", {})
        fork = fork_store.export_checkpoint()
        self.assertEqual(fork["sequence"], original["sequence"])
        self.assertNotEqual(fork["head"], original["head"])
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.anchor.pin(fork, fork_store)
        self.assertEqual(self.anchor.snapshot()["head"], original["head"])

    def test_same_sequence_and_head_is_idempotent(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        first = self.audit_store.export_checkpoint()
        self.anchor.pin(first, self.audit_store)
        regenerated = self.audit_store.export_checkpoint()
        result = self.anchor.pin(regenerated, self.audit_store)
        self.assertEqual(result["sequence"], first["sequence"])
        self.assertEqual(result["head"], first["head"])

    def test_symlink_anchor_is_rejected_without_following_target(self):
        target = self.root / "target"
        target.write_text("{}")
        self.anchor_path.symlink_to(target)
        with self.anchor._lock:
            with self.assertRaises(audit.RecoveryAuditIntegrityError):
                self.anchor._read_locked()
        self.assertEqual(self.anchor.snapshot()["status"], "unavailable")
        self.assertEqual(target.read_text(), "{}")

    def test_deeply_nested_anchor_json_is_reported_as_integrity_error(self):
        self.anchor_path.write_bytes(b'[' * 2000 + b'0' + b']' * 2000)
        self.anchor_path.chmod(0o600)
        with self.anchor._lock:
            with self.assertRaises(audit.RecoveryAuditIntegrityError):
                self.anchor._read_locked()
        self.assertEqual(self.anchor.snapshot()["status"], "unavailable")

    def test_anchor_json_nesting_scan_ignores_container_characters_inside_strings(self):
        payload = b'{"value":"' + b'[' * 2000 + b'"}'
        audit._validate_json_nesting(payload)

    def test_deeply_nested_checkpoint_history_json_is_reported_as_integrity_error(self):
        history_path = self.anchor.history_path
        history_path.write_bytes(b'[' * 2000 + b'0' + b']' * 2000 + b'\\n')
        history_path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.anchor.export_history()

    def test_temp_name_collision_is_never_deleted_as_owned_file(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        checkpoint = self.audit_store.export_checkpoint()
        collision = self.root / ("recovery-audit-checkpoint-anchor.json." + "01" * 8 + ".tmp")
        collision.write_bytes(b"unowned")
        with patch("action_recovery_audit.os.urandom", return_value=bytes.fromhex("01" * 8)):
            with self.assertRaises(FileExistsError):
                self.anchor.pin(checkpoint, self.audit_store)
        self.assertEqual(collision.read_bytes(), b"unowned")


class RecoveryAuditAnchorEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.audit_path = self.root / "audit.jsonl"
        self.anchor_path = self.root / "recovery-audit-checkpoint-anchor.json"
        self.audit_store = audit.RecoveryAuditStore(self.audit_path)
        self.anchor = audit.RecoveryAuditAnchorStore(self.anchor_path)

    def tearDown(self):
        self.temp.cleanup()

    def test_corrupt_anchor_is_copied_privately_and_source_is_unchanged(self):
        original = b'{"schema_version":1,"checkpoint":'
        self.anchor_path.write_bytes(original)
        self.anchor_path.chmod(0o600)
        result = audit.preserve_unavailable_anchor_evidence(self.anchor_path)
        self.assertEqual(result["status"], "preserved")
        evidence = self.root / "recovery-audit-anchor-recovery" / result["filename"]
        self.assertEqual(evidence.read_bytes(), original)
        self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
        self.assertEqual(result["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(self.anchor_path.read_bytes(), original)
        self.assertTrue(result["source_unchanged"])

    def test_anchor_evidence_refuses_symlink_and_oversized_source(self):
        target = self.root / "target"
        target.write_bytes(b'{"trusted":"target"}')
        self.anchor_path.symlink_to(target)
        result = audit.preserve_unavailable_anchor_evidence(self.anchor_path)
        self.assertEqual(result["status"], "not_preserved")
        self.assertEqual(result["category"], "source_unsafe")
        self.assertEqual(target.read_bytes(), b'{"trusted":"target"}')
        self.anchor_path.unlink()
        self.anchor_path.write_bytes(b"x" * 8193)
        self.anchor_path.chmod(0o600)
        result = audit.preserve_unavailable_anchor_evidence(self.anchor_path)
        self.assertEqual(result["status"], "not_preserved")
        self.assertEqual(result["category"], "source_unsafe")
        self.assertEqual(self.anchor_path.stat().st_size, 8193)

    def test_corrupt_anchor_restore_requires_current_external_checkpoint_and_preserves_evidence(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        checkpoint = self.audit_store.export_checkpoint()
        original = b'{"broken":'
        self.anchor_path.write_bytes(original)
        self.anchor_path.chmod(0o600)
        preview = self.anchor.preview_restore(checkpoint, self.audit_store)
        self.assertEqual(preview["checkpoint_sequence"], 1)
        with self.assertRaises(ValueError):
            self.anchor.restore(checkpoint, preview["preview_id"], self.audit_store, confirmed=False)
        result = self.anchor.restore(checkpoint, preview["preview_id"], self.audit_store, confirmed=True)
        self.assertTrue(result["restored"])
        self.assertTrue(result["restart_required"])
        self.assertFalse(result["replayed"])
        self.assertEqual(result["evidence"]["status"], "preserved")
        evidence = self.root / "recovery-audit-anchor-recovery" / result["evidence"]["filename"]
        self.assertEqual(evidence.read_bytes(), original)
        self.assertEqual(self.anchor.verify(self.audit_store)["status"], "verified")
        self.assertEqual(self.anchor_path.stat().st_mode & 0o777, 0o600)

    def test_anchor_restore_rejects_stale_preview_and_non_current_checkpoint(self):
        self.audit_store.append("native_action_invocation_recovery_test", {})
        checkpoint = self.audit_store.export_checkpoint()
        self.anchor_path.write_bytes(b"corrupt")
        self.anchor_path.chmod(0o600)
        preview = self.anchor.preview_restore(checkpoint, self.audit_store)
        self.anchor_path.write_bytes(b"different")
        self.anchor_path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.anchor.restore(checkpoint, preview["preview_id"], self.audit_store, confirmed=True)
        older = dict(checkpoint)
        self.audit_store.append("native_action_invocation_recovery_next", {})
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.anchor.preview_restore(older, self.audit_store)

    def test_missing_anchor_is_not_reported_as_corruption(self):
        result = audit.preserve_unavailable_anchor_evidence(self.anchor_path)
        self.assertEqual(result, {"status": "not_present", "source_unchanged": True})



class RecoveryAuditChainEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "invocation-recovery-audit.jsonl"

    def tearDown(self):
        self.temp.cleanup()

    def test_corrupt_chain_evidence_is_private_and_source_unchanged(self):
        original = b'{"bad":'
        self.path.write_bytes(original)
        self.path.chmod(0o600)
        result = audit.preserve_unavailable_audit_evidence(self.path)
        self.assertEqual(result["status"], "preserved")
        evidence = self.root / "recovery-audit-chain-recovery" / result["filename"]
        self.assertEqual(evidence.read_bytes(), original)
        self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.read_bytes(), original)

    def test_chain_evidence_refuses_symlink_and_oversized_source(self):
        target = self.root / "target"
        target.write_bytes(b"untouched")
        self.path.symlink_to(target)
        result = audit.preserve_unavailable_audit_evidence(self.path)
        self.assertEqual(result["status"], "not_preserved")
        self.assertEqual(target.read_bytes(), b"untouched")
        self.path.unlink()
        self.path.write_bytes(b"x" * (audit.MAX_BYTES + 1))
        self.path.chmod(0o600)
        result = audit.preserve_unavailable_audit_evidence(self.path)
        self.assertEqual(result["status"], "not_preserved")
        self.assertEqual(self.path.stat().st_size, audit.MAX_BYTES + 1)


class RecoveryAuditArchiveRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.active_path = self.root / "invocation-recovery-audit.jsonl"
        self.anchor_path = self.root / "recovery-audit-checkpoint-anchor.json"
        self.source = audit.RecoveryAuditStore(self.root / "source-audit.jsonl")
        self.source.append("native_action_invocation_recovery_test", {"outcome": "one"})
        self.checkpoint = self.source.export_checkpoint()
        self.anchor = audit.RecoveryAuditAnchorStore(self.anchor_path)
        self.anchor.pin(self.checkpoint, self.source)
        self.archive = self.source.export_archive()
        self.active_path.write_bytes(b'{"damaged":')
        self.active_path.chmod(0o600)
        self.recovery = audit.RecoveryAuditArchiveRecovery(self.active_path, self.anchor)

    def tearDown(self):
        self.temp.cleanup()

    def test_preview_restore_preserves_damaged_chain_and_requires_restart(self):
        preview = self.recovery.preview_restore(self.archive, self.checkpoint)
        self.assertEqual(preview["record_count"], 1)
        result = self.recovery.restore(self.archive, self.checkpoint, preview["preview_id"], confirmed=True)
        self.assertTrue(result["restored"])
        self.assertTrue(result["restart_required"])
        self.assertFalse(result["replayed"])
        self.assertEqual(result["evidence"]["status"], "preserved")
        evidence = self.root / "recovery-audit-chain-recovery" / result["evidence"]["filename"]
        self.assertEqual(evidence.read_bytes(), b'{"damaged":')
        restored = audit.RecoveryAuditStore(self.active_path)
        self.assertEqual(restored.snapshot()["head"], self.checkpoint["head"])
        restored.require_restart_after_restore()
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            restored.append("native_action_invocation_must_wait_for_restart", {})
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.preview_restore(self.archive, self.checkpoint)

    def test_restore_rejects_archive_fork_and_stale_preview(self):
        preview = self.recovery.preview_restore(self.archive, self.checkpoint)
        tampered = json.loads(json.dumps(self.archive))
        tampered["records"][0]["event"] = "native_action_invocation_forged"
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.restore(tampered, self.checkpoint, preview["preview_id"], confirmed=True)
        self.active_path.write_bytes(b'{"different":')
        self.active_path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.restore(self.archive, self.checkpoint, preview["preview_id"], confirmed=True)

    def test_restore_refuses_to_replace_a_healthy_chain_already_containing_anchor(self):
        self.active_path.write_bytes((self.root / "source-audit.jsonl").read_bytes())
        self.active_path.chmod(0o600)
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.preview_restore(self.archive, self.checkpoint)

    def test_restore_requires_checkpoint_from_pinned_anchor(self):
        other = audit.RecoveryAuditStore(self.root / "other.jsonl")
        other.append("native_action_invocation_other_chain", {})
        other_checkpoint = other.export_checkpoint()
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.preview_restore(self.archive, other_checkpoint)

    def test_export_through_trusted_checkpoint_excludes_unanchored_tail(self):
        self.source.append("native_action_invocation_unanchored_tail", {"outcome": "later"})
        full = self.source.export_archive()
        anchored = self.source.export_archive(self.checkpoint)
        self.assertEqual(full["record_count"], 2)
        self.assertEqual(anchored["record_count"], 1)
        self.assertEqual(anchored["head"], self.checkpoint["head"])
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            self.recovery.preview_restore(full, self.checkpoint)
        self.assertEqual(self.recovery.preview_restore(anchored, self.checkpoint)["record_count"], 1)

    def test_archive_export_is_content_bound_and_validated(self):
        self.assertEqual(audit._validate_recovery_archive(self.archive)["head"], self.checkpoint["head"])
        tampered = dict(self.archive)
        tampered["head"] = "f" * 64
        with self.assertRaises(audit.RecoveryAuditIntegrityError):
            audit._validate_recovery_archive(tampered)

if __name__ == "__main__":
    unittest.main()
