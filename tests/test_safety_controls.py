"""Tests for the durable outbound emergency-stop interlock."""
import os
import tempfile
import unittest
from pathlib import Path

from safety_controls import emergency_stop_active, set_emergency_stop


class EmergencyStopStoreTests(unittest.TestCase):
    def test_stop_state_persists_and_can_be_explicitly_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertFalse(emergency_stop_active(root))
            set_emergency_stop(root, True)
            self.assertTrue(emergency_stop_active(root))
            self.assertEqual((root / "emergency-stop.json").stat().st_mode & 0o777, 0o600)
            set_emergency_stop(root, False)
            self.assertFalse(emergency_stop_active(root))

    def test_state_reader_fails_closed_for_fifo_symlink_and_oversized_file(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            state = root / "emergency-stop.json"
            os.mkfifo(state)
            self.assertTrue(emergency_stop_active(root))
            state.unlink()

            target = Path(outside) / "state.json"
            target.write_text('{"schema_version":1,"enabled":false}', encoding="utf-8")
            state.symlink_to(target)
            self.assertTrue(emergency_stop_active(root))
            state.unlink()

            state.write_bytes(b" " * (16 * 1024 + 1))
            self.assertTrue(emergency_stop_active(root))

    def test_boolean_schema_version_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "emergency-stop.json"
            state.write_text('{"schema_version":true,"enabled":false}', encoding="utf-8")
            self.assertTrue(emergency_stop_active(Path(directory)))

    def test_corrupt_state_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "emergency-stop.json").write_text("{broken", encoding="utf-8")
            self.assertTrue(emergency_stop_active(root))


if __name__ == "__main__":
    unittest.main()
