"""Regression coverage for approved dashboard audit events."""
import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import _test_environment  # noqa: F401 - configure isolated APP_DATA_DIR before webapp import
import webapp


class CharacterLibraryAuditEventTests(unittest.TestCase):
    def test_all_character_library_actions_are_accepted_by_audit_log(self):
        events = (
            "character_created",
            "character_saved",
            "character_loaded",
            "character_deleted",
            "character_exported",
            "character_imported",
        )
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            audit_file = data_dir / "audit.jsonl"
            with patch.object(webapp, "DATA_DIR", data_dir), patch.object(webapp, "AUDIT_FILE", audit_file):
                for event in events:
                    webapp.append_audit_event(event, {"character_id": "a1b2c3d4e5f6"})
            records = [json.loads(line) for line in audit_file.read_text(encoding="utf-8").splitlines()]
        self.assertEqual([record["event"] for record in records], list(events))
        expected_hash = hashlib.sha256(b"a1b2c3d4e5f6").hexdigest()[:16]
        self.assertTrue(all(record["metadata"]["character_id_hash"] == expected_hash for record in records))
        self.assertTrue(all("character_id" not in record["metadata"] for record in records))

    def test_unknown_audit_event_remains_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported audit event"):
            webapp.append_audit_event("arbitrary_event_from_client")


if __name__ == "__main__":
    unittest.main()
