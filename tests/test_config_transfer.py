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

    def test_import_rejects_secret_fields_and_unsupported_schema(self):
        hardware = {"tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 4, "gpu_layers": 0, "context_size": 4096, "parallel": 1}
        validator = lambda value: value
        with self.assertRaises(ValueError):
            validate_configuration_import({"schema_version": 1, "settings": {"stream_password": "secret"}, "hardware": hardware, "character_profile": default_character_profile(), "model_parameters": {}}, validator, validator, validate_character_profile, validate_model_parameter_bundle)
        with self.assertRaises(ValueError):
            validate_configuration_import({"schema_version": 99, "settings": {"temperature": 0.7}, "hardware": hardware, "character_profile": default_character_profile(), "model_parameters": {}}, validator, validator, validate_character_profile, validate_model_parameter_bundle)

    def test_import_summary_identifies_restart_required_settings(self):
        current = {"temperature": 0.7, "model": "a.gguf"}
        candidate = {"temperature": 0.5, "model": "b.gguf"}
        hardware = {"context_size": 4096, "parallel": 1}
        summary = import_summary(current, candidate, hardware, {"context_size": 8192, "parallel": 1})
        self.assertEqual(summary["changed_settings"], ["model", "temperature"])
        self.assertTrue(summary["requires_runtime_restart"])


if __name__ == "__main__":
    unittest.main()
