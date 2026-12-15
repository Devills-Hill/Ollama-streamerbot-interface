"""Tests for guarded inactive GGUF removal."""
import tempfile
import unittest
from pathlib import Path

from model_manager import remove_downloaded_model


class ModelRemovalTests(unittest.TestCase):
    def test_removes_only_confirmed_inactive_gguf_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "unused.gguf").write_bytes(b"GGUF" + b"x" * 20)
            result = remove_downloaded_model(
                root, "unused.gguf", active_model="active.gguf",
                confirmation="DELETE MODEL unused.gguf",
            )
            self.assertTrue(result["removed"])
            self.assertFalse((root / "unused.gguf").exists())

    def test_active_model_and_unconfirmed_removal_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "active.gguf").write_bytes(b"GGUF" + b"x" * 20)
            with self.assertRaises(PermissionError):
                remove_downloaded_model(root, "active.gguf", active_model="active.gguf",
                                         confirmation="DELETE MODEL active.gguf")
            with self.assertRaises(PermissionError):
                remove_downloaded_model(root, "active.gguf", active_model="other.gguf",
                                         confirmation="wrong")

    def test_path_traversal_and_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            external = Path(outside) / "external.gguf"
            external.write_bytes(b"GGUF" + b"x" * 20)
            (root / "link.gguf").symlink_to(external)
            with self.assertRaises(ValueError):
                remove_downloaded_model(root, "../external.gguf", confirmation="DELETE MODEL ../external.gguf")
            with self.assertRaises(ValueError):
                remove_downloaded_model(root, "link.gguf", confirmation="DELETE MODEL link.gguf")


if __name__ == "__main__":
    unittest.main()
