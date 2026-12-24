"""Tests for versioned secret-filtered configuration transfer."""
import unittest

from config_transfer import export_configuration, import_summary, validate_configuration_import
from character_profile import default_character_profile, validate_character_profile
from model_parameters import validate_model_parameter_bundle


class ConfigurationTransferTests(unittest.TestCase):
    def test_export_excludes_stream_url_and_secret_like_fields(self):
        exported = export_configuration({
            "temperature": 0.7, "stream_url": "ws://user:secret@host", "api_token": "secret",
        }, {"tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 4, "gpu_layers": 0, "context_size": 4096, "parallel": 1}, default_character_profile())
        self.assertIn("temperature", exported["settings"])
        self.assertNotIn("stream_url", exported["settings"])
        self.assertNotIn("api_token", exported["settings"])

    def test_export_redacts_camel_case_and_punctuation_secret_keys_recursively(self):
        exported = export_configuration({
            "temperature": 0.7,
            "apiKey": "must-not-export",
            "accessToken": "must-not-export",
            "streamUrl": "must-not-export",
            "safe_setting": {"private.key": "must-not-export", "quality": "clear"},
        }, {}, {"voiceStyle": "must-not-export", "name": "Companion"})
        serialized = __import__("json").dumps(exported)
        for secret in ("must-not-export", "apiKey", "accessToken", "streamUrl", "private.key", "voiceStyle"):
            self.assertNotIn(secret, serialized)
        self.assertEqual(exported["settings"]["safe_setting"], {"quality": "clear"})
        self.assertEqual(exported["character_profile"]["name"], "Companion")

    def test_import_rejects_camel_case_and_punctuation_secret_keys(self):
        hardware = {"tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 4,
                    "gpu_layers": 0, "context_size": 4096, "parallel": 1}
        validator = lambda value: value
        for secret_key in ("apiKey", "accessToken", "private.key", "streamUrl"):
            package = {
                "schema_version": 1,
                "settings": {"temperature": 0.7, secret_key: "must-not-import"},
                "hardware": hardware,
                "character_profile": default_character_profile(),
                "model_parameters": {},
            }
            with self.subTest(secret_key=secret_key), self.assertRaises(ValueError):
                validate_configuration_import(
                    package, validator, validator, validate_character_profile,
                    validate_model_parameter_bundle,
                )

    def test_import_rejects_secret_fields_and_unsupported_schema(self):
        hardware = {"tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 4, "gpu_layers": 0, "context_size": 4096, "parallel": 1}
        validator = lambda value: value
        with self.assertRaises(ValueError):
            validate_configuration_import({"schema_version": 1, "settings": {"stream_password": "secret"}, "hardware": hardware, "character_profile": default_character_profile(), "model_parameters": {}}, validator, validator, validate_character_profile, validate_model_parameter_bundle)
        with self.assertRaises(ValueError):
            validate_configuration_import({"schema_version": 99, "settings": {"temperature": 0.7}, "hardware": hardware, "character_profile": default_character_profile(), "model_parameters": {}}, validator, validator, validate_character_profile, validate_model_parameter_bundle)

    def test_import_summary_distinguishes_model_reload_from_runtime_restart(self):
        current = {"temperature": 0.7, "model": "a.gguf", "bot_login": "old_bot", "num_ctx": 4096}
        candidate = {"temperature": 0.5, "model": "b.gguf", "bot_login": "new_bot", "num_ctx": 8192}
        hardware = {"context_size": 4096, "parallel": 1}
        summary = import_summary(current, candidate, hardware, hardware)
        self.assertEqual(summary["changed_settings"], ["bot_login", "model", "num_ctx", "temperature"])
        self.assertEqual(summary["restart_required"], ["bot_login"])
        self.assertTrue(summary["requires_runtime_restart"])
        self.assertTrue(summary["model_reload_required"])

    def test_import_summary_does_not_mark_legacy_context_target_as_restart(self):
        current = {"num_ctx": 4096}
        candidate = {"num_ctx": 8192}
        hardware = {"context_size": 4096, "parallel": 1}
        summary = import_summary(current, candidate, hardware, hardware)
        self.assertEqual(summary["restart_required"], [])
        self.assertFalse(summary["requires_runtime_restart"])
        self.assertFalse(summary["model_reload_required"])


if __name__ == "__main__":
    unittest.main()
