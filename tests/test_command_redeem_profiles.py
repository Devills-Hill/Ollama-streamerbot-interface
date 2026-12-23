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

    def test_retry_reuses_persisted_value_for_same_event(self):
        profile = self.profile()
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            with patch("command_redeem_profiles.secrets.randbelow", return_value=7) as roll:
                first = store.values_for_event(profile, "provider-event-123")
                second = store.values_for_event(profile, "provider-event-123")
            self.assertEqual(first, second)
            roll.assert_called_once()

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

    def test_template_accepts_only_allowlisted_context_and_rng_placeholders(self):
        result = render_template("Hi {user}, result={random.length}", {"user": "viewer"},
                                 {"length": 12})
        self.assertEqual(result, "Hi viewer, result=12")
        with self.assertRaises(ValueError):
            render_template("{unknown}", {}, {})


if __name__ == "__main__":
    unittest.main()
