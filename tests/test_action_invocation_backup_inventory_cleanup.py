"""Regression tests for forensic backup inventory cleanup containment."""
from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import action_invocation_journal as journal


class BackupInventoryCleanupTests(unittest.TestCase):
    def test_close_error_does_not_discard_completed_backup_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            payload = b"forensic backup survives descriptor cleanup failure"
            digest = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)

            real_close = os.close
            failed = False

            def close_then_report_error(fd):
                nonlocal failed
                real_close(fd)
                if not failed:
                    failed = True
                    raise OSError("injected descriptor cleanup error")

            with patch.object(journal.os, "close", side_effect=close_then_report_error):
                inventory = journal.inspect_pre_restore_backups(recovery)

            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["checksum_status"], "verified")
            self.assertEqual(inventory["items"][0]["sha256"], digest)
            self.assertEqual(backup.read_bytes(), payload)


    def test_directory_close_error_does_not_escape_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            payload = b"directory cleanup must not escape diagnostics"
            digest = hashlib.sha256(payload).hexdigest()
            backup = recovery / f"native_action_invocations-pre-restore-test-{digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)

            real_close = os.close
            failed = False

            def close_directory_then_report_error(fd):
                nonlocal failed
                is_directory = os.path.isdir(f"/proc/self/fd/{fd}") if os.path.exists("/proc/self/fd") else False
                real_close(fd)
                if is_directory and not failed:
                    failed = True
                    raise OSError("injected recovery-directory close error")

            with patch.object(journal.os, "close", side_effect=close_directory_then_report_error):
                inventory = journal.inspect_pre_restore_backups(recovery)

            self.assertTrue(failed)
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["items"][0]["checksum_status"], "verified")
            self.assertEqual(inventory["items"][0]["sha256"], digest)
            self.assertEqual(backup.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
