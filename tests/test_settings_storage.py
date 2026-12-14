"""Regression tests for safe local inference URLs and durable settings storage."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import streamerbot_ai
from streamerbot_ai import Settings, validate_local_llama_url


class SettingsStorageTests(unittest.TestCase):
    def test_non_object_settings_json_falls_back_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            with patch.object(streamerbot_ai, "CONFIG_FILE", path):
                for invalid in ("[]", "null", '"settings"', "42"):
                    path.write_text(invalid, encoding="utf-8")
                    self.assertEqual(Settings.load(), Settings())

    def test_wrong_typed_values_are_reset_individually(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({"temperature": "hot", "top_k": True,
                                       "proactive_enabled": "yes", "model": 7}), encoding="utf-8")
            with patch.object(streamerbot_ai, "CONFIG_FILE", path):
                settings = Settings.load()
            self.assertEqual(settings.temperature, Settings().temperature)
            self.assertEqual(settings.top_k, Settings().top_k)
            self.assertEqual(settings.proactive_enabled, Settings().proactive_enabled)
            self.assertEqual(settings.model, Settings().model)


    def test_out_of_range_numeric_settings_fall_back_to_safe_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({
                "temperature": 999, "top_p": -1, "top_k": 999999,
                "repeat_penalty": 0, "num_ctx": -10, "num_predict": 0,
                "request_timeout": -1, "context_messages": 100000,
                "max_pending_replies": 1000000,
            }), encoding="utf-8")
            with patch.object(streamerbot_ai, "CONFIG_FILE", path):
                settings = Settings.load()
            defaults = Settings()
            for field in ("temperature", "top_p", "top_k", "repeat_penalty",
                          "num_ctx", "num_predict", "request_timeout",
                          "context_messages", "max_pending_replies"):
                self.assertEqual(getattr(settings, field), getattr(defaults, field))

    def test_settings_save_replaces_atomically_and_cleans_temp_file(self):
        with tempfile.TemporaryDirectory() as directory:
            app_dir = Path(directory) / "config"
            target = app_dir / "settings.json"
            with patch.object(streamerbot_ai, "APP_DIR", app_dir), patch.object(streamerbot_ai, "CONFIG_FILE", target):
                Settings(model="test-model").save()
                self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["model"], "test-model")
                self.assertEqual(list(app_dir.glob(".settings-*.tmp")), [])

    def test_llama_endpoint_must_be_loopback_and_clean_v1_url(self):
        for url in ("http://127.0.0.1:8081/v1", "http://localhost/v1/", "http://[::1]:8081/v1"):
            self.assertEqual(validate_local_llama_url(url), url)
        for url in ("https://127.0.0.1/v1", "http://192.168.1.5:8081/v1",
                    "http://evil.example/v1", "http://user:pass@localhost/v1",
                    "http://localhost/v1?token=x", "http://localhost/api"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_local_llama_url(url)


if __name__ == "__main__":
    unittest.main()
