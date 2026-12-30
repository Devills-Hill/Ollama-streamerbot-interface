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
            # File tails start at EOF on first registration; append the
            # oversized record only after the watcher has established its cursor.
            target.write_bytes(b"")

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
                with target.open("ab") as stream:
                    stream.write(b"x" * (NativeActionFileTailScheduler.MAX_LINE_BYTES + 100))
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
            # Existing file content is intentionally skipped when a tail is
            # first registered; create the watcher at EOF before appending
            # the oversized record that this regression needs to observe.
            target.write_bytes(b"")
            submitted = []
            scheduler = NativeActionFileTailScheduler(
                _Definitions(), root,
                lambda action_id, **kwargs: submitted.append(kwargs["context"].arguments["file_line"]) or "job",
            )
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
            safety_calls = []
            scheduler._safety_check = lambda: safety_calls.append(True) or True
            admission_trace = []
            original_current = scheduler._trigger_is_current
            scheduler._trigger_is_current = lambda snapshot, action_id, trigger_id, path: (
                admission_trace.append({
                    "generation": scheduler._generation,
                    "stopped": scheduler._stop.is_set(),
                    "snapshot_valid": original_current(snapshot, action_id, trigger_id, path),
                    "action_id": action_id, "trigger_id": trigger_id, "path": path,
                }) or original_current(snapshot, action_id, trigger_id, path)
            )
            try:
                scheduler._tick()
                with target.open("ab") as stream:
                    stream.write(b"x" * (NativeActionFileTailScheduler.MAX_LINE_BYTES + 100))
                scheduler._tick()
                state = scheduler._states[("action-one", "tail-one")]
                self.assertTrue(state["discarding_oversize"])

                replacement = root / "replacement.log"
                replacement.write_bytes(b"fresh event\n")
                os.replace(replacement, target)
                scheduler._tick()

                target_metadata = target.stat()
                self.assertEqual(
                    state["signature"], (target_metadata.st_dev, target_metadata.st_ino),
                    msg=f"rotation signature not adopted: {state!r}",
                )
                self.assertFalse(state["discarding_oversize"], msg=f"discard state survived rotation: {state!r}")
                self.assertEqual(
                    submitted, ["fresh event"],
                    msg=(f"rotated file was not admitted: state={state!r}; "
                         f"admission={admission_trace!r}; safety_calls={len(safety_calls)}; "
                         f"snapshot={scheduler.snapshot()!r}; "
                         f"direct_current={original_current(_Definitions().snapshot(), 'action-one', 'tail-one', 'events.log')}"),
                )
            finally:
                scheduler.stop()
                if scheduler._root_fd is not None:
                    os.close(scheduler._root_fd)
                    scheduler._root_fd = None


    def test_disabled_definition_during_safety_check_is_not_submitted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "events.log"
            target.write_bytes(b"")
            definitions = _Definitions()
            submitted = []
            scheduler = NativeActionFileTailScheduler(
                definitions, root,
                lambda action_id, **kwargs: submitted.append(kwargs["context"].arguments["file_line"]) or "job",
            )
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
            calls = 0
            def safety():
                nonlocal calls
                calls += 1
                if calls == 1:
                    definitions.value["actions"][0]["enabled"] = False
                return True
            scheduler._safety_check = safety
            try:
                scheduler._tick()
                with target.open("ab") as stream:
                    stream.write(b"should not run\n")
                scheduler._tick()
                self.assertEqual(submitted, [])
            finally:
                scheduler.stop()
                if scheduler._root_fd is not None:
                    os.close(scheduler._root_fd)
                    scheduler._root_fd = None

    def test_path_edit_during_safety_check_fences_old_file_event(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "events.log"
            target.write_bytes(b"")
            definitions = _Definitions()
            submitted = []
            scheduler = NativeActionFileTailScheduler(
                definitions, root,
                lambda action_id, **kwargs: submitted.append(kwargs["context"].arguments["file_line"]) or "job",
            )
            scheduler._root_fd = os.open(
                str(root), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
            calls = 0
            def safety():
                nonlocal calls
                calls += 1
                if calls == 1:
                    definitions.value["actions"][0]["triggers"][0]["config"]["path"] = "replacement.log"
                return True
            scheduler._safety_check = safety
            try:
                scheduler._tick()
                with target.open("ab") as stream:
                    stream.write(b"stale path event\n")
                scheduler._tick()
                self.assertEqual(submitted, [])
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
