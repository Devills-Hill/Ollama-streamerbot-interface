"""Privacy regression tests for Streamer.bot action audit records."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import streamerbot_ai
from streamerbot_ai import Chatbot


class ActionAuditPrivacyTests(unittest.TestCase):
    def test_audit_record_contains_metadata_but_no_action_argument_values(self):
        bot = object.__new__(Chatbot)
        with tempfile.TemporaryDirectory() as directory:
            audit_path = Path(directory) / "action_audit.jsonl"
            bot.action_audit_file = audit_path
            bot.log = lambda _message: None
            with patch.object(streamerbot_ai, "APP_DIR", Path(directory)):
                bot._audit_action("action-123", "Safe scene switch", "requested", "request-456")
            record = json.loads(audit_path.read_text(encoding="utf-8").strip())
        self.assertEqual(record["action_id"], "action-123")
        self.assertEqual(record["action_name"], "Safe scene switch")
        self.assertEqual(record["outcome"], "requested")
        self.assertEqual(record["request_id"], "request-456")
        self.assertFalse({"arguments", "args", "password", "viewer_memory"} & record.keys())


if __name__ == "__main__":
    unittest.main()
