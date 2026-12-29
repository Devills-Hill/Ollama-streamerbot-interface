"""Tests for the UI-independent runtime settings module."""

import json
import tempfile
import unittest
from pathlib import Path

from runtime_settings import APP_DIR, CONFIG_FILE, Settings, validate_local_llama_url


class RuntimeSettingsTests(unittest.TestCase):
    def test_new_install_does_not_assume_a_legacy_twitch_bot_account(self):
        self.assertEqual(Settings().bot_login, "")

    def test_native_twitch_viewer_lookup_defaults_on_and_persists(self):
        self.assertTrue(Settings().native_twitch_viewer_lookup_enabled)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            Settings(native_twitch_viewer_lookup_enabled=True).save(config_file=path)
            self.assertTrue(Settings.load(config_file=path).native_twitch_viewer_lookup_enabled)

    def test_native_provider_selection_settings_default_and_persist(self):
        defaults = Settings()
        self.assertEqual(defaults.provider_mode, "native_twitch")
        self.assertEqual(defaults.twitch_broadcaster_user_id, "")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            Settings(provider_mode="native_twitch",
                     twitch_broadcaster_user_id="123456").save(config_file=path)
            loaded = Settings.load(config_file=path)
            self.assertEqual(loaded.provider_mode, "native_twitch")
            self.assertEqual(loaded.twitch_broadcaster_user_id, "123456")

    def test_twitch_command_prefix_defaults_persists_and_validates(self):
        self.assertEqual(Settings().twitch_command_prefix, "!")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            Settings(twitch_command_prefix="?").save(config_file=path)
            self.assertEqual(Settings.load(config_file=path).twitch_command_prefix, "?")
            for invalid in ("", " ", "word", "x" * 9, "🔥"):
                path.write_text(json.dumps({"twitch_command_prefix": invalid}), encoding="utf-8")
                with self.subTest(prefix=repr(invalid)):
                    self.assertEqual(Settings.load(config_file=path).twitch_command_prefix, "!")

    def test_native_provider_selection_rejects_unknown_mode_and_bounds_account_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({
                "provider_mode": "unknown-provider",
                "twitch_broadcaster_user_id": "x" * 300,
            }), encoding="utf-8")
            loaded = Settings.load(config_file=path)
            self.assertEqual(loaded.provider_mode, "native_twitch")
            self.assertEqual(loaded.twitch_broadcaster_user_id, "")

    def test_default_settings_directory_uses_the_current_product_identity(self):
        self.assertEqual(APP_DIR.name, "localcast-ai")
        self.assertEqual(CONFIG_FILE, APP_DIR / "settings.json")

    def test_retired_external_provider_settings_are_not_exposed_or_persisted(self):
        defaults = Settings()
        self.assertFalse(hasattr(defaults, "streamerbot_global_allowlist_json"))
        self.assertFalse(hasattr(defaults, "streamerbot_global_context_enabled"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({
                "streamerbot_global_allowlist_json": '["legacy"]',
                "streamerbot_global_context_enabled": True,
                "model": "kept-model",
            }), encoding="utf-8")
            loaded = Settings.load(config_file=path)
            self.assertEqual(loaded.model, "kept-model")
            saved = json.loads(loaded.save(config_file=path) or path.read_text(encoding="utf-8"))
            self.assertNotIn("streamerbot_global_allowlist_json", saved)
            self.assertNotIn("streamerbot_global_context_enabled", saved)

    def test_retired_inference_fields_are_ignored_when_loading_old_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({
                "legacy_inference_url": "http://127.0.0.1:8081",
                "legacy_gpu_selection": "GPU-old-device",
                "model": "kept-model",
            }), encoding="utf-8")
            settings = Settings.load(config_file=path)
            self.assertEqual(settings.model, "kept-model")
            self.assertFalse(hasattr(settings, "legacy_inference_url"))
            self.assertFalse(hasattr(settings, "legacy_gpu_selection"))

    def test_module_has_no_desktop_ui_dependency(self):
        import runtime_settings
        self.assertFalse(hasattr(runtime_settings, "tk"))

    def test_settings_load_sanitizes_types_and_ranges(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({
                "temperature": 999,
                "top_k": True,
                "proactive_enabled": "yes",
                "personality_state": "hostile",
                "model": "local-model",
            }), encoding="utf-8")
            settings = Settings.load(config_file=path)
            self.assertEqual(settings.temperature, Settings().temperature)
            self.assertEqual(settings.top_k, Settings().top_k)
            self.assertFalse(settings.proactive_enabled)
            self.assertEqual(settings.personality_state, Settings().personality_state)
            self.assertEqual(settings.model, "local-model")

    def test_legacy_personality_preset_migrates_to_neutral_companion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(json.dumps({"personality_preset": "Johnny 5-inspired"}), encoding="utf-8")
            self.assertEqual(Settings.load(config_file=path).personality_preset, "Balanced companion")

    def test_settings_load_rejects_extremely_large_integer_for_float_without_losing_other_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text(
                '{"temperature": ' + ("9" * 10000) + ', "model": "kept-model"}',
                encoding="utf-8",
            )
            settings = Settings.load(config_file=path)
            self.assertEqual(settings.temperature, Settings().temperature)
            self.assertEqual(settings.model, "kept-model")

    def test_settings_save_is_atomic_and_private(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "state" / "settings.json"
            settings = Settings(model="nr5-test")
            settings.save(config_file=path, app_dir=path.parent)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["model"], "nr5-test")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            payload = path.read_bytes()
            self.assertTrue(payload.endswith(b"\n"))
            self.assertFalse(payload.endswith(b"\\n"))
            self.assertEqual(list(path.parent.glob(".settings-*.tmp")), [])

    def test_settings_save_places_temporary_file_on_destination_filesystem(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "destination" / "settings.json"
            unrelated_app_dir = root / "separate-app-directory"
            Settings(model="portable-save").save(
                config_file=destination, app_dir=unrelated_app_dir,
            )
            self.assertEqual(
                json.loads(destination.read_text(encoding="utf-8"))["model"],
                "portable-save",
            )
            self.assertFalse(unrelated_app_dir.exists())
            self.assertEqual(list(destination.parent.glob(".settings-*.tmp")), [])
    def test_inference_url_stays_loopback_only(self):
        self.assertEqual(validate_local_llama_url("http://127.0.0.1:8081/v1"), "http://127.0.0.1:8081/v1")
        for value in (
            "https://127.0.0.1:8081/v1",
            "http://example.com:8081/v1",
            "http://user:pass@127.0.0.1:8081/v1",
            "http://127.0.0.1:8081/v1?token=x",
            "http://127.0.0.1:8081/v1//",
            "http://127.0.0.1:8081/v1/extra",
            "http://127.0.0.1:99999/v1",
            "http://127.0.0.1:bad/v1",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_local_llama_url(value)

    def test_inference_url_allows_only_the_canonical_optional_trailing_slash(self):
        self.assertEqual(validate_local_llama_url("http://127.0.0.1:8081/v1/"),
                         "http://127.0.0.1:8081/v1/")

    def test_only_explicit_internal_inference_hosts_are_allowed(self):
        self.assertEqual(
            validate_local_llama_url("http://llama:8080/v1", allowed_hosts={"llama"}),
            "http://llama:8080/v1",
        )
        with self.assertRaises(ValueError):
            validate_local_llama_url("http://other-service:8080/v1", allowed_hosts={"llama"})


if __name__ == "__main__":
    unittest.main()
