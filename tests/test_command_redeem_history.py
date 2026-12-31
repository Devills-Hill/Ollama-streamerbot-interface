"""Regression coverage for durable privacy-safe Commands & Redeems history."""
import json
import tempfile
import unittest
from pathlib import Path

from command_redeem_history import CommandRedeemHistoryStore


class CommandRedeemHistoryStoreTests(unittest.TestCase):
    def test_history_rejects_symlinked_storage_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            actual = root / "actual"
            actual.mkdir()
            linked = root / "linked"
            try:
                linked.symlink_to(actual, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks are unavailable on this platform")
            store = CommandRedeemHistoryStore(linked / "history.json")
            with self.assertRaises(OSError):
                store.snapshot()

    def test_history_persists_only_profile_and_hashed_delivery_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json")
            profile = {"kind": "command", "id": "twitch:123:command:hello"}
            store.append(profile, "secret-event-id", "admitted")
            store.append(profile, "secret-event-id", "dispatched_to_handler")
            raw = (Path(directory) / "history.json").read_text(encoding="utf-8")
            self.assertNotIn("secret-event-id", raw)
            self.assertNotIn("viewer", raw)
            snapshot = store.snapshot(profile_id=profile["id"])
            self.assertEqual(snapshot["matching"], 2)
            self.assertEqual(snapshot["records"][0]["outcome"], "dispatched_to_handler")
            self.assertEqual(len(snapshot["records"][0]["event_fingerprint"]), 24)

    def test_history_persists_output_blocked_delivery_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = CommandRedeemHistoryStore(path)
            profile = {"kind": "command", "id": "command:blocked"}
            record = store.append(profile, "event-blocked", "output_blocked")
            self.assertEqual(record["outcome"], "output_blocked")
            reopened = CommandRedeemHistoryStore(path)
            snapshot = reopened.snapshot(profile_id=profile["id"], outcome="output_blocked")
            self.assertEqual(snapshot["matching"], 1)
            self.assertEqual(snapshot["records"][0]["outcome"], "output_blocked")

    def test_history_is_bounded_and_rejects_invalid_outcomes(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json", max_records=2)
            profile = {"kind": "redeem", "id": "twitch:123:redeem:456"}
            for index in range(3):
                store.append(profile, f"event-{index}", "admitted")
            self.assertEqual(store.snapshot()["retained"], 2)
            with self.assertRaises(ValueError):
                store.append(profile, "event-4", "raw_chat_payload")

    def test_history_filters_and_paginates_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json")
            command = {"kind": "command", "id": "command:one"}
            redeem = {"kind": "redeem", "id": "redeem:one"}
            store.append(command, "event-1", "admitted")
            store.append(redeem, "event-2", "suppressed")
            store.append(command, "event-3", "dispatched_to_handler")
            page = store.snapshot(profile_id=command["id"], limit=1, offset=1)
            self.assertEqual(page["records"][0]["outcome"], "admitted")
            self.assertFalse(page["has_more"])
            filtered = store.snapshot(outcome="suppressed")
            self.assertEqual(filtered["matching"], 1)
            self.assertEqual(filtered["records"][0]["profile_id"], redeem["id"])

    def test_history_delete_is_revision_guarded_and_profile_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json")
            command = {"kind": "command", "id": "command:one"}
            redeem = {"kind": "redeem", "id": "redeem:one"}
            store.append(command, "event-1", "admitted")
            revision = store.snapshot()["revision"]
            store.append(redeem, "event-2", "admitted")
            with self.assertRaises(RuntimeError):
                store.delete(profile_id=command["id"], expected_revision=revision)
            current = store.snapshot()["revision"]
            result = store.delete(profile_id=command["id"], expected_revision=current)
            self.assertEqual(result["removed"], 1)
            self.assertEqual(store.snapshot()["retained"], 1)
            result = store.delete(expected_revision=result["revision"])
            self.assertEqual(result["removed"], 1)
            self.assertEqual(store.snapshot()["retained"], 0)

    def test_retention_setting_persists_and_trims_oldest_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = CommandRedeemHistoryStore(path)
            profile = {"kind": "command", "id": "command:one"}
            for index in range(3):
                store.append(profile, f"event-{index}", "admitted")
            revision = store.snapshot()["revision"]
            result = store.set_retention(2, expected_revision=revision)
            self.assertEqual(result["removed"], 1)
            reopened = CommandRedeemHistoryStore(path)
            snapshot = reopened.snapshot()
            self.assertEqual(snapshot["retention_limit"], 2)
            self.assertEqual(snapshot["retained"], 2)
            with self.assertRaises(RuntimeError):
                reopened.set_retention(1, expected_revision=revision)

    def test_corrupt_history_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
            store = CommandRedeemHistoryStore(path)
            with self.assertRaises(ValueError):
                store.snapshot()


    def test_history_rejects_symlink_and_hardlink_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text("{}", encoding="utf-8")
            target.chmod(0o600)
            link = root / "history-link.json"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(link).snapshot()
            hardlink = root / "history-hardlink.json"
            import os
            os.link(target, hardlink)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(hardlink).snapshot()

    def test_history_rejects_oversized_file_before_json_decode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_bytes(b" " * (2 * 1024 * 1024 + 1))
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(path).snapshot()


    def test_history_uses_private_cross_process_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = CommandRedeemHistoryStore(path)
            store.append({"kind": "command", "id": "command:one"}, "event-1", "admitted")
            lock_path = Path(str(path) + ".lock")
            self.assertTrue(lock_path.is_file())
            if hasattr(lock_path, "stat"):
                import os
                if os.name == "posix":
                    self.assertEqual(lock_path.stat().st_mode & 0o077, 0)

    def test_history_rejects_symlink_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "history.json"
            target = root / "lock-target"
            target.write_bytes(b"")
            target.chmod(0o600)
            Path(str(path) + ".lock").symlink_to(target)
            with self.assertRaises((OSError, ValueError)):
                CommandRedeemHistoryStore(path).snapshot()

    def test_history_rejects_malformed_record_types_without_type_errors(self):
        malformed_records = [
            {"kind": [], "profile_id": "command:one", "outcome": "admitted",
             "event_fingerprint": "a" * 24, "occurred_at": "2026-01-01T00:00:00Z"},
            {"kind": "command", "profile_id": "command:one", "outcome": [],
             "event_fingerprint": "a" * 24, "occurred_at": "2026-01-01T00:00:00Z"},
            {"kind": "command", "profile_id": "command:one", "outcome": "admitted",
             "event_fingerprint": "z" * 24, "occurred_at": "2026-01-01T00:00:00Z"},
        ]
        for record in malformed_records:
            with self.subTest(record=record), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "history.json"
                path.write_text(json.dumps({
                    "schema_version": 1, "revision": 1,
                    "retention_limit": 10, "records": [record],
                }), encoding="utf-8")
                path.chmod(0o600)
                with self.assertRaises(ValueError):
                    CommandRedeemHistoryStore(path).snapshot()

    def test_history_rejects_unknown_document_and_record_fields(self):
        valid_record = {
            "kind": "command", "profile_id": "command:one",
            "outcome": "admitted", "event_fingerprint": "a" * 24,
            "occurred_at": "2026-01-01T00:00:00Z",
        }
        cases = [
            ({
                "schema_version": 1, "revision": 0, "retention_limit": 10,
                "records": [], "unexpected": "metadata",
            }),
            ({
                "schema_version": 1, "revision": 0, "retention_limit": 10,
                "records": [{**valid_record, "unexpected": "metadata"}],
            }),
        ]
        for document in cases:
            with self.subTest(document=document), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "history.json"
                path.write_text(json.dumps(document), encoding="utf-8")
                path.chmod(0o600)
                with self.assertRaises(ValueError):
                    CommandRedeemHistoryStore(path).snapshot()

    def test_invalid_history_does_not_partially_apply_retention_setting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 1,
                "retention_limit": 2,
                "records": [{
                    "kind": "invalid", "profile_id": "command:one",
                    "outcome": "admitted", "event_fingerprint": "a" * 24,
                    "occurred_at": "2026-01-01T00:00:00Z"
                }]
            }), encoding="utf-8")
            path.chmod(0o600)
            store = CommandRedeemHistoryStore(path, max_records=10)
            with self.assertRaises(ValueError):
                store.snapshot()
            self.assertEqual(store.max_records, 10)

    def test_snapshot_page_size_is_independent_of_retention_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json", max_records=10)
            profile = {"kind": "command", "id": "command:one"}
            store.append(profile, "event-1", "admitted")
            store.set_retention(2, expected_revision=store.snapshot()["revision"])
            snapshot = store.snapshot(limit=100)
            self.assertEqual(snapshot["retention_limit"], 2)
            self.assertEqual(snapshot["limit"], 100)
            self.assertEqual(len(snapshot["records"]), 1)


    def test_failed_retention_write_preserves_live_limit(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = CommandRedeemHistoryStore(path, max_records=10)
            profile = {"kind": "command", "id": "command:one"}
            store.append(profile, "event-1", "admitted")
            with patch.object(store, "_write", side_effect=OSError("disk unavailable")):
                with self.assertRaises(OSError):
                    store.set_retention(2, expected_revision=store.snapshot()["revision"])
            self.assertEqual(store.max_records, 10)
            self.assertEqual(store.snapshot()["retention_limit"], 10)

    def test_history_deeply_nested_json_fails_with_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text("[" * 1500 + "0" + "]" * 1500, encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(path).snapshot()

    def test_history_invalid_utf8_fails_with_value_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_bytes(bytes([0xFF]))
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(path).snapshot()

    def test_history_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(
                '{"schema_version":1,"schema_version":1,"revision":0,'
                '"retention_limit":10,"records":[]}', encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                CommandRedeemHistoryStore(path).snapshot()

    def test_history_revision_exhaustion_and_oversize_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            profile = {"kind": "command", "id": "command:one"}
            store = CommandRedeemHistoryStore(path)
            path.write_text(json.dumps({
                "schema_version": 1, "revision": (1 << 63),
                "retention_limit": 10, "records": []
            }), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                store.append(profile, "event", "admitted")

            path.write_text(json.dumps({
                "schema_version": 1, "revision": (1 << 63) - 1,
                "retention_limit": 10, "records": []
            }), encoding="utf-8")
            with self.assertRaises(OverflowError):
                store.append(profile, "event", "admitted")
            self.assertEqual(json.loads(path.read_text())["revision"], (1 << 63) - 1)

    def test_history_directory_fsync_failure_is_reported_after_replace(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = CommandRedeemHistoryStore(path)
            real_fsync = os.fsync
            calls = 0

            def fail_directory_sync(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("directory sync failed")
                return real_fsync(fd)

            with patch("command_redeem_history.os.fsync", side_effect=fail_directory_sync):
                with self.assertRaises(OSError):
                    store.append({"kind": "command", "id": "command:one"},
                                 "uncertain-history", "admitted")
            self.assertEqual(store.snapshot()["retained"], 1)

    def test_history_append_rejects_surrogate_delivery_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            store = CommandRedeemHistoryStore(Path(directory) / "history.json")
            with self.assertRaises(ValueError):
                store.append({"kind": "command", "id": "command:one"},
                             "bad-" + chr(0xD800) + "-id", "admitted")


if __name__ == "__main__":
    unittest.main()
