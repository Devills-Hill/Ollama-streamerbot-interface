import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from queue_policy_store import QueuePolicyStore

class QueuePolicyStoreTests(unittest.TestCase):
    def test_round_trip_and_replace_queue_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            store=QueuePolicyStore(Path(directory)/"policies.json")
            first={"id":"default","capacity":100,"workers":8,"action_capacity_percent":30,"action_worker_percent":60}
            store.save(first)
            second={"id":"alerts","capacity":50,"workers":4,"action_capacity_percent":20,"action_worker_percent":40}
            snapshot=store.save(second)
            self.assertEqual(len(snapshot["queues"]),2)
            self.assertEqual(store.snapshot(),snapshot)
            first["action_capacity_percent"]=35
            store.save(first)
            self.assertEqual(store.snapshot()["queues"][0]["action_capacity_percent"],35)

    def test_replace_all_atomically_replaces_complete_policy_set(self):
        with tempfile.TemporaryDirectory() as directory:
            store=QueuePolicyStore(Path(directory)/"policies.json")
            original={"id":"default","capacity":100,"workers":4,"action_capacity_percent":25,"action_worker_percent":50}
            store.save(original)
            replacement={"id":"alerts","capacity":40,"workers":2,"action_capacity_percent":30,"action_worker_percent":60}
            result=store.replace_all([replacement])
            self.assertEqual(result,{"schema_version":1,"queues":[replacement]})
            self.assertEqual(store.snapshot(),result)

    def test_replace_all_rejects_invalid_batch_without_changing_saved_policies(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"policies.json"
            store=QueuePolicyStore(path)
            original={"id":"default","capacity":100,"workers":4,"action_capacity_percent":25,"action_worker_percent":50}
            store.save(original)
            before=path.read_bytes()
            invalid={"id":"alerts","capacity":40,"workers":2,"action_capacity_percent":True,"action_worker_percent":60}
            with self.assertRaises(ValueError):
                store.replace_all([invalid])
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(store.snapshot()["queues"],[original])

    def test_replace_all_failed_atomic_replace_preserves_previous_document(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"policies.json"
            store=QueuePolicyStore(path)
            original={"id":"default","capacity":100,"workers":4,"action_capacity_percent":25,"action_worker_percent":50}
            store.save(original)
            before=path.read_bytes()
            with patch("queue_policy_store.os.replace",side_effect=OSError("simulated replace failure")):
                with self.assertRaises(OSError):
                    store.replace_all([])
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(store.snapshot()["queues"],[original])

    def test_rejects_boolean_and_out_of_range_values(self):
        with tempfile.TemporaryDirectory() as directory:
            store=QueuePolicyStore(Path(directory)/"policies.json")
            for value in (True,0,101,"25"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    store.save({"id":"default","capacity":100,"workers":8,"action_capacity_percent":value,"action_worker_percent":50})

    def test_reset_atomically_replaces_invalid_policy_with_empty_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"policies.json"
            path.write_text("{invalid")
            path.chmod(0o600)
            store=QueuePolicyStore(path)
            self.assertEqual(store.reset(), {"schema_version":1,"queues":[]})
            self.assertEqual(store.snapshot(), {"schema_version":1,"queues":[]})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_failed_atomic_replace_preserves_previous_policy_document(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"policies.json"
            store=QueuePolicyStore(path)
            original={"id":"default","capacity":100,"workers":4,"action_capacity_percent":25,"action_worker_percent":50}
            store.save(original)
            before=path.read_bytes()
            updated=dict(original, action_capacity_percent=40)
            with patch("queue_policy_store.os.replace", side_effect=OSError("simulated replace failure")):
                with self.assertRaises(OSError):
                    store.save(updated)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(store.snapshot()["queues"], [original])

    def test_rejects_symlink_and_permissive_policy_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); target=root/"target"; target.write_text('{"schema_version":1,"queues":[]}')
            link=root/"policies.json"; link.symlink_to(target)
            with self.assertRaises(OSError):
                QueuePolicyStore(link).snapshot()
            link.unlink()
            link.write_text('{"schema_version":1,"queues":[]}')
            link.chmod(0o644)
            with self.assertRaises(ValueError):
                QueuePolicyStore(link).snapshot()

if __name__=="__main__":
    unittest.main()
