"""Tests for update status and verified pre-update checkpoints."""
import tempfile
import unittest
from pathlib import Path

from update_manager import create_pre_update_checkpoint, update_status


class UpdateManagerTests(unittest.TestCase):
    def test_update_status_is_read_only_and_reports_release_source_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            status = update_status(Path(directory))
            self.assertFalse(status["automatic_deployment"])
            self.assertFalse(status["github_actions_used"])
            self.assertEqual(status["release_check"], "not_configured")

    def test_pre_update_checkpoint_is_created_and_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.7}', encoding="utf-8")
            backup = create_pre_update_checkpoint(root)
            self.assertTrue((root / "backups" / backup["filename"]).is_file())
            self.assertGreater(backup["file_count"], 0)


if __name__ == "__main__":
    unittest.main()
