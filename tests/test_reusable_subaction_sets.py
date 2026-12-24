from __future__ import annotations

import tempfile
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from pathlib import Path
from unittest.mock import patch

import reusable_subaction_sets
from reusable_subaction_sets import ReusableSubactionSetStore, validate_subaction_set


def sample_set():
    return {"schema_version": 1, "id": "welcome-pack", "name": "Welcome pack",
            "description": "Reusable greeting sequence",
            "subactions": [{"id": "hello", "type": "chat.send", "enabled": True,
                            "name": "Say hello", "config": {"message": "Hello!", "platform": "twitch"}}]}


class ReusableSubactionSetValidationTests(unittest.TestCase):
    def test_normalizes_and_preserves_nested_steps(self):
        value = sample_set()
        value["subactions"].append({"id": "group", "type": "group", "enabled": True,
                                    "name": "Nested", "config": {"mode": "sequential"},
                                    "children": [{"id": "wait", "type": "delay", "enabled": True,
                                                  "name": "Wait", "config": {"milliseconds": 10}}]})
        normalized = validate_subaction_set(value)
        self.assertEqual(normalized["subactions"][1]["children"][0]["id"], "wait")

    def test_rejects_duplicate_nested_ids_and_unknown_fields(self):
        value = sample_set()
        value["subactions"].append({"id": "hello", "type": "delay", "enabled": True,
                                    "name": "Duplicate", "config": {"milliseconds": 1}})
        with self.assertRaises(ValueError):
            validate_subaction_set(value)
        value = sample_set()
        value["shell"] = "not allowed"
        with self.assertRaises(ValueError):
            validate_subaction_set(value)

    def test_rejects_unimplemented_or_invalid_steps(self):
        value = sample_set()
        value["subactions"][0]["type"] = "shell.execute"
        with self.assertRaises(ValueError):
            validate_subaction_set(value)


class ReusableSubactionSetStoreTests(unittest.TestCase):
    def test_revision_checked_save_delete_and_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            saved = store.save(sample_set(), 0)
            self.assertEqual(saved["revision"], 1)
            self.assertEqual(store.snapshot()["sets"][0]["name"], "Welcome pack")
            with self.assertRaises(RuntimeError):
                store.save(sample_set(), 0)
            deleted = store.delete("welcome-pack", 1)
            self.assertEqual(deleted["revision"], 2)
            self.assertEqual(deleted["sets"], [])

    def test_delete_missing_set_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            with self.assertRaises(KeyError):
                store.delete("missing", 0)


class ReusableSubactionSetDeepNestingTests(unittest.TestCase):
    def test_round_trips_nested_groups_and_both_condition_branches(self):
        value = sample_set()
        value["subactions"].append({
            "id": "outer-group", "type": "group", "enabled": True,
            "name": "Outer", "config": {"random": False},
            "children": [{
                "id": "outer-condition", "type": "condition", "enabled": True,
                "name": "Decision", "config": {
                    "source": "variable", "name": "approved",
                    "operator": "equals", "value": True,
                },
                "children": [{
                    "id": "true-group", "type": "group", "enabled": True,
                    "name": "True branch group", "config": {"random": False},
                    "children": [{
                        "id": "true-leaf", "type": "delay", "enabled": True,
                        "name": "True leaf", "config": {"milliseconds": 10},
                    }],
                }],
                "else_children": [{
                    "id": "else-group", "type": "group", "enabled": True,
                    "name": "Else branch group", "config": {"random": False},
                    "children": [{
                        "id": "else-leaf", "type": "delay", "enabled": True,
                        "name": "Else leaf", "config": {"milliseconds": 20},
                    }],
                }],
            }],
        })
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(value, 0)
            exported = store.export_bundle()
            imported = ReusableSubactionSetStore(Path(directory) / "copy.json")
            imported.import_bundle(exported, 0)
            branch = imported.snapshot()["sets"][0]["subactions"][1]["children"][0]
            self.assertEqual(branch["children"][0]["children"][0]["id"], "true-leaf")
            self.assertEqual(branch["else_children"][0]["children"][0]["id"], "else-leaf")

    def test_rejects_nested_template_beyond_action_nesting_limit(self):
        from action_definitions import MAX_NESTING_DEPTH
        value = sample_set()
        children = [{"id": "deep-leaf", "type": "delay", "enabled": True,
                     "name": "Leaf", "config": {"milliseconds": 10}}]
        for index in reversed(range(MAX_NESTING_DEPTH + 1)):
            children = [{
                "id": "deep-group-" + str(index), "type": "group", "enabled": True,
                "name": "Deep group", "config": {"random": False}, "children": children,
            }]
        value["subactions"].extend(children)
        with self.assertRaises(ValueError):
            validate_subaction_set(value)


if ( __name__ == "__main__" ):
    unittest.main()


class ReusableSubactionSetPortabilityTests(unittest.TestCase):
    def test_export_bundle_round_trips_validated_nested_templates(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            bundle = store.export_bundle()
            self.assertEqual(bundle["format"], "native-subaction-sets")
            other = ReusableSubactionSetStore(Path(directory) / "other.json")
            result = other.import_bundle(bundle, 0)
            self.assertEqual(result["imported"], 1)
            self.assertEqual(other.snapshot()["sets"][0]["id"], "welcome-pack")

    def test_export_is_deterministic_and_returns_an_isolated_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            first = sample_set()
            second = sample_set()
            second["id"] = "second-set"
            second["name"] = "Second"
            store.save(first, 0)
            store.save(second, 1)
            exported = store.export_bundle()
            encoded = __import__("json").dumps(exported, ensure_ascii=False, separators=(",", ":"))
            self.assertEqual(exported, store.export_bundle())
            exported["sets"][0]["subactions"][0]["config"]["message"] = "Tampered export copy"
            self.assertNotEqual(store.snapshot()["sets"][0]["subactions"][0]["config"]["message"], "Tampered export copy")
            self.assertEqual(encoded, __import__("json").dumps(store.export_bundle(), ensure_ascii=False, separators=(",", ":")))

    def test_export_refuses_package_over_configured_portability_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            with patch.object(reusable_subaction_sets, "MAX_BUNDLE_BYTES", 1):
                with self.assertRaisesRegex(ValueError, "export exceeds"):
                    store.export_bundle()

    def test_import_refuses_package_over_configured_portability_limit(self):
        bundle = {"format": "native-subaction-sets", "schema_version": 1, "sets": [sample_set()]}
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            with patch.object(reusable_subaction_sets, "MAX_BUNDLE_BYTES", 1):
                with self.assertRaisesRegex(ValueError, "exceeds the size limit"):
                    store.import_bundle(bundle, 0)
            self.assertEqual(store.snapshot()["revision"], 0)

    def test_import_skip_replace_and_revision_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            changed = sample_set()
            changed["name"] = "Updated greeting"
            bundle = {"format": "native-subaction-sets", "schema_version": 1, "sets": [changed]}
            skipped = store.import_bundle(bundle, 1, "skip")
            self.assertEqual(skipped["skipped"], 1)
            replaced = store.import_bundle(bundle, 1, "replace")
            self.assertEqual(replaced["replaced"], 1)
            self.assertEqual(store.snapshot()["sets"][0]["name"], "Updated greeting")
            with self.assertRaises(RuntimeError):
                store.import_bundle(bundle, 1, "replace")

    def test_import_rejects_invalid_package_and_duplicate_ids_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            bundle = {"format": "native-subaction-sets", "schema_version": 1,
                      "sets": [sample_set(), sample_set()]}
            with self.assertRaises(ValueError):
                store.import_bundle(bundle, 0)
            self.assertEqual(store.snapshot()["revision"], 0)


    def test_replace_preserves_existing_case_insensitive_library_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            original = sample_set()
            original["id"] = "Welcome-Pack"
            store.save(original, 0)
            replacement = sample_set()
            replacement["id"] = "welcome-pack"
            replacement["name"] = "Updated greeting"
            result = store.import_bundle({
                "format": "native-subaction-sets", "schema_version": 1,
                "sets": [replacement],
            }, 1, "replace")
            self.assertEqual(result["replaced"], 1)
            self.assertEqual(result["sets"][0]["id"], "Welcome-Pack")
            self.assertEqual(result["sets"][0]["name"], "Updated greeting")
            self.assertEqual(result["revision"], 2)

    def test_skip_conflicts_is_a_true_noop_and_preserves_original_content(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            original = sample_set()
            store.save(original, 0)
            before = store.snapshot()
            incoming = sample_set()
            incoming["name"] = "Must not overwrite"
            result = store.import_bundle({
                "format": "native-subaction-sets", "schema_version": 1,
                "sets": [incoming],
            }, 1, "skip")
            self.assertEqual(result["skipped"], 1)
            self.assertEqual(result["revision"], before["revision"])
            self.assertEqual(result["sets"], before["sets"])
            self.assertEqual(store.snapshot(), before)

    def test_invalid_later_import_item_leaves_store_and_revision_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            before = store.snapshot()
            valid_new = sample_set()
            valid_new["id"] = "another-set"
            invalid = sample_set()
            invalid["subactions"][0]["type"] = "unsupported.action"
            bundle = {
                "format": "native-subaction-sets", "schema_version": 1,
                "sets": [valid_new, invalid],
            }
            with self.assertRaises(ValueError):
                store.import_bundle(bundle, 1, "replace")
            self.assertEqual(store.snapshot(), before)

    def test_failed_atomic_write_leaves_previous_library_file_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            store.save(sample_set(), 0)
            original_bytes = path.read_bytes()
            incoming = sample_set()
            incoming["name"] = "Replacement"
            with patch.object(store, "_write", side_effect=OSError("disk unavailable")):
                with self.assertRaises(OSError):
                    store.import_bundle({
                        "format": "native-subaction-sets", "schema_version": 1,
                        "sets": [incoming],
                    }, 1, "replace")
            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertEqual(store.snapshot()["revision"], 1)

class ReusableSubactionSetMetadataTests(unittest.TestCase):
    def test_category_and_tags_are_normalized(self):
        value = sample_set()
        value["category"] = "  Community  "
        value["tags"] = [" Greeting ", "CHAT", "greeting"]
        normalized = validate_subaction_set(value)
        self.assertEqual(normalized["category"], "Community")
        self.assertEqual(normalized["tags"], ["greeting", "chat"])

    def test_rejects_invalid_category_and_tags(self):
        value = sample_set()
        value["category"] = ""
        with self.assertRaises(ValueError):
            validate_subaction_set(value)
        value = sample_set()
        value["tags"] = ["valid", 4]
        with self.assertRaises(ValueError):
            validate_subaction_set(value)


class ReusableSubactionSetElseBranchTests(unittest.TestCase):
    def test_rejects_duplicate_ids_across_true_and_else_branches(self):
        value = sample_set()
        value["subactions"].append({
            "id": "decision", "type": "condition", "enabled": True,
            "name": "Branch", "config": {
                "source": "variable", "name": "approved",
                "operator": "equals", "value": True,
            },
            "children": [{
                "id": "shared-child", "type": "delay", "enabled": True,
                "name": "True wait", "config": {"milliseconds": 10},
            }],
            "else_children": [{
                "id": "shared-child", "type": "delay", "enabled": True,
                "name": "Else wait", "config": {"milliseconds": 20},
            }],
        })
        with self.assertRaises(ValueError):
            validate_subaction_set(value)

    def test_rejects_case_insensitive_duplicate_ids_across_nested_group_and_else(self):
        value = sample_set()
        value["subactions"].append({
            "id": "decision", "type": "condition", "enabled": True,
            "name": "Branch", "config": {
                "source": "variable", "name": "approved",
                "operator": "equals", "value": True,
            },
            "children": [{
                "id": "Shared-Step", "type": "group", "enabled": True,
                "name": "True group", "config": {"random": False},
                "children": [{
                    "id": "true-leaf", "type": "delay", "enabled": True,
                    "name": "True wait", "config": {"milliseconds": 10},
                }],
            }],
            "else_children": [{
                "id": "shared-step", "type": "delay", "enabled": True,
                "name": "Else wait", "config": {"milliseconds": 20},
            }],
        })
        with self.assertRaisesRegex(ValueError, "IDs must be unique"):
            validate_subaction_set(value)

    def test_preserves_unique_ids_in_nested_else_branches(self):
        value = sample_set()
        value["subactions"].append({
            "id": "decision", "type": "condition", "enabled": True,
            "name": "Branch", "config": {
                "source": "variable", "name": "approved",
                "operator": "equals", "value": True,
            },
            "children": [],
            "else_children": [{
                "id": "else-group", "type": "group", "enabled": True,
                "name": "Else group", "config": {"random": False},
                "children": [{
                    "id": "else-delay", "type": "delay", "enabled": True,
                    "name": "Else wait", "config": {"milliseconds": 20},
                }],
            }],
        })
        normalized = validate_subaction_set(value)
        branch = normalized["subactions"][1]
        self.assertEqual(branch["else_children"][0]["children"][0]["id"], "else-delay")


class ReusableSubactionSetInspectionTests(unittest.TestCase):
    def test_inspection_distinguishes_missing_and_healthy_without_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            self.assertEqual(store.inspect()["status"], "missing")
            store.save(sample_set(), 0)
            report = store.inspect()
            self.assertEqual(report["status"], "healthy")
            self.assertEqual(report["revision"], 1)
            self.assertEqual(report["set_count"], 1)
            self.assertNotIn("sets", report)
            self.assertNotIn("name", report)

    def test_inspection_reports_corruption_without_modifying_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            path.write_text("{damaged", encoding="utf-8")
            before = path.read_bytes()
            report = ReusableSubactionSetStore(path).inspect()
            self.assertEqual(report["status"], "corrupt")
            self.assertEqual(path.read_bytes(), before)

    @unittest.skipUnless(os.name == "posix", "POSIX file modes required")
    def test_inspection_rejects_broad_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            path.write_text('{"schema_version":1,"revision":0,"sets":[]}', encoding="utf-8")
            path.chmod(0o644)
            self.assertEqual(ReusableSubactionSetStore(path).inspect()["status"], "unsafe_permissions")

    def test_inspection_rejects_symlink_without_following_it(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.json"
            target.write_text('{"schema_version":1,"revision":0,"sets":[]}', encoding="utf-8")
            link = Path(directory) / "sets.json"
            link.symlink_to(target)
            self.assertEqual(ReusableSubactionSetStore(link).inspect()["status"], "unsafe_file_type")
            with self.assertRaisesRegex(ValueError, "regular file"):
                ReusableSubactionSetStore(link).snapshot()

    def test_inspection_reports_oversized_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            path.write_bytes(b" " * (reusable_subaction_sets.MAX_BUNDLE_BYTES + 64 * 1024 + 1))
            path.chmod(0o600)
            self.assertEqual(ReusableSubactionSetStore(path).inspect()["status"], "oversized")


class ReusableSubactionSetLastGoodRecoveryTests(unittest.TestCase):
    def test_each_successful_update_preserves_previous_valid_library(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            first = sample_set()
            store.save(first, 0)
            updated = dict(first, name="Updated template")
            store.save(updated, 1)
            backup = ReusableSubactionSetStore(store.backup_path).snapshot()
            self.assertEqual(backup["revision"], 1)
            self.assertEqual(backup["sets"][0]["name"], first["name"])
            self.assertEqual(store.snapshot()["sets"][0]["name"], "Updated template")

    def test_recovery_preview_does_not_create_a_backup_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            backup_lock = Path(str(store.backup_path) + ".lock")
            self.assertFalse(backup_lock.exists())
            preview = store.recovery_preview()
            self.assertEqual(preview["backup_status"], "healthy")
            self.assertFalse(backup_lock.exists())

    def test_recovery_restore_does_not_create_a_backup_lock_file(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            store.path.write_text("{corrupt", encoding="utf-8")
            preview = store.recovery_preview()
            backup_lock = Path(str(store.backup_path) + ".lock")
            self.assertFalse(backup_lock.exists())
            store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertFalse(backup_lock.exists())

    def test_explicit_recovery_restores_backup_only_if_active_file_is_still_damaged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            path.write_text("{corrupt", encoding="utf-8")
            preview = store.recovery_preview()
            self.assertEqual(preview["active_status"], "corrupt")
            self.assertEqual(preview["backup_status"], "healthy")
            self.assertTrue(preview["recoverable"])
            with self.assertRaisesRegex(ValueError, "Exact recovery confirmation"):
                store.restore_last_good(preview["active_fingerprint"], "restore")
            result = store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertTrue(result["restored"])
            self.assertEqual(store.snapshot()["sets"][0]["name"], sample_set()["name"])
            self.assertEqual(store.snapshot()["revision"], 1)



    @unittest.skipUnless(os.name == "posix", "POSIX file modes required")
    def test_recovery_preview_classifies_unsafe_active_permissions_consistently(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            store.path.chmod(0o644)
            preview = store.recovery_preview()
            self.assertEqual(preview["active_status"], "unsafe_permissions")
            self.assertFalse(preview["recoverable"])
            self.assertEqual(store.inspect()["status"], "unsafe_permissions")

    def test_recovery_preview_classifies_symlink_backup_without_following_it(self):
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks unavailable")
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            target = Path(directory) / "outside.json"
            target.write_text(store.path.read_text(encoding="utf-8"), encoding="utf-8")
            store.backup_path.symlink_to(target)
            store.path.write_text("{damaged", encoding="utf-8")
            preview = store.recovery_preview()
            self.assertEqual(preview["backup_status"], "unsafe_file_type")
            self.assertFalse(preview["recoverable"])
            self.assertTrue(target.exists())

    def test_recovery_preview_classifies_oversized_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.backup_path.write_bytes(b"x" * (reusable_subaction_sets.MAX_BUNDLE_BYTES + 64 * 1024 + 1))
            store.path.write_text("{damaged", encoding="utf-8")
            preview = store.recovery_preview()
            self.assertEqual(preview["backup_status"], "oversized")
            self.assertFalse(preview["recoverable"])

    def test_recovery_can_retry_after_active_publication_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.path.write_text("{damaged", encoding="utf-8")
            preview = store.recovery_preview()
            preserved_backup = store.backup_path.read_bytes()
            original_write = store._atomic_write_bytes
            def fail_active(destination, payload):
                if destination == store.path:
                    raise OSError("simulated disk full")
                return original_write(destination, payload)
            with patch.object(store, "_atomic_write_bytes", side_effect=fail_active):
                with self.assertRaisesRegex(OSError, "simulated disk full"):
                    store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertEqual(store.path.read_text(encoding="utf-8"), "{damaged")
            self.assertEqual(store.backup_path.read_bytes(), preserved_backup)
            retry = store.recovery_preview()
            self.assertTrue(retry["recoverable"])
            result = store.restore_last_good(retry["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertTrue(result["restored"])

    def test_recovery_rejects_stale_fingerprint_and_never_overwrites_healthy_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            store.save(sample_set(), 0)
            with self.assertRaisesRegex(ValueError, "healthy"):
                store.restore_last_good("0" * 64, "RESTORE_LAST_GOOD_REUSABLE_SETS")
            path.write_text("{broken", encoding="utf-8")
            preview = store.recovery_preview()
            path.write_text("{changed", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")


    def test_recovery_preview_reports_missing_backup_as_not_recoverable(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            preview = store.recovery_preview()
            self.assertEqual(preview["backup_status"], "missing")
            self.assertFalse(preview["recoverable"])


    def test_explicit_recovery_can_restore_a_missing_active_library(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Second"), 1)
            path.unlink()
            preview = store.recovery_preview()
            self.assertEqual(preview["active_status"], "missing")
            self.assertTrue(preview["recoverable"])
            store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertEqual(store.snapshot()["sets"][0]["name"], sample_set()["name"])


    @unittest.skipUnless(os.name == "posix", "POSIX advisory file locks required")
    def test_independent_store_instances_serialize_concurrent_revision_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            initial = ReusableSubactionSetStore(path)
            initial.save(sample_set(), 0)
            barrier = Barrier(2)
            def update(name):
                store = ReusableSubactionSetStore(path)
                barrier.wait()
                try:
                    store.save(dict(sample_set(), name=name), 1)
                    return "saved"
                except RuntimeError as exc:
                    if str(exc) == "conflict":
                        return "conflict"
                    raise
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(update, ("Concurrent A", "Concurrent B")))
            self.assertCountEqual(outcomes, ["saved", "conflict"])
            self.assertEqual(ReusableSubactionSetStore(path).snapshot()["revision"], 2)



    def test_atomic_write_closes_descriptor_when_secure_mode_setup_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            destination = Path(directory) / "atomic.json"
            original_mkstemp = reusable_subaction_sets.tempfile.mkstemp
            captured = {}

            def capture_descriptor(*args, **kwargs):
                descriptor, temporary = original_mkstemp(*args, **kwargs)
                captured["descriptor"] = descriptor
                captured["temporary"] = temporary
                return descriptor, temporary

            with patch.object(reusable_subaction_sets.tempfile, "mkstemp", side_effect=capture_descriptor), \
                 patch("os.fchmod", side_effect=OSError("simulated mode setup failure")):
                with self.assertRaisesRegex(OSError, "mode setup failure"):
                    store._atomic_write_bytes(destination, b"payload")
            with self.assertRaises(OSError):
                os.fstat(captured["descriptor"])
            self.assertFalse(Path(captured["temporary"]).exists())
            self.assertFalse(destination.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX file modes required")
    def test_restore_rejects_unsafe_active_permissions_even_with_valid_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            store.path.write_bytes(b"{damaged")
            store.path.chmod(0o644)
            fingerprint = store.recovery_preview()["active_fingerprint"]
            with self.assertRaisesRegex(ValueError, "unsafe permissions"):
                store.restore_last_good(fingerprint, "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertEqual(store.path.read_bytes(), b"{damaged")

    def test_backup_rotation_uses_bounded_no_follow_read(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            backup = store.backup_path
            backup.write_bytes(b"old backup")
            active = store.path.read_bytes()
            # A symlink swap between validation and backup copy must fail closed.
            original = store._read_bounded_regular_bytes
            with patch.object(store, "_read_bounded_regular_bytes", side_effect=ValueError("unsafe swap")):
                with self.assertRaisesRegex(ValueError, "unsafe swap"):
                    store.save(dict(sample_set(), name="Updated"), 1)
            self.assertEqual(store.path.read_bytes(), active)
            self.assertEqual(backup.read_bytes(), b"old backup")


    @unittest.skipUnless(os.name == "posix", "POSIX advisory locking only")
    def test_process_lock_rejects_hard_link_without_changing_target_permissions(self):
        if not hasattr(os, "link") or os.name != "posix":
            self.skipTest("POSIX hard links unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ReusableSubactionSetStore(root / "sets.json")
            target = root / "unrelated"
            target.write_text("protected", encoding="utf-8")
            target.chmod(0o644)
            os.link(target, root / "sets.json.lock")
            with self.assertRaisesRegex(ValueError, "link count"):
                store.snapshot()
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)
            self.assertEqual(target.read_text(encoding="utf-8"), "protected")

    def test_process_lock_wait_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            with patch.object(reusable_subaction_sets, "PROCESS_LOCK_TIMEOUT_SECONDS", 0.01), \
                 patch("fcntl.flock", side_effect=BlockingIOError):
                with self.assertRaises(TimeoutError):
                    store.snapshot()

    def test_store_inspection_surfaces_lock_failure_to_api_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            with patch.object(store, "_process_lock", side_effect=OSError("lock unavailable")):
                with self.assertRaisesRegex(OSError, "lock unavailable"):
                    store.inspect()

    def test_backup_write_failure_leaves_active_library_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            active_before = store.path.read_bytes()
            with patch.object(store, "_atomic_write_bytes", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    store.save(dict(sample_set(), name="Updated"), 1)
            self.assertEqual(store.path.read_bytes(), active_before)
            self.assertEqual(store.snapshot()["sets"][0]["name"], sample_set()["name"])

    def test_active_publish_failure_keeps_old_active_and_valid_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            active_before = store.path.read_bytes()
            real_write = store._atomic_write_bytes
            calls = 0
            def fail_active_publish(destination, payload):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise OSError("disk full on active publish")
                return real_write(destination, payload)
            with patch.object(store, "_atomic_write_bytes", side_effect=fail_active_publish):
                with self.assertRaisesRegex(OSError, "active publish"):
                    store.save(dict(sample_set(), name="Updated"), 1)
            self.assertEqual(store.path.read_bytes(), active_before)
            self.assertEqual(ReusableSubactionSetStore(store.backup_path).snapshot()["sets"][0]["name"], sample_set()["name"])


    @unittest.skipUnless(os.name == "posix", "POSIX advisory file locks required")
    def test_concurrent_restore_allows_one_commit_and_rejects_stale_second_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            first = ReusableSubactionSetStore(path)
            first.save(sample_set(), 0)
            first.save(dict(sample_set(), name="Newer"), 1)
            path.write_bytes(b"{concurrent restore damage")
            preview = first.recovery_preview()
            second = ReusableSubactionSetStore(path)
            entered_evidence = Event()
            release_first = Event()
            second_started = Event()
            original_create = first._atomic_create_bytes

            def pause_evidence(destination, payload):
                entered_evidence.set()
                if not release_first.wait(2):
                    raise TimeoutError("test synchronization timed out")
                return original_create(destination, payload)

            def restore_one():
                with patch.object(first, "_atomic_create_bytes", side_effect=pause_evidence):
                    return first.restore_last_good(
                        preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")

            def restore_two():
                if not entered_evidence.wait(2):
                    raise TimeoutError("first restore did not reach evidence publication")
                second_started.set()
                return second.restore_last_good(
                    preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")

            with ThreadPoolExecutor(max_workers=2) as pool:
                one = pool.submit(restore_one)
                two = pool.submit(restore_two)
                self.assertTrue(entered_evidence.wait(2))
                self.assertTrue(second_started.wait(2))
                release_first.set()
                result = one.result(timeout=3)
                with self.assertRaisesRegex(RuntimeError, "conflict"):
                    two.result(timeout=3)
            self.assertTrue(result["restored"])
            self.assertEqual(first.snapshot()["sets"][0]["name"], sample_set()["name"])
            self.assertEqual(first.recovery_preview()["active_status"], "healthy")

    def test_evidence_write_failure_aborts_recovery_without_changing_active_file(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Updated"), 1)
            damaged = b"{broken but retained"
            store.path.write_bytes(damaged)
            preview = store.recovery_preview()
            with patch.object(store, "_atomic_create_bytes", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "preserved"):
                    store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertEqual(store.path.read_bytes(), damaged)
            self.assertEqual(store.recovery_preview()["active_status"], "corrupt")

    def test_evidence_collision_with_symlink_aborts_without_following_or_replacing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ReusableSubactionSetStore(Path(directory) / "sets.json")
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Updated"), 1)
            damaged = b"{symlink collision"
            store.path.write_bytes(damaged)
            preview = store.recovery_preview()
            evidence = store.path.with_name(store.path.name + ".corrupt-" + preview["active_fingerprint"] + ".evidence")
            target = Path(directory) / "target"
            target.write_bytes(damaged)
            evidence.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "does not match"):
                store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            self.assertTrue(evidence.is_symlink())
            self.assertEqual(store.path.read_bytes(), damaged)

    def test_corrupt_active_bytes_are_preserved_as_verified_evidence_before_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sets.json"
            store = ReusableSubactionSetStore(path)
            store.save(sample_set(), 0)
            store.save(dict(sample_set(), name="Newer"), 1)
            damaged = b"{damaged evidence"
            path.write_bytes(damaged)
            preview = store.recovery_preview()
            result = store.restore_last_good(preview["active_fingerprint"], "RESTORE_LAST_GOOD_REUSABLE_SETS")
            evidence = Path(directory) / result["evidence_file"]
            self.assertEqual(evidence.read_bytes(), damaged)
            self.assertEqual(hashlib.sha256(damaged).hexdigest(), result["evidence_fingerprint"])
            self.assertEqual(store.snapshot()["sets"][0]["name"], sample_set()["name"])


