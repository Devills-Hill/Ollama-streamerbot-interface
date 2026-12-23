from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from action_invocation_journal import ActionInvocationJournal


class ActionInvocationJournalTests(unittest.TestCase):
    def test_records_lifecycle_without_arguments_or_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            journal = ActionInvocationJournal(path)
            journal.record("job-1", "action-1", "default", "pending")
            journal.record("job-1", "action-1", "default", "running")
            journal.record("job-1", "action-1", "default", "completed")
            snapshot = journal.snapshot()
            self.assertEqual([r["status"] for r in snapshot["records"]], ["completed"])
            self.assertNotIn("arguments", path.read_text())
            if os.name == "posix":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_startup_marks_pending_and_running_interrupted_without_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invocations.json"
            first = ActionInvocationJournal(path)
            first.record("pending-1", "a", "default", "pending")
            first.record("running-1", "b", "alerts", "pending")
            first.record("running-1", "b", "alerts", "running")
            first.record("done-1", "c", "default", "pending")
            first.record("done-1", "c", "default", "completed")
            restarted = ActionInvocationJournal(path)
            snap = restarted.snapshot()
            states = {r["job_id"]: r["status"] for r in snap["records"]}
            self.assertEqual(states["pending-1"], "interrupted")
            self.assertEqual(states["running-1"], "interrupted")
            self.assertEqual(states["done-1"], "completed")
            self.assertFalse(snap["recovery"]["replayed"])
            self.assertEqual(snap["recovery"]["interrupted_count"], 2)

    def test_rejects_invalid_transitions_and_mutating_terminal_records(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            with self.assertRaises(ValueError):
                journal.record("x", "a", "default", "running")
            journal.record("x", "a", "default", "pending")
            journal.record("x", "a", "default", "running")
            journal.record("x", "a", "default", "failed")
            with self.assertRaises(ValueError):
                journal.record("x", "a", "default", "completed")

    def test_rejects_symlink_and_permissive_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(ValueError):
                ActionInvocationJournal(link)
            if os.name == "posix":
                target.chmod(0o644)
                with self.assertRaises(PermissionError):
                    ActionInvocationJournal(target)




    def test_pending_invocation_can_be_marked_failed_before_runner_start(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record("not-started", "action-a", "default", "pending")
            result = journal.record("not-started", "action-a", "default", "failed")
            self.assertEqual(result["status"], "failed")

    def test_operator_acknowledgement_is_metadata_only_and_never_replays(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.json"
            journal = ActionInvocationJournal(path)
            journal.record("interrupted-1", "action-a", "default", "pending")
            restarted = ActionInvocationJournal(path)
            result = restarted.acknowledge_interrupted(["interrupted-1"])
            self.assertEqual(result["acknowledged"], ["interrupted-1"])
            self.assertFalse(result["replayed"])
            record = restarted.snapshot()["records"][0]
            self.assertEqual(record["status"], "interrupted")
            self.assertTrue(record["acknowledged_at"])
            repeated = restarted.acknowledge_interrupted(["interrupted-1"])
            self.assertEqual(repeated["revision"], result["revision"])
            self.assertEqual(ActionInvocationJournal(path).snapshot()["records"][0]["status"], "interrupted")

    def test_operator_cannot_acknowledge_non_interrupted_or_unknown_invocations(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json")
            journal.record("pending-1", "action-a", "default", "pending")
            with self.assertRaises(ValueError):
                journal.acknowledge_interrupted(["pending-1"])
            with self.assertRaises(ValueError):
                journal.acknowledge_interrupted(["missing"])


    def test_retention_prunes_terminal_records_before_active_records(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json", max_records=2)
            journal.record("active", "action-a", "default", "pending")
            journal.record("finished", "action-b", "default", "pending")
            journal.record("finished", "action-b", "default", "completed")
            journal.record("new", "action-c", "default", "pending")
            records = journal.snapshot()["records"]
            self.assertEqual({item["job_id"] for item in records}, {"active", "new"})
            self.assertEqual(next(item for item in records if item["job_id"] == "active")["status"], "pending")

    def test_retention_rejects_new_invocation_when_all_retained_records_are_active(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "journal.json", max_records=2)
            journal.record("active-a", "action-a", "default", "pending")
            journal.record("active-b", "action-b", "default", "pending")
            with self.assertRaises(ValueError):
                journal.record("active-c", "action-c", "default", "pending")
            self.assertEqual(journal.snapshot()["retained"], 2)



if __name__ == "__main__":
    unittest.main()
