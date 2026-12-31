from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from action_invocation_journal import ActionInvocationJournal


class ArchiveOnlyHistorySnapshotTests(unittest.TestCase):
    def _configured_journal(self, root: Path) -> ActionInvocationJournal:
        runtime = root / "runtime"
        runtime.mkdir(mode=0o700)
        archive_path = root / "external" / "idempotency-archive.json"
        archive_path.parent.mkdir(mode=0o700)
        def record_completed(journal, job_id, action_id, key):
            journal.record(job_id, action_id, "default", "pending", idempotency_key=key)
            journal.record(job_id, action_id, "default", "running", idempotency_key=key)
            journal.record(job_id, action_id, "default", "completed", idempotency_key=key)

        # Bootstrap the configured external archive from a separate verified
        # source journal; the configured journal must never admit keyed work
        # before its external tombstone archive has been installed.
        source = ActionInvocationJournal(runtime / "source-invocations.json", max_records=4)
        record_completed(source, "job-one", "action-one", "provider:one")
        record_completed(source, "job-two", "action-two", "provider:two")
        exported = source.export_idempotency_archive()
        journal = ActionInvocationJournal(
            runtime / "invocations.json", max_records=2,
            idempotency_archive_path=archive_path,
        )
        journal.bootstrap_configured_idempotency_archive(exported)
        record_completed(journal, "job-three", "action-three", "provider:three")
        return journal

    def test_portable_checkpoint_must_match_its_later_chain_prefix(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryAuditStore(Path(directory) / "audit.jsonl")
            store.append("native_action_invocation_archive_only_assessed", {
                "candidate_sha256": hashlib.sha256(b"provider:one").hexdigest(),
                "sha256": "a" * 64, "outcome": "outcome_unknown",
            })
            boundary = store.export_archive()
            checkpoint = store.export_checkpoint()
            later = store.export_archive()
            verified = RecoveryAuditStore.archive_only_assessments_from_archive(
                later, ["provider:one"], trusted_checkpoint=checkpoint,
                max_sequence=boundary["record_count"],
            )
            self.assertEqual(verified[hashlib.sha256(b"provider:one").hexdigest()]["assessment"],
                             "outcome_unknown")
            malformed = dict(checkpoint)
            malformed["checkpoint_id"] = "0" * 64
            with self.assertRaisesRegex(Exception, "fingerprint"):
                RecoveryAuditStore.archive_only_assessments_from_archive(
                    later, ["provider:one"], trusted_checkpoint=malformed,
                    max_sequence=boundary["record_count"],
                )
            mismatched = dict(checkpoint)
            mismatched["head"] = "f" * 64
            unsigned = {key: mismatched[key] for key in
                        ("schema_version", "sequence", "head", "created_at")}
            mismatched["checkpoint_id"] = hashlib.sha256(
                json.dumps(unsigned, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True, allow_nan=False).encode("utf-8")
            ).hexdigest()
            with self.assertRaisesRegex(Exception, "checkpoint prefix"):
                RecoveryAuditStore.archive_only_assessments_from_archive(
                    later, ["provider:one"], trusted_checkpoint=mismatched,
                    max_sequence=boundary["record_count"],
                )

    def test_portable_assessments_are_limited_to_exported_audit_boundary(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryAuditStore(Path(directory) / "audit.jsonl")
            digest = hashlib.sha256(b"provider:one").hexdigest()
            store.append("native_action_invocation_archive_only_assessed", {
                "candidate_sha256": digest, "sha256": "a" * 64,
                "outcome": "outcome_unknown",
            })
            first = store.export_archive()
            store.append("native_action_invocation_archive_only_assessed", {
                "candidate_sha256": digest, "sha256": "a" * 64,
                "outcome": "operator_reports_completed",
            })
            later = store.export_archive()
            before = RecoveryAuditStore.archive_only_assessments_from_archive(
                later, ["provider:one"], max_sequence=first["record_count"]
            )
            after = RecoveryAuditStore.archive_only_assessments_from_archive(
                later, ["provider:one"]
            )
            self.assertEqual(before[digest]["assessment"], "outcome_unknown")
            self.assertEqual(after[digest]["assessment"], "operator_reports_completed")
            with self.assertRaisesRegex(ValueError, "sequence boundary"):
                RecoveryAuditStore.archive_only_assessments_from_archive(
                    later, ["provider:one"], max_sequence=later["record_count"] + 1
                )

    def test_audit_assessment_snapshot_returns_chain_boundary_with_assessments(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryAuditStore(Path(directory) / "audit.jsonl")
            store.append("native_action_invocation_archive_only_assessed", {
                "candidate_sha256": hashlib.sha256(b"provider:one").hexdigest(),
                "sha256": "a" * 64,
                "outcome": "outcome_unknown",
            })
            snapshot = store.archive_only_assessments_snapshot(["provider:one"])
            self.assertEqual(snapshot["audit_sequence"], 1)
            self.assertEqual(snapshot["audit_head"], snapshot["assessments"][
                hashlib.sha256(b"provider:one").hexdigest()
            ]["audit_hash"])
            self.assertEqual(
                store.archive_only_assessments(["provider:one"]),
                snapshot["assessments"],
            )

    def test_archive_history_pages_are_bound_to_verified_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            first = journal.list_archive_only_invocations(limit=1)
            self.assertEqual(first["status"], "verified")
            self.assertEqual(first["total"], 2)
            self.assertEqual(first["returned"], 1)
            self.assertEqual(len(first["snapshot_token"]), 64)

            second = journal.list_archive_only_invocations(
                limit=1, offset=1, expected_snapshot=first["snapshot_token"]
            )
            self.assertEqual(second["records"][0]["idempotency_key"], "provider:one")
            with self.assertRaisesRegex(ValueError, "changed while browsing"):
                journal.list_archive_only_invocations(
                    limit=1, offset=1, status_filter="terminal",
                    expected_snapshot=first["snapshot_token"]
                )

    def test_archive_history_rejects_snapshot_after_journal_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            first = journal.list_archive_only_invocations(limit=1)
            journal.record("job-four", "action-four", "default", "pending")
            journal.record("job-four", "action-four", "default", "running")
            journal.record("job-four", "action-four", "default", "completed")
            with self.assertRaisesRegex(ValueError, "changed while browsing"):
                journal.list_archive_only_invocations(
                    limit=1, offset=1, expected_snapshot=first["snapshot_token"]
                )

    def test_archive_history_rejects_malformed_snapshot_token(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            with self.assertRaisesRegex(ValueError, "snapshot token is invalid"):
                journal.list_archive_only_invocations(expected_snapshot="not-a-token")

    def test_assessment_changes_invalidate_archive_history_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            state = {"outcome": "outcome_unknown"}
            archive_sha256 = json.loads(
                journal.idempotency_archive_path.read_text(encoding="utf-8")
            )["sha256"]
            def lookup(keys):
                return {
                    hashlib.sha256(key.encode("utf-8")).hexdigest(): {
                        "assessment": state["outcome"],
                        "archive_sha256": archive_sha256,
                        "audit_sequence": 1,
                        "audit_hash": "a" * 64,
                        "recorded_at": "2026-12-26T00:00:00Z",
                        "assertion_verified": False,
                    }
                    for key in keys if key == "provider:one"
                }
            first = journal.list_archive_only_invocations(
                limit=1, assessment_lookup=lookup
            )
            state["outcome"] = "operator_reports_completed"
            with self.assertRaisesRegex(ValueError, "changed while browsing"):
                journal.list_archive_only_invocations(
                    limit=1, offset=1, expected_snapshot=first["snapshot_token"],
                    assessment_lookup=lookup,
                )

    def test_archive_history_rejects_malformed_assessment_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            bad_lookup = lambda keys: {
                "f" * 64: {
                    "assessment": "outcome_unknown",
                    "archive_sha256": "a" * 64,
                    "audit_sequence": 1,
                    "audit_hash": "b" * 64,
                    "recorded_at": "2026-12-26T00:00:00Z",
                    "assertion_verified": False,
                }
            }
            with self.assertRaisesRegex(ValueError, "invalid or unrelated"):
                journal.list_archive_only_invocations(
                    assessment_lookup=bad_lookup
                )

            incomplete_lookup = lambda keys: {
                hashlib.sha256("provider:one".encode("utf-8")).hexdigest(): {
                    "assessment": "outcome_unknown",
                }
            }
            with self.assertRaisesRegex(ValueError, "invalid or unrelated"):
                journal.list_archive_only_invocations(
                    assessment_lookup=incomplete_lookup
                )

    def test_archive_history_rejects_assessment_for_different_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            lookup = lambda keys: {
                hashlib.sha256("provider:one".encode("utf-8")).hexdigest(): {
                    "assessment": "outcome_unknown",
                    "archive_sha256": "0" * 64,
                    "audit_sequence": 1,
                    "audit_hash": "b" * 64,
                    "recorded_at": "2026-12-26T00:00:00Z",
                    "assertion_verified": False,
                }
            }
            with self.assertRaisesRegex(ValueError, "invalid or unrelated"):
                journal.list_archive_only_invocations(assessment_lookup=lookup)

    def test_export_verification_distinguishes_portable_and_local_audit_boundaries(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            journal = self._configured_journal(root)
            document = journal.export_archive_only_history()
            self.assertEqual(document["filter"]["assessment_status"], "all")
            self.assertEqual(document["audit_snapshot"]["sequence"], 0)
            audit = RecoveryAuditStore(root / "audit.jsonl")
            portable = journal.verify_archive_only_history_export(
                document, audit_archive=audit.export_archive()
            )
            self.assertTrue(portable["audit_snapshot_matched"])
            self.assertEqual(
                portable["audit_snapshot_verification"],
                "portable_archive_boundary_matched",
            )

            local = journal.verify_archive_only_history_export(
                document, assessment_lookup=lambda keys: {}
            )
            self.assertIsNone(local["audit_snapshot_matched"])
            self.assertEqual(
                local["audit_snapshot_verification"],
                "not_checked_by_assessment_lookup",
            )
            with self.assertRaisesRegex(ValueError, "invalid snapshot"):
                journal.verify_archive_only_history_export(
                    document, assessment_lookup=lambda keys: []
                )

    def test_assessment_filter_uses_one_snapshot_for_membership_and_page(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            archive_sha256 = json.loads(
                journal.idempotency_archive_path.read_text(encoding="utf-8")
            )["sha256"]
            def lookup(keys):
                return {
                    hashlib.sha256("provider:one".encode("utf-8")).hexdigest(): {
                        "assessment": "outcome_unknown",
                        "archive_sha256": archive_sha256,
                        "audit_sequence": 1,
                        "audit_hash": "b" * 64,
                        "recorded_at": "2026-12-26T00:00:00Z",
                        "assertion_verified": False,
                    }
                }
            page = journal.list_archive_only_invocations(
                limit=10, assessment_filter="assessed", assessment_lookup=lookup
            )
            self.assertEqual([item["idempotency_key"] for item in page["records"]],
                             ["provider:one"])
            self.assertEqual(page["records"][0]["operator_assessment"]["assessment"], "outcome_unknown")
