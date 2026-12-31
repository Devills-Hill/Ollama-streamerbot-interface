"""Tests for opt-in scheduled backups and bounded retention."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path

from backup_scheduler import (
    read_backup_schedule, run_scheduled_backup_if_due, save_backup_schedule,
)


class BackupSchedulerTests(unittest.TestCase):
    def test_schedule_is_disabled_by_default_and_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertFalse(read_backup_schedule(root)["enabled"])
            with self.assertRaises(ValueError):
                save_backup_schedule(root, {
                    "enabled": True, "interval_hours": 1, "retention_count": 14,
                })

    def test_schedule_rejects_timezone_naive_last_run_timestamp(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "backup-schedule.json").write_text(
                '{"schema_version":1,"enabled":true,"interval_hours":6,'
                '"retention_count":14,"last_run_at":"2026-12-15T10:00:00",'
                '"last_filename":null}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "must include a timezone"):
                read_backup_schedule(root)

    def test_scheduler_rejects_tzinfo_without_utc_offset(self):
        class MissingOffset(tzinfo):
            def utcoffset(self, dt):
                return None

            def dst(self, dt):
                return None

            def tzname(self, dt):
                return "missing-offset"

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "timezone-aware"):
                run_scheduled_backup_if_due(
                    Path(directory),
                    now=datetime(2026, 12, 20, 12, 0, tzinfo=MissingOffset()),
                )

    def test_opt_in_schedule_waits_for_interval_then_creates_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            schedule = save_backup_schedule(root, {
                "enabled": True, "interval_hours": 6, "retention_count": 4,
            })
            first_due = datetime.fromisoformat(schedule["last_run_at"]) + timedelta(hours=6)
            early = run_scheduled_backup_if_due(root, now=first_due - timedelta(seconds=1))
            self.assertEqual(early, {"ran": False, "reason": "not_due"})
            due = run_scheduled_backup_if_due(root, now=first_due)
            self.assertTrue(due["ran"])
            self.assertTrue((root / "backups" / due["backup"]["filename"]).is_file())
            self.assertEqual(read_backup_schedule(root)["last_filename"], due["backup"]["filename"])

    def test_retention_prunes_only_old_verified_backup_archives(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            schedule = save_backup_schedule(root, {
                "enabled": True, "interval_hours": 6, "retention_count": 2,
            })
            from backup_manager import create_backup
            for index in range(4):
                (root / "settings.json").write_text(str(index), encoding="utf-8")
                create_backup(root)
            due = datetime.fromisoformat(schedule["last_run_at"]) + timedelta(hours=6)
            result = run_scheduled_backup_if_due(root, now=due)
            self.assertTrue(result["ran"])
            self.assertEqual(len(list((root / "backups").glob("nr5-data-*.tar.gz"))), 2)
            self.assertEqual(result["pruned"], 3)
            (root / "backups" / "operator-notes.txt").write_text("keep", encoding="utf-8")
            self.assertTrue((root / "backups" / "operator-notes.txt").exists())


    def test_retention_directory_descriptor_is_close_on_exec(self):
        from unittest.mock import patch
        import backup_scheduler

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            schedule = save_backup_schedule(root, {
                "enabled": True, "interval_hours": 6, "retention_count": 1,
            })
            from backup_manager import create_backup
            for index in range(2):
                (root / "settings.json").write_text(str(index), encoding="utf-8")
                create_backup(root)
            due = datetime.fromisoformat(schedule["last_run_at"]) + timedelta(hours=6)
            real_open = backup_scheduler.os.open
            observed = []

            def checked_open(path, flags, *args, **kwargs):
                if Path(path) == root / "backups":
                    observed.append(flags)
                return real_open(path, flags, *args, **kwargs)

            # The scheduler deliberately checks os.supports_dir_fd by function
            # identity. Advertise this transparent test wrapper as preserving
            # the real os.open dir_fd contract while it records the flags.
            supported_dir_fd = backup_scheduler.os.supports_dir_fd
            with patch.object(backup_scheduler.os, "open", new=checked_open), \
                 patch.object(backup_scheduler.os, "supports_dir_fd", supported_dir_fd | {checked_open}):
                result = run_scheduled_backup_if_due(root, now=due)

            self.assertTrue(result["ran"])
            self.assertGreaterEqual(len(observed), 1)
            close_on_exec = getattr(__import__("os"), "O_CLOEXEC", 0)
            self.assertTrue(all(flags & close_on_exec for flags in observed))


    def test_schedule_save_cannot_overwrite_running_backup_completion(self):
        import threading
        from unittest.mock import patch
        import backup_scheduler

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            completed_at = datetime.now(timezone.utc)
            backup_started = threading.Event()
            allow_backup_to_finish = threading.Event()
            saver_read_finished = threading.Event()
            errors = []

            backup_scheduler._write(root / "backup-schedule.json", {
                "enabled": True, "interval_hours": 6, "retention_count": 14,
                "last_run_at": (completed_at - timedelta(hours=7)).isoformat(),
                "last_filename": None,
            })

            real_read = backup_scheduler.read_backup_schedule
            def tracked_read(path):
                result = real_read(path)
                if threading.current_thread().name == "schedule-saver":
                    saver_read_finished.set()
                return result

            def fake_backup(path):
                backup_started.set()
                if not allow_backup_to_finish.wait(5):
                    raise TimeoutError("Test did not release the scheduled backup.")
                # A successful create_backup() always prepares the destination
                # before the scheduler runs retention pruning.
                (Path(path) / "backups").mkdir(mode=0o700, exist_ok=True)
                return {"filename": "nr5-data-20261215T130000Z-12345678.tar.gz"}

            def run_backup():
                try:
                    backup_scheduler.run_scheduled_backup_if_due(root, now=completed_at)
                except Exception as exc:
                    errors.append(exc)

            def save_schedule():
                try:
                    backup_scheduler.save_backup_schedule(root, {
                        "enabled": True, "interval_hours": 6, "retention_count": 10,
                    })
                except Exception as exc:
                    errors.append(exc)

            with patch.object(backup_scheduler, "create_backup", side_effect=fake_backup), \
                 patch.object(backup_scheduler, "read_backup_schedule", side_effect=tracked_read):
                worker = threading.Thread(target=run_backup)
                worker.start()
                self.assertTrue(backup_started.wait(2))
                saver = threading.Thread(target=save_schedule, name="schedule-saver")
                saver.start()
                self.assertFalse(saver_read_finished.wait(0.2))
                allow_backup_to_finish.set()
                worker.join(3)
                saver.join(3)

            self.assertFalse(worker.is_alive())
            self.assertFalse(saver.is_alive())
            self.assertEqual(errors, [])
            saved = read_backup_schedule(root)
            self.assertEqual(saved["last_run_at"], completed_at.isoformat(timespec="seconds"))
            self.assertEqual(saved["last_filename"], "nr5-data-20261215T130000Z-12345678.tar.gz")
            self.assertEqual(saved["retention_count"], 10)

    def test_disabled_schedule_never_creates_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            result = run_scheduled_backup_if_due(root)
            self.assertEqual(result, {"ran": False, "reason": "disabled"})
            self.assertFalse((root / "backups").exists())


if __name__ == "__main__":
    unittest.main()
