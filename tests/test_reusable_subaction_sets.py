from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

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


if ( __name__ == "__main__" ):
    unittest.main()
