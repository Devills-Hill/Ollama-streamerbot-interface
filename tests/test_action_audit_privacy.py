"""Privacy regression tests for the current web application audit log."""

import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import webapp


class ActionAuditPrivacyTests(unittest.TestCase):
    def test_action_audit_records_only_non_sensitive_operation_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(
                webapp, "AUDIT_FILE", root / "audit.jsonl"
            ):
                webapp.append_audit_event(
                    "action_execution_requested",
                    {"action_id_hash": "a" * 64},
                )
            record = json.loads((root / "audit.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(record["event"], "action_execution_requested")
        self.assertEqual(record["metadata"], {"action_id_hash": "a" * 64})
        encoded = json.dumps(record).casefold()
        for forbidden in ("arguments", "password", "viewer_memory", "secret-value"):
            self.assertNotIn(forbidden, encoded)

    def test_action_definition_audit_accepts_only_hashed_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(
                webapp, "AUDIT_FILE", root / "audit.jsonl"
            ):
                webapp.append_audit_event(
                    "native_action_definition_saved", {"action_id_hash": "b" * 16},
                )
                with self.assertRaises(ValueError):
                    webapp.append_audit_event(
                        "native_action_definition_saved", {"action_id_hash": "raw-action-id"},
                    )
            record = json.loads((root / "audit.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(record["event"], "native_action_definition_saved")
        self.assertEqual(record["metadata"], {"action_id_hash": "b" * 16})

    def test_audit_hashes_raw_identifiers_before_persistence(self):
        character_id = "private-character-id"
        character_name = "Private Character Name"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(
                webapp, "AUDIT_FILE", root / "audit.jsonl"
            ):
                webapp.append_audit_event(
                    "character_loaded",
                    {"character_id": character_id, "name": character_name},
                )
            record = json.loads((root / "audit.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(record["metadata"], {
            "character_id_hash": hashlib.sha256(character_id.encode()).hexdigest()[:16],
            "name_hash": hashlib.sha256(character_name.encode()).hexdigest()[:16],
        })
        encoded = json.dumps(record)
        self.assertNotIn(character_id, encoded)
        self.assertNotIn(character_name, encoded)

    def test_twitch_redemption_audit_normalizes_status_and_hashes_reward_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(
                webapp, "AUDIT_FILE", root / "audit.jsonl"
            ):
                webapp.append_audit_event(
                    "twitch_reward_redemption_status_updated",
                    {"status": "unfulfilled", "reward_id": "private-reward-id"},
                )
            record = json.loads((root / "audit.jsonl").read_text(encoding="utf-8").strip())
        self.assertEqual(record["metadata"]["status"], "UNFULFILLED")
        self.assertNotIn("reward_id", record["metadata"])
        self.assertEqual(
            record["metadata"]["reward_id_hash"],
            hashlib.sha256(b"private-reward-id").hexdigest()[:16],
        )

    def test_audit_rejects_unregistered_event_and_unbounded_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(
                webapp, "AUDIT_FILE", root / "audit.jsonl"
            ):
                with self.assertRaises(ValueError):
                    webapp.append_audit_event("arbitrary_event", {})
                with self.assertRaises(ValueError):
                    webapp.append_audit_event(
                        "action_execution_requested", {str(index): index for index in range(13)}
                    )
            self.assertFalse((root / "audit.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
