"""Tests for the non-destructive setup wizard state and overview."""
import tempfile
import unittest
from pathlib import Path

from setup_wizard import build_setup_overview, mark_setup_complete, read_setup_state, reopen_setup


class SetupWizardTests(unittest.TestCase):
    def test_existing_installation_is_detected_without_overwriting_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "settings.json"
            settings.write_text('{"temperature":0.7}', encoding="utf-8")
            overview = build_setup_overview(root, {"bot_login": "localcastbot", "personality_preset": "Balanced companion"},
                {"connected": True}, {"connected": True},
                {"connected": True}, {"status": "ready", "capabilities": {}})
            self.assertTrue(overview["existing_installation"])
            self.assertTrue(overview["required_ready"])
            self.assertEqual(settings.read_text(), '{"temperature":0.7}')

    def test_external_streamerbot_is_not_a_setup_requirement(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(
                Path(directory),
                {"bot_login": "localcastbot", "personality_preset": "Balanced companion"},
                {"connected": True},
                {"connected": False, "status": "inactive", "integration": "streamerbot"},
                {"connected": False},
                {"status": "ready", "capabilities": {}},
            )
            self.assertTrue(overview["required_ready"])
            self.assertNotIn("streamerbot", {step["id"] for step in overview["steps"]})
            native_twitch = next(step for step in overview["steps"] if step["id"] == "native_twitch")
            self.assertFalse(native_twitch["required"])
            self.assertEqual(native_twitch["state"], "optional")

    def test_setup_completion_can_be_reopened(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mark_setup_complete(root)
            self.assertTrue(read_setup_state(root)["completed"])
            reopen_setup(root)
            self.assertFalse(read_setup_state(root)["completed"])

    def test_optional_steps_do_not_block_required_setup(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(Path(directory),
                {"bot_login": "localcastbot", "personality_preset": "Balanced companion"},
                {"connected": True}, {"connected": False},
                {"connected": True}, {"status": "ready", "capabilities": {}})
            self.assertTrue(overview["required_ready"])
            self.assertEqual(overview["steps"][-1]["state"], "optional")


    def test_character_readiness_ignores_non_string_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(
                Path(directory),
                {"bot_login": "localcastbot", "personality_preset": {"unexpected": "value"},
                 "custom_instructions": 123},
                {"connected": True}, {"connected": True},
                {"connected": True}, {"status": "ready", "capabilities": {}},
            )
            character = next(item for item in overview["steps"] if item["id"] == "character")
            self.assertEqual(character["state"], "attention")
            self.assertFalse(overview["required_ready"])

    def test_character_readiness_rejects_unsupported_personality_preset(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(
                Path(directory),
                {"bot_login": "localcastbot", "personality_preset": "Unrecognised preset"},
                {"connected": True}, {"connected": True},
                {"connected": True}, {"status": "ready", "capabilities": {}},
            )
            character = next(item for item in overview["steps"] if item["id"] == "character")
            self.assertEqual(character["state"], "attention")
            self.assertFalse(overview["required_ready"])

    def test_twitch_readiness_rejects_invalid_login_format(self):
        for login in ("invalid login", "name!", "x" * 26, ""):
            with self.subTest(login=login), tempfile.TemporaryDirectory() as directory:
                overview = build_setup_overview(
                    Path(directory),
                    {"bot_login": login, "personality_preset": "Balanced companion"},
                    {"connected": True}, {"connected": True},
                    {"connected": True}, {"status": "ready", "capabilities": {}},
                )
                twitch = next(item for item in overview["steps"] if item["id"] == "twitch")
                self.assertEqual(twitch["state"], "attention")
                self.assertFalse(overview["required_ready"])

    def test_invalid_obs_configuration_is_not_reported_as_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(
                Path(directory),
                {"bot_login": "localcastbot", "personality_preset": "Balanced companion"},
                {"connected": True}, {"connected": True},
                {"connected": True}, {"status": "ready", "capabilities": {}},
                obs={"configured": False, "connected": False, "configuration_valid": False},
            )
            obs_step = next(item for item in overview["steps"] if item["id"] == "obs")
            self.assertEqual(obs_step["state"], "attention")
            self.assertIn("could not be validated", obs_step["detail"])
    def test_setup_overview_includes_safe_offline_event_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            overview = build_setup_overview(
                Path(directory), {"bot_login": "localcastbot", "personality_preset": "Balanced companion"},
                {"connected": True}, {"connected": False},
                {"connected": False}, {"status": "disconnected", "capabilities": {}},
            )
            step = next(item for item in overview["steps"] if item["id"] == "event_preview")
            self.assertEqual(step["state"], "ready")
            self.assertIn("without sending an event", step["detail"])


if __name__ == "__main__":
    unittest.main()
