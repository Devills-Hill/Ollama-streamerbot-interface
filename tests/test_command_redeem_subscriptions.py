"""Tests for safe native command subscription planning."""
import unittest

from command_redeem_subscriptions import plan_native_command_subscriptions


class CommandSubscriptionPlannerTests(unittest.TestCase):
    def setUp(self):
        self.current = {"Twitch": ["ChatMessage", "StreamOnline"]}
        self.catalog = {"Command": ["Triggered", "Cooldown"]}

    def test_no_enabled_command_profiles_preserves_subscriptions(self):
        self.assertEqual(plan_native_command_subscriptions(
            self.current, [{"kind": "command", "enabled": False}], self.catalog),
            self.current)

    def test_enabled_command_adds_only_verified_triggered_event(self):
        result = plan_native_command_subscriptions(
            self.current, [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
            self.catalog)
        self.assertEqual(result["Twitch"], self.current["Twitch"])
        self.assertEqual(result["Command"], ["Triggered"])

    def test_existing_subscription_is_not_duplicated(self):
        current = {"command": ["triggered", "Cooldown"]}
        result = plan_native_command_subscriptions(
            current, [{"kind": "command", "enabled": True, "mode": "ai_prompt"}],
            self.catalog)
        self.assertEqual(result["command"], ["triggered", "Cooldown"])

    def test_observe_only_does_not_enable_subscription(self):
        self.assertEqual(plan_native_command_subscriptions(
            self.current, [{"kind": "command", "enabled": True, "mode": "observe_only"}],
            self.catalog), self.current)

    def test_missing_event_catalog_entry_fails_closed(self):
        with self.assertRaises(ValueError):
            plan_native_command_subscriptions(
                self.current, [{"kind": "command", "enabled": True, "mode": "fixed_template"}],
                {"Command": ["Cooldown"]})

    def test_malformed_current_settings_rejected(self):
        with self.assertRaises(ValueError):
            plan_native_command_subscriptions(
                {"Twitch": "ChatMessage"},
                [{"kind": "command", "enabled": True}], self.catalog)

    def test_does_not_add_redeem_subscriptions(self):
        result = plan_native_command_subscriptions(
            self.current, [{"kind": "redeem", "enabled": True, "mode": "fixed_template"}],
            self.catalog)
        self.assertEqual(result, self.current)


if __name__ == "__main__":
    unittest.main()
