"""Tests for additive application-data migrations."""
import os
import tempfile
import unittest
from unittest.mock import patch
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

    def test_schema_marker_open_is_nonblocking_and_rejects_fifo_replacement(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFOs are unavailable on this platform.")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "application-schema.json"
            marker.write_text('{"schema_version":1,"current_version":0}', encoding="utf-8")
            real_open = os.open
            observed = {}

            def replace_with_fifo(path, flags, *args, **kwargs):
                if Path(path) == marker:
                    marker.unlink()
                    os.mkfifo(marker)
                    observed["flags"] = flags
                return real_open(path, flags, *args, **kwargs)

            with patch("migration_manager.os.open", side_effect=replace_with_fifo):
                with self.assertRaisesRegex(ValueError, "regular file"):
                    migration_status(root)
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_applied_migration_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            apply_migrations(root, "APPLY DATA MIGRATIONS")
            second = apply_migrations(root, "APPLY DATA MIGRATIONS")
            self.assertEqual(second["applied"], [])
            self.assertIsNone(second["safety_checkpoint"])


if __name__ == "__main__":
    unittest.main()
