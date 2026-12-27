from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from action_execution import (
    ActionExecutionEngine, ActionExecutionStatus, StepExecutionOutcome,
    SubActionExecutorRegistry,
)
from action_history import ActionExecutionHistoryStore


def make_result(status="completed"):
    registry = SubActionExecutorRegistry()
    registry.register("ok", lambda config, context, cancel: None)
    engine = ActionExecutionEngine(registry)
    return engine.execute({
        "id": "action-123", "enabled": True, "options": {"enabled": True},
        "subactions": [{"id": "step-1", "type": "ok", "enabled": True, "config": {}}],
    })


class ActionExecutionHistoryStoreTests(unittest.TestCase):
    def test_append_and_snapshot_return_newest_first_with_timestamps(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionExecutionHistoryStore(Path(directory) / "history.json")
            first = store.append(make_result())
            second = store.append(make_result())
            snapshot = store.snapshot()
            self.assertEqual(snapshot["retained"], 2)
            self.assertEqual([r["id"] for r in snapshot["records"]], [second["id"], first["id"]])
            self.assertTrue(snapshot["records"][0]["started_at"].endswith("Z"))
            self.assertEqual(snapshot["records"][0]["steps"][0]["status"], "completed")

    def test_retention_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionExecutionHistoryStore(Path(directory) / "history.json", max_records=2)
            for _ in range(3):
                store.append(make_result())
            snapshot = store.snapshot()
            self.assertEqual(snapshot["retained"], 2)
            self.assertEqual(len(snapshot["records"]), 2)

    def test_history_does_not_persist_execution_context_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = ActionExecutionHistoryStore(path)
            store.append(make_result())
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("access_token", raw)
            self.assertNotIn("viewer_secret", raw)

    def test_clear_requires_current_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionExecutionHistoryStore(Path(directory) / "history.json")
            store.append(make_result())
            with self.assertRaises(RuntimeError):
                store.clear(expected_revision=0)
            revision = store.snapshot()["revision"]
            self.assertEqual(store.clear(expected_revision=revision), revision + 1)
            self.assertEqual(store.snapshot()["retained"], 0)

    def test_corrupt_or_oversized_history_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text('{"schema_version":99,"revision":0,"records":[]}', encoding="utf-8")
            store = ActionExecutionHistoryStore(path)
            with self.assertRaises(ValueError):
                store.snapshot()
            with self.assertRaises(ValueError):
                store.snapshot(limit=0)

    def test_append_fails_closed_when_revision_is_exhausted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 2**63 - 1, "records": [],
            }), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            store = ActionExecutionHistoryStore(path)
            with self.assertRaises(OSError):
                store.append(make_result())
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(after["revision"], 2**63 - 1)
            self.assertEqual(after["records"], [])

    def test_clear_fails_closed_when_revision_is_exhausted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            record = {"id": "retained-record"}
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 2**63 - 1, "records": [record],
            }), encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            store = ActionExecutionHistoryStore(path)
            with self.assertRaises(OSError):
                store.clear(expected_revision=2**63 - 1)
            after = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(after["revision"], 2**63 - 1)
            self.assertEqual(after["records"], [record])

    def test_result_type_is_required(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionExecutionHistoryStore(Path(directory) / "history.json")
            with self.assertRaises(ValueError):
                store.append({"action_id": "not-a-result"})


    def test_storage_health_is_read_only_and_reports_uninitialized_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "history.json"
            store = ActionExecutionHistoryStore(path)
            before = path.parent.exists()
            health = store.storage_health()
            self.assertEqual(health, {"status": "not_initialized", "category": None})
            self.assertEqual(path.parent.exists(), before)

    def test_storage_health_reports_healthy_after_append(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            store = ActionExecutionHistoryStore(path)
            store.append(make_result())
            self.assertEqual(store.storage_health()["status"], "healthy")

    def test_storage_health_reports_corrupt_document_without_exposing_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text("{broken", encoding="utf-8")
            if os.name == "posix":
                path.chmod(0o600)
            store = ActionExecutionHistoryStore(path)
            health = store.storage_health()
            self.assertEqual(health["status"], "degraded")
            self.assertEqual(health["category"], "invalid_or_unreadable")
            self.assertNotIn(str(path), json.dumps(health))

    def test_storage_health_rejects_symlinked_history_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.json"
            target.write_text('{"schema_version":1,"revision":0,"records":[]}', encoding="utf-8")
            link = root / "history.json"
            link.symlink_to(target)
            health = ActionExecutionHistoryStore(link).storage_health()
            self.assertEqual(health, {"status": "degraded", "category": "unsafe_file"})



if __name__ == "__main__":
    unittest.main()
