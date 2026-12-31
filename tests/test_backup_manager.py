"""Tests for safe application-data backup creation and inventory."""
import json
import os
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from backup_manager import create_backup, inspect_backup, list_backups, restore_backup
from safety_controls import emergency_stop_active, set_emergency_stop


class BackupManagerTests(unittest.TestCase):
    def test_backup_contains_app_data_manifest_and_excludes_backup_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.7}', encoding="utf-8")
            (root / "viewer_memory.json").write_text('{"123":{"interests":["robots"]}}', encoding="utf-8")
            result = create_backup(root)
            archive_path = root / "backups" / result["filename"]
            self.assertEqual(archive_path.stat().st_mode & 0o777, 0o600)
            with tarfile.open(archive_path, "r:gz") as archive:
                names = archive.getnames()
                self.assertIn("settings.json", names)
                self.assertIn("viewer_memory.json", names)
                self.assertIn("backup-manifest.json", names)
                self.assertFalse(any(name.startswith("backups/") for name in names))
                manifest = json.load(archive.extractfile("backup-manifest.json"))
            self.assertEqual(manifest["scope"], "application-data-only")
            self.assertFalse(manifest["includes_models"])
            self.assertEqual(result["file_count"], 2)

    def test_inspection_rejects_oversized_manifest_before_json_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backup_root = root / "backups"
            backup_root.mkdir()
            filename = "nr5-data-20261215T120000Z-0123abcd.tar.gz"
            archive_path = backup_root / filename
            oversized = b" " * (16 * 1024 * 1024 + 1)
            with tarfile.open(archive_path, "w:gz") as archive:
                info = tarfile.TarInfo("backup-manifest.json")
                info.size = len(oversized)
                archive.addfile(info, __import__("io").BytesIO(oversized))
            with self.assertRaisesRegex(ValueError, "manifest exceeds"):
                inspect_backup(root, filename)

    def test_archive_open_is_nonblocking_and_rejects_fifo_replacement(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFOs are unavailable on this platform.")
        import backup_manager
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.tar.gz"
            path.write_bytes(b"placeholder")
            real_open = os.open
            observed = {}

            def replace_with_fifo(target, flags, *args, **kwargs):
                if Path(target) == path:
                    path.unlink()
                    os.mkfifo(path)
                    observed["flags"] = flags
                return real_open(target, flags, *args, **kwargs)

            with patch("backup_manager.os.open", side_effect=replace_with_fifo):
                with self.assertRaisesRegex(ValueError, "regular file"):
                    backup_manager._inspect_archive_file(path)
            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_NOFOLLOW", 0))

    def test_inspect_archive_open_is_nonblocking_and_close_on_exec(self):
        import backup_manager
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "archive.tar.gz"
            path.write_bytes(b"placeholder")
            real_open = os.open
            observed = {}

            def checked_open(target, flags, *args, **kwargs):
                if Path(target) == path:
                    observed["flags"] = flags
                return real_open(target, flags, *args, **kwargs)

            with patch.object(backup_manager.os, "open", side_effect=checked_open):
                with self.assertRaises(ValueError):
                    backup_manager._inspect_archive_file(path)

            self.assertTrue(observed["flags"] & getattr(os, "O_NONBLOCK", 0))
            self.assertTrue(observed["flags"] & getattr(os, "O_CLOEXEC", 0))

    def test_inspect_archive_rejects_fifo_without_blocking(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("FIFOs are unavailable on this platform.")
        import backup_manager
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "archive.tar.gz"
            os.mkfifo(path)
            with self.assertRaisesRegex(ValueError, "regular file"):
                backup_manager._inspect_archive_file(path)


    def test_inventory_lists_only_valid_archives(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            result = create_backup(root)
            (root / "backups" / "nr5-data-corrupt.tar.gz").write_bytes(b"not a tar")
            inventory = list_backups(root)
            self.assertEqual([item["filename"] for item in inventory], [result["filename"]])

    def test_backup_destination_is_private_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            first = create_backup(root)
            second = create_backup(root)
            self.assertNotEqual(first["filename"], second["filename"])
            self.assertEqual((root / "backups").stat().st_mode & 0o777, 0o700)
            self.assertEqual(len(list_backups(root)), 2)

    def test_symlinked_source_files_are_not_archived(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            external = Path(outside) / "secret.txt"
            external.write_text("outside", encoding="utf-8")
            (root / "linked-secret.txt").symlink_to(external)
            result = create_backup(root)
            with tarfile.open(root / "backups" / result["filename"], "r:gz") as archive:
                self.assertNotIn("linked-secret.txt", archive.getnames())


    def test_inspection_reports_verified_manifest_and_file_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.8}', encoding="utf-8")
            created = create_backup(root)
            inspected = inspect_backup(root, created["filename"])
            self.assertEqual(inspected["integrity"], "verified")
            self.assertEqual(inspected["file_count"], 1)
            self.assertEqual(inspected["files"][0]["path"], "settings.json")

    def test_restore_creates_checkpoint_and_preserves_backup_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.6}', encoding="utf-8")
            (root / "viewer_memory.json").write_text('{"123":{}}', encoding="utf-8")
            snapshot = create_backup(root)
            (root / "settings.json").write_text('{"temperature":1.9}', encoding="utf-8")
            (root / "newer-data.json").write_text('{"new":true}', encoding="utf-8")
            restored = restore_backup(root, snapshot["filename"])
            self.assertEqual(json.loads((root / "settings.json").read_text())["temperature"], 0.6)
            self.assertTrue((root / "viewer_memory.json").exists())
            self.assertFalse((root / "newer-data.json").exists())
            self.assertTrue((root / "backups" / snapshot["filename"]).exists())
            self.assertTrue((root / "backups" / restored["safety_checkpoint"]).exists())
            self.assertTrue(restored["models_preserved"])
            self.assertTrue(restored["backups_preserved"])
            self.assertFalse(restored["runtime_restarted"])

    def test_inspection_and_restore_accept_generated_backup_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"value":"before"}', encoding="utf-8")
            snapshot = create_backup(root)
            self.assertRegex(snapshot["filename"], r"^nr5-data-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.tar\.gz$")
            self.assertEqual(inspect_backup(root, snapshot["filename"])["integrity"], "verified")
            (root / "settings.json").write_text('{"value":"after"}', encoding="utf-8")
            restore_backup(root, snapshot["filename"])
            self.assertEqual(json.loads((root / "settings.json").read_text())["value"], "before")

    def test_restore_preserves_current_network_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"value":"before"}', encoding="utf-8")
            allowlist = root / "allowed-networks.json"
            allowlist.write_text('{"cidrs":["192.0.2.0/24"]}', encoding="utf-8")
            snapshot = create_backup(root)
            allowlist.write_text('{"cidrs":["198.51.100.0/24"]}', encoding="utf-8")
            restore_backup(root, snapshot["filename"])
            self.assertEqual(allowlist.read_text(encoding="utf-8"), '{"cidrs":["198.51.100.0/24"]}')

    def test_restore_rolls_back_original_data_if_snapshot_install_fails(self):
        from unittest.mock import patch
        import backup_manager

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "settings.json"
            settings.write_text('{"value":"before"}', encoding="utf-8")
            snapshot = create_backup(root)
            settings.write_text('{"value":"current"}', encoding="utf-8")
            (root / "current-only.json").write_text('{"keep":true}', encoding="utf-8")

            original_replace = os.replace

            def fail_snapshot_install(source, destination, **kwargs):
                source_directory_fd = kwargs.get("src_dir_fd")
                if source_directory_fd is not None:
                    source_parent = os.readlink(f"/proc/self/fd/{source_directory_fd}")
                    if Path(source_parent).name.startswith(".restore-stage-"):
                        raise OSError("simulated snapshot install failure")
                return original_replace(source, destination, **kwargs)

            with patch.object(backup_manager.os, "replace", side_effect=fail_snapshot_install):
                with self.assertRaisesRegex(OSError, "simulated snapshot install failure"):
                    restore_backup(root, snapshot["filename"])

            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"value": "current"})
            self.assertEqual(json.loads((root / "current-only.json").read_text(encoding="utf-8")), {"keep": True})
            self.assertTrue((root / "backups" / snapshot["filename"]).exists())

    def test_restore_rejects_tampered_snapshot_without_mutating_current_data(self):
        import io

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "settings.json"
            settings.write_text('{"value":"snapshot"}', encoding="utf-8")
            snapshot = create_backup(root)
            archive_path = root / "backups" / snapshot["filename"]
            tampered_path = root / "backups" / "tampered.tar.gz"

            with tarfile.open(archive_path, "r:gz") as original:
                with tarfile.open(tampered_path, "w:gz") as tampered:
                    for member in original.getmembers():
                        source = original.extractfile(member)
                        self.assertIsNotNone(source)
                        payload = source.read()
                        if member.name == "settings.json":
                            payload = b'{"value":"tampered"}'
                        updated = tarfile.TarInfo(member.name)
                        updated.size = len(payload)
                        updated.mode = member.mode
                        tampered.addfile(updated, io.BytesIO(payload))

            tampered_path.replace(archive_path)
            settings.write_text('{"value":"current"}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                restore_backup(root, snapshot["filename"])

            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"value": "current"})
            self.assertFalse(any(root.glob(".restore-stage-*")))
            self.assertFalse(any(root.glob(".restore-rollback-*")))
            self.assertTrue(archive_path.is_file())

    def test_restore_rejects_unknown_backup_without_mutating_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "settings.json"
            original.write_text('{"keep":true}', encoding="utf-8")
            with self.assertRaises((ValueError, FileNotFoundError)):
                restore_backup(root, "nr5-data-20000101T000000Z-00000000.tar.gz")
            self.assertEqual(json.loads(original.read_text()), {"keep": True})


    def test_backup_excludes_dashboard_token_and_runtime_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            (root / "web-ui-token").write_text("do-not-export-this-token", encoding="utf-8")
            (root / "runtime.log").write_text("private runtime log", encoding="utf-8")
            result = create_backup(root)
            with tarfile.open(root / "backups" / result["filename"], "r:gz") as archive:
                names = archive.getnames()
            self.assertNotIn("web-ui-token", names)
            self.assertNotIn("runtime.log", names)

    def test_backup_excludes_local_security_controls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            (root / "web-ui-token").write_text("dashboard-secret", encoding="utf-8")
            (root / "emergency-stop.json").write_text('{"active":true}', encoding="utf-8")
            (root / "allowed-networks.json").write_text('{"cidrs":["192.0.2.0/24"]}', encoding="utf-8")
            (root / "obs-websocket-secret").write_text("obs-secret", encoding="utf-8")
            result = create_backup(root)
            with tarfile.open(root / "backups" / result["filename"], "r:gz") as archive:
                names = set(archive.getnames())
            self.assertIn("settings.json", names)
            self.assertNotIn("web-ui-token", names)
            self.assertNotIn("emergency-stop.json", names)
            self.assertNotIn("allowed-networks.json", names)
            self.assertNotIn("obs-websocket-secret", names)

    def test_restore_preserves_current_token_and_emergency_stop_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"value":"old"}', encoding="utf-8")
            (root / "web-ui-token").write_text("current-token", encoding="utf-8")
            (root / "runtime.log").write_text("current log", encoding="utf-8")
            set_emergency_stop(root, False)
            snapshot = create_backup(root)
            (root / "settings.json").write_text('{"value":"new"}', encoding="utf-8")
            (root / "web-ui-token").write_text("rotated-token", encoding="utf-8")
            (root / "runtime.log").write_text("new runtime log", encoding="utf-8")
            set_emergency_stop(root, True)
            restore_backup(root, snapshot["filename"])
            self.assertEqual((root / "web-ui-token").read_text(), "rotated-token")
            self.assertEqual((root / "runtime.log").read_text(), "new runtime log")
            self.assertTrue(emergency_stop_active(root))
            self.assertEqual(json.loads((root / "settings.json").read_text())["value"], "old")


    def test_backup_excludes_trusted_recovery_checkpoint_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "recovery-audit-checkpoint-anchor.json").write_text('{"trusted":"anchor"}', encoding="utf-8")
            (root / "settings.json").write_text('{"theme":"dark"}', encoding="utf-8")
            result = create_backup(root)
            archive_path = root / "backups" / result["filename"]
            with tarfile.open(archive_path, "r:gz") as archive:
                names = archive.getnames()
            self.assertNotIn("recovery-audit-checkpoint-anchor.json", names)

    def test_restore_preserves_current_trusted_recovery_checkpoint_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"theme":"dark"}', encoding="utf-8")
            result = create_backup(root)
            anchor = root / "recovery-audit-checkpoint-anchor.json"
            anchor.write_text('{"sequence":17,"head":"trusted"}', encoding="utf-8")
            restored = restore_backup(root, result["filename"])
            self.assertTrue(restored["restored"])
            self.assertEqual(anchor.read_text(encoding="utf-8"), '{"sequence":17,"head":"trusted"}')


    def test_backup_restore_round_trips_viewer_membership_groups(self):
        from membership_groups import MembershipGroupStore

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            groups_path = root / "membership-groups.json"
            store = MembershipGroupStore(groups_path)
            store.create_group("Regulars", group_id="regulars")
            identity = {
                "provider": "twitch", "platform": "twitch",
                "account_id": "broadcaster-1", "user_id": "viewer-42",
                "login": "viewer", "display_name": "Viewer",
            }
            store.add_member("regulars", identity)
            member_key = {key: identity[key] for key in (
                "provider", "platform", "account_id", "user_id",
            )}

            snapshot = create_backup(root)
            store.remove_member("regulars", member_key)
            self.assertFalse(store.contains("regulars", member_key))

            restored = restore_backup(root, snapshot["filename"])
            self.assertTrue(restored["restored"])
            recovered = MembershipGroupStore(groups_path)
            self.assertTrue(recovered.contains("regulars", member_key))
            self.assertEqual(recovered.list_groups()[0]["member_count"], 1)


if __name__ == "__main__":
    unittest.main()
