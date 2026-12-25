from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from action_file_tail_scheduler import NativeActionFileTailScheduler


class _Definitions:
    def __init__(self):
        self.value = {
            "actions": [{
                "id": "action-one",
                "enabled": True,
                "options": {"enabled": True},
                "triggers": [{
                    "id": "tail-one",
                    "type": "file.tail",
                    "enabled": True,
                    "config": {"path": "events.log"},
                }],
            }]
        }

    def snapshot(self):
        return self.value


class NativeActionFileTailSchedulerTests(unittest.TestCase):
    def test_oversized_unterminated_line_is_discarded_and_watcher_recovers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "events.log"
            target.write_bytes(b"x" * (NativeActionFileTailScheduler.MAX_LINE_BYTES + 100))

            submitted = []
            scheduler = NativeActionFileTailScheduler(
                _Definitions(), root,
                lambda action_id, **kwargs: submitted.append(kwargs["context"].arguments["file_line"]) or "job",
            )
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
            scheduler._safety_check = lambda: True

            try:
                scheduler._tick()
                state = scheduler._states[("action-one", "tail-one")]
                self.assertTrue(state["discarding_oversize"])
                self.assertEqual(state["pending"], b"")
                self.assertEqual(scheduler.snapshot()["lines_rejected"], 1)

                with target.open("ab") as stream:
                    stream.write(b"\nvalid event\n")
                scheduler._tick()

                self.assertEqual(submitted, ["valid event"])
                self.assertFalse(state["discarding_oversize"])
                self.assertEqual(scheduler.snapshot()["lines_submitted"], 1)
            finally:
                scheduler.stop()
                if scheduler._root_fd is not None:
                    os.close(scheduler._root_fd)
                    scheduler._root_fd = None



    def test_file_rotation_clears_oversized_record_discard_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "events.log"
            target.write_bytes(b"x" * (NativeActionFileTailScheduler.MAX_LINE_BYTES + 100))
            submitted = []
            scheduler = NativeActionFileTailScheduler(
                _Definitions(), root,
                lambda action_id, **kwargs: submitted.append(kwargs["context"].arguments["file_line"]) or "job",
            )
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
            scheduler._safety_check = lambda: True
            try:
                scheduler._tick()
                state = scheduler._states[("action-one", "tail-one")]
                self.assertTrue(state["discarding_oversize"])

                replacement = root / "replacement.log"
                replacement.write_bytes(b"fresh event\\n")
                os.replace(replacement, target)
                scheduler._tick()

                self.assertEqual(submitted, ["fresh event"])
                self.assertFalse(state["discarding_oversize"])
            finally:
                scheduler.stop()
                if scheduler._root_fd is not None:
                    os.close(scheduler._root_fd)
                    scheduler._root_fd = None


    def test_root_open_rejects_replaced_intermediate_directory_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "base"
            root = base / "action-files"
            root.mkdir(parents=True)
            outside = Path(directory) / "outside"
            outside.mkdir()
            scheduler = NativeActionFileTailScheduler(_Definitions(), root, lambda *args, **kwargs: "job")

            moved = Path(directory) / "moved"
            base.rename(moved)
            base.symlink_to(outside, target_is_directory=True)
            try:
                with self.assertRaises(OSError):
                    scheduler.start(lambda: True)
                self.assertIsNone(scheduler._root_fd)
            finally:
                scheduler.stop()

if __name__ == "__main__":
    unittest.main()
