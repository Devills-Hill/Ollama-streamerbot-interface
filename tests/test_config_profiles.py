"""Tests for secret-free named configuration profiles."""
import os
import tempfile
import unittest
from pathlib import Path

from config_profiles import (
    BUILTIN_PROFILE_TEMPLATES, create_profile, delete_profile, duplicate_profile,
    list_profiles, profile_apply_summary, read_profile, save_profile,
    set_active_profile, template_hardware_settings,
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


    def test_concurrent_profile_save_preserves_existing_sections(self):
        import threading

        with tempfile.TemporaryDirectory() as directory:
            profile = create_profile(
                Path(directory), "Concurrent", {"temperature": 0.7}, validate,
                hardware_settings={"backend_mode": "cuda"},
                hardware_validator=lambda value: dict(value),
            )
            validator_entered = threading.Event()
            release_validator = threading.Event()
            second_started = threading.Event()
            errors = []

            def blocking_hardware_validator(value):
                validator_entered.set()
                if not release_validator.wait(2):
                    raise AssertionError("timed out waiting to release first save")
                return dict(value)

            def first_save():
                try:
                    save_profile(
                        Path(directory), profile["id"], "Concurrent",
                        {"temperature": 0.6}, validate,
                        hardware_settings={"backend_mode": "cpu"},
                        hardware_validator=blocking_hardware_validator,
                    )
                except Exception as exc:
                    errors.append(exc)

            def second_save():
                second_started.set()
                try:
                    save_profile(
                        Path(directory), profile["id"], "Concurrent",
                        {"temperature": 0.5}, validate,
                    )
                except Exception as exc:
                    errors.append(exc)

            first = threading.Thread(target=first_save)
            second = threading.Thread(target=second_save)
            first.start()
            self.assertTrue(validator_entered.wait(2))
            second.start()
            self.assertTrue(second_started.wait(2))
            # The second save must not read the profile while the first
            # read/modify/write transaction is still in progress.
            self.assertTrue(second.is_alive())
            release_validator.set()
            first.join(2)
            second.join(2)
            self.assertFalse(first.is_alive())
            self.assertFalse(second.is_alive())
            self.assertEqual(errors, [])
            saved = read_profile(Path(directory), profile["id"])
            self.assertEqual(saved["settings"]["temperature"], 0.5)
            self.assertEqual(saved["hardware"], {"backend_mode": "cpu"})

    def test_duplicate_profile_revalidates_each_structured_domain(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = create_profile(
                Path(directory), "Structured", {"temperature": 0.7}, validate,
                hardware_settings={"backend_mode": "cuda"},
                hardware_validator=lambda value: dict(value),
                character_profile={"display_name": "Companion"},
                character_validator=lambda value: dict(value),
                model_parameters={"model.gguf": {"temperature": 0.8}},
                model_parameters_validator=lambda value: dict(value),
            )
            with self.assertRaisesRegex(ValueError, "hardware rejected"):
                duplicate_profile(
                    Path(directory), profile["id"], "Duplicate", validate,
                    hardware_validator=lambda value: (_ for _ in ()).throw(ValueError("hardware rejected")),
                    character_validator=lambda value: dict(value),
                    model_parameters_validator=lambda value: dict(value),
                )

    def test_profile_and_active_marker_reads_reject_fifos_and_oversized_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile = create_profile(root, "Bounded", {"temperature": 0.7}, validate)
            profile_path = root / "profiles" / f"{profile['id']}.json"
            marker_path = root / "active-profile.json"

            os.mkfifo(marker_path)
            listed = list_profiles(root)
            self.assertEqual(len(listed), 1)
            self.assertFalse(listed[0]["active"])
            marker_path.unlink()
            marker_path.write_bytes(b'{"schema_version":1,' + b" " * (64 * 1024))
            listed = list_profiles(root)
            self.assertEqual(len(listed), 1)
            self.assertFalse(listed[0]["active"])

            profile_path.unlink()
            os.mkfifo(profile_path)
            with self.assertRaisesRegex(ValueError, "unavailable"):
                read_profile(root, profile["id"])
            profile_path.unlink()
            profile_path.write_bytes(b'{"schema_version":1,' + b" " * (1024 * 1024))
            with self.assertRaisesRegex(ValueError, "unavailable"):
                read_profile(root, profile["id"])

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

    def test_cpu_only_fallback_template_disables_gpu_without_losing_hardware_tuning(self):
        current = {
            "tuning_mode": "automatic", "backend_mode": "cuda", "cpu_threads": 6,
            "gpu_layers": 42, "context_size": 8192, "parallel": 2,
        }
        candidate = template_hardware_settings("CPU-only Fallback", current)
        self.assertEqual(candidate["tuning_mode"], "manual")
        self.assertEqual(candidate["backend_mode"], "cpu")
        self.assertEqual(candidate["gpu_layers"], 0)
        self.assertEqual(candidate["cpu_threads"], 6)
        self.assertEqual(candidate["context_size"], 8192)
        self.assertEqual(candidate["parallel"], 2)
        self.assertIn("CPU-only Fallback", BUILTIN_PROFILE_TEMPLATES)

    def test_other_templates_preserve_current_hardware_settings(self):
        current = {"backend_mode": "cuda", "gpu_layers": 20}
        self.assertEqual(template_hardware_settings("Low Resource", current), current)


if __name__ == "__main__":
    unittest.main()
