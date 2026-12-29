"""Tests for capability status and dependency evaluation."""
import unittest

from capability_manager import (build_capability_manifest, capability_is_supported, capability_support_evidence)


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
        self.assertEqual(items["native-actions"]["state"], "blocked")
        self.assertEqual(items["local-inference"]["state"], "active")

    def test_capability_cards_are_backed_by_versioned_manifest_metadata(self):
        manifest = build_capability_manifest(
            {"offline_mode": False}, {"connected": True}, {"connected": True},
            {"connected": True}, {"status": "ready", "capabilities": {}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["model-manager"]["capability_type"], "model_manager")
        self.assertIn("models.write", items["model-manager"]["required_permissions"])
        self.assertEqual(items["native-actions"]["capability_version"], "1.0.0")
        self.assertGreaterEqual(len(manifest["manifest_catalogue"]), len(items))

    def test_unknown_capabilities_are_not_claimed_as_supported(self):
        self.assertFalse(capability_is_supported("future-discord"))
        self.assertIsNone(capability_support_evidence("future-discord"))

    def test_builtin_manifest_without_explicit_supported_field_uses_evidence_gate(self):
        from capability_contracts import builtin_capability_manifests

        for item in builtin_capability_manifests():
            self.assertTrue(capability_is_supported(item["id"]))

    def test_every_supported_builtin_has_explicit_implementation_and_regression_evidence(self):
        from pathlib import Path
        from capability_contracts import builtin_capability_manifests

        root = Path(__file__).resolve().parents[1]
        manifest = build_capability_manifest(
            {"offline_mode": False}, {"connected": True}, {"connected": True},
            {"connected": True}, {"status": "ready", "capabilities": {}}, False,
        )
        catalogue = {item["id"]: item for item in manifest["manifest_catalogue"]}
        for builtin in builtin_capability_manifests():
            item = catalogue[builtin["id"]]
            self.assertTrue(item["supported"], builtin["id"])
            self.assertTrue((root / item["implementation_evidence"]["module"]).is_file())
            self.assertTrue((root / item["implementation_evidence"]["tests"]).is_file())


    def test_native_twitch_capability_uses_first_party_runtime_not_external_discovery(self):
        manifest = build_capability_manifest(
            {"offline_mode": False}, {"connected": True}, {"connected": False},
            {"connected": True}, {"status": "inactive", "capabilities": {}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["native-twitch-connection"]["state"], "active")
        self.assertEqual(items["native-twitch-connection"]["title"], "Native Twitch connection")
        self.assertEqual(items["native-actions"]["state"], "not_configured")
        self.assertFalse(any("streamerbot" in item["id"] for item in items.values()))

    def test_manifest_distinguishes_not_configured_disconnected_and_disabled(self):
        manifest = build_capability_manifest(
            {"chat_output_enabled": False, "offline_mode": False,
             "stream_events_json": "{}", "event_response_events_json": "{}"},
            {"connected": False}, {"connected": False}, {"connected": False},
            {"status": "disconnected", "capabilities": {}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["twitch-chat-output"]["state"], "disabled")
        self.assertEqual(items["native-twitch-connection"]["state"], "disconnected")
        self.assertEqual(items["event-reactions"]["state"], "not_configured")
        self.assertEqual(items["model-manager"]["state"], "active")
        self.assertEqual(manifest["manifest_version"], 1)
        self.assertTrue(all(item["manifest_version"] == 1 for item in items.values()))
        self.assertTrue(all("permission_scope" in item for item in items.values()))
        self.assertIn("no manifest can invoke shell", manifest["execution_policy"])

    def test_disabled_capabilities_are_not_reported_as_failures(self):
        manifest = build_capability_manifest(
            {"chat_output_enabled": True, "offline_mode": False},
            {"connected": True}, {"connected": True}, {"connected": True},
            {"status": "ready", "capabilities": {}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["viewer-memory"]["state"], "disabled")
        self.assertEqual(items["native-actions"]["state"], "not_configured")

    def test_untrusted_settings_json_is_bounded_and_ignored(self):
        manifest = build_capability_manifest(
            {
                "offline_mode": False,
                "action_allowlist_json": '["' + ('x' * 5000) + '"]',
                "stream_events_json": '{"events": [' + ','.join('1' for _ in range(600)) + ']}',
                "event_response_events_json": '{"events": [' + ','.join('1' for _ in range(600)) + ']}',
            },
            {"connected": True}, {"connected": True}, {"connected": True},
            {"status": "ready", "capabilities": {str(i): True for i in range(10000)}}, False,
        )
        items = {item["id"]: item for item in manifest["capabilities"]}
        self.assertEqual(items["native-actions"]["state"], "not_configured")
        self.assertIn("0 response event(s)", items["event-reactions"]["description"])
        self.assertEqual(len(manifest["discovered_capability_names"]), 100)

    def test_malformed_nested_settings_json_does_not_break_manifest(self):
        manifest = build_capability_manifest(
            {"offline_mode": False, "stream_events_json": "{", "event_response_events_json": "[]"},
            {"connected": False}, {"connected": False}, {"connected": False},
            {"status": "unknown", "capabilities": []}, False,
        )
        self.assertEqual(manifest["discovered_capability_names"], [])


if __name__ == "__main__":
    unittest.main()
