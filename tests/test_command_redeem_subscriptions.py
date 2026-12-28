"""Tests for opt-in native command subscription planning."""
import unittest

from command_redeem_subscriptions import plan_native_command_subscriptions


class CommandSubscriptionPlannerTests(unittest.TestCase):
    def setUp(self):
        self.configured = {"Twitch": ["ChatMessage", "StreamOnline"]}
        self.catalog = {"Command": [{"name": "Triggered"}, {"name": "Cooldown"}]}

    def test_no_enabled_command_profiles_preserves_subscriptions(self):
        self.assertEqual(
            plan_native_command_subscriptions(
                self.configured, [{"kind": "command", "enabled": False}], self.catalog
            ),
            self.configured,
        )

    def test_enabled_command_adds_only_verified_triggered_event(self):
        result = plan_native_command_subscriptions(
            self.configured,
            [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
            self.catalog,
        )
        self.assertEqual(result["Twitch"], self.configured["Twitch"])
        self.assertEqual(result["Command"], ["Triggered"])

    def test_live_catalog_gates_subscription_to_existing_profile_identity(self):
        profile = {"kind": "command", "id": "streamerbot:command:cmd-1",
                   "enabled": True, "mode": "fixed_template", "template": "Hi {user}"}
        commands = [{"id": "cmd-1", "name": "!hello"}]
        self.assertEqual(
            plan_native_command_subscriptions(self.configured, [profile], self.catalog, commands)["Command"],
            ["Triggered"],
        )
        self.assertEqual(
            plan_native_command_subscriptions(self.configured, [profile], self.catalog,
                                              [{"id": "cmd-2", "name": "!other"}]),
            self.configured,
        )

    def test_invalid_saved_profile_does_not_enable_native_subscription(self):
        invalid = {"kind": "command", "id": "streamerbot:command:cmd-1",
                   "enabled": True, "mode": "fixed_template", "template": ""}
        commands = [{"id": "cmd-1", "name": "!hello"}]
        self.assertEqual(
            plan_native_command_subscriptions(
                self.configured, [invalid], self.catalog, commands
            ),
            self.configured,
        )

    def test_live_catalog_profile_identity_is_not_overridden_by_name_fallback(self):
        profile = {"kind": "command", "id": "streamerbot:command:other-id",
                   "display_name": "!hello", "enabled": True,
                   "mode": "fixed_template", "template": "Hi"}
        commands = [{"id": "cmd-1", "name": "!hello"}]
        self.assertEqual(
            plan_native_command_subscriptions(
                self.configured, [profile], self.catalog, commands
            ),
            self.configured,
        )

    def test_live_catalog_unavailable_or_malformed_fails_closed(self):
        profile = {"kind": "command", "id": "streamerbot:command:cmd-1",
                   "enabled": True, "mode": "fixed_template"}
        for commands in (None, "invalid", [{"id": "bad id", "name": "!hello"}]):
            with self.subTest(commands=commands):
                self.assertEqual(
                    plan_native_command_subscriptions(
                        self.configured, [profile], self.catalog, commands
                    ),
                    self.configured,
                )

    def test_existing_subscription_is_not_duplicated(self):
        configured = {"command": ["triggered", "Cooldown"]}
        result = plan_native_command_subscriptions(
            configured,
            [{"kind": "command", "enabled": True, "mode": "ai_prompt"}],
            self.catalog,
        )
        self.assertEqual(result["command"], ["triggered", "Cooldown"])

    def test_observe_only_or_redeem_profile_does_not_add_subscription(self):
        for profile in (
            {"kind": "command", "enabled": True, "mode": "observe_only"},
            {"kind": "redeem", "enabled": True, "mode": "fixed_template"},
        ):
            with self.subTest(profile=profile):
                self.assertEqual(
                    plan_native_command_subscriptions(self.configured, [profile], self.catalog),
                    self.configured,
                )

    def test_malformed_profile_modes_do_not_crash_subscription_planning(self):
        for mode in ([], {}, {"unexpected": True}, None, 1, True):
            with self.subTest(mode=mode):
                result = plan_native_command_subscriptions(
                    self.configured,
                    [{"kind": "command", "enabled": True, "mode": mode}],
                    self.catalog,
                )
                self.assertEqual(result, self.configured)

    def test_unadvertised_event_does_not_add_subscription(self):
        result = plan_native_command_subscriptions(
            self.configured,
            [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
            {"Command": ["Cooldown"]},
        )
        self.assertEqual(result, self.configured)

    def test_malformed_catalog_fails_closed(self):
        result = plan_native_command_subscriptions(
            self.configured,
            [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
            {"Command": ["Triggered", None]},
        )
        self.assertEqual(result, self.configured)

    def test_malformed_configured_subscriptions_are_rejected(self):
        with self.assertRaises(ValueError):
            plan_native_command_subscriptions(
                {"Twitch": "ChatMessage"},
                [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                self.catalog,
            )

    def test_noncanonical_subscription_names_fail_closed(self):
        for catalog in (
            {"Command": [" Triggered"]},
            {"Command": ["Triggered "]},
            {"Command": ["Triggered\\n"]},
            {" Command": ["Triggered"]},
        ):
            with self.subTest(catalog=catalog):
                self.assertEqual(
                    plan_native_command_subscriptions(
                        self.configured,
                        [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                        catalog,
                    ),
                    self.configured,
                )
        for configured in (
            {"Command ": ["Triggered"]},
            {"Command": ["Triggered\\n"]},
        ):
            with self.subTest(configured=configured):
                with self.assertRaises(ValueError):
                    plan_native_command_subscriptions(configured, [], self.catalog)

    def test_duplicate_configured_categories_are_rejected_case_insensitively(self):
        for configured in (
            {"Command": ["Triggered"], "command": ["Cooldown"]},
            {"Command": ["Triggered", "triggered"]},
        ):
            with self.subTest(configured=configured):
                with self.assertRaises(ValueError):
                    plan_native_command_subscriptions(
                        configured,
                        [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                        self.catalog,
                    )

    def test_case_variant_duplicate_event_categories_fail_closed(self):
        catalog = {
            "Command": [{"name": "Triggered"}],
            "command": [{"name": "Cooldown"}],
        }
        self.assertEqual(
            plan_native_command_subscriptions(
                self.configured,
                [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                catalog,
            ),
            self.configured,
        )

    def test_oversized_catalog_and_configured_subscription_lists_are_bounded(self):
        catalog = {"Command": ["Triggered"] * 1001}
        self.assertEqual(
            plan_native_command_subscriptions(
                self.configured,
                [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                catalog,
            ),
            self.configured,
        )
        with self.assertRaises(ValueError):
            plan_native_command_subscriptions(
                {"Command": ["Triggered"] * 1001}, [], self.catalog
            )

    def test_planner_does_not_mutate_input(self):
        configured = {"Twitch": ["ChatMessage"]}
        snapshot = {"Twitch": ["ChatMessage"]}
        plan_native_command_subscriptions(
            configured,
            [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
            self.catalog,
        )
        self.assertEqual(configured, snapshot)


if __name__ == "__main__":
    unittest.main()
