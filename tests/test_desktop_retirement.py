"""Contracts for retiring the legacy Tkinter desktop application."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DesktopRetirementTests(unittest.TestCase):
    def test_guided_desktop_installer_is_removed(self):
        self.assertFalse((ROOT / "install.sh").exists())

    def test_legacy_desktop_entrypoint_refuses_to_launch(self):
        source = (ROOT / "streamerbot_ai.py").read_text(encoding="utf-8")
        self.assertIn("The LocalCast AI desktop interface has been retired.", source)
        self.assertNotIn("App().mainloop()", source)
        self.assertNotIn("import tkinter", source)
        self.assertNotIn("from tkinter", source)
        self.assertNotIn("class App(", source)
        self.assertNotIn("class Tooltip(", source)
        self.assertNotIn("ttk.", source)
        self.assertNotIn("messagebox.", source)
        self.assertNotIn("install the operating-system Tk package", source)

    def test_legacy_module_is_only_a_retired_entrypoint_notice(self):
        source = (ROOT / "streamerbot_ai.py").read_text(encoding="utf-8")
        self.assertIn("The supported LocalCast AI application runs through webapp.py", source)
        self.assertNotIn("class Chatbot", source)
        self.assertNotIn("class Settings", source)
        self.assertNotIn("import websocket", source)
        self.assertNotIn("import requests", source)

    def test_readme_does_not_describe_the_legacy_module_as_a_runtime(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("small retired-entrypoint notice", readme)
        self.assertNotIn("retained temporarily as a headless runtime compatibility module", readme)

    def test_historical_audit_marks_compatibility_runtime_as_retired(self):
        audit = (ROOT / "docs" / "CODE_AUDIT_AND_COMPONENT_COMPLIANCE.md").read_text(encoding="utf-8")
        self.assertIn("`streamerbot_ai.py` is now a notice-only retired entrypoint", audit)
        self.assertNotIn("remains temporarily as a headless compatibility module", audit.split("\n\n", 1)[0])

    def test_production_python_sources_do_not_import_retired_module(self):
        import re
        for path in ROOT.rglob("*.py"):
            if "tests" in path.relative_to(ROOT).parts or path.name == "streamerbot_ai.py":
                continue
            source = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"^\s*(?:from\s+streamerbot_ai\s+import|import\s+streamerbot_ai)\b", source, re.MULTILINE), str(path))
    def test_compose_uses_localcast_container_names_and_preserves_existing_volumes(self):
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("container_name: localcast-ai-web", compose)
        self.assertIn("container_name: localcast-ai-llama", compose)
        self.assertIn("nr5-data:/data", compose)
        self.assertIn("nr5-models:/models", compose)
        self.assertIn("nr5-internal:", compose)
        self.assertNotIn("container_name: saint-nr5-web", compose)
        self.assertNotIn("container_name: saint-nr5-llama", compose)

    def test_startup_and_inference_scripts_use_localcast_container_names(self):
        startup = (ROOT / "docker-up.sh").read_text(encoding="utf-8")
        inference = (ROOT / "docker-apply-inference.sh").read_text(encoding="utf-8")
        self.assertIn("localcast-ai-llama", startup)
        self.assertIn("localcast-ai-llama", inference)
        self.assertNotIn("saint-nr5-llama", startup)
        self.assertNotIn("saint-nr5-llama", inference)

    def test_release_updater_accepts_old_backend_name_during_transition(self):
        deploy = (ROOT / "docker-deploy.sh").read_text(encoding="utf-8")
        self.assertIn('BACKEND_CONTAINER="localcast-ai-web"', deploy)
        self.assertIn('LEGACY_BACKEND_CONTAINER="saint-nr5-web"', deploy)
        self.assertIn('PREVIOUS_BACKEND_CONTAINER="$LEGACY_BACKEND_CONTAINER"', deploy)
        self.assertIn("localcast-ai-web|saint-nr5-web", deploy)

    def test_production_image_uses_only_the_web_entrypoint(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('CMD ["python", "/app/webapp.py"]', dockerfile)
        self.assertNotIn("streamerbot_ai.py", dockerfile)

    def test_headless_runtime_policy_dependencies_are_in_backend_image(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        for module in (
            "headless_runtime_policy.py",
            "proactive_policy.py",
            "chat_routing.py",
            "chat_message_utils.py",
        ):
            with self.subTest(module=module):
                self.assertIn(module, dockerfile)

    def test_runtime_requirements_do_not_install_tkinter(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").casefold()
        self.assertNotIn("tkinter", requirements)
        self.assertNotIn("\ntk\n", requirements)

    def test_one_time_data_migration_remains_available(self):
        migration = ROOT / "migrate-desktop.sh"
        self.assertTrue(migration.is_file())
        source = migration.read_text(encoding="utf-8")
        self.assertIn("Legacy settings file is unreadable or invalid JSON.", source)
        self.assertNotIn("NVIDIA_GPU_UUID", source)
        self.assertNotIn("saint_prototype_nr5", source)
        self.assertIn('settings["personality_preset"] = "Balanced companion"', source)
        self.assertNotIn('{"Johnny 5-inspired", "Balanced companion", "Quiet observer"}', source)

    def test_development_guide_uses_owner_configured_companion_profile(self):
        guide = (ROOT / "docs" / "DEVELOPMENT_TESTING_AND_VERIFICATION.md").read_text(encoding="utf-8")
        self.assertIn("### 8.3 Owner-configured companion profile", guide)
        self.assertIn("do not assume a bundled fictional character or film persona", guide)
        self.assertNotIn("### 8.3 Number 5 character engine", guide)
        self.assertNotIn("A request that tests the Number 5 character voice.", guide)

    def test_production_runtime_has_no_retired_film_reference_path(self):
        runtime = (ROOT / "headless_runtime.py").read_text(encoding="utf-8")
        self.assertNotIn("select_movie_reference", runtime)
        self.assertNotIn("recent_movie_reference_keys", runtime)
        self.assertNotIn("fictional film memory", runtime)

    def test_web_server_logger_uses_product_identity(self):
        source = (ROOT / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('logging.getLogger("localcast-ai-web")', source)
        self.assertNotIn('logging.getLogger("saint-web")', source)


if __name__ == "__main__":
    unittest.main()
