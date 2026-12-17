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

    def test_production_image_uses_only_the_web_entrypoint(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('CMD ["python", "/app/webapp.py"]', dockerfile)
        self.assertNotIn("streamerbot_ai.py", dockerfile)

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


if __name__ == "__main__":
    unittest.main()
