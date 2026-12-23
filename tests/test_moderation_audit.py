import json
import tempfile
import unittest
from pathlib import Path

from moderation_audit import ModerationAuditStore


class ModerationAuditStoreTests(unittest.TestCase):
    def test_records_only_fingerprint_and_bounded_result_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ModerationAuditStore(Path(directory) / "audit.json", max_records=2)
            target = "123456789"
            record = store.append("ban", target, "sent")
            self.assertNotIn(target, json.dumps(record))
            self.assertEqual(len(record["target_fingerprint"]), 16)
            self.assertEqual(record["operation"], "ban")
            self.assertEqual(record["status"], "sent")
            self.assertEqual(store.snapshot()["retained"], 1)
            self.assertEqual((Path(directory) / "audit.json").stat().st_mode & 0o777, 0o600)

    def test_retention_and_newest_first_order(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ModerationAuditStore(Path(directory) / "audit.json", max_records=2)
            store.append("timeout", "user-1", "sent")
            store.append("ban", "user-2", "unknown")
            store.append("unban", "user-3", "sent")
            snapshot = store.snapshot()
            self.assertEqual(snapshot["retained"], 2)
            self.assertEqual([item["operation"] for item in snapshot["records"]], ["unban", "ban"])

    def test_rejects_invalid_operation_status_and_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ModerationAuditStore(Path(directory) / "audit.json")
            for operation, status in (("shell", "sent"), ("ban", "success")):
                with self.assertRaises(ValueError):
                    store.append(operation, "user", status)
            for limit in (0, 501, True):
                with self.assertRaises(ValueError):
                    store.snapshot(limit=limit)

    def test_corrupt_document_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text('{"schema_version":99}')
            with self.assertRaises(ValueError):
                ModerationAuditStore(path).snapshot()
