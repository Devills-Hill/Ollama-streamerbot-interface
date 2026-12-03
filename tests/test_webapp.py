"""Offline regression tests for the Docker web control plane."""
import importlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_TEMP = tempfile.TemporaryDirectory(prefix="nr5-web-tests-")
os.environ["APP_DATA_DIR"] = _TEMP.name
os.environ["WEB_UI_TOKEN"] = "test-token-that-is-long-enough-123456"
import webapp


class WebSettingsTests(unittest.TestCase):
    def setUp(self):
        self.settings_path = webapp.SETTINGS_FILE
        self.original = self.settings_path.read_text(encoding="utf-8") if self.settings_path.exists() else None
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text('{"bot_login":"saint_prototype_nr5"}', encoding="utf-8")

    def tearDown(self):
        if self.original is None:
            self.settings_path.unlink(missing_ok=True)
        else:
            self.settings_path.write_text(self.original, encoding="utf-8")

    def test_only_allowlisted_settings_are_exposed(self):
        webapp.SETTINGS_FILE.write_text(
            '{"bot_login":"saint_prototype_nr5","stream_password":"secret","action_allowlist_json":"[1]"}',
            encoding="utf-8",
        )
        self.assertEqual(webapp.safe_settings(), {"bot_login": "saint_prototype_nr5"})

    def test_valid_personality_settings_are_merged(self):
        merged = webapp.validate_settings({"personality_state": "angry", "personality_intensity": 88})
        self.assertEqual(merged["bot_login"], "saint_prototype_nr5")
        self.assertEqual(merged["personality_state"], "angry")
        self.assertEqual(merged["personality_intensity"], 88)

    def test_rejects_secret_and_action_settings(self):
        with self.assertRaises(ValueError):
            webapp.validate_settings({"stream_password": "do-not-accept"})
        with self.assertRaises(ValueError):
            webapp.validate_settings({"action_execution_enabled": True})

    def test_rejects_out_of_range_values_and_boolean_as_integer(self):
        for payload in (
            {"personality_intensity": 101},
            {"num_ctx": 999999},
            {"temperature": 3.0},
            {"top_k": True},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_atomic_save_round_trips_validated_settings(self):
        merged = webapp.validate_settings({"personality_preset": "Quiet observer"})
        webapp.atomic_save_settings(merged)
        self.assertEqual(webapp.read_settings()["personality_preset"], "Quiet observer")
        self.assertEqual(webapp.SETTINGS_FILE.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
