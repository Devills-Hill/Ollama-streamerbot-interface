"""Regression tests for forensic backup inventory cleanup containment."""
from __future__ import annotations

import hashlib
import os
import stat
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
                is_directory = stat.S_ISDIR(os.fstat(fd).st_mode)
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


    def test_checksum_mismatch_is_reported_without_changing_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory)
            payload = b"forensic backup whose filename digest is incorrect"
            actual_digest = hashlib.sha256(payload).hexdigest()
            incorrect_digest = "0" * 64
            self.assertNotEqual(actual_digest, incorrect_digest)
            backup = recovery / f"native_action_invocations-pre-restore-test-{incorrect_digest}.evidence"
            backup.write_bytes(payload)
            backup.chmod(0o600)

            inventory = journal.inspect_pre_restore_backups(recovery)

            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            item = inventory["items"][0]
            self.assertEqual(item["category"], "checksum_mismatch")
            self.assertEqual(item["checksum_status"], "mismatch")
            self.assertEqual(item["sha256"], actual_digest)
            self.assertEqual(item["size_bytes"], len(payload))
            self.assertEqual(backup.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
