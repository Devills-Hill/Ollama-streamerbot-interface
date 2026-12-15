"""Tests for additive application-data migrations."""
import tempfile
import unittest
from pathlib import Path

from migration_manager import apply_migrations, migration_status


class MigrationManagerTests(unittest.TestCase):
    def test_initial_migration_creates_private_directories_and_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            self.assertEqual(migration_status(root)["current_version"], 0)
            result = apply_migrations(root, "APPLY DATA MIGRATIONS")
            self.assertEqual(result["status"]["current_version"], 1)
            self.assertTrue((root / "backups" / result["safety_checkpoint"]).exists())
            for name in ("backups", "profiles", "prompt-drafts", "character-profile-history"):
                self.assertEqual((root / name).stat().st_mode & 0o777, 0o700)

    def test_applied_migration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            apply_migrations(root, "APPLY DATA MIGRATIONS")
            second = apply_migrations(root, "APPLY DATA MIGRATIONS")
            self.assertEqual(second["applied"], [])
            self.assertIsNone(second["safety_checkpoint"])


if __name__ == "__main__":
    unittest.main()
