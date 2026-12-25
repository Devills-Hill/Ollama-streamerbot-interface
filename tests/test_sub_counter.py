"""Regression coverage for canonical application-owned sub-counter scopes."""
import json
import tempfile
import unittest
from pathlib import Path

from sub_counter import SubCounterStore


class SubCounterScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "sub-counters.json"
        self.store = SubCounterStore(self.path)

    def test_scope_must_be_canonical_and_unicode_scalar_text(self):
        invalid = (" channel", "channel ", "channel\\n", "channel\\x7f",
                   "channel\\ud800", "", "  ")
        for channel_id in invalid:
            with self.subTest(channel_id=repr(channel_id)):
                with self.assertRaises(ValueError):
                    self.store.get(channel_id)

    def test_scope_requires_exact_builtin_string(self):
        class StringSubclass(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("overridden strip must never execute")
        with self.assertRaises(ValueError):
            self.store.get(StringSubclass("channel"))

    def test_valid_scope_is_preserved_exactly_across_operations(self):
        self.assertEqual(self.store.set_count("channel-123", 4)["count"], 4)
        self.assertEqual(self.store.increment("channel-123", 2)["count"], 6)
        self.assertEqual(self.store.export_channel("channel-123")["channel_id"], "channel-123")
        self.assertEqual(self.store.get("channel-123")["count"], 6)

    def test_persisted_noncanonical_channel_key_fails_closed(self):
        self.path.write_text(json.dumps({
            "schema_version": 1,
            "channels": {
                " channel-123": {"count": 1, "rollover": 0, "rollover_count": 0}
            },
        }), encoding="utf-8")
        self.path.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "channel identity"):
            self.store.get("channel-123")

    def test_rollover_allows_intermediate_total_above_storage_limit(self):
        from sub_counter import MAX_COUNTER

        self.store.set_count("channel-123", MAX_COUNTER)
        result = self.store.increment(
            "channel-123", MAX_COUNTER, rollover_at=2_000_000_000
        )
        self.assertEqual(result["count"], (2 * MAX_COUNTER) % 2_000_000_000)
        self.assertEqual(result["rollover"], result["count"])
        self.assertEqual(result["rollover_count"], 1)

    def test_non_rollover_increment_still_rejects_storage_overflow(self):
        from sub_counter import MAX_COUNTER

        self.store.set_count("channel-123", MAX_COUNTER)
        with self.assertRaisesRegex(ValueError, "supported maximum"):
            self.store.increment("channel-123", 1)
        self.assertEqual(self.store.get("channel-123")["count"], MAX_COUNTER)


if __name__ == "__main__":
    unittest.main()
