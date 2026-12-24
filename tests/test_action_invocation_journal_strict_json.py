from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from action_invocation_journal import ActionInvocationJournal, inspect_journal_evidence


class StrictInvocationJournalJsonTests(unittest.TestCase):
    def _private_file(self, path: Path, payload: str) -> None:
        path.write_text(payload, encoding="utf-8")
        if os.name == "posix":
            path.chmod(0o600)

    def test_active_journal_rejects_duplicate_keys_and_nonstandard_numbers(self):
        invalid_documents = (
            '{"schema_version":1,"schema_version":1,"revision":0,"records":[]}',
            '{"schema_version":1,"revision":0,"records":[{"job_id":"a","job_id":"b","action_id":"x","queue_id":"default","status":"pending","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}]}',
            '{"schema_version":1,"revision":NaN,"records":[]}',
            '{"schema_version":1,"revision":Infinity,"records":[]}',
            '{"schema_version":1,"revision":0,"records":' + '[' * 1500 + '0' + ']' * 1500 + '}',
        )
        for payload in invalid_documents:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "journal.json"
                self._private_file(path, payload)
                with self.assertRaises(ValueError):
                    ActionInvocationJournal(path)

    def test_evidence_preview_rejects_duplicate_keys_and_nonstandard_numbers(self):
        invalid_documents = (
            '{"schema_version":1,"schema_version":1,"revision":0,"records":[]}',
            '{"schema_version":1,"revision":0,"records":[{"job_id":"a","job_id":"b","action_id":"x","queue_id":"default","status":"pending","created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}]}',
            '{"schema_version":1,"revision":NaN,"records":[]}',
            '{"schema_version":1,"revision":-Infinity,"records":[]}',
            '{"schema_version":1,"revision":0,"records":' + '[' * 1500 + '0' + ']' * 1500 + '}',
        )
        for payload in invalid_documents:
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                recovery = root / "journal-recovery"
                recovery.mkdir(mode=0o700)
                if os.name == "posix":
                    recovery.chmod(0o700)
                evidence = recovery / "native_action_invocations-invalid.candidate"
                self._private_file(evidence, payload)
                with self.assertRaises(ValueError):
                    inspect_journal_evidence(root, evidence.name)


if __name__ == "__main__":
    unittest.main()
