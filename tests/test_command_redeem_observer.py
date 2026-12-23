"""Tests for the native command no-output observation boundary."""
import unittest

from command_redeem_observer import observe_command_event


class CommandEventObserverTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [{"name": "hello", "id": "provider-1"}]
        self.profile = {
            "kind": "command", "id": "streamerbot:command:provider-1",
            "display_name": "hello", "enabled": True, "mode": "fixed_template",
        }

    def test_valid_event_matches_provider_id_profile_without_output(self):
        result = observe_command_event(
            {"command": "HELLO", "message": "viewer text", "user": None},
            self.catalog, [self.profile])
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["profile_id"], self.profile["id"])
        self.assertTrue(result["enabled"])
        self.assertFalse(result["output_performed"])
        self.assertEqual(result["delivery_identity"], "unverified")
        self.assertNotIn("viewer text", repr(result))

    def test_missing_command_label_fails_closed(self):
        self.assertEqual(observe_command_event({}, self.catalog, [self.profile])["status"],
                         "missing_command_label")

    def test_ambiguous_catalog_does_not_match(self):
        result = observe_command_event(
            {"command": "hello"}, self.catalog + [{"name": "hello", "id": "provider-2"}],
            [self.profile])
        self.assertEqual(result["status"], "unmatched_or_ambiguous")

    def test_unknown_command_does_not_match(self):
        self.assertEqual(observe_command_event(
            {"command": "unknown"}, self.catalog, [self.profile])["status"],
            "unmatched_or_ambiguous")

    def test_malformed_event_is_rejected(self):
        self.assertEqual(observe_command_event(
            {"command": "hello", "unexpected": "field"}, self.catalog, [self.profile])["status"],
            "invalid_event_or_catalog")

    def test_disabled_profile_can_be_observed_but_not_activated(self):
        disabled = dict(self.profile, enabled=False)
        result = observe_command_event({"command": "hello"}, self.catalog, [disabled])
        self.assertEqual(result["status"], "matched")
        self.assertFalse(result["enabled"])
        self.assertFalse(result["output_performed"])


if __name__ == "__main__":
    unittest.main()
