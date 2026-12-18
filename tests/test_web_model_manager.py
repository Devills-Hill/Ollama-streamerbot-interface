"""Offline tests for the Docker Hugging Face model manager service."""

import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import _test_environment  # noqa: F401 — isolate import-time token/data initialization
import webapp
from model_manager import DownloadCancelled


class ModelDownloadServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.model_dir = Path(self.temp.name)
        self.old_state = dict(webapp.MODEL_DOWNLOAD)
        self.old_thread = webapp.MODEL_DOWNLOAD_THREAD
        self.old_cancel = webapp.MODEL_DOWNLOAD_CANCEL
        webapp.MODEL_DOWNLOAD_THREAD = None
        webapp.MODEL_DOWNLOAD_CANCEL = None
        webapp.MODEL_DOWNLOAD.update({
            "status": "idle", "repo_id": "", "path": "", "downloaded": 0,
            "total": None, "error": "", "result": "",
        })
        self.model_dir_patch = patch.object(webapp, "MODEL_DIR", self.model_dir)
        self.model_dir_patch.start()
        self.addCleanup(self.model_dir_patch.stop)
        self.state_file_patch = patch.object(webapp, "MODEL_DOWNLOAD_STATE_FILE", self.model_dir / "download-state.json")
        self.state_file_patch.start()
        self.addCleanup(self.state_file_patch.stop)
        self.addCleanup(self.temp.cleanup)

    def tearDown(self):
        webapp.MODEL_DOWNLOAD.update(self.old_state)
        webapp.MODEL_DOWNLOAD_THREAD = self.old_thread
        webapp.MODEL_DOWNLOAD_CANCEL = self.old_cancel

    def details(self):
        return {"access": "public", "sha": "a" * 40}

    def catalogue(self):
        return [{
            "path": "nested/model.Q4_K_M.gguf",
            "revision": "a" * 40,
            "size": 100,
            "sha256": "a" * 64,
        }]

    def payload(self):
        return {
            "repo_id": "owner/model",
            "path": "nested/model.Q4_K_M.gguf",
            "revision": "a" * 40,
            "size": 100,
            "sha256": "a" * 64,
        }

    def test_public_model_download_tracks_progress_and_relative_result(self):
        def fake_download(repo_id, path, destination, progress, **kwargs):
            progress(50, 100)
            progress(100, 100)
            return Path(destination) / path

        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.download_gguf", side_effect=fake_download):
            webapp.start_model_download(self.payload())
            worker = webapp.MODEL_DOWNLOAD_THREAD
            worker.join(timeout=2)
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "completed")
        self.assertEqual(snapshot["downloaded"], 100)
        self.assertEqual(snapshot["result"], "nested/model.Q4_K_M.gguf")

    def test_worker_start_failure_releases_download_reservation(self):
        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.threading.Thread.start", side_effect=RuntimeError("thread limit reached")):
            with self.assertRaisesRegex(RuntimeError, "worker could not be started"):
                webapp.start_model_download(self.payload())
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "failed")
        self.assertIn("thread limit reached", snapshot["error"])
        self.assertIsNone(webapp.MODEL_DOWNLOAD_THREAD)
        self.assertIsNone(webapp.MODEL_DOWNLOAD_CANCEL)
        persisted = __import__("json").loads(webapp.MODEL_DOWNLOAD_STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(persisted["status"], "failed")

    def test_unexpected_worker_exit_is_reported_as_failed(self):
        def abort_worker(*args, **kwargs):
            raise SystemExit("simulated worker exit")

        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.download_gguf", side_effect=abort_worker):
            webapp.start_model_download(self.payload())
            worker = webapp.MODEL_DOWNLOAD_THREAD
            worker.join(timeout=2)
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "failed")
        self.assertIn("exited before reporting", snapshot["error"])

    def test_download_state_is_persisted_after_worker_completion(self):
        def fake_download(repo_id, path, destination, progress, **kwargs):
            progress(100, 100)
            return Path(destination) / path

        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.download_gguf", side_effect=fake_download):
            webapp.start_model_download(self.payload())
            webapp.MODEL_DOWNLOAD_THREAD.join(timeout=2)
        persisted = __import__("json").loads(webapp.MODEL_DOWNLOAD_STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(persisted["status"], "completed")
        self.assertEqual(persisted["result"], "nested/model.Q4_K_M.gguf")
        self.assertNotIn("token", persisted)

    def test_active_download_state_restores_as_interrupted(self):
        webapp.MODEL_DOWNLOAD_STATE_FILE.write_text(
            __import__("json").dumps({
                "status": "downloading", "repo_id": "owner/model",
                "path": "nested/model.Q4_K_M.gguf", "downloaded": 40,
                "total": 100, "error": "", "result": "",
            }),
            encoding="utf-8",
        )
        webapp._load_model_download_state()
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "interrupted")
        self.assertEqual(snapshot["downloaded"], 40)
        self.assertIn("start the same download again to resume", snapshot["error"])
        persisted = __import__("json").loads(webapp.MODEL_DOWNLOAD_STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(persisted["status"], "interrupted")

    def test_corrupt_download_journal_is_visible_and_does_not_assume_idle(self):
        webapp.MODEL_DOWNLOAD_STATE_FILE.write_text("{not valid json", encoding="utf-8")
        webapp._load_model_download_state()
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "recovery_error")
        self.assertIn("could not be read or was invalid", snapshot["error"])
        self.assertIn("partial file was left untouched", snapshot["error"])

    def test_symlink_download_journal_is_rejected_with_visible_warning(self):
        target = self.model_dir / "outside-state.json"
        target.write_text(__import__("json").dumps({
            "status": "completed", "repo_id": "owner/model",
            "path": "nested/model.Q4_K_M.gguf", "downloaded": 100,
            "total": 100, "error": "", "result": "nested/model.Q4_K_M.gguf",
        }), encoding="utf-8")
        webapp.MODEL_DOWNLOAD_STATE_FILE.symlink_to(target)
        webapp._load_model_download_state()
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "recovery_error")
        self.assertIn("symbolic link", snapshot["error"])
        self.assertIn("Remove that symlink", snapshot["error"])
        with self.assertRaises(OSError):
            with webapp.MODEL_DOWNLOAD_LOCK:
                webapp._persist_model_download_locked()
        self.assertEqual(__import__("json").loads(target.read_text(encoding="utf-8"))["status"], "completed")

    def test_private_repository_is_rejected(self):
        with patch("webapp.get_model_details", return_value={"access": "gated"}):
            with self.assertRaises(ValueError):
                webapp.start_model_download(self.payload())

    def test_downloader_reports_insufficient_remaining_disk_space(self):
        def fail_for_space(*args, **kwargs):
            raise ValueError("Insufficient free disk space for remaining bytes.")

        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.download_gguf", side_effect=fail_for_space):
            webapp.start_model_download(self.payload())
            webapp.MODEL_DOWNLOAD_THREAD.join(timeout=2)
        snapshot = webapp.model_download_snapshot()
        self.assertEqual(snapshot["status"], "failed")
        self.assertIn("Insufficient free disk space", snapshot["error"])

    def test_download_can_be_cancelled_and_partial_is_reported_as_retained(self):
        def wait_for_cancel(repo_id, path, destination, progress, cancel_event, **kwargs):
            while not cancel_event.wait(0.01):
                progress(25, 100)
            raise DownloadCancelled()

        with patch("webapp.get_model_details", return_value=self.details()), \
             patch("webapp.list_gguf_files", return_value=self.catalogue()), \
             patch("webapp.download_gguf", side_effect=wait_for_cancel):
            webapp.start_model_download(self.payload())
            deadline = time.monotonic() + 2
            while not webapp.MODEL_DOWNLOAD_THREAD.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            webapp.cancel_model_download()
            webapp.MODEL_DOWNLOAD_THREAD.join(timeout=2)
        self.assertEqual(webapp.model_download_snapshot()["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
