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

    def test_temporary_user_values_do_not_modify_persisted_user_values(self):
        self.store.set("mode", "saved", scope="user", user_identity=self.user_a)
        self.store.set("mode", "temporary", scope="user", persisted=False, user_identity=self.user_a)
        self.assertEqual(self.store.get("mode", scope="user", user_identity=self.user_a), (True, "saved"))
        self.assertEqual(self.store.get("mode", scope="user", persisted=False, user_identity=self.user_a), (True, "temporary"))


if __name__ == "__main__":
    unittest.main()
