"""Offline tests for the Hugging Face GGUF model manager."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from model_manager import (
    download_gguf, list_gguf_files, search_gguf_models,
    validate_gguf_filename, validate_repo_id,
)


class ModelManagerTests(unittest.TestCase):
    def test_repository_and_filename_validation(self):
        self.assertEqual(validate_repo_id("owner/model-name"), "owner/model-name")
        for value in ("../model", "owner", "owner/model/extra", "owner/model?x=1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_repo_id(value)
        self.assertEqual(validate_gguf_filename("model-Q4_K_M.gguf"), "model-Q4_K_M.gguf")
        for value in ("../model.gguf", "sub/model.gguf", "model.bin", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_gguf_filename(value)

    @patch("model_manager.requests.get")
    def test_search_returns_only_valid_repo_ids(self, get):
        response = Mock()
        response.json.return_value = [
            {"id": "owner/model", "downloads": 120},
            {"id": "../bad", "downloads": 999},
            {"id": "owner/another", "downloads": "unknown"},
        ]
        response.raise_for_status.return_value = None
        get.return_value = response
        rows = search_gguf_models("7b")
        self.assertEqual([row["id"] for row in rows], ["owner/model", "owner/another"])
        self.assertEqual(rows[0]["downloads"], 120)
        self.assertEqual(rows[1]["downloads"], 0)

    @patch("model_manager.requests.get")
    def test_file_listing_filters_non_gguf_and_nested_paths(self, get):
        response = Mock()
        response.json.return_value = [
            {"type": "file", "path": "model-Q4.gguf", "size": 123},
            {"type": "file", "path": "README.md", "size": 10},
            {"type": "directory", "path": "folder"},
            {"type": "file", "path": "folder/other.gguf", "size": 50},
        ]
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(list_gguf_files("owner/model"), [
            {"filename": "model-Q4.gguf", "size": 123},
        ])

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_writes_file_and_reports_progress(self, get, disk_usage):
        response = Mock()
        response.url = "https://cdn-lfs.huggingface.co/blob"
        response.headers = {"Content-Length": "6"}
        response.iter_content.return_value = [b"GGU", b"Fxx"]
        response.raise_for_status.return_value = None
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        progress = []
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf("owner/model", "model.gguf", directory,
                                   lambda done, total: progress.append((done, total)))
            self.assertEqual(Path(result).read_bytes(), b"GGUFxx")
            self.assertEqual(progress, [(3, 6), (6, 6)])
            self.assertEqual(list(Path(directory).glob("*.part")), [])

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_invalid_gguf_signature_is_removed(self, get, disk_usage):
        response = Mock()
        response.url = "https://cdn-lfs.huggingface.co/blob"
        response.headers = {"Content-Length": "6"}
        response.iter_content.return_value = [b"NOTGGF"]
        response.raise_for_status.return_value = None
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                download_gguf("owner/model", "model.gguf", directory)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_incomplete_download_is_removed(self, get, disk_usage):
        response = Mock()
        response.url = "https://cdn-lfs.huggingface.co/blob"
        response.headers = {"Content-Length": "8"}
        response.iter_content.return_value = [b"short"]
        response.raise_for_status.return_value = None
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(IOError):
                download_gguf("owner/model", "model.gguf", directory)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
