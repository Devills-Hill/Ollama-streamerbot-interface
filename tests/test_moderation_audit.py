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

    def test_append_fails_closed_when_revision_is_exhausted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            original = {
                "schema_version": 1, "revision": 2**63 - 1, "records": [],
            }
            path.write_text(json.dumps(original), encoding="utf-8")
            path.chmod(0o600)
            store = ModerationAuditStore(path)
            with self.assertRaises(OSError):
                store.append("ban", "user-1", "sent")
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(after, original)

    def test_rejects_invalid_operation_status_and_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ModerationAuditStore(Path(directory) / "audit.json")
            for operation, status in (("shell", "sent"), ("ban", "success"), ([], "sent"), ("ban", [])):
                with self.assertRaises(ValueError):
                    store.append(operation, "user", status)
            for limit in (0, 501, True):
                with self.assertRaises(ValueError):
                    store.snapshot(limit=limit)

    def test_corrupt_document_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text('{"schema_version":99}')
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                ModerationAuditStore(path).snapshot()


class ModerationAuditFingerprintSecurityTests(unittest.TestCase):
    def test_fingerprint_uses_private_installation_key_and_is_stable(self):
        with tempfile.TemporaryDirectory() as directory:
            audit_path = Path(directory) / "nested" / "audit.json"
            store = ModerationAuditStore(audit_path)
            first = store.append("ban", "known-user-id", "sent")
            second = store.append("unban", "known-user-id", "sent")
            key_path = Path(str(audit_path) + ".key")
            self.assertTrue(key_path.is_file())
            self.assertEqual(key_path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(first["target_fingerprint"], second["target_fingerprint"])
            self.assertEqual(first["fingerprint_scheme"], "hmac-sha256-v1")
            self.assertNotEqual(first["target_fingerprint"], "known-user-id")
            self.assertNotIn("known-user-id", audit_path.read_text(encoding="utf-8"))

    def test_rejects_malformed_record_types_without_type_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 1,
                "records": [{"id": "a" * 32, "timestamp": "now", "operation": [],
                    "target_fingerprint": "b" * 16, "status": "sent"}]
            }), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                ModerationAuditStore(path).snapshot()


    def test_refuses_audit_file_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external = root / "external.json"
            external.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            external.chmod(0o600)
            link = root / "audit.json"
            link.symlink_to(external)
            with self.assertRaises(OSError):
                ModerationAuditStore(link).snapshot()


class ModerationAuditLegacyCompatibilityTests(unittest.TestCase):
    def test_reads_legacy_unkeyed_fingerprint_records_without_rewriting_them(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            legacy = {
                "schema_version": 1, "revision": 1,
                "records": [{"id": "c" * 32, "timestamp": "2026-12-23T12:00:00Z",
                    "operation": "timeout", "target_fingerprint": "d" * 16, "status": "sent"}]
            }
            path.write_text(json.dumps(legacy), encoding="utf-8")
            path.chmod(0o600)
            snapshot = ModerationAuditStore(path).snapshot()
            self.assertEqual(snapshot["records"], legacy["records"])
            self.assertFalse(Path(str(path) + ".key").exists())
