from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

from action_global_variables import GlobalVariableStore


class GlobalVariableStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "action_global_variables.json"
        self.store = GlobalVariableStore(self.path)
        self.user_a = {"platform": "twitch", "account_id": "broadcaster-a", "actor_id": "viewer-1"}
        self.user_b = {"platform": "twitch", "account_id": "broadcaster-b", "actor_id": "viewer-1"}

    def tearDown(self):
        self.temp.cleanup()

    def test_store_creates_private_dedicated_parent_directory(self):
        nested = self.path.parent / "private" / "globals.json"
        store = GlobalVariableStore(nested)
        store.set("created", True)
        self.assertEqual(store.get("created"), (True, True))
        if __import__("os").name == "posix":
            self.assertEqual(nested.parent.stat().st_mode & 0o777, 0o700)

    def test_persisted_application_value_survives_new_store_instance(self):
        self.store.set("counter", 3)
        self.assertEqual(GlobalVariableStore(self.path).get("counter"), (True, 3))

    def test_user_globals_are_isolated_by_platform_account_and_actor(self):
        self.store.set("points", 50, scope="user", user_identity=self.user_a)
        self.store.set("points", 12, scope="user", user_identity=self.user_b)
        self.assertEqual(self.store.get("points", scope="user", user_identity=self.user_a), (True, 50))
        self.assertEqual(self.store.get("points", scope="user", user_identity=self.user_b), (True, 12))

    def test_user_scope_fails_closed_without_stable_identity(self):
        with self.assertRaises(ValueError):
            self.store.set("points", 1, scope="user", user_identity={"platform": "twitch", "account_id": "channel"})
        with self.assertRaises(ValueError):
            self.store.get("points", scope="user")

    def test_ephemeral_values_are_not_persisted_and_clear_separately(self):
        self.store.set("temporary", "app", persisted=False)
        self.store.set("temporary", "user", scope="user", persisted=False, user_identity=self.user_a)
        self.assertEqual(self.store.clear_non_persisted_globals(), 1)
        self.assertEqual(self.store.get("temporary", persisted=False), (False, None))
        self.assertEqual(self.store.get("temporary", scope="user", persisted=False, user_identity=self.user_a), (True, "user"))
        self.assertEqual(self.store.clear_non_persisted_user_globals(), 1)
        restarted = GlobalVariableStore(self.path)
        self.assertEqual(restarted.get("temporary", persisted=False), (False, None))
        self.assertEqual(restarted.get("temporary", scope="user", persisted=False, user_identity=self.user_a), (False, None))

    def test_get_can_atomically_create_default(self):
        self.assertEqual(self.store.get("created", create_if_missing=True, default_value={"count": 0}), (True, {"count": 0}))
        self.assertEqual(GlobalVariableStore(self.path).get("created"), (True, {"count": 0}))

    def test_increment_and_decrement_are_atomic_across_store_instances(self):
        stores = [GlobalVariableStore(self.path) for _ in range(4)]
        errors = []
        def update(store):
            try:
                for _ in range(40):
                    store.set("counter", 1, mode="increment")
            except BaseException as exc:
                errors.append(type(exc).__name__)
        threads = [threading.Thread(target=update, args=(store,)) for store in stores]
        for thread in threads: thread.start()
        for thread in threads: thread.join(5)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        self.assertEqual(self.store.get("counter"), (True, 160))
        self.assertEqual(self.store.set("counter", 2, mode="decrement"), 158)

    def test_invalid_non_finite_and_oversized_values_are_rejected(self):
        for value in (float("nan"), float("inf"), 10 ** 10000):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError):
                    self.store.set("bad", value)
        with self.assertRaises(ValueError):
            self.store.set("large", "x" * 40000)


    def test_action_service_executors_share_store_and_write_execution_variables(self):
        from action_definitions import ActionDefinitionStore
        from action_execution import ExecutionContext
        from action_history import ActionExecutionHistoryStore
        from action_service import NativeActionService

        service = NativeActionService(
            ActionDefinitionStore(self.path.parent / "actions.json"),
            ActionExecutionHistoryStore(self.path.parent / "history.json"),
            global_variable_store=self.store,
        )
        try:
            context = ExecutionContext(arguments={
                "platform": "twitch", "account_id": "broadcaster-a", "actor_id": "viewer-1"
            })
            cancel = threading.Event()
            set_result = service.executors.get("global.set")(
                {"name": "score", "scope": "user", "persisted": True, "mode": "increment", "value": 4},
                context, cancel)
            self.assertIsNone(set_result)
            get_result = service.executors.get("global.get")(
                {"name": "score", "scope": "user", "persisted": True,
                 "variable_name": "scoreValue", "found_variable": "scoreFound"},
                context, cancel)
            self.assertIsNone(get_result)
            self.assertEqual(context.variables.lookup("scoreValue").value, 4)
            self.assertIs(context.variables.lookup("scoreFound").value, True)
        finally:
            service.shutdown(wait=True)

    def test_action_definition_schema_accepts_global_operations_and_rejects_bad_types(self):
        from action_definitions import validate_action_definition

        def definition(kind, config):
            return {"id": "global-action", "name": "Global action", "enabled": True,
                    "options": {"enabled": True}, "triggers": [],
                    "subactions": [{"id": "global-step", "type": kind, "enabled": True, "config": config}]}
        valid = definition("global.get", {"name": "counter", "variable_name": "result",
                          "scope": "user", "persisted": True, "create_if_missing": True, "default_value": 0})
        self.assertEqual(validate_action_definition(valid)["subactions"][0]["type"], "global.get")
        for kind, config in (("global.get", {"name": "x", "variable_name": "y", "scope": []}),
                             ("global.set", {"name": "x", "scope": {}, "mode": "set", "value": 1}),
                             ("global.set", {"name": "x", "mode": "increment", "value": True})):
            with self.subTest(kind=kind, config=config):
                with self.assertRaises(ValueError):
                    validate_action_definition(definition(kind, config))
        for kind in ("global.clear_non_persisted", "global.clear_non_persisted_user"):
            self.assertEqual(validate_action_definition(definition(kind, {}))["subactions"][0]["type"], kind)

    def test_temporary_user_values_do_not_modify_persisted_user_values(self):
        self.store.set("mode", "saved", scope="user", user_identity=self.user_a)
        self.store.set("mode", "temporary", scope="user", persisted=False, user_identity=self.user_a)
        self.assertEqual(self.store.get("mode", scope="user", user_identity=self.user_a), (True, "saved"))
        self.assertEqual(self.store.get("mode", scope="user", persisted=False, user_identity=self.user_a), (True, "temporary"))


if __name__ == "__main__":
    unittest.main()
