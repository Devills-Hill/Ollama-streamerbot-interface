"""Tests for durable recovery checkpoint outbox."""
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

from recovery_checkpoint_outbox import RecoveryCheckpointOutbox, inspect_pre_restore_evidence, inspect_interrupted_restore_temps

def make_checkpoint(sequence=2, head="a" * 64, created_at="2026-12-23T12:00:00+00:00"):
    import hashlib
    import json
    unsigned = {
        "schema_version": 1, "sequence": sequence, "head": head,
        "created_at": created_at,
    }
    checkpoint_id = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {**unsigned, "checkpoint_id": checkpoint_id}


CHECKPOINT = make_checkpoint()


class RecoveryCheckpointOutboxTests(unittest.TestCase):
    def test_outbox_process_lock_rejects_second_instance_in_same_process(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery-checkpoint-outbox.json"
            owner = RecoveryCheckpointOutbox(path)
            with self.assertRaises(BlockingIOError):
                RecoveryCheckpointOutbox(path)
            self.assertEqual(owner.snapshot()["process_lock"], "held")

    def test_failed_outbox_load_releases_process_lock(self):
        import recovery_checkpoint_outbox as outbox_module
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery-checkpoint-outbox.json"
            lock_key = str(path.with_name("recovery-checkpoint-outbox.lock").absolute())
            with patch.object(RecoveryCheckpointOutbox, "_load", side_effect=ValueError("invalid test document")):
                with self.assertRaisesRegex(ValueError, "invalid test document"):
                    RecoveryCheckpointOutbox(path)
            self.assertNotIn(lock_key, outbox_module._OUTBOX_PROCESS_LOCKS)
            self.assertNotIn(str(path.absolute()), outbox_module._OUTBOX_ACTIVE_INSTANCES)
            owner = RecoveryCheckpointOutbox(path)
            self.assertEqual(owner.snapshot()["status"], "healthy")
            self.assertEqual(owner.snapshot()["process_lock"], "held")

    def test_outbox_process_lock_rejects_second_process_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery-checkpoint-outbox.json"
            owner = RecoveryCheckpointOutbox(path)
            script = (
                "import sys; from recovery_checkpoint_outbox import RecoveryCheckpointOutbox; "
                "p=sys.argv[1]; "
                "exec('try:\\n RecoveryCheckpointOutbox(p)\\n print(\\\"unexpected\\\")"
                "\\nexcept BlockingIOError:\\n print(\\\"locked\\\")')"
            )
            result = subprocess.run(
                [sys.executable, "-c", script, str(path)],
                cwd=str(Path(__file__).resolve().parents[1]),
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "locked")
            self.assertEqual(owner.snapshot()["status"], "healthy")

    def test_unavailable_sentinel_reports_lock_owned_by_another_process(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery-checkpoint-outbox.json"
            script = (
                "import sys; from recovery_checkpoint_outbox import RecoveryCheckpointOutbox; "
                "RecoveryCheckpointOutbox(sys.argv[1]); print('ready', flush=True); sys.stdin.readline()"
            )
            process = subprocess.Popen(
                [sys.executable, "-c", script, str(path)],
                cwd=str(Path(__file__).resolve().parents[1]),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            )
            try:
                self.assertEqual(process.stdout.readline().strip(), "ready")
                sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", path)
                self.assertEqual(sentinel.snapshot()["process_lock"], "unavailable")
                self.assertEqual(sentinel.snapshot()["category"], "process_lock_unavailable")
                with self.assertRaises(OSError):
                    sentinel.restore_backup({}, "a" * 64, confirmed=True)
            finally:
                process.stdin.close()
                process.wait(timeout=10)
                if process.returncode not in (0, None):
                    self.fail(process.stderr.read())

    @unittest.skipUnless(os.name == "posix", "POSIX lock-file permissions")
    def test_outbox_process_lock_rejects_permissive_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "recovery-checkpoint-outbox.json"
            lock = root / "recovery-checkpoint-outbox.lock"
            lock.write_bytes(b"")
            lock.chmod(0o644)
            with self.assertRaises(OSError):
                RecoveryCheckpointOutbox(path)

    def test_outbox_process_lock_rejects_symlink_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "recovery-checkpoint-outbox.json"
            target = root / "target"
            target.write_bytes(b"")
            (root / "recovery-checkpoint-outbox.lock").symlink_to(target)
            with self.assertRaises(OSError):
                RecoveryCheckpointOutbox(path)
            self.assertEqual(target.read_bytes(), b"")

    def test_pre_restore_evidence_inventory_is_read_only_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            recovery = Path(directory) / "recovery"
            recovery.mkdir(mode=0o700)
            evidence = recovery / ("recovery-checkpoint-outbox-pre-restore-" + "a" * 16 + ".evidence")
            original = b'{"forensic":"do not modify"}\\n'
            evidence.write_bytes(original)
            evidence.chmod(0o600)
            for index in range(17):
                path = recovery / ("recovery-checkpoint-outbox-pre-restore-" + format(index, "016x") + ".evidence")
                path.write_bytes(b"evidence")
                path.chmod(0o600)
            result = inspect_pre_restore_evidence(recovery)
            self.assertEqual(result["status"], "detected")
            self.assertEqual(result["count"], 18)
            self.assertEqual(len(result["items"]), 16)
            self.assertTrue(result["truncated"])
            self.assertEqual(evidence.read_bytes(), original)
            self.assertEqual(result["items"][0]["category"], "preserved_pre_restore_evidence_unverified")

    def test_pre_restore_evidence_inventory_reports_missing_and_unsafe_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            self.assertEqual(inspect_pre_restore_evidence(missing)["status"], "clear")
            actual = Path(directory) / "actual"
            actual.mkdir(mode=0o700)
            link = Path(directory) / "link"
            link.symlink_to(actual, target_is_directory=True)
            result = inspect_pre_restore_evidence(link)
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "unsafe_recovery_directory")


    def test_interrupted_restore_temp_inventory_is_read_only_and_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            names = [".recovery-checkpoint-outbox-restore-" + format(index, "032x") + ".tmp" for index in range(18)]
            for name in names:
                (root / name).write_bytes(b"unfinished restore bytes")
            unrelated = root / ".recovery-checkpoint-outbox-restore-not-a-token.tmp"
            unrelated.write_bytes(b"unrelated")
            matching_symlink = root / (".recovery-checkpoint-outbox-restore-" + "f" * 32 + ".tmp")
            matching_symlink.symlink_to(unrelated)
            matching_directory = root / (".recovery-checkpoint-outbox-restore-" + "e" * 32 + ".tmp")
            matching_directory.mkdir()
            before = {name: (root / name).read_bytes() for name in names}
            result = inspect_interrupted_restore_temps(root)
            self.assertEqual(result["status"], "detected")
            self.assertEqual(result["count"], 18)
            self.assertEqual(len(result["items"]), 16)
            self.assertTrue(result["truncated"])
            self.assertEqual(result["items"][0]["category"], "abandoned_restore_temporary_unverified")
            self.assertEqual({name: (root / name).read_bytes() for name in names}, before)
            self.assertEqual(unrelated.read_bytes(), b"unrelated")

    def test_interrupted_restore_temp_inventory_reports_effective_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            result = inspect_interrupted_restore_temps(directory, limit=3, scan_limit=7)
            self.assertEqual(result["display_limit"], 3)
            self.assertEqual(result["scan_limit"], 7)
            self.assertEqual(result["scanned_entries"], 0)

    def test_interrupted_restore_temp_inventory_bounds_directory_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(20):
                (root / ("unrelated-" + str(index))).write_text("x")
            result = inspect_interrupted_restore_temps(root, scan_limit=5)
            self.assertEqual(result["status"], "clear")
            self.assertEqual(result["scanned_entries"], 5)
            self.assertTrue(result["truncated"])

    def test_interrupted_restore_temp_inventory_fails_closed_on_candidate_stat_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / (".recovery-checkpoint-outbox-restore-" + "a" * 32 + ".tmp")
            candidate.write_bytes(b"preserve me")
            with patch("recovery_checkpoint_outbox.os.stat", side_effect=PermissionError("denied")):
                result = inspect_interrupted_restore_temps(root)
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "data_directory_scan_failed")
            self.assertEqual(candidate.read_bytes(), b"preserve me")

    def test_interrupted_restore_temp_inventory_tolerates_candidate_removed_before_stat(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("recovery_checkpoint_outbox.os.stat", side_effect=FileNotFoundError("removed")):
                result = inspect_interrupted_restore_temps(directory)
            self.assertEqual(result["status"], "clear")
            self.assertEqual(result["count"], 0)

    def test_interrupted_restore_temp_inventory_closes_duplicate_fd_when_scandir_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            duplicated = []
            real_dup = os.dup

            def capture_dup(fd):
                result = real_dup(fd)
                duplicated.append(result)
                return result

            with patch("recovery_checkpoint_outbox.os.dup", side_effect=capture_dup), \
                 patch("recovery_checkpoint_outbox.os.scandir", side_effect=OSError("scan unavailable")):
                result = inspect_interrupted_restore_temps(directory)

            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "data_directory_scan_failed")
            self.assertEqual(len(duplicated), 1)
            with self.assertRaises(OSError):
                os.fstat(duplicated[0])

    def test_interrupted_restore_temp_inventory_closes_directory_fd_if_scan_fd_close_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            duplicated = []
            directory_fds = []
            real_dup = os.dup
            real_close = os.close

            def capture_dup(fd):
                result = real_dup(fd)
                duplicated.append(result)
                return result

            def fail_scan_close(fd):
                if duplicated and fd == duplicated[0]:
                    raise OSError("injected scan descriptor close failure")
                try:
                    if stat.S_ISDIR(os.fstat(fd).st_mode):
                        directory_fds.append(fd)
                except OSError:
                    pass
                return real_close(fd)

            with patch("recovery_checkpoint_outbox.os.dup", side_effect=capture_dup), \
                 patch("recovery_checkpoint_outbox.os.close", side_effect=fail_scan_close):
                result = inspect_interrupted_restore_temps(directory)

            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "descriptor_cleanup_failed")
            self.assertTrue(directory_fds)
            for fd in directory_fds:
                with self.assertRaises(OSError):
                    os.fstat(fd)
            # The injected close failure deliberately leaves the duplicated fd
            # open; release it with the unpatched close to avoid leaking the test fd.
            self.assertEqual(len(duplicated), 1)
            os.fstat(duplicated[0])
            real_close(duplicated[0])

    def test_interrupted_restore_temp_inventory_closes_duplicate_fd_after_successful_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            duplicated = []
            real_dup = os.dup

            def capture_dup(fd):
                result = real_dup(fd)
                duplicated.append(result)
                return result

            with patch("recovery_checkpoint_outbox.os.dup", side_effect=capture_dup):
                result = inspect_interrupted_restore_temps(directory)

            self.assertEqual(result["status"], "clear")
            self.assertEqual(len(duplicated), 1)
            with self.assertRaises(OSError):
                os.fstat(duplicated[0])

    def test_interrupted_restore_temp_inventory_rejects_directory_substitution_during_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            moved = Path(directory) / "moved"
            replacement = Path(directory) / "replacement"
            replacement.mkdir()
            real_scandir = os.scandir
            def substitute_then_scan(fd):
                root.rename(moved)
                root.symlink_to(replacement, target_is_directory=True)
                return real_scandir(fd)
            with patch("recovery_checkpoint_outbox.os.scandir", side_effect=substitute_then_scan):
                result = inspect_interrupted_restore_temps(root)
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "data_directory_changed")
            self.assertTrue(root.is_symlink())
            self.assertTrue(moved.is_dir())

    def test_interrupted_restore_temp_inventory_rejects_boolean_scan_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                inspect_interrupted_restore_temps(directory, scan_limit=True)

    def test_interrupted_restore_temp_inventory_reports_missing_and_unsafe_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            self.assertEqual(inspect_interrupted_restore_temps(missing)["status"], "clear")
            actual = Path(directory) / "actual"
            actual.mkdir()
            link = Path(directory) / "link"
            link.symlink_to(actual, target_is_directory=True)
            result = inspect_interrupted_restore_temps(link)
            self.assertEqual(result["status"], "unavailable")
            self.assertEqual(result["category"], "unsafe_data_directory")


    def test_persists_pending_checkpoint_across_restart_and_delivers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            box = RecoveryCheckpointOutbox(path)
            self.assertTrue(box.enqueue(CHECKPOINT))
            restarted = RecoveryCheckpointOutbox(path)
            self.assertEqual(restarted.claim_due()["sequence"], 2)
            restarted.finish_attempt(True)
            final = RecoveryCheckpointOutbox(path).snapshot()
            self.assertIsNone(final["pending"])
            self.assertEqual(final["history"][0]["state"], "delivered")

    def test_failure_uses_bounded_exponential_backoff(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "timeout", now=datetime(2026, 12, 23, tzinfo=timezone.utc))
            pending = box.snapshot()["pending"]
            self.assertEqual(pending["attempts"], 1)
            self.assertEqual(pending["last_error_category"], "timeout")
            self.assertEqual(pending["next_attempt_at"], "2026-12-23T00:00:05+00:00")

    def test_newer_checkpoint_supersedes_pending_but_not_delivered_history(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            newer = make_checkpoint(3, "c" * 64)
            self.assertTrue(box.enqueue(newer))
            self.assertEqual(box.snapshot()["pending"]["checkpoint"]["sequence"], 3)

    def test_attempt_limit_moves_item_to_exhausted_history(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "network_error")
            self.assertIsNone(box.snapshot()["pending"])
            self.assertEqual(box.snapshot()["history"][0]["state"], "exhausted")

    def test_rejects_symlink_and_corrupt_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            target = Path(directory) / "target"
            target.write_text("{}")
            path.symlink_to(target)
            with self.assertRaises(OSError):
                RecoveryCheckpointOutbox(path)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            path.write_text("{}")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                RecoveryCheckpointOutbox(path)


    def test_newer_checkpoint_survives_older_inflight_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            in_flight = box.claim_due()
            newer = make_checkpoint(3, "c" * 64)
            box.enqueue(newer)
            box.finish_attempt(True)
            snapshot = box.snapshot()
            self.assertEqual(snapshot["pending"]["checkpoint"]["checkpoint_id"], newer["checkpoint_id"])
            self.assertEqual(snapshot["history"][0]["checkpoint"]["checkpoint_id"], in_flight["checkpoint_id"])


    def test_operator_can_requeue_exhausted_checkpoint_only_with_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "network_error")
            with self.assertRaises(ValueError):
                box.requeue_exhausted(CHECKPOINT["checkpoint_id"], confirmed=False)
            result = box.requeue_exhausted(CHECKPOINT["checkpoint_id"], confirmed=True)
            self.assertTrue(result["queued"])
            self.assertEqual(box.snapshot()["pending"]["attempts"], 0)

    def test_corrupt_outbox_sentinel_refuses_writes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error")
        self.assertEqual(sentinel.snapshot()["status"], "unavailable")
        with self.assertRaises(OSError):
            sentinel.enqueue(CHECKPOINT)

    def test_unavailable_outbox_can_restore_verified_backup_and_preserves_corrupt_bytes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup_source = RecoveryCheckpointOutbox(root / "source.json")
            backup_source.enqueue(CHECKPOINT)
            backup = backup_source.export_backup()
            active = root / "recovery-checkpoint-outbox.json"
            corrupt = b'{"partial": "original forensic bytes"'
            active.write_bytes(corrupt)
            active.chmod(0o600)
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            self.assertTrue(preview["active_file_exists"])
            self.assertEqual(preview["active_outbox_state"], "unavailable")
            result = sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertTrue(result["restored"])
            self.assertTrue(result["replaced_unavailable_outbox"])
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            evidence = root / "recovery-checkpoint-outbox-recovery" / result["active_backup"]["filename"]
            self.assertEqual(evidence.read_bytes(), corrupt)
            self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
            installed = RecoveryCheckpointOutbox(active)
            self.assertEqual(installed.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])
            self.assertEqual(sentinel.snapshot()["status"], "restored_restart_required")
            self.assertTrue(sentinel.snapshot()["restart_required"])
            self.assertIsNone(sentinel.claim_due())

    def test_unavailable_outbox_restore_rejects_stale_active_file_and_preserves_it(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup_source = RecoveryCheckpointOutbox(root / "source.json")
            backup = backup_source.export_backup()
            active = root / "recovery-checkpoint-outbox.json"
            active.write_bytes(b"damaged-a")
            active.chmod(0o600)
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            active.write_bytes(b"damaged-b")
            with self.assertRaises(RuntimeError):
                sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), b"damaged-b")

    def test_unavailable_outbox_restore_never_follows_symlink(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.write_bytes(b"do not follow")
            active = root / "recovery-checkpoint-outbox.json"
            active.symlink_to(target)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            with self.assertRaises(OSError):
                sentinel.preview_restore(backup)
            self.assertEqual(target.read_bytes(), b"do not follow")

    def test_unavailable_restore_rejects_symlinked_parent_directory(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            active = root / "linked" / "recovery-checkpoint-outbox.json"
            (root / "linked").symlink_to(real, target_is_directory=True)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            with self.assertRaises(OSError):
                sentinel.preview_restore(backup)

    def test_unavailable_restore_never_deletes_unowned_temp_collision(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            collision = root / (".recovery-checkpoint-outbox-restore-" + "1" * 32 + ".tmp")
            collision.write_bytes(b"unowned")
            with patch("secrets.token_hex", return_value="1" * 32):
                with self.assertRaises(FileExistsError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(collision.read_bytes(), b"unowned")
            self.assertEqual(active.exists(), False)

    def test_unavailable_restore_evidence_write_failure_keeps_active_bytes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            original = b"corrupt-evidence-write"
            active.write_bytes(original)
            active.chmod(0o600)
            (root / "recovery-checkpoint-outbox-recovery").mkdir(mode=0o700)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            with patch("recovery_checkpoint_outbox.os.write", side_effect=OSError("evidence write fault")):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), original)
            self.assertEqual(sentinel.snapshot()["status"], "unavailable")

    def test_unavailable_restore_evidence_file_fsync_failure_keeps_active_bytes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            original = b"corrupt-evidence-fsync"
            active.write_bytes(original)
            active.chmod(0o600)
            (root / "recovery-checkpoint-outbox-recovery").mkdir(mode=0o700)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=OSError("evidence fsync fault")):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), original)
            evidence = list((root / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), original)

    def test_unavailable_restore_evidence_directory_fsync_failure_keeps_active_bytes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            original = b"corrupt-evidence-dir-fsync"
            active.write_bytes(original)
            active.chmod(0o600)
            (root / "recovery-checkpoint-outbox-recovery").mkdir(mode=0o700)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_evidence_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("evidence directory fsync fault")
                return real_fsync(fd)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=fail_evidence_directory_sync):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), original)
            evidence = list((root / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), original)

    def test_unavailable_restore_temp_file_fsync_failure_keeps_active_bytes(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            original = b"corrupt-temp-fsync"
            active.write_bytes(original)
            active.chmod(0o600)
            (root / "recovery-checkpoint-outbox-recovery").mkdir(mode=0o700)
            backup_source = RecoveryCheckpointOutbox(root / "source.json")
            backup_source.enqueue(CHECKPOINT)
            backup = backup_source.export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_temp_sync(fd):
                calls["count"] += 1
                if calls["count"] == 3:
                    raise OSError("temporary file fsync fault")
                return real_fsync(fd)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=fail_temp_sync):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), original)
            self.assertEqual(sentinel.snapshot()["status"], "unavailable")
            self.assertFalse(list(root.glob(".recovery-checkpoint-outbox-restore-*.tmp")))

    def test_unavailable_restore_replace_failure_keeps_original_and_evidence(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            original = b"corrupt-but-preserve"
            active.write_bytes(original)
            active.chmod(0o600)
            backup = RecoveryCheckpointOutbox(root / "source.json").export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            with patch("recovery_checkpoint_outbox.os.replace", side_effect=OSError("replace fault")):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(active.read_bytes(), original)
            evidence_dir = root / "recovery-checkpoint-outbox-recovery"
            evidence = list(evidence_dir.glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), original)
            self.assertEqual(sentinel.snapshot()["status"], "unavailable")

    def test_unavailable_restore_detects_parent_directory_substitution(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            moved = Path(directory) / "data-original"
            other = Path(directory) / "replacement"
            other.mkdir()
            active = root / "recovery-checkpoint-outbox.json"
            active.write_bytes(b"corrupt")
            active.chmod(0o600)
            backup_source = RecoveryCheckpointOutbox(Path(directory) / "source.json")
            backup_source.enqueue(CHECKPOINT)
            backup = backup_source.export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            real_replace = os.replace
            def swap_parent_then_replace(src, dst, **kwargs):
                root.rename(moved)
                root.symlink_to(other, target_is_directory=True)
                return real_replace(src, dst, **kwargs)
            with patch("recovery_checkpoint_outbox.os.replace", side_effect=swap_parent_then_replace):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(sentinel.snapshot()["status"], "degraded")
            self.assertTrue(sentinel.snapshot()["restart_required"])
            installed = RecoveryCheckpointOutbox(moved / "recovery-checkpoint-outbox.json")
            self.assertEqual(installed.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])
            self.assertFalse((other / "recovery-checkpoint-outbox.json").exists())

    def test_unavailable_restore_directory_fsync_failure_after_replace_requires_restart(self):
        from recovery_checkpoint_outbox import UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            active.write_bytes(b"corrupt-but-preserve")
            active.chmod(0o600)
            (root / "recovery-checkpoint-outbox-recovery").mkdir(mode=0o700)
            backup_source = RecoveryCheckpointOutbox(root / "source.json")
            backup_source.enqueue(CHECKPOINT)
            backup = backup_source.export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_parent_sync(fd):
                calls["count"] += 1
                if calls["count"] == 4:
                    raise OSError("parent directory fsync fault")
                return real_fsync(fd)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=fail_parent_sync):
                with self.assertRaises(OSError):
                    sentinel.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual(sentinel.snapshot()["status"], "degraded")
            self.assertTrue(sentinel.snapshot()["restart_required"])
            self.assertTrue(sentinel.snapshot()["recovery_required"])
            installed = RecoveryCheckpointOutbox(active)
            self.assertEqual(installed.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])


    def test_backup_export_preview_and_restore_preserve_active_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            original = RecoveryCheckpointOutbox(path)
            original.enqueue(CHECKPOINT)
            backup = original.export_backup()
            original.claim_due()
            original.finish_attempt(False, "network_error")
            active_bytes_before_restore = path.read_bytes()
            preview = original.preview_restore(backup)
            restored = original.restore_backup(
                backup, preview["preview_id"], confirmed=True
            )
            self.assertTrue(restored["restored"])
            self.assertTrue(restored["active_backup"]["filename"].endswith(".evidence"))
            self.assertEqual(original.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])
            evidence = path.parent / "recovery-checkpoint-outbox-recovery" / restored["active_backup"]["filename"]
            self.assertTrue(evidence.is_file())
            self.assertEqual(evidence.read_bytes(), active_bytes_before_restore)
            self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)

    def test_backup_restore_rejects_tampering_and_stale_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            backup = box.export_backup()
            tampered = dict(backup)
            tampered["document"] = dict(backup["document"], revision=backup["document"]["revision"] + 1)
            with self.assertRaises(ValueError):
                box.preview_restore(tampered)
            preview = box.preview_restore(backup)
            newer = make_checkpoint(3, "c" * 64)
            box.enqueue(newer)
            with self.assertRaises(RuntimeError):
                box.restore_backup(backup, preview["preview_id"], confirmed=True)

    def test_uncertain_restore_write_fails_closed_until_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            backup = box.export_backup()
            preview = box.preview_restore(backup)
            with patch.object(RecoveryCheckpointOutbox, "_save", side_effect=OSError("fsync")):
                with self.assertRaises(OSError):
                    box.restore_backup(backup, preview["preview_id"], confirmed=True)
            snapshot = box.snapshot()
            self.assertEqual(snapshot["status"], "degraded")
            self.assertTrue(snapshot["restart_required"])
            self.assertTrue(snapshot["recovery_required"])
            self.assertIsNone(box.claim_due())

    def test_restore_refuses_while_delivery_is_in_flight(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            backup = box.export_backup()
            box.claim_due()
            preview = box.preview_restore(backup)
            with self.assertRaises(RuntimeError):
                box.restore_backup(backup, preview["preview_id"], confirmed=True)

    def test_backup_restore_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            backup = box.export_backup()
            preview = box.preview_restore(backup)
            with self.assertRaises(ValueError):
                box.restore_backup(backup, preview["preview_id"], confirmed=False)

    def test_restore_never_replays_pending_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            source = RecoveryCheckpointOutbox(path)
            source.enqueue(CHECKPOINT)
            backup = source.export_backup()
            target_path = Path(directory) / "target.json"
            target = RecoveryCheckpointOutbox(target_path)
            preview = target.preview_restore(backup)
            result = target.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertIsNone(result["active_backup"])
            self.assertFalse(result["replayed"])
            self.assertFalse(target.snapshot()["in_flight"])
            self.assertTrue(target.snapshot()["restart_required"])
            self.assertIsNone(target.claim_due())
            self.assertEqual(target.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])


    def test_persistence_failure_degrades_outbox_and_blocks_future_delivery_and_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            box = RecoveryCheckpointOutbox(path)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=OSError("injected fsync failure")):
                with self.assertRaises(OSError):
                    box.enqueue(CHECKPOINT)
            snapshot = box.snapshot()
            self.assertEqual(snapshot["status"], "degraded")
            self.assertTrue(snapshot["storage_degraded"])
            self.assertIsNone(box.claim_due())
            with self.assertRaises(OSError):
                box.enqueue(CHECKPOINT)


    def test_degraded_outbox_blocks_backup_preview_and_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "outbox.json"
            box = RecoveryCheckpointOutbox(path)
            backup = box.export_backup()
            preview = box.preview_restore(backup)
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=OSError("injected fsync failure")):
                with self.assertRaises(OSError):
                    box.enqueue(CHECKPOINT)
            with self.assertRaises(OSError):
                box.export_backup()
            with self.assertRaises(OSError):
                box.preview_restore(backup)
            with self.assertRaises(OSError):
                box.restore_backup(backup, preview["preview_id"], confirmed=True)

    def test_backup_restore_writer_initializes_storage_health_state(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.json"
            source = RecoveryCheckpointOutbox(source_path)
            source.enqueue(CHECKPOINT)
            backup = source.export_backup()
            target = RecoveryCheckpointOutbox(Path(directory) / "target.json")
            preview = target.preview_restore(backup)
            result = target.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertTrue(result["restored"])
            self.assertTrue(target.snapshot()["restart_required"])


    def test_remote_delivery_completion_persistence_failure_is_reported_uncertain(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            claimed = box.claim_due()
            self.assertEqual(claimed["checkpoint_id"], CHECKPOINT["checkpoint_id"])
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=OSError("injected completion fsync failure")):
                with self.assertRaises(OSError):
                    box.finish_attempt(True)
            state = box.snapshot()
            self.assertEqual(state["status"], "degraded")
            self.assertTrue(state["storage_degraded"])
            self.assertTrue(state["delivery_outcome_uncertain"])
            self.assertIsNone(box.claim_due())


    def test_acknowledgement_failures_are_preserved_in_durable_retry_state(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "acknowledgement_missing")
            state = box.snapshot()
            self.assertEqual(state["pending"]["state"], "pending")
            self.assertEqual(state["pending"]["last_error_category"], "acknowledgement_missing")
            restarted = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            self.assertEqual(
                restarted.snapshot()["pending"]["last_error_category"],
                "acknowledgement_missing",
            )


    def test_older_checkpoint_cannot_be_enqueued_after_newer_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            newer = make_checkpoint(3, "c" * 64)
            box.enqueue(newer)
            box.claim_due()
            box.finish_attempt(True)
            self.assertFalse(box.enqueue(CHECKPOINT))
            self.assertIsNone(box.snapshot()["pending"])

    def test_conflicting_pending_checkpoint_sequence_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            conflict = make_checkpoint(2, "c" * 64)
            with self.assertRaises(ValueError):
                box.enqueue(conflict)
            self.assertEqual(box.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])

    def test_older_exhausted_checkpoint_cannot_be_requeued_after_newer_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(False, "network_error")
            newer = make_checkpoint(3, "c" * 64)
            box.enqueue(newer)
            box.claim_due()
            box.finish_attempt(True)
            with self.assertRaises(ValueError):
                box.requeue_exhausted(CHECKPOINT["checkpoint_id"], confirmed=True)
            self.assertIsNone(box.snapshot()["pending"])

    def test_restore_validation_rejects_pending_checkpoint_behind_delivered_history(self):
        delivered = {
            "checkpoint": make_checkpoint(3, "c" * 64),
            "attempts": 1, "next_attempt_at": "2026-12-23T12:00:00+00:00",
            "state": "delivered", "last_error_category": None,
            "updated_at": "2026-12-23T12:00:00+00:00",
        }
        pending = {
            "checkpoint": CHECKPOINT, "attempts": 0,
            "next_attempt_at": "2026-12-23T12:00:00+00:00",
            "state": "pending", "last_error_category": None,
            "updated_at": "2026-12-23T12:00:00+00:00",
        }
        document = {"schema_version": 1, "revision": 1, "pending": pending, "history": [delivered]}
        with self.assertRaises(ValueError):
            RecoveryCheckpointOutbox._validate_document(document)


    def test_conflicting_checkpoint_at_latest_delivered_sequence_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(True)
            conflict = make_checkpoint(2, "c" * 64)
            with self.assertRaises(ValueError):
                box.enqueue(conflict)
            self.assertIsNone(box.snapshot()["pending"])


    def test_regenerated_checkpoint_with_same_delivered_head_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            box.claim_due()
            box.finish_attempt(True)
            regenerated = dict(CHECKPOINT, created_at="2026-12-23T13:00:00+00:00")
            self.assertNotEqual(regenerated["checkpoint_id"], CHECKPOINT["checkpoint_id"])
            self.assertFalse(box.enqueue(regenerated))
            self.assertIsNone(box.snapshot()["pending"])

    def test_regenerated_checkpoint_with_same_pending_head_does_not_replace_id(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            regenerated = dict(CHECKPOINT, created_at="2026-12-23T13:00:00+00:00")
            self.assertFalse(box.enqueue(regenerated))
            self.assertEqual(box.snapshot()["pending"]["checkpoint"]["checkpoint_id"], CHECKPOINT["checkpoint_id"])

    def test_same_sequence_with_different_chain_head_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            box.enqueue(CHECKPOINT)
            fork = make_checkpoint(2, "c" * 64)
            with self.assertRaises(ValueError):
                box.enqueue(fork)


    def test_bounded_history_retains_latest_delivered_sequence_watermark(self):
        with tempfile.TemporaryDirectory() as directory:
            box = RecoveryCheckpointOutbox(Path(directory) / "outbox.json", max_attempts=1)
            delivered = make_checkpoint(3, "c" * 64)
            box.enqueue(delivered)
            box.claim_due()
            box.finish_attempt(True)
            exhausted = make_checkpoint(4, "e" * 64)
            for _ in range(101):
                box.enqueue(exhausted)
                box.claim_due()
                box.finish_attempt(False, "network_error")
                if _ != 100:
                    box.requeue_exhausted(exhausted["checkpoint_id"], confirmed=True)
            state = box.snapshot()
            self.assertLessEqual(state["history_retained"], 100)
            self.assertTrue(any(
                item["state"] == "delivered"
                and item["checkpoint"]["sequence"] == 3
                for item in state["history"]
            ))
            self.assertFalse(box.enqueue(CHECKPOINT))
            self.assertIsNone(box.snapshot()["pending"])


    def test_checkpoint_fingerprint_mismatch_is_rejected(self):
        from recovery_checkpoint_outbox import _validate_checkpoint
        tampered = dict(CHECKPOINT, head="c" * 64)
        with self.assertRaises(ValueError):
            _validate_checkpoint(tampered)


    def test_checkpoint_sequence_cannot_exceed_audit_record_limit(self):
        from recovery_checkpoint_outbox import _validate_checkpoint
        with self.assertRaises(ValueError):
            _validate_checkpoint(make_checkpoint(5001))


    def test_audit_chain_mismatch_blocks_pending_checkpoint_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            outbox.enqueue(CHECKPOINT)
            result = outbox.verify_against_audit(
                lambda checkpoint: {"status": "mismatch", "matched": False}
            )
            self.assertEqual(result["status"], "mismatch")
            self.assertIsNone(outbox.claim_due())
            self.assertTrue(outbox.snapshot()["checkpoint_integrity_degraded"])
            self.assertEqual(outbox.snapshot()["status"], "degraded")
            with self.assertRaises(OSError):
                outbox.enqueue(make_checkpoint(3, "c" * 64))

    def test_delivered_history_without_trusted_anchor_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            outbox.enqueue(CHECKPOINT)
            outbox.claim_due()
            outbox.finish_attempt(True)
            result = outbox.verify_against_audit(
                lambda item: {"status": "verified", "matched": True}
            )
            self.assertEqual(result["status"], "mismatch")
            self.assertEqual(result["reason"], "delivered_history_without_trusted_anchor")
            self.assertTrue(outbox.snapshot()["checkpoint_integrity_degraded"])

    def test_anchor_acknowledgement_reconciles_matching_pending_without_resend(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            checkpoint = make_checkpoint(3, "c" * 64)
            outbox.enqueue(checkpoint)
            verifier = lambda item: {"status": "verified", "matched": True}
            result = outbox.verify_against_audit(verifier, checkpoint)
            self.assertTrue(result["pending_reconciled_as_delivered"])
            state = outbox.snapshot()
            self.assertIsNone(state["pending"])
            self.assertEqual(state["history"][-1]["state"], "delivered")
            self.assertIsNone(outbox.claim_due())

    def test_pending_older_than_trusted_anchor_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            pending = make_checkpoint(2, "b" * 64)
            trusted = make_checkpoint(3, "c" * 64)
            outbox.enqueue(pending)
            result = outbox.verify_against_audit(
                lambda item: {"status": "verified", "matched": True}, trusted
            )
            self.assertEqual(result["status"], "mismatch")
            self.assertEqual(result["reason"], "pending_checkpoint_behind_or_forked_from_trusted_anchor")
            self.assertTrue(outbox.snapshot()["checkpoint_integrity_degraded"])
            self.assertIsNone(outbox.claim_due())

    def test_delivered_checkpoint_ahead_of_trusted_anchor_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            checkpoint = make_checkpoint(4, "d" * 64)
            outbox.enqueue(checkpoint)
            outbox.claim_due()
            outbox.finish_attempt(True)
            trusted = make_checkpoint(3, "c" * 64)
            result = outbox.verify_against_audit(
                lambda item: {"status": "verified", "matched": True}, trusted
            )
            self.assertEqual(result["status"], "mismatch")
            self.assertEqual(result["reason"], "delivered_checkpoint_ahead_of_trusted_anchor")
            self.assertTrue(outbox.snapshot()["checkpoint_integrity_degraded"])

    def test_audit_chain_verification_checks_retained_delivered_checkpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            outbox.enqueue(CHECKPOINT)
            self.assertEqual(outbox.claim_due(), CHECKPOINT)
            outbox.finish_attempt(True)
            calls = []
            def verifier(checkpoint):
                calls.append(checkpoint["checkpoint_id"])
                return {"status": "verified", "matched": True}
            result = outbox.verify_against_audit(verifier)
            self.assertEqual(result, {"status": "verified", "verified": 1, "mismatches": 0})
            self.assertEqual(calls, [CHECKPOINT["checkpoint_id"]])


    def test_restore_rejects_parent_directory_substitution_before_replace(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent = root / "data"
            parent.mkdir()
            outbox = RecoveryCheckpointOutbox(parent / "outbox.json")
            checkpoint = CHECKPOINT
            outbox.enqueue(checkpoint)
            backup = outbox.export_backup()
            preview = outbox.preview_restore(backup)
            active_before = outbox.path.read_bytes()
            moved = root / "data-original"
            real_fsync = os.fsync
            calls = {"count": 0}
            def substitute_after_temp_sync(fd):
                calls["count"] += 1
                result = real_fsync(fd)
                # Evidence file and evidence directory are synced first; the
                # third sync is the staged replacement file.
                if calls["count"] == 3:
                    os.rename(parent, moved)
                    os.symlink(moved, parent, target_is_directory=True)
                return result
            with patch("recovery_checkpoint_outbox.os.fsync", side_effect=substitute_after_temp_sync):
                with self.assertRaises(OSError):
                    outbox.restore_backup(backup, preview["preview_id"], confirmed=True)
            self.assertEqual((moved / "outbox.json").read_bytes(), active_before)
            self.assertTrue(parent.is_symlink())
            self.assertEqual((parent / "outbox.json").read_bytes(), active_before)
            self.assertTrue(outbox.snapshot()["restart_required"])


    def test_pinned_restore_directory_descriptor_closes_when_temp_cleanup_fails(self):
        import os
        import stat
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            outbox = RecoveryCheckpointOutbox(Path(directory) / "outbox.json")
            real_close = os.close
            closed_directory_fds = []
            def tracked_close(fd):
                try:
                    if stat.S_ISDIR(os.fstat(fd).st_mode):
                        closed_directory_fds.append(fd)
                except OSError:
                    pass
                return real_close(fd)
            def fail_owned_temp_unlink(path, *args, **kwargs):
                if isinstance(path, str) and path.startswith(".recovery-checkpoint-outbox-restore-"):
                    raise OSError("injected owned temporary cleanup failure")
                raise AssertionError("unexpected unlink")
            with patch("recovery_checkpoint_outbox.os.replace", side_effect=OSError("injected replace failure")), \
                 patch("recovery_checkpoint_outbox.os.unlink", side_effect=fail_owned_temp_unlink), \
                 patch("recovery_checkpoint_outbox.os.close", side_effect=tracked_close):
                with self.assertRaisesRegex(OSError, "injected owned temporary cleanup failure"):
                    outbox._save_restore_document_pinned(outbox._empty())
            self.assertTrue(closed_directory_fds)
            for fd in closed_directory_fds:
                with self.assertRaises(OSError):
                    os.fstat(fd)
            abandoned = list(Path(directory).glob(".recovery-checkpoint-outbox-restore-*.tmp"))
            self.assertEqual(len(abandoned), 1)
            inventory = inspect_interrupted_restore_temps(directory)
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], abandoned[0].name)


if __name__ == "__main__":
    unittest.main()
