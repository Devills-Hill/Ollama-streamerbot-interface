"""Tests for capability status and dependency evaluation."""
import unittest

from capability_manager import build_capability_manifest


class CapabilityManifestTests(unittest.TestCase):
    def test_emergency_stop_blocks_chat_and_actions_but_keeps_diagnostics_available(self):
        manifest = build_capability_manifest(
            {"chat_output_enabled": True, "action_execution_enabled": True,
             "action_allowlist_json": '["safe"]', "offline_mode": False},
            {"connected": True}, {"connected": True}, {"connected": True},
            {"status": "ready", "capabilities": {"obs": True}}, True,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["twitch-chat-output"]["state"], "blocked")
        self.assertEqual(items["streamerbot-actions"]["state"], "blocked")
        self.assertEqual(items["local-inference"]["state"], "active")

    def test_disabled_capabilities_are_not_reported_as_failures(self):
        manifest = build_capability_manifest(
            {"chat_output_enabled": True, "offline_mode": False},
            {"connected": True}, {"connected": True}, {"connected": True},
            {"status": "ready", "capabilities": {}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["viewer-memory"]["state"], "available")
        self.assertEqual(items["streamerbot-actions"]["state"], "available")


if __name__ == "__main__":
    unittest.main()
