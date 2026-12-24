"""Tests for native command/redeem profile validation and response RNG."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from command_redeem_profiles import (
    EventRollStore, generate_random_values, render_template,
    validate_profile, validate_rng_sources,
)


class CommandRedeemProfileTests(unittest.TestCase):
    def profile(self, **changes):
        value = {"id": "twitch:command:pp", "kind": "command", "display_name": "!pp",
                 "mode": "fixed_template", "template": "{user}: {random.length} cm",
                 "random_values": [{"name": "length", "minimum": 1, "maximum": 30}]}
        value.update(changes)
        return validate_profile(value)

    def test_profiles_default_to_disabled_and_observe_only(self):
        profile = validate_profile({"id": "twitch:redeem:reward-1", "kind": "redeem",
                                    "display_name": "Mystery reward"})
        self.assertFalse(profile["enabled"])
        self.assertEqual(profile["mode"], "observe_only")

    def test_rng_integer_bounds_are_inclusive_and_unbiased_source_is_used(self):
        sources = [{"name": "roll", "minimum": 2, "maximum": 4}]
        with patch("command_redeem_profiles.secrets.randbelow", return_value=2) as randbelow:
            self.assertEqual(generate_random_values(sources), {"roll": 4})
            randbelow.assert_called_once_with(3)

    def test_decimal_precision_and_formatting(self):
        sources = [{"name": "score", "minimum": 1.2, "maximum": 1.8,
                    "type": "decimal", "precision": 1}]
        with patch("command_redeem_profiles.secrets.randbelow", return_value=3):
            self.assertEqual(generate_random_values(sources), {"score": 1.5})

    def test_multiple_named_random_values(self):
        sources = [{"name": "a", "minimum": 0, "maximum": 1},
                   {"name": "b", "minimum": 10, "maximum": 20}]
        with patch("command_redeem_profiles.secrets.randbelow", side_effect=[0, 10]):
            self.assertEqual(generate_random_values(sources), {"a": 0, "b": 20})

    def test_invalid_ranges_names_precision_and_duplicate_names_rejected(self):
        cases = [
            [{"name": "x", "minimum": 2, "maximum": 1}],
            [{"name": "1bad", "minimum": 0, "maximum": 1}],
            [{"name": "x", "minimum": 0, "maximum": 1, "type": "decimal", "precision": 99}],
            [{"name": "x", "minimum": 0, "maximum": 1}, {"name": "X", "minimum": 0, "maximum": 1}],
        ]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rng_sources(value)

    def test_decimal_bounds_must_match_configured_precision(self):
        with self.assertRaisesRegex(ValueError, "representable"):
            validate_rng_sources([{
                "name": "score", "minimum": 1.23, "maximum": 2.0,
                "type": "decimal", "precision": 1,
            }])

    def test_retry_reuses_persisted_value_for_same_event(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", return_value=7) as roll:
                first = store.values_for_event(profile, "provider-event-123")
                second = store.values_for_event(profile, "provider-event-123")
            self.assertEqual(first, second)
            roll.assert_called_once()

    def test_retry_rejects_corrupted_or_out_of_range_cached_values(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            key = "command:" + profile["id"] + ":provider-event"
            for invalid in ({"length": True}, {"length": 999}, {"unexpected": 4}, []):
                path.write_text(__import__("json").dumps({key: invalid}), encoding="utf-8")
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    store.values_for_event(profile, "provider-event")

    def test_retry_rejects_cached_values_with_wrong_decimal_precision(self):
        profile = self.profile(random_values=[{
            "name": "score", "minimum": 1.0, "maximum": 2.0,
            "type": "decimal", "precision": 1,
        }])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rolls.json"
            store = EventRollStore(path)
            key = "command:" + profile["id"] + ":event-decimal"
            path.write_text(__import__("json").dumps({key: {"score": 1.23}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                store.values_for_event(profile, "event-decimal")

    def test_distinct_events_get_fresh_rolls(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", side_effect=[1, 2]):
                self.assertNotEqual(store.values_for_event(profile, "event-1"),
                                    store.values_for_event(profile, "event-2"))

    def test_preview_rerolls_without_persisting_or_sending(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", side_effect=[1, 2]):
                first = store.values_for_event(profile, "preview", preview=True)
                second = store.values_for_event(profile, "preview", preview=True)
            self.assertNotEqual(first, second)
            self.assertFalse((Path(directory) / "rolls.json").exists())

    def test_profile_store_rejects_oversized_document_before_json_parse(self):
        from command_redeem_profiles import MAX_PROFILE_DOCUMENT_BYTES, ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_bytes(b" " * (MAX_PROFILE_DOCUMENT_BYTES + 1))
            store = ProfileStore(path)
            with self.assertRaisesRegex(ValueError, "size limit"):
                store.snapshot()

    def test_profile_store_saves_with_revision_and_rejects_stale_editor(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            first = store.save(self.profile(), 0)
            self.assertEqual(first["revision"], 1)
            with self.assertRaises(RuntimeError):
                store.save(self.profile(display_name="stale edit"), 0)
            self.assertEqual(store.snapshot()["profiles"][0]["display_name"], "!pp")

    def test_profile_store_deletes_only_local_profile_and_checks_revision(self):
        from command_redeem_profiles import ProfileStore
        with tempfile.TemporaryDirectory() as directory:
            store = ProfileStore(Path(directory) / "profiles.json")
            saved = store.save(self.profile(), 0)
            deleted = store.delete("command", "twitch:command:pp", saved["revision"])
            self.assertEqual(deleted["profiles"], [])
            self.assertEqual(deleted["revision"], 2)

    def test_template_accepts_only_allowlisted_context_and_rng_placeholders(self):
        result = render_template("Hi {user}, result={random.length}", {"user": "viewer"},
                                 {"length": 12})
        self.assertEqual(result, "Hi viewer, result=12")
        with self.assertRaises(ValueError):
            render_template("{unknown}", {}, {})

    def test_template_rejects_non_finite_or_unbounded_random_values(self):
        for value in (float("nan"), float("inf"), float("-inf"), 1_000_000_001):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render_template("{random.roll}", {}, {"roll": value})

    def test_template_rejects_non_scalar_or_non_finite_context_values(self):
        for value in ({"nested": "object"}, ["list"], float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                render_template("{user}", {"user": value}, {})

    def test_builtin_profiles_require_allowlisted_handler(self):
        base = {"id": "twitch:123:command:greet", "kind": "command",
                "display_name": "!greet", "mode": "built_in"}
        with self.assertRaises(ValueError):
            validate_profile(base)
        with self.assertRaises(ValueError):
            validate_profile({**base, "handler": "arbitrary.python"})
        self.assertEqual(validate_profile({**base, "handler": "greet_user"})["handler"],
                         "greet_user")


if __name__ == "__main__":
    unittest.main()
