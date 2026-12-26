from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path

from action_file_tail_scheduler import NativeActionFileTailScheduler
from action_file_watcher_scheduler import NativeActionFileWatcherScheduler


class _Definitions:
    def snapshot(self):
        return {"actions": [{
            "id": "action-one", "enabled": True, "options": {"enabled": True},
            "triggers": [{
                "id": "tail-one", "type": "file.tail", "enabled": True,
                "config": {"path": "events.log"},
            }],
        }]}


class FileTriggerAdmissionTests(unittest.TestCase):
    def _assert_stop_waits_for_admission(self, submit_operation, stop_operation):
        entered = threading.Event()
        release = threading.Event()
        stopped = threading.Event()

        def submit(*args, **kwargs):
            entered.set()
            if not release.wait(2):
                raise TimeoutError("test did not release queue admission")
            return "job-one"

        worker = threading.Thread(target=lambda: submit_operation(submit))
        worker.start()
        self.assertTrue(entered.wait(1), "queue submission did not begin")

        stopper = threading.Thread(target=lambda: (stop_operation(), stopped.set()))
        stopper.start()
        time.sleep(0.05)
        self.assertFalse(stopped.is_set(), "Stop returned during an in-flight queue admission")

        release.set()
        worker.join(2)
        stopper.join(2)
        self.assertFalse(worker.is_alive())
        self.assertFalse(stopper.is_alive())
        self.assertTrue(stopped.is_set())

    def test_file_watcher_stop_waits_for_inflight_queue_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            scheduler = NativeActionFileWatcherScheduler(
                _Definitions(), Path(directory), lambda *args, **kwargs: "unused")
            scheduler._outbox_path = None

            def submit_operation(submit):
                scheduler.submit = submit
                result = scheduler._submit_event(
                    "action-one", "watch-one", "file.folder.created",
                    {"filter": "*"}, "watch", "watch/new.txt", "Created", None,
                    (1, 2, 3, 4), lambda: True, scheduler._generation, "default",
                    "file-watcher:" + "a" * 64)
                self.assertTrue(result)

            self._assert_stop_waits_for_admission(
                submit_operation, lambda: scheduler.stop(timeout=0))

    def test_file_tail_stop_waits_for_inflight_queue_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "events.log"
            target.write_bytes(b"")
            scheduler = NativeActionFileTailScheduler(
                _Definitions(), root, lambda *args, **kwargs: "unused")
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            scheduler._safety_check = lambda: True
            scheduler._generation = 1

            def submit_operation(submit):
                scheduler.submit = submit
                scheduler._tick()  # Establish the initial end-of-file baseline.
                with target.open("ab") as stream:
                    stream.write(b"hello\n")
                scheduler._tick()

            try:
                self._assert_stop_waits_for_admission(
                    submit_operation, lambda: scheduler.stop(timeout=0))
            finally:
                scheduler.stop(timeout=0)
                if scheduler._root_fd is not None:
                    os.close(scheduler._root_fd)
                    scheduler._root_fd = None


if __name__ == "__main__":
    unittest.main()
