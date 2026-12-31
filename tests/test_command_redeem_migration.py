"""Regression coverage for safe Commands & Redeems legacy profile migration."""
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from command_redeem_migration import (
    _write_private_atomic, apply_migration, build_migration_preview, rollback_migration,
)
from command_redeem_profiles import ProfileStore, validate_profile


def legacy_reward():
    return {
        "schema_version": 1, "id": "twitch:redeem:reward-1", "kind": "redeem",
        "display_name": "Legacy reward", "enabled": False, "mode": "fixed_template",
        "prompt": "Keep this prompt", "template": "Hello {user} {random.roll}",
        "handler": "", "cooldown_seconds": 30, "per_user_cooldown_seconds": 60,
        "rate_limit_per_minute": 2, "permission": "everyone",
        "output_destination": "default",
        "random_values": [{"name": "roll", "minimum": 1, "maximum": 20, "type": "integer"}],
    }


class CommandRedeemMigrationTests(unittest.TestCase):
    def test_checkpoint_atomic_replace_fsyncs_file_and_parent_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "backups" / "checkpoint.json"
            real_fsync = os.fsync
            with patch("command_redeem_migration.os.fsync", wraps=real_fsync) as fsync:
                _write_private_atomic(target, b'{"schema_version":1}')
            self.assertTrue(target.is_file())
            self.assertEqual(target.read_bytes(), b'{"schema_version":1}')
            self.assertEqual(fsync.call_count, 2)

    def test_preview_maps_only_discovered_targets_and_preserves_settings_disabled(self):
        source = validate_profile(legacy_reward())
        plan = build_migration_preview(
            [source],
            [{"kind": "redeem", "old_id": source["id"],
              "new_id": "twitch:12345:redeem:reward-1"}],
            {("redeem", "twitch:12345:redeem:reward-1")},
        )
        self.assertEqual(plan["count"], 1)
        migrated = plan["profiles"][0]["_profile"]
        self.assertFalse(migrated["enabled"])
        self.assertEqual(migrated["prompt"], source["prompt"])
        self.assertEqual(migrated["template"], source["template"])
        self.assertEqual(migrated["random_values"], validate_profile(source)["random_values"])
        self.assertEqual(migrated["permission"], source["permission"])
        self.assertEqual(migrated["identity_scope"], "account_scoped")

    def test_preview_rederives_identity_metadata_from_stored_legacy_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            source = legacy_reward()
            store.save(source, 0)
            stored = store.snapshot()["profiles"]
            plan = build_migration_preview(
                stored,
                [{"kind": "redeem", "old_id": source["id"],
                  "new_id": "twitch:12345:redeem:reward-1"}],
                {("redeem", "twitch:12345:redeem:reward-1")},
            )
            migrated = plan["profiles"][0]["_profile"]
            self.assertEqual(migrated["identity_provider"], "twitch")
            self.assertEqual(migrated["account_id"], "12345")
            self.assertEqual(migrated["resource_id"], "reward-1")
            self.assertEqual(migrated["identity_scope"], "account_scoped")

    def test_preview_rejects_unverified_destination_and_duplicate_mapping(self):
        source = validate_profile(legacy_reward())
        mapping = {"kind": "redeem", "old_id": source["id"],
                   "new_id": "twitch:12345:redeem:reward-1"}
        with self.assertRaises(ValueError):
            build_migration_preview([source], [mapping], set())
        with self.assertRaises(ValueError):
            build_migration_preview([source], [mapping, mapping],
                                    {("redeem", mapping["new_id"])})

    def test_apply_creates_application_backup_and_profile_checkpoint_then_rolls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ProfileStore(root / "command_redeem_profiles.json")
            store.save(legacy_reward(), 0)
            applied = apply_migration(
                store,
                [{"kind": "redeem", "old_id": "twitch:redeem:reward-1",
                  "new_id": "twitch:12345:redeem:reward-1"}],
                {("redeem", "twitch:12345:redeem:reward-1")},
                1, root,
            )
            self.assertTrue((root / "backups" / applied["application_backup"]).is_file())
            self.assertTrue((root / "backups" / applied["checkpoint"]).is_file())
            current = store.snapshot()
            self.assertEqual(current["revision"], 2)
            imported = current["profiles"][0]
            self.assertEqual(imported["id"], "twitch:12345:redeem:reward-1")
            self.assertFalse(imported["enabled"])
            self.assertTrue(applied["comparison"][0]["matches"])
            self.assertIn("random_values", applied["comparison"][0]["preserved_fields"])
            rolled_back = rollback_migration(store, root, applied["checkpoint"], 2)
            self.assertTrue(rolled_back["rolled_back"])
            restored = store.snapshot()
            self.assertEqual(restored["revision"], 3)
            self.assertEqual(restored["profiles"][0]["id"], "twitch:redeem:reward-1")
            self.assertFalse(restored["profiles"][0]["enabled"])

    def test_rollback_rejects_stale_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ProfileStore(root / "command_redeem_profiles.json")
            store.save(legacy_reward(), 0)
            applied = apply_migration(
                store,
                [{"kind": "redeem", "old_id": "twitch:redeem:reward-1",
                  "new_id": "twitch:12345:redeem:reward-1"}],
                {("redeem", "twitch:12345:redeem:reward-1")},
                1, root,
            )
            with self.assertRaises(RuntimeError):
                rollback_migration(store, root, applied["checkpoint"], 1)
            self.assertEqual(store.snapshot()["profiles"][0]["id"],
                             "twitch:12345:redeem:reward-1")

    def test_apply_rejects_stale_revision_without_changing_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ProfileStore(root / "command_redeem_profiles.json")
            store.save(legacy_reward(), 0)
            with self.assertRaises(RuntimeError):
                apply_migration(
                    store,
                    [{"kind": "redeem", "old_id": "twitch:redeem:reward-1",
                      "new_id": "twitch:12345:redeem:reward-1"}],
                    {("redeem", "twitch:12345:redeem:reward-1")},
                    0, root,
                )
            self.assertEqual(store.snapshot()["revision"], 1)
            self.assertEqual(store.snapshot()["profiles"][0]["id"], "twitch:redeem:reward-1")


if __name__ == "__main__":
    unittest.main()
