"""Offline regression tests for safe Hugging Face GGUF management."""
import hashlib
import os
import struct
import stat
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from model_manager import (
    DownloadCancelled, download_gguf, estimate_model_suitability, get_model_details, _api_get,
    list_gguf_files, search_gguf_models, validate_gguf_filename, _partial_download_path,
    validate_repo_id, validate_repo_path, normalize_hf_repo_reference, _json_get, _tree_page,
    _promote_partial_without_overwrite, inspect_gguf_file, list_stale_partial_downloads, _sha256_file,
    _open_regular_file_writable, _regular_file_size_at,
    _open_regular_file_readonly_at, _open_regular_file_writable_at, _sha256_file_at,
    _open_absolute_directory_nofollow, _open_or_create_directory_chain,
    _open_regular_file_readonly_fd,
    _open_regular_file_writable_fd, _sha256_file_fd, _unlink_at, _entry_exists_at,
    _promote_partial_without_overwrite_at,
)


class ModelManagerTests(unittest.TestCase):

    def test_json_get_closes_response_after_success(self):
        response = Mock(status_code=200)
        response.json.return_value = {"sha": "a" * 40}
        with patch("model_manager._api_get", return_value=response):
            self.assertEqual(_json_get("https://huggingface.co/api/models/owner/model"),
                             {"sha": "a" * 40})
        response.close.assert_called_once()

    def test_json_get_closes_response_when_json_decoding_fails(self):
        response = Mock(status_code=200)
        response.json.side_effect = ValueError("invalid JSON")
        with patch("model_manager._api_get", return_value=response):
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                _json_get("https://huggingface.co/api/models/owner/model")
        response.close.assert_called_once()

    def test_json_get_closes_response_for_http_errors(self):
        response = Mock(status_code=404)
        with patch("model_manager._api_get", return_value=response):
            with self.assertRaises(LookupError):
                _json_get("https://huggingface.co/api/models/owner/model")
        response.close.assert_called_once()

    def test_download_rejects_invalid_expected_size_before_network(self):
        for size in (-1, True, 1.5, "12"):
            with self.subTest(size=size):
                with tempfile.TemporaryDirectory() as directory:
                    with patch("model_manager.requests.get") as get:
                        with self.assertRaisesRegex(ValueError, "non-negative integer"):
                            download_gguf("owner/model", "model.gguf", directory,
                                          expected_size=size, revision="a" * 40)
                        get.assert_not_called()

    def test_download_rejects_invalid_timeout_before_network(self):
        for timeout in (0, -1, float("inf"), float("nan"), True, "30"):
            with self.subTest(timeout=timeout):
                with tempfile.TemporaryDirectory() as directory:
                    with patch("model_manager.requests.get") as get:
                        with self.assertRaisesRegex(ValueError, "finite positive number"):
                            download_gguf("owner/model", "model.gguf", directory,
                                          timeout=timeout, revision="a" * 40)
                        get.assert_not_called()

    def test_partial_descriptor_read_write_and_hash_use_pinned_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            name = ".model.gguf." + "c" * 24 + ".part"
            with _open_regular_file_writable_at(root, name, append=False) as handle:
                handle.write(b"GGUF-prefix")
                handle.flush()
            with _open_regular_file_readonly_at(root, name) as handle:
                self.assertEqual(handle.read(), b"GGUF-prefix")
            self.assertEqual(_sha256_file_at(root, name), hashlib.sha256(b"GGUF-prefix").hexdigest())

    def test_partial_publication_rejects_symlink_leaf(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external = root / "external.gguf"
            external.write_bytes(b"GGUF-external")
            partial_name = ".model.gguf." + "e" * 24 + ".part"
            (root / partial_name).symlink_to(external)
            parent_fd = _open_absolute_directory_nofollow(root)
            try:
                with self.assertRaisesRegex(ValueError, "regular, non-symlink"):
                    _promote_partial_without_overwrite_at(
                        parent_fd, partial_name, "model.gguf",
                    )
                self.assertFalse((root / "model.gguf").exists())
                self.assertEqual(external.read_bytes(), b"GGUF-external")
            finally:
                os.close(parent_fd)

    def test_partial_publication_preserves_existing_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial_name = ".model.gguf." + "f" * 24 + ".part"
            (root / partial_name).write_bytes(b"GGUF-valid")
            (root / "model.gguf").write_bytes(b"GGUF-existing")
            parent_fd = _open_absolute_directory_nofollow(root)
            try:
                with self.assertRaises(FileExistsError):
                    _promote_partial_without_overwrite_at(
                        parent_fd, partial_name, "model.gguf",
                    )
                self.assertEqual((root / "model.gguf").read_bytes(), b"GGUF-existing")
                self.assertEqual((root / partial_name).read_bytes(), b"GGUF-valid")
            finally:
                os.close(parent_fd)

    def test_nested_download_directory_creation_rejects_symlink_components(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "models"
            outside = root / "outside"
            destination.mkdir()
            outside.mkdir()
            (destination / "nested").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(OSError):
                _open_or_create_directory_chain(destination, ["nested", "deeper"])
            self.assertFalse((outside / "deeper").exists())

    def test_nested_download_directory_creation_pins_real_components(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "models"
            destination.mkdir()
            descriptor = _open_or_create_directory_chain(destination, ["owner", "model"])
            try:
                self.assertTrue((destination / "owner" / "model").is_dir())
                self.assertTrue(stat.S_ISDIR(os.fstat(descriptor).st_mode))
            finally:
                os.close(descriptor)

    def test_download_transaction_descriptor_stays_bound_after_parent_path_swap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "models"
            parent.mkdir()
            (parent / "partial.part").write_bytes(b"GGUF-original")
            parent_fd = _open_absolute_directory_nofollow(parent)
            moved = root / "models-original"
            parent.rename(moved)
            parent.mkdir()
            (parent / "partial.part").write_bytes(b"GGUF-replacement")
            try:
                with _open_regular_file_readonly_fd(parent_fd, "partial.part") as handle:
                    self.assertEqual(handle.read(), b"GGUF-original")
                with _open_regular_file_writable_fd(parent_fd, "partial.part", append=True) as handle:
                    handle.write(b"-continued")
                    handle.flush()
                self.assertEqual(
                    _sha256_file_fd(parent_fd, "partial.part"),
                    hashlib.sha256(b"GGUF-original-continued").hexdigest(),
                )
                self.assertTrue(_entry_exists_at(parent_fd, "partial.part"))
                _unlink_at(parent_fd, "partial.part")
                self.assertFalse(_entry_exists_at(parent_fd, "partial.part"))
                self.assertEqual((parent / "partial.part").read_bytes(), b"GGUF-replacement")
            finally:
                os.close(parent_fd)

    def test_partial_descriptor_reader_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside.part"
            outside.write_bytes(b"GGUF-external")
            name = ".model.gguf." + "d" * 24 + ".part"
            try:
                (root / name).symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("File symlinks are unavailable on this platform.")
            with self.assertRaisesRegex(ValueError, "regular, non-symlink"):
                _open_regular_file_readonly_at(root, name)
            self.assertEqual(outside.read_bytes(), b"GGUF-external")

    def test_partial_preflight_reads_size_relative_to_pinned_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / (".model.gguf." + "a" * 24 + ".part")
            partial.write_bytes(b"GGUF-prefix")
            parent_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                self.assertEqual(_regular_file_size_at(parent_fd, partial.name), len(b"GGUF-prefix"))
                self.assertIsNone(_regular_file_size_at(parent_fd, "missing.part"))
            finally:
                os.close(parent_fd)

    def test_partial_preflight_rejects_symlink_without_following_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside.part"
            outside.write_bytes(b"GGUF-outside")
            partial = root / (".model.gguf." + "b" * 24 + ".part")
            try:
                partial.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("File symlinks are unavailable on this platform.")
            parent_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                with self.assertRaisesRegex(ValueError, "regular, non-symlink"):
                    _regular_file_size_at(parent_fd, partial.name)
                self.assertEqual(outside.read_bytes(), b"GGUF-outside")
            finally:
                os.close(parent_fd)

    def test_partial_preflight_rejects_fifo_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / (".model.gguf." + "a" * 24 + ".part")
            os.mkfifo(partial)
            parent_fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                with self.assertRaisesRegex(ValueError, "regular, non-symlink"):
                    _regular_file_size_at(parent_fd, partial.name)
            finally:
                os.close(parent_fd)

    def test_partial_writer_rejects_fifo_replacement_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".model.gguf.partial"
            path.write_bytes(b"GGUF-existing")
            original_open = os.open
            observed = {}

            def replace_with_fifo(candidate, flags, *args, **kwargs):
                if Path(candidate) == path:
                    path.unlink()
                    os.mkfifo(path)
                    observed["flags"] = flags
                return original_open(candidate, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_with_fifo):
                with self.assertRaises(ValueError):
                    _open_regular_file_writable(path, append=True)
            self.assertTrue(path.is_fifo())
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_sha256_reader_rejects_fifo_replacement_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partial.gguf"
            path.write_bytes(b"GGUF" + b"x" * 16)
            original_open = os.open
            observed = {}

            def replace_with_fifo(candidate, flags, *args, **kwargs):
                if Path(candidate) == path:
                    path.unlink()
                    os.mkfifo(path)
                    observed["flags"] = flags
                return original_open(candidate, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_with_fifo):
                with self.assertRaises(ValueError):
                    _sha256_file(path)
            self.assertTrue(path.is_fifo())
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_stale_partial_inventory_rejects_fifo_replacement_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / ("." + "model.gguf" + "." + "a" * 24 + ".part")
            partial.write_bytes(b"GGUF" + b"x" * 20)
            old_time = 1_000_000
            os.utime(partial, (old_time, old_time))
            original_open = os.open
            observed = {}

            def replace_with_fifo(candidate, flags, *args, **kwargs):
                if Path(candidate) == partial:
                    partial.unlink()
                    os.mkfifo(partial)
                    observed["flags"] = flags
                return original_open(candidate, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_with_fifo):
                rows = list_stale_partial_downloads(
                    root, older_than_seconds=60, now=old_time + 120,
                )

            self.assertEqual(rows, [])
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_gguf_inspector_rejects_fifo_replacement_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.gguf"
            path.write_bytes(b"GGUF" + b"\\0" * 32)
            original_open = os.open
            observed = {}

            def replace_with_fifo(candidate, flags, *args, **kwargs):
                if Path(candidate) == path:
                    path.unlink()
                    os.mkfifo(path)
                    observed["flags"] = flags
                return original_open(candidate, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_with_fifo):
                with self.assertRaisesRegex(ValueError, "regular"):
                    inspect_gguf_file(path)

            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_gguf_inspector_skips_large_irrelevant_metadata_arrays(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.gguf"
            entries = 100_001
            with path.open("wb") as handle:
                handle.write(b"GGUF")
                handle.write(struct.pack("<IQQ", 3, 0, 3))
                key = b"tokenizer.ggml.token_type"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<IIQ", 9, 4, entries))  # array type, uint32 subtype, count
                handle.write(struct.pack("<I", 1) * entries)
                key = b"general.architecture"
                value = b"llama"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<I", 8))
                handle.write(struct.pack("<Q", len(value)) + value)
                key = b"llama.context_length"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<II", 4, 8192))

            result = inspect_gguf_file(path)
            self.assertEqual(result["architecture"], "llama")
            self.assertEqual(result["context_length"], 8192)

    def test_gguf_inspector_skips_large_irrelevant_string_arrays(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.gguf"
            entries = 100_001
            with path.open("wb") as handle:
                handle.write(b"GGUF")
                handle.write(struct.pack("<IQQ", 3, 0, 3))
                key = b"tokenizer.ggml.tokens"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<IIQ", 9, 8, entries))  # array of strings
                handle.write(struct.pack("<Q", 0) * entries)
                key = b"general.architecture"
                value = b"llama"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<I", 8))
                handle.write(struct.pack("<Q", len(value)) + value)
                key = b"llama.context_length"
                handle.write(struct.pack("<Q", len(key)) + key)
                handle.write(struct.pack("<II", 4, 4096))

            result = inspect_gguf_file(path)
            self.assertEqual(result["architecture"], "llama")
            self.assertEqual(result["context_length"], 4096)

    def test_hugging_face_repository_reference_accepts_direct_model_urls(self):
        self.assertEqual(
            normalize_hf_repo_reference("https://huggingface.co/nace-ai/Qwen3.5-9B-GGUF"),
            "nace-ai/Qwen3.5-9B-GGUF",
        )
        self.assertEqual(normalize_hf_repo_reference("owner/model"), "owner/model")

    def test_hugging_face_repository_reference_rejects_non_repository_urls(self):
        for value in (
            "http://huggingface.co/owner/model",
            "https://evil.example/owner/model",
            "https://huggingface.co/owner/model/tree/main",
            "https://huggingface.co/owner/model?download=true",
            "https://user:pass@huggingface.co/owner/model",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_hf_repo_reference(value)

    def test_repository_and_path_validation(self):
        self.assertEqual(validate_repo_id("owner/model-name"), "owner/model-name")
        for value in ("../model", "owner", "owner/model/extra", "owner/model?x=1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_repo_id(value)
        self.assertEqual(validate_gguf_filename("model-Q4_K_M.gguf"), "model-Q4_K_M.gguf")
        self.assertEqual(validate_repo_path("quantized/model-Q4.gguf"), "quantized/model-Q4.gguf")
        for value in ("../model.gguf", "/absolute.gguf", "folder/../model.gguf",
                      "folder\\model.gguf", "model.bin", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_repo_path(value)
        with self.assertRaises(ValueError):
            validate_gguf_filename("sub/model.gguf")

    @patch("model_manager.requests.get")
    def test_search_returns_only_valid_repo_ids(self, get):
        response = Mock()
        response.status_code = 200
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
    def test_unavailable_repository_is_reported_distinctly(self, get):
        response = Mock()
        response.status_code = 404
        response.raise_for_status.side_effect = AssertionError("404 should be translated before raise_for_status")
        get.return_value = response
        with self.assertRaisesRegex(LookupError, "unavailable"):
            get_model_details("owner/missing")

    @patch("model_manager.requests.get")
    def test_json_api_rejects_redirects_instead_of_following_them(self, get):
        response = Mock(status_code=302)
        get.return_value = response
        with self.assertRaisesRegex(ValueError, "unexpected redirect"):
            _json_get("https://huggingface.co/api/models/owner/model")
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("model_manager.requests.get")
    def test_tree_listing_uses_non_expanded_page_size(self, get):
        response = Mock(status_code=200)
        response.json.return_value = []
        response.links = {}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(_tree_page("owner/model", "a" * 40, 15), [])
        self.assertEqual(get.call_args.kwargs["params"], {
            "recursive": "true", "limit": 1000,
        })
        self.assertNotIn("expand", get.call_args.kwargs["params"])

    @patch("model_manager.requests.get")
    def test_tree_page_closes_response_after_success(self, get):
        response = Mock(status_code=200)
        response.json.return_value = [{"path": "model.gguf"}]
        response.links = {}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(_tree_page("owner/model", "a" * 40, 15), [{"path": "model.gguf"}])
        response.close.assert_called_once()

    @patch("model_manager.requests.get")
    def test_tree_page_closes_response_when_payload_is_invalid(self, get):
        response = Mock(status_code=200)
        response.json.return_value = {"not": "a list"}
        response.links = {}
        response.raise_for_status.return_value = None
        get.return_value = response
        with self.assertRaisesRegex(ValueError, "invalid repository file list"):
            _tree_page("owner/model", "a" * 40, 15)
        response.close.assert_called_once()

    @patch("model_manager.requests.get")
    def test_tree_page_closes_response_when_pagination_url_is_untrusted(self, get):
        response = Mock(status_code=200)
        response.json.return_value = []
        response.links = {"next": {"url": "https://huggingface.co:444/next"}}
        response.raise_for_status.return_value = None
        get.return_value = response
        with self.assertRaisesRegex(ValueError, "untrusted pagination URL"):
            _tree_page("owner/model", "a" * 40, 15)
        response.close.assert_called_once()

    @patch("model_manager.requests.get")
    def test_tree_pagination_rejects_untrusted_port(self, get):
        response = Mock(status_code=200)
        response.json.return_value = []
        response.links = {"next": {"url": "https://huggingface.co:444/next"}}
        response.raise_for_status.return_value = None
        get.return_value = response
        with self.assertRaisesRegex(ValueError, "untrusted pagination URL"):
            _tree_page("owner/model", "a" * 40, 15)
        get.assert_called_once()
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("model_manager.get_model_details")
    def test_list_gguf_files_uses_model_metadata_siblings(self, get_details):
        get_details.return_value = {
            "id": "owner/model", "sha": "a" * 40,
            "siblings": [
                {"rfilename": "model-Q4.gguf", "size": 123},
                {"rfilename": "nested/model-IQ4.gguf", "lfs": {
                    "size": 456, "sha256": "b" * 64,
                }},
                {"rfilename": "README.md", "size": 10},
            ],
        }
        rows = list_gguf_files("owner/model")
        self.assertEqual([row["path"] for row in rows],
                         ["model-Q4.gguf", "nested/model-IQ4.gguf"])
        self.assertEqual(rows[1]["size"], 456)
        self.assertEqual(rows[1]["sha256"], "b" * 64)
        self.assertEqual(rows[0]["revision"], "a" * 40)

    @patch("model_manager._tree_page")
    @patch("model_manager.get_model_details")
    def test_tree_enrichment_never_adds_non_gguf_files(self, get_details, tree_page):
        get_details.return_value = {
            "id": "owner/model", "sha": "a" * 40,
            "siblings": [{"rfilename": "model-Q4.gguf"}],
        }
        tree_page.return_value = [
            {"path": "model-Q4.gguf", "size": 123},
            {"path": "README.md", "size": 10},
            {"path": "config.json", "size": 20},
            {"path": "tokenizer/model.bin", "size": 30},
            {"path": "nested/model-IQ4.GGUF", "size": 456},
        ]
        rows = list_gguf_files("owner/model")
        self.assertEqual(
            [row["path"] for row in rows],
            ["model-Q4.gguf", "nested/model-IQ4.GGUF"],
        )

    @patch("model_manager.time.sleep")
    @patch("model_manager.requests.get")
    def test_hugging_face_api_retries_rate_limit_once(self, get, sleep):
        limited = Mock(status_code=429, headers={"Retry-After": "0"})
        limited.close.return_value = None
        success = Mock(status_code=200)
        success.json.return_value = []
        success.raise_for_status.return_value = None
        get.side_effect = [limited, success]
        self.assertEqual(search_gguf_models("model"), [])
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(0.0)

    @patch("model_manager.time.sleep")
    @patch("model_manager.requests.get")
    def test_hugging_face_api_closes_retry_response_if_retry_header_access_fails(self, get, sleep):
        limited = Mock(status_code=429)
        limited.headers.get.side_effect = RuntimeError("malformed response headers")
        get.return_value = limited
        with self.assertRaisesRegex(RuntimeError, "malformed response headers"):
            _api_get("https://huggingface.co/api/models")
        limited.close.assert_called_once()
        sleep.assert_not_called()

    @patch("model_manager._json_get")
    def test_model_details_expose_license_and_access(self, get):
        get.return_value = {
            "id": "owner/model", "gated": "auto", "private": False, "sha": "a" * 40,
            "cardData": {"license": "apache-2.0", "description": "A test model", "language": ["en"]},
            "siblings": [{"rfilename": "model.gguf", "size": 123}],
            "downloads": 10,
        }
        details = get_model_details("owner/model")
        self.assertEqual(details["access"], "gated")
        self.assertEqual(details["license"], "apache-2.0")
        self.assertEqual(details["description"], "A test model")
        self.assertEqual(details["sha"], "a" * 40)
        self.assertEqual(details["siblings"][0]["rfilename"], "model.gguf")
        self.assertIsNone(get.call_args.kwargs.get("params"))

    @patch("model_manager._json_get")
    def test_model_details_uses_canonical_endpoint_without_optional_blob_query(self, get):
        get.return_value = {
            "id": "owner/model", "sha": "a" * 40,
            "siblings": [{"rfilename": "model-Q4.gguf"}],
        }
        details = get_model_details("owner/model")
        self.assertEqual(details["siblings"][0]["rfilename"], "model-Q4.gguf")
        get.assert_called_once()
        self.assertIsNone(get.call_args.kwargs.get("params"))

    @patch("model_manager._json_get")
    def test_model_details_resolves_the_requested_branch_or_tag(self, get):
        get.return_value = {
            "id": "owner/model", "sha": "b" * 40,
            "siblings": [{"rfilename": "model-Q4.gguf"}],
        }
        details = get_model_details("owner/model", revision="release-tag")
        self.assertEqual(details["sha"], "b" * 40)
        self.assertEqual(get.call_args.kwargs.get("params"), {"revision": "release-tag"})

    @patch("model_manager._tree_page")
    @patch("model_manager.get_model_details")
    def test_list_gguf_files_enriches_canonical_siblings_from_tree(self, details, tree):
        details.return_value = {
            "id": "owner/model", "sha": "a" * 40,
            "siblings": [{"rfilename": "model-Q4.gguf"}],
        }
        tree.return_value = [
            {"path": "model-Q4.gguf", "size": 1234,
             "lfs": {"oid": "sha256:" + "b" * 64, "size": 1234}},
            {"path": "nested/model-IQ4.gguf", "size": 456},
            {"path": "README.md", "size": 10},
        ]
        rows = list_gguf_files("owner/model")
        self.assertEqual([row["path"] for row in rows],
                         ["model-Q4.gguf", "nested/model-IQ4.gguf"])
        self.assertEqual(rows[0]["size"], 1234)
        self.assertEqual(rows[0]["sha256"], "b" * 64)
        self.assertEqual(rows[1]["size"], 456)
        tree.assert_called_once_with("owner/model", "a" * 40, 15)

    @patch("model_manager._tree_page")
    @patch("model_manager.get_model_details")
    def test_list_gguf_files_survives_tree_http_400_with_filename_catalogue(self, details, tree):
        details.return_value = {
            "id": "owner/model", "sha": "a" * 40,
            "siblings": [{"rfilename": "model-Q4.gguf"}],
        }
        response = Mock(status_code=400)
        tree.side_effect = __import__("requests").HTTPError("bad tree query", response=response)
        rows = list_gguf_files("owner/model")
        self.assertEqual([row["path"] for row in rows], ["model-Q4.gguf"])
        self.assertIsNone(rows[0]["size"])
        self.assertIsNone(rows[0]["sha256"])

    @patch("model_manager._tree_page")
    @patch("model_manager.get_model_details")
    def test_list_gguf_files_uses_tree_when_sibling_catalogue_is_empty(self, details, tree):
        details.return_value = {"id": "owner/model", "sha": "a" * 40, "siblings": []}
        tree.return_value = [{"path": "nested/model-Q4.gguf", "size": 987}]
        rows = list_gguf_files("owner/model")
        self.assertEqual([row["path"] for row in rows], ["nested/model-Q4.gguf"])
        self.assertEqual(rows[0]["size"], 987)

    @patch("model_manager.get_model_details")
    def test_nested_gguf_files_use_resolved_default_revision_and_checksum(self, details):
        details.return_value = {"id": "owner/model", "sha": "b" * 40, "siblings": [
            {"rfilename": "model-Q4.gguf", "size": 123},
            {"rfilename": "quantized/model-Q5.gguf", "size": 456,
             "lfs": {"sha256": "c" * 64, "size": 456}},
            {"rfilename": "README.md", "size": 10},
            {"rfilename": "../escape.gguf", "size": 10},
        ]}
        rows = list_gguf_files("owner/model")
        self.assertEqual([row["path"] for row in rows],
                         ["model-Q4.gguf", "quantized/model-Q5.gguf"])
        self.assertEqual(rows[1]["sha256"], "c" * 64)
        self.assertEqual(rows[0]["revision"], "b" * 40)

    def test_suitability_handles_unknown_quantization_without_crashing(self):
        result = estimate_model_suitability("custom-model.gguf", 4 * 1024 ** 3,
                                            system_ram_gib=16)
        self.assertEqual(result["quantization"], "unknown quantization")
        self.assertIn("Quantization could not be inferred", result["warning"])

    def test_suitability_accounts_for_context_and_quantization(self):
        size = int(4.5 * 1024 ** 3)
        low = estimate_model_suitability("model-Q4_K_M.gguf", size, 4096)
        high = estimate_model_suitability("model-Q4_K_M.gguf", size, 16384)
        self.assertEqual(low["quantization"], "Q4_K_M")
        self.assertGreater(high["estimated_kv_reserve_gib"], low["estimated_kv_reserve_gib"])
        self.assertIn(low["level"], {"likely", "partial", "impractical"})
        huge = estimate_model_suitability("model-Q8.gguf", 14 * 1024 ** 3)
        self.assertEqual(huge["level"], "impractical")
        low_ram = estimate_model_suitability("model-IQ4_XS.gguf", 6 * 1024 ** 3,
                                             system_ram_gib=2.0)
        self.assertEqual(low_ram["quantization"], "IQ4_XS")
        self.assertIn("system RAM appears low", low_ram["warning"])

    def _response(self, chunks, total, status=200, content_range=None):
        response = Mock()
        response.url = "https://cdn-lfs.huggingface.co/blob"
        response.status_code = status
        response.headers = {"Content-Length": str(total)}
        if content_range:
            response.headers["Content-Range"] = content_range
        response.iter_content.return_value = chunks
        response.raise_for_status.return_value = None
        response.close.return_value = None
        return response

    def test_partial_identity_changes_with_repository_path_and_revision(self):
        target = Path("model.gguf")
        identities = {
            _partial_download_path(target, "owner/model", "model.gguf", "a" * 40),
            _partial_download_path(target, "owner/other", "model.gguf", "a" * 40),
            _partial_download_path(target, "owner/model", "nested/model.gguf", "a" * 40),
            _partial_download_path(target, "owner/model", "model.gguf", "b" * 40),
        }
        self.assertEqual(len(identities), 4)

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_same_destination_filename_does_not_reuse_another_source_partial(self, get, disk_usage):
        payload = b"GGUF-model-from-repository-two"
        response = self._response([payload], len(payload))
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            first_partial = _partial_download_path(target, "owner/first", "model.gguf", "a" * 40)
            second_partial = _partial_download_path(target, "owner/second", "model.gguf", "b" * 40)
            first_partial.write_bytes(b"GGUF-prefix-from-first-source")
            self.assertNotEqual(first_partial, second_partial)
            result = download_gguf("owner/second", "model.gguf", directory,
                                   expected_size=len(payload), revision="b" * 40)
            self.assertEqual(Path(result).read_bytes(), payload)
            self.assertNotIn("Range", get.call_args.kwargs["headers"])
            self.assertEqual(first_partial.read_bytes(), b"GGUF-prefix-from-first-source")
            self.assertFalse(second_partial.exists())

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_download_writes_file_and_verifies_checksum(self, get, details, disk_usage):
        payload = b"GGUF-model-data"
        response = self._response([payload], len(payload))
        get.return_value = response
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf(
                "owner/model", "model.gguf", directory,
                expected_size=len(payload), expected_sha256=hashlib.sha256(payload).hexdigest(),
                revision="a" * 40,
            )
            self.assertEqual(Path(result).read_bytes(), payload)
            self.assertEqual(get.call_args.kwargs["headers"].get("Accept-Encoding"), "identity")
            self.assertFalse((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).exists())

    def test_partial_promotion_is_atomic_and_never_replaces_existing_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            partial = root / ".model.gguf.test.part"
            target = root / "model.gguf"
            partial.write_bytes(b"GGUF-verified-partial")
            target.write_bytes(b"existing-user-model")
            with self.assertRaises(FileExistsError):
                _promote_partial_without_overwrite(partial, target)
            self.assertEqual(target.read_bytes(), b"existing-user-model")
            self.assertEqual(partial.read_bytes(), b"GGUF-verified-partial")

    def test_partial_promotion_rejects_symlinked_ancestor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_parent = root / "real" / "models"
            real_parent.mkdir(parents=True)
            alias = root / "alias"
            alias.symlink_to(root / "real", target_is_directory=True)
            partial = alias / "models" / ".model.gguf.test.part"
            target = alias / "models" / "model.gguf"
            (real_parent / partial.name).write_bytes(b"GGUF-verified-partial")

            with self.assertRaises(OSError):
                _promote_partial_without_overwrite(partial, target)

            self.assertTrue((real_parent / partial.name).exists())
            self.assertFalse((real_parent / target.name).exists())

    def test_partial_promotion_stays_in_pinned_parent_after_path_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "models"
            moved = Path(directory) / "models-moved"
            root.mkdir()
            partial = root / ".model.gguf.test.part"
            target = root / "model.gguf"
            partial.write_bytes(b"GGUF-verified-partial")
            original_link = os.link

            def replace_parent_before_link(*args, **kwargs):
                root.rename(moved)
                root.mkdir()
                return original_link(*args, **kwargs)

            with patch("model_manager.os.link", side_effect=replace_parent_before_link):
                _promote_partial_without_overwrite(partial, target)

            self.assertEqual((moved / "model.gguf").read_bytes(), b"GGUF-verified-partial")
            self.assertFalse((moved / partial.name).exists())
            self.assertEqual(list(root.iterdir()), [])
    def test_download_rejects_mutable_or_abbreviated_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            for revision in ("main", "bdc3d03"):
                with self.subTest(revision=revision):
                    with self.assertRaisesRegex(ValueError, "full 40-character immutable Hugging Face commit SHA"):
                        download_gguf("owner/model", "model.gguf", directory, revision=revision)

    def test_nested_download_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            destination = base / "models"
            outside = base / "outside"
            destination.mkdir()
            outside.mkdir()
            try:
                (destination / "quantized").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks are unavailable on this platform.")
            with self.assertRaisesRegex(ValueError, "outside the chosen download folder"):
                download_gguf("owner/model", "quantized/model.gguf", destination,
                              revision="a" * 40)

    @patch("model_manager.requests.get")
    def test_completed_partial_does_not_overwrite_model_created_during_recovery(self, get):
        payload = b"GGUF-complete"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            partial = _partial_download_path(target, "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)

            def create_target_then_return_416(*args, **kwargs):
                target.write_bytes(b"existing-user-model")
                return self._response([], len(payload), status=416,
                                      content_range=f"bytes */{len(payload)}")

            get.side_effect = create_target_then_return_416
            with self.assertRaises(FileExistsError):
                download_gguf(
                    "owner/model", "model.gguf", directory,
                    expected_size=len(payload), revision="a" * 40, resume=True,
                )
            self.assertEqual(target.read_bytes(), b"existing-user-model")
            self.assertTrue(partial.exists())

    @patch("model_manager.requests.get")
    def test_completed_partial_requires_remote_range_confirmation_before_finalizing(self, get):
        payload = b"GGUF-complete"
        response = self._response([], len(payload), status=416,
                                  content_range=f"bytes */{len(payload)}")
        get.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)
            progress = []
            with patch.object(Path, "read_bytes", side_effect=AssertionError("must hash incrementally")):
                result = download_gguf(
                    "owner/model", "model.gguf", directory,
                    expected_size=len(payload), revision="a" * 40, resume=True,
                    progress=lambda downloaded, total: progress.append((downloaded, total)),
                )
            self.assertEqual(progress, [(len(payload), len(payload))])
            self.assertEqual(get.call_args.kwargs["headers"]["Range"], f"bytes={len(payload)}-")
            with Path(result).open("rb") as handle:
                self.assertEqual(handle.read(), payload)
            self.assertFalse(partial.exists())

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_nested_download_preserves_repository_folder(self, get, disk_usage):
        payload = b"GGUF-nested-model"
        get.return_value = self._response([payload], len(payload))
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf("owner/model", "quantized/model.gguf", directory,
                                   expected_size=len(payload), revision="a" * 40)
            self.assertEqual(Path(result), Path(directory) / "quantized" / "model.gguf")
            self.assertEqual(Path(result).read_bytes(), payload)

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_resume_rejects_inconsistent_content_range_metadata(self, get, disk_usage):
        payload = b"GGUF-prefix"
        response = self._response([b"suffix"], 6, status=206,
                                  content_range="bytes 4-9/20")
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)
            with self.assertRaisesRegex(IOError, "inconsistent range metadata"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_size=21, revision="a" * 40)
            self.assertFalse(partial.exists())
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_unsolicited_partial_response(self, get, disk_usage):
        response = self._response([b"GGUF-fragment"], 12, status=206,
                                  content_range="bytes 0-11/100")
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "without a resume request"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_content_length_that_disagrees_with_catalogue_size(self, get, disk_usage):
        response = self._response([b"GGUF-model"], 9)
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "does not match the expected model size"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_size=100, revision="a" * 40)
            self.assertFalse((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).exists())
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_stops_and_removes_partial_when_body_exceeds_advertised_size(self, get, disk_usage):
        response = self._response([b"GGUF-model-is-larger-than-header"], 5)
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "exceeded the advertised size"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])
        response.close.assert_called_once()

    @patch("model_manager.requests.get")
    def test_download_rejects_untrusted_redirect_before_following_it(self, get):
        response = self._response([], 0, status=302)
        response.headers["Location"] = "http://127.0.0.1:8080/private"
        get.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "untrusted host"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
        get.assert_called_once()
        self.assertFalse((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).exists())

    @patch("model_manager.requests.get")
    def test_download_follows_only_trusted_https_redirects(self, get):
        redirect = self._response([], 0, status=302)
        redirect.headers["Location"] = "https://cdn-lfs.huggingface.co/model.gguf"
        final = self._response([b"GGUF-redirected"], len(b"GGUF-redirected"))
        get.side_effect = [redirect, final]
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(Path(result).read_bytes(), b"GGUF-redirected")
        self.assertEqual(get.call_count, 2)
        self.assertTrue(all(call.kwargs["allow_redirects"] is False for call in get.call_args_list))

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_checksum_mismatch_removes_partial(self, get, details, disk_usage):
        payload = b"GGUF-model-data"
        get.return_value = self._response([payload], len(payload))
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_sha256="0" * 64, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_insufficient_remaining_disk_space_before_network(self, get, disk_usage):
        disk_usage.return_value = Mock(free=11)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Insufficient free disk space"):
                download_gguf(
                    "owner/model", "model.gguf", directory, expected_size=12,
                    revision="a" * 40, resume=True,
                )
        get.assert_not_called()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_resume_disk_preflight_only_requires_remaining_bytes(self, get, disk_usage):
        payload = b"GGUFabcdefgh"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            partial = _partial_download_path(target, "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload[:8])
            disk_usage.return_value = Mock(free=4)
            get.return_value = self._response(
                [payload[8:]], len(payload) - 8, status=206,
                content_range="bytes 8-11/12",
            )
            result = download_gguf(
                "owner/model", "model.gguf", directory, expected_size=len(payload),
                revision="a" * 40, resume=True,
            )
            self.assertEqual(result.read_bytes(), payload)

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_pre_stream_preparation_failure_closes_response(self, get, details, disk_usage):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            partial = _partial_download_path(target, "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(b"GGUF-retained-prefix")
            response = self._response([], 100)
            get.return_value = response
            details.return_value = {"sha": "a" * 40}
            disk_usage.side_effect = [Mock(free=1000), OSError("simulated disk-usage failure")]

            with self.assertRaisesRegex(OSError, "disk-usage failure"):
                download_gguf(
                    "owner/model", "model.gguf", directory,
                    revision="a" * 40, expected_size=100,
                )

            response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_cancel_retains_partial_and_retry_resumes(self, get, details, disk_usage):
        payload = b"GGUF-rest-of-model"
        event = threading.Event()
        first = self._response([b"GGUF-", b"ignored"], len(payload))
        second = self._response([b"rest-of-model"], len(payload) - len(b"GGUF-"),
                                status=206, content_range=f"bytes {len(b'GGUF-')}-{len(payload)-1}/{len(payload)}")
        get.side_effect = [first, second]
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            def cancel_after_first(received, total):
                event.set()
            with self.assertRaises(DownloadCancelled):
                download_gguf("owner/model", "model.gguf", directory, progress=cancel_after_first,
                              cancel_event=event, expected_size=len(payload), revision="a" * 40)
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            self.assertEqual(partial.read_bytes(), b"GGUF-")
            result = download_gguf("owner/model", "model.gguf", directory,
                                   expected_size=len(payload), revision="a" * 40)
            self.assertEqual(Path(result).read_bytes(), payload)
            self.assertEqual(get.call_args_list[1].kwargs["headers"]["Range"], "bytes=5-")

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_incomplete_download_retains_resumable_prefix(self, get, details, disk_usage):
        get.return_value = self._response([b"GGUF-short"], 100)
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(IOError):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).read_bytes(), b"GGUF-short")

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_network_interruption_retains_prefix_and_retry_resumes(self, get, disk_usage):
        payload = b"GGUF-network-interruption"
        prefix = payload[:8]
        first = self._response([], len(payload))
        second = self._response(
            [payload[len(prefix):]], len(payload) - len(prefix), status=206,
            content_range=f"bytes {len(prefix)}-{len(payload) - 1}/{len(payload)}",
        )

        def interrupted_chunks(*_args, **_kwargs):
            yield prefix
            raise IOError("simulated network interruption")

        first.iter_content.side_effect = interrupted_chunks
        get.side_effect = [first, second]
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(
                Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40,
            )
            with self.assertRaisesRegex(IOError, "simulated network interruption"):
                download_gguf(
                    "owner/model", "model.gguf", directory,
                    expected_size=len(payload), revision="a" * 40,
                )
            self.assertEqual(partial.read_bytes(), prefix)
            first.close.assert_called_once()

            result = download_gguf(
                "owner/model", "model.gguf", directory,
                expected_size=len(payload), revision="a" * 40,
            )

            self.assertEqual(Path(result).read_bytes(), payload)
            self.assertEqual(get.call_count, 2)
            self.assertEqual(
                get.call_args_list[1].kwargs["headers"]["Range"],
                f"bytes={len(prefix)}-",
            )
            second.close.assert_called_once()
            self.assertFalse(partial.exists())

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_error_cleanup_rejects_fifo_replacement_without_blocking(
            self, get, details, disk_usage):
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(
                Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40,
            )
            response = self._response([], 4)
            def broken_chunks(*args, **kwargs):
                raise IOError("simulated stream failure")
                yield b""
            response.iter_content.side_effect = broken_chunks
            get.return_value = response
            details.return_value = {"sha": "a" * 40}
            disk_usage.return_value = Mock(free=1000)
            original_open = os.open
            calls = {"partial": 0}
            observed = {}

            def replace_during_cleanup(path, flags, *args, **kwargs):
                if Path(path) == partial:
                    calls["partial"] += 1
                    if calls["partial"] == 2:
                        partial.unlink()
                        os.mkfifo(partial)
                        observed["flags"] = flags
                return original_open(path, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_during_cleanup):
                with self.assertRaisesRegex(IOError, "simulated stream failure"):
                    download_gguf(
                        "owner/model", "model.gguf", directory, revision="a" * 40,
                    )
            self.assertFalse(partial.exists())
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_invalid_magic_is_removed(self, get, details, disk_usage):
        get.return_value = self._response([b"NOTGGF"], 6)
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "GGUF"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])


    def test_partial_promotion_pins_parent_directory_during_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "models"
            moved = Path(directory) / "models-moved"
            root.mkdir()
            partial = root / ".model.gguf.test.part"
            target = root / "model.gguf"
            partial.write_bytes(b"GGUF-verified-partial")
            original_link = os.link

            def replace_parent_before_link(*args, **kwargs):
                root.rename(moved)
                root.mkdir()
                return original_link(*args, **kwargs)

            with patch("model_manager.os.link", side_effect=replace_parent_before_link):
                _promote_partial_without_overwrite(partial, target)

            self.assertEqual((moved / "model.gguf").read_bytes(), b"GGUF-verified-partial")
            self.assertFalse((moved / partial.name).exists())
            self.assertEqual(list(root.iterdir()), [])

    def test_download_rejects_mutable_or_abbreviated_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            for revision in ("main", "bdc3d03"):
                with self.subTest(revision=revision):
                    with self.assertRaisesRegex(ValueError, "full 40-character immutable Hugging Face commit SHA"):
                        download_gguf("owner/model", "model.gguf", directory, revision=revision)

    def test_nested_download_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            destination = base / "models"
            outside = base / "outside"
            destination.mkdir()
            outside.mkdir()
            try:
                (destination / "quantized").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks are unavailable on this platform.")
            with self.assertRaisesRegex(ValueError, "outside the chosen download folder"):
                download_gguf("owner/model", "quantized/model.gguf", destination,
                              revision="a" * 40)

    @patch("model_manager.requests.get")
    def test_completed_partial_does_not_overwrite_model_created_during_recovery(self, get):
        payload = b"GGUF-complete"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            partial = _partial_download_path(target, "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)

            def create_target_then_return_416(*args, **kwargs):
                target.write_bytes(b"existing-user-model")
                return self._response([], len(payload), status=416,
                                      content_range=f"bytes */{len(payload)}")

            get.side_effect = create_target_then_return_416
            with self.assertRaises(FileExistsError):
                download_gguf(
                    "owner/model", "model.gguf", directory,
                    expected_size=len(payload), revision="a" * 40, resume=True,
                )
            self.assertEqual(target.read_bytes(), b"existing-user-model")
            self.assertTrue(partial.exists())

    @patch("model_manager.requests.get")
    def test_completed_partial_requires_remote_range_confirmation_before_finalizing(self, get):
        payload = b"GGUF-complete"
        response = self._response([], len(payload), status=416,
                                  content_range=f"bytes */{len(payload)}")
        get.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)
            progress = []
            with patch.object(Path, "read_bytes", side_effect=AssertionError("must hash incrementally")):
                result = download_gguf(
                    "owner/model", "model.gguf", directory,
                    expected_size=len(payload), revision="a" * 40, resume=True,
                    progress=lambda downloaded, total: progress.append((downloaded, total)),
                )
            self.assertEqual(progress, [(len(payload), len(payload))])
            self.assertEqual(get.call_args.kwargs["headers"]["Range"], f"bytes={len(payload)}-")
            with Path(result).open("rb") as handle:
                self.assertEqual(handle.read(), payload)
            self.assertFalse(partial.exists())

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_nested_download_preserves_repository_folder(self, get, disk_usage):
        payload = b"GGUF-nested-model"
        get.return_value = self._response([payload], len(payload))
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf("owner/model", "quantized/model.gguf", directory,
                                   expected_size=len(payload), revision="a" * 40)
            self.assertEqual(Path(result), Path(directory) / "quantized" / "model.gguf")
            self.assertEqual(Path(result).read_bytes(), payload)

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_resume_rejects_inconsistent_content_range_metadata(self, get, disk_usage):
        payload = b"GGUF-prefix"
        response = self._response([b"suffix"], 6, status=206,
                                  content_range="bytes 4-9/20")
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload)
            with self.assertRaisesRegex(IOError, "inconsistent range metadata"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_size=21, revision="a" * 40)
            self.assertFalse(partial.exists())
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_unsolicited_partial_response(self, get, disk_usage):
        response = self._response([b"GGUF-fragment"], 12, status=206,
                                  content_range="bytes 0-11/100")
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "without a resume request"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_content_length_that_disagrees_with_catalogue_size(self, get, disk_usage):
        response = self._response([b"GGUF-model"], 9)
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "does not match the expected model size"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_size=100, revision="a" * 40)
            self.assertFalse((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).exists())
        response.close.assert_called_once()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_stops_and_removes_partial_when_body_exceeds_advertised_size(self, get, disk_usage):
        response = self._response([b"GGUF-model-is-larger-than-header"], 5)
        get.return_value = response
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(IOError, "exceeded the advertised size"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])
        response.close.assert_called_once()

    @patch("model_manager.requests.get")
    def test_download_rejects_untrusted_redirect_before_following_it(self, get):
        response = self._response([], 0, status=302)
        response.headers["Location"] = "http://127.0.0.1:8080/private"
        get.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "untrusted host"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
        get.assert_called_once()
        self.assertFalse((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).exists())

    @patch("model_manager.requests.get")
    def test_download_follows_only_trusted_https_redirects(self, get):
        redirect = self._response([], 0, status=302)
        redirect.headers["Location"] = "https://cdn-lfs.huggingface.co/model.gguf"
        final = self._response([b"GGUF-redirected"], len(b"GGUF-redirected"))
        get.side_effect = [redirect, final]
        with tempfile.TemporaryDirectory() as directory:
            result = download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(Path(result).read_bytes(), b"GGUF-redirected")
        self.assertEqual(get.call_count, 2)
        self.assertTrue(all(call.kwargs["allow_redirects"] is False for call in get.call_args_list))

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_checksum_mismatch_removes_partial(self, get, details, disk_usage):
        payload = b"GGUF-model-data"
        get.return_value = self._response([payload], len(payload))
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                download_gguf("owner/model", "model.gguf", directory,
                              expected_sha256="0" * 64, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_download_rejects_insufficient_remaining_disk_space_before_network(self, get, disk_usage):
        disk_usage.return_value = Mock(free=11)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Insufficient free disk space"):
                download_gguf(
                    "owner/model", "model.gguf", directory, expected_size=12,
                    revision="a" * 40, resume=True,
                )
        get.assert_not_called()

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.requests.get")
    def test_resume_disk_preflight_only_requires_remaining_bytes(self, get, disk_usage):
        payload = b"GGUFabcdefgh"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.gguf"
            partial = _partial_download_path(target, "owner/model", "model.gguf", "a" * 40)
            partial.write_bytes(payload[:8])
            disk_usage.return_value = Mock(free=4)
            get.return_value = self._response(
                [payload[8:]], len(payload) - 8, status=206,
                content_range="bytes 8-11/12",
            )
            result = download_gguf(
                "owner/model", "model.gguf", directory, expected_size=len(payload),
                revision="a" * 40, resume=True,
            )
            self.assertEqual(result.read_bytes(), payload)

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_cancel_retains_partial_and_retry_resumes(self, get, details, disk_usage):
        payload = b"GGUF-rest-of-model"
        event = threading.Event()
        first = self._response([b"GGUF-", b"ignored"], len(payload))
        second = self._response([b"rest-of-model"], len(payload) - len(b"GGUF-"),
                                status=206, content_range=f"bytes {len(b'GGUF-')}-{len(payload)-1}/{len(payload)}")
        get.side_effect = [first, second]
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            def cancel_after_first(received, total):
                event.set()
            with self.assertRaises(DownloadCancelled):
                download_gguf("owner/model", "model.gguf", directory, progress=cancel_after_first,
                              cancel_event=event, expected_size=len(payload), revision="a" * 40)
            partial = _partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)
            self.assertEqual(partial.read_bytes(), b"GGUF-")
            result = download_gguf("owner/model", "model.gguf", directory,
                                   expected_size=len(payload), revision="a" * 40)
            self.assertEqual(Path(result).read_bytes(), payload)
            self.assertEqual(get.call_args_list[1].kwargs["headers"]["Range"], "bytes=5-")

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_incomplete_download_retains_resumable_prefix(self, get, details, disk_usage):
        get.return_value = self._response([b"GGUF-short"], 100)
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(IOError):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual((_partial_download_path(Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40)).read_bytes(), b"GGUF-short")

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_error_cleanup_rejects_fifo_replacement_without_blocking(
            self, get, details, disk_usage):
        with tempfile.TemporaryDirectory() as directory:
            partial = _partial_download_path(
                Path(directory) / "model.gguf", "owner/model", "model.gguf", "a" * 40,
            )
            response = self._response([], 4)
            def broken_chunks(*args, **kwargs):
                raise IOError("simulated stream failure")
                yield b""
            response.iter_content.side_effect = broken_chunks
            get.return_value = response
            details.return_value = {"sha": "a" * 40}
            disk_usage.return_value = Mock(free=1000)
            original_open = os.open
            calls = {"partial": 0}
            observed = {}

            def replace_during_cleanup(path, flags, *args, **kwargs):
                if Path(path) == partial:
                    calls["partial"] += 1
                    if calls["partial"] == 2:
                        partial.unlink()
                        os.mkfifo(partial)
                        observed["flags"] = flags
                return original_open(path, flags, *args, **kwargs)

            with patch("model_manager.os.open", side_effect=replace_during_cleanup):
                with self.assertRaisesRegex(IOError, "simulated stream failure"):
                    download_gguf(
                        "owner/model", "model.gguf", directory, revision="a" * 40,
                    )
            self.assertFalse(partial.exists())
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    @patch("model_manager.shutil.disk_usage")
    @patch("model_manager.get_model_details")
    @patch("model_manager.requests.get")
    def test_invalid_magic_is_removed(self, get, details, disk_usage):
        get.return_value = self._response([b"NOTGGF"], 6)
        details.return_value = {"sha": "a" * 40}
        disk_usage.return_value = Mock(free=1000)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "GGUF"):
                download_gguf("owner/model", "model.gguf", directory, revision="a" * 40)
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
