from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from action_invocation_journal import ActionInvocationJournal


class ArchiveOnlyHistorySnapshotTests(unittest.TestCase):
    def _configured_journal(self, root: Path) -> ActionInvocationJournal:
        runtime = root / "runtime"
        runtime.mkdir(mode=0o700)
        archive_path = root / "external" / "idempotency-archive.json"
        journal = ActionInvocationJournal(
            runtime / "invocations.json", max_records=1,
            idempotency_archive_path=archive_path,
        )
        journal.record("job-one", "action-one", "default", "completed",
                       idempotency_key="provider:one")
        exported = journal.export_idempotency_archive()
        journal.bootstrap_configured_idempotency_archive(exported)
        journal.record("job-two", "action-two", "default", "completed",
                       idempotency_key="provider:two")
        journal.record("job-three", "action-three", "default", "completed",
                       idempotency_key="provider:three")
        return journal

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
            journal.record("job-four", "action-four", "default", "completed",
                           idempotency_key="provider:four")
            with self.assertRaisesRegex(ValueError, "changed while browsing"):
                journal.list_archive_only_invocations(
                    limit=1, offset=1, expected_snapshot=first["snapshot_token"]
                )

    def test_archive_history_rejects_malformed_snapshot_token(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = self._configured_journal(Path(directory))
            with self.assertRaisesRegex(ValueError, "snapshot token is invalid"):
                journal.list_archive_only_invocations(expected_snapshot="not-a-token")
