"""Offline tests for safe stale GGUF partial-download cleanup."""
import os
import tempfile
import unittest
from pathlib import Path

from model_manager import list_stale_partial_downloads, remove_stale_partial_download


class PartialDownloadCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.old_time = 1_700_000_000
        self.stale = self.root / (".model.Q4_K_M.gguf." + "a" * 24 + ".part")
        self.stale.write_bytes(b"GGUF" + b"x" * 20)
        os.utime(self.stale, (self.old_time, self.old_time))

    def tearDown(self):
        self.temp.cleanup()

    def test_lists_only_old_valid_partial_files(self):
        recent = self.root / (".recent.gguf." + "b" * 24 + ".part")
        recent.write_bytes(b"GGUF" + b"y" * 20)
        os.utime(recent, (self.old_time + 900_000, self.old_time + 900_000))
        invalid = self.root / (".invalid.gguf." + "c" * 24 + ".part")
        invalid.write_bytes(b"not a gguf file")
        os.utime(invalid, (self.old_time, self.old_time))

        found = list_stale_partial_downloads(self.root, older_than_seconds=604800,
                                             now=self.old_time + 900_000)
        self.assertEqual([item["path"] for item in found], [self.stale.name])
        self.assertEqual(found[0]["size_bytes"], 24)

    def test_cleanup_requires_exact_confirmation_and_stale_age(self):
        with self.assertRaises(PermissionError):
            remove_stale_partial_download(
                self.root, self.stale.name, confirmation="wrong",
                older_than_seconds=604800, now=self.old_time + 900_000,
            )
        with self.assertRaises(PermissionError):
            remove_stale_partial_download(
                self.root, self.stale.name, confirmation=f"DELETE PARTIAL {self.stale.name}",
                older_than_seconds=604800, now=self.old_time + 100,
            )
        result = remove_stale_partial_download(
            self.root, self.stale.name, confirmation=f"DELETE PARTIAL {self.stale.name}",
            older_than_seconds=604800, now=self.old_time + 900_000,
        )
        self.assertTrue(result["removed"])
        self.assertFalse(self.stale.exists())

    def test_symlinks_and_model_files_are_never_listed_or_removed(self):
        external = self.root / "external"
        external.write_bytes(b"GGUF" + b"z" * 20)
        link = self.root / (".linked.gguf." + "d" * 24 + ".part")
        link.symlink_to(external)
        model = self.root / "kept.gguf"
        model.write_bytes(b"GGUF" + b"m" * 20)
        os.utime(model, (self.old_time, self.old_time))

        found = list_stale_partial_downloads(self.root, older_than_seconds=604800,
                                             now=self.old_time + 900_000)
        # The valid stale fixture from setUp remains listable; the symlink and model do not.
        self.assertEqual([item["path"] for item in found], [self.stale.name])
        with self.assertRaises(ValueError):
            remove_stale_partial_download(
                self.root, link.name, confirmation=f"DELETE PARTIAL {link.name}",
                older_than_seconds=604800, now=self.old_time + 900_000,
            )
        self.assertTrue(external.exists())
        self.assertTrue(model.exists())


if __name__ == "__main__":
    unittest.main()
