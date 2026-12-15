"""Tests for secret-free named configuration profiles."""
import tempfile
import unittest
from pathlib import Path

from config_profiles import (
    create_profile, delete_profile, duplicate_profile, list_profiles,
    profile_apply_summary, read_profile, save_profile, set_active_profile,
)


def validate(settings):
    if not isinstance(settings, dict) or any(not isinstance(key, str) for key in settings):
        raise ValueError("invalid settings")
    return dict(settings)


class ConfigurationProfileTests(unittest.TestCase):
    def test_create_list_duplicate_update_and_delete_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            first = create_profile(Path(directory), "Normal Streaming", {"temperature": 0.7}, validate)
            self.assertEqual(list_profiles(Path(directory))[0]["name"], "Normal Streaming")
            copy = duplicate_profile(Path(directory), first["id"], "Quiet Stream", validate)
            updated = save_profile(Path(directory), copy["id"], "Quiet Stream", {"temperature": 0.4}, validate)
            self.assertEqual(updated["settings"]["temperature"], 0.4)
            delete_profile(Path(directory), first["id"], "DELETE PROFILE " + first["id"])
            self.assertEqual([item["id"] for item in list_profiles(Path(directory))], [copy["id"]])

    def test_profiles_reject_secret_or_unsupported_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "secret settings"):
                create_profile(Path(directory), "Unsafe", {"stream_password": "secret"}, validate)

    def test_active_profile_marker_and_model_reload_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = create_profile(Path(directory), "Model profile", {"model": "qwen.gguf", "temperature": 0.8}, validate)
            set_active_profile(Path(directory), profile["id"])
            self.assertTrue(next(item for item in list_profiles(Path(directory)) if item["id"] == profile["id"])["active"])
            summary = profile_apply_summary({"model": "", "temperature": 0.7}, profile["settings"])
            self.assertEqual(summary["restart_required_keys"], [])
            self.assertTrue(summary["model_reload_required"])
            self.assertEqual(summary["takes_effect"], "after the selected model is reloaded")

    def test_profile_context_target_does_not_require_runtime_restart(self):
        summary = profile_apply_summary({"num_ctx": 4096}, {"num_ctx": 8192})
        self.assertEqual(summary["restart_required_keys"], [])
        self.assertFalse(summary["model_reload_required"])


if __name__ == "__main__":
    unittest.main()
