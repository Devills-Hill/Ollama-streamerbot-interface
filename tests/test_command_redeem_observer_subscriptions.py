"""Regression tests for native command event observation and subscription planning."""
import unittest

from command_redeem_observer import observe_command_event
from command_redeem_subscriptions import plan_native_command_subscriptions


class CommandObserverTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [{"id": "42", "name": "!hello"}]
        self.profiles = [{"kind": "command", "id": "streamerbot:command:42",
                          "display_name": "!hello", "enabled": True}]

    def test_matched_event_returns_bounded_metadata_only(self):
        result = observe_command_event(
            {"command": "!hello", "message": "secret viewer text"}, self.catalog, self.profiles)
        self.assertEqual(result["status"], "matched")
        self.assertTrue(result["enabled"])
        self.assertNotIn("secret viewer text", str(result))

    def test_malformed_and_unavailable_inputs_fail_closed(self):
        self.assertEqual(observe_command_event({}, None, self.profiles)["status"], "catalog_unavailable")
        self.assertEqual(observe_command_event({"unexpected": 1}, self.catalog, self.profiles)["status"],
                         "malformed_event_or_catalog")
        self.assertEqual(observe_command_event({}, self.catalog, None)["status"], "invalid_profiles")

    def test_ambiguous_and_unknown_commands_do_not_match(self):
        self.assertEqual(observe_command_event({"command": "!nope"}, self.catalog, self.profiles)["status"],
                         "unmatched_or_ambiguous")
        duplicate = self.profiles + [{"kind": "command", "id": "other", "display_name": "!hello"}]
        self.assertEqual(observe_command_event({"command": "!hello"}, self.catalog, duplicate)["status"],
                         "unmatched_or_ambiguous")


class CommandSubscriptionPlannerTests(unittest.TestCase):
    def setUp(self):
        self.configured = {"Twitch": ["ChatMessage"], "General": ["Custom"]}
        self.catalog = {"Command": ["Triggered", "Removed"], "Twitch": [{"name": "ChatMessage"}]}

    def test_adds_only_verified_command_event_and_preserves_existing(self):
        profiles = [{"kind": "command", "enabled": True, "mode": "fixed_template"}]
        result = plan_native_command_subscriptions(self.configured, profiles, self.catalog)
        self.assertEqual(result["Twitch"], ["ChatMessage"])
        self.assertEqual(result["General"], ["Custom"])
        self.assertEqual(result["Command"], ["Triggered"])

    def test_no_enabled_or_observe_only_profile_does_not_subscribe(self):
        for profile in [
            {"kind": "command", "enabled": False, "mode": "fixed_template"},
            {"kind": "command", "enabled": True, "mode": "observe_only"},
            {"kind": "redeem", "enabled": True, "mode": "fixed_template"},
        ]:
            self.assertEqual(plan_native_command_subscriptions(self.configured, [profile], self.catalog),
                             self.configured)

    def test_unknown_or_missing_mode_does_not_subscribe(self):
        for profile in [
            {"kind": "command", "enabled": True, "mode": "unknown"},
            {"kind": "command", "enabled": True},
        ]:
            self.assertEqual(
                plan_native_command_subscriptions(self.configured, [profile], self.catalog),
                self.configured,
            )

    def test_missing_or_malformed_catalog_fails_closed(self):
        profile = [{"kind": "command", "enabled": True, "mode": "ai_prompt"}]
        self.assertEqual(plan_native_command_subscriptions(self.configured, profile, None), self.configured)
        self.assertEqual(plan_native_command_subscriptions(self.configured, profile,
                                                            {"Twitch": ["ChatMessage"]}), self.configured)

    def test_supports_documented_event_descriptor_and_case_insensitive_category(self):
        profile = [{"kind": "command", "enabled": True, "mode": "ai_prompt"}]
        catalog = {"cOmMaNd": [{"name": "tRiGgErEd"}]}
        self.assertEqual(plan_native_command_subscriptions({}, profile, catalog),
                         {"Command": ["Triggered"]})

    def test_does_not_duplicate_existing_event(self):
        profile = [{"kind": "command", "enabled": True, "mode": "ai_prompt"}]
        configured = {"command": ["triggered"]}
        self.assertEqual(plan_native_command_subscriptions(configured, profile, self.catalog), configured)


    def test_uses_persisted_profile_schema_mode_field(self):
        # This is the actual normalized ProfileStore shape, not the old
        # reaction_mode alias used by the initial planner tests.
        profiles = [{
            "schema_version": 1, "id": "streamerbot:command:42",
            "kind": "command", "display_name": "!hello", "enabled": True,
            "mode": "fixed_template", "template": "Hello!",
            "random_values": [],
        }]
        self.assertEqual(
            plan_native_command_subscriptions(self.configured, profiles, self.catalog)["Command"],
            ["Triggered"],
        )

    def test_disabled_profile_does_not_retain_stale_native_subscription(self):
        # The planner receives the configured baseline, not the previously
        # negotiated live subscription set. A stale live Command entry must
        # therefore not be copied forward when the profile is disabled.
        configured = {"Twitch": ["ChatMessage"]}
        profiles = [{"kind": "command", "enabled": False, "mode": "fixed_template"}]
        planned = plan_native_command_subscriptions(configured, profiles, self.catalog)
        self.assertEqual(planned, configured)
        self.assertNotIn("Command", planned)

    def test_observe_only_profile_does_not_activate_native_subscription(self):
        configured = {"Twitch": ["ChatMessage"]}
        profiles = [{"kind": "command", "enabled": True, "mode": "observe_only"}]
        self.assertEqual(
            plan_native_command_subscriptions(configured, profiles, self.catalog),
            configured,
        )

    def test_invalid_configured_shape_rejected(self):
        with self.assertRaises(ValueError):
            plan_native_command_subscriptions({"Twitch": "ChatMessage"}, [], self.catalog)


if __name__ == "__main__":
    unittest.main()
