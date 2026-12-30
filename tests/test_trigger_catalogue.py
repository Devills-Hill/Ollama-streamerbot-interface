from __future__ import annotations

import unittest

from trigger_catalogue import get_trigger_catalogue


class NativeTriggerCatalogueTests(unittest.TestCase):
    def test_catalogue_is_categorized_searchable_and_reports_runtime_status(self):
        items = get_trigger_catalogue()
        by_type = {item["type"]: item for item in items}
        self.assertEqual(len(items), 56)
        self.assertEqual(by_type["channel.shared_chat"]["status"], "supported")
        self.assertEqual(by_type["channel.guest_star"]["status"], "supported_with_moderator_scope")
        self.assertEqual(by_type["channel.chat_settings"]["status"], "supported")
        self.assertEqual(by_type["channel.moderator"]["status"], "supported")
        self.assertEqual(by_type["channel.vip"]["status"], "supported")
        self.assertEqual(by_type["channel.shield_mode"]["status"], "supported")
        self.assertEqual(by_type["channel.suspicious_user"]["status"], "supported_with_moderator_scope")
        self.assertEqual(by_type["channel.unban_request"]["status"], "supported_with_moderator_scope")
        self.assertEqual(by_type["channel.warning"]["status"], "supported_with_moderator_scope")
        self.assertEqual(by_type["channel.shoutout"]["status"], "supported_with_moderator_scope")
        self.assertEqual(by_type["channel.update"]["status"], "supported")
        self.assertEqual(by_type["channel.stream_marker"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["chat.command"]["category"], "Chat")
        self.assertEqual(by_type["channel.raid"]["category"], "Channel")
        self.assertEqual(by_type["channel.cheer"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["channel.hype_train"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["channel.poll"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["channel.prediction"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["channel.goal"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["channel.charity"]["status"], "supported_with_provider_scope")
        self.assertEqual(by_type["twitch.automod.message.hold"]["category"], "Moderation")
        self.assertEqual(by_type["twitch.automod.message.update"]["status"], "supported_with_moderator_scope")
        for trigger_type in ("channel.raid", "channel.ad_break.begin"):
            with self.subTest(trigger_type=trigger_type):
                field_keys = {field["key"] for field in by_type[trigger_type]["fields"]}
                self.assertIn("account_id", field_keys)
        self.assertEqual(by_type["stream.offline"]["status"], "supported_with_safety_gate")
        self.assertEqual(by_type["timer.interval"]["status"], "configuration_only")
        self.assertEqual(by_type["manual"]["status"], "supported")
        self.assertTrue(all(item["description"] and isinstance(item["fields"], list) for item in items))

    def test_catalogue_returns_detached_field_schemas(self):
        first = get_trigger_catalogue()
        first[0]["fields"][0]["label"] = "mutated"
        second = get_trigger_catalogue()
        self.assertNotEqual(second[0]["fields"][0]["label"], "mutated")


if __name__ == "__main__":
    unittest.main()


class GuestStarCatalogueDescriptionTests(unittest.TestCase):
    def test_guest_star_catalogue_describes_only_documented_event_families(self):
        import trigger_catalogue
        entries = trigger_catalogue.get_trigger_catalogue()
        guest_star = next(item for item in entries if item["type"] == "channel.guest_star")
        self.assertIn("settings updates", guest_star["description"])
        self.assertNotIn("session begin, update, end", guest_star["description"])


class TriggerCatalogueTemplateFieldCoverageTests(unittest.TestCase):
    def test_template_fields_are_top_level_for_dashboard_consumption(self):
        for trigger in TRIGGER_CATALOGUE:
            if "template_fields" in trigger:
                self.assertIsInstance(trigger["template_fields"], list)
                self.assertNotIn("template_fields", next(
                    (field for field in trigger.get("fields", []) if field.get("key") == "platform"), {}
                ))

    def test_moderation_rewards_lifecycle_and_runtime_triggers_publish_fields(self):
        by_type = {trigger["type"]: trigger for trigger in TRIGGER_CATALOGUE}
        expected = (
            "twitch.automod.message.hold", "twitch.automod.message.update",
            "channel.stream_marker", "channel.cheer", "channel.raid",
            "channel.chat.notification", "channel.chat.message_moderation",
            "channel.reward_redemption", "channel.reward_redemption_update",
            "channel.ad_break.begin", "stream.online", "stream.offline",
            "quote.shown", "quote.added", "global.variable.changed",
            "global.variable.created", "global.variable.updated",
            "global.variable.deleted", "user.global.variable.updated",
            "obs.connected", "obs.disconnected", "obs.event",
            "timer.interval", "file.tail", "file.folder.changed",
            "file.folder.created", "file.folder.deleted", "file.folder.renamed",
            "custom.event",
        )
        for trigger_type in expected:
            with self.subTest(trigger_type=trigger_type):
                self.assertTrue(by_type[trigger_type]["template_fields"])


class TriggerTemplateFieldContractTests(unittest.TestCase):
    def test_template_paths_match_action_event_payload_root(self):
        items = get_trigger_catalogue()
        by_type = {item["type"]: item for item in items}
        for trigger_type in (
            "channel.guest_star", "channel.shared_chat", "channel.poll",
            "channel.prediction", "channel.hype_train", "channel.goal",
            "channel.charity", "channel.update", "channel.shoutout",
            "channel.raid", "channel.cheer", "channel.stream_marker",
        ):
            with self.subTest(trigger_type=trigger_type):
                paths = [field[0] for field in by_type[trigger_type]["template_fields"]]
                self.assertTrue(paths)
                self.assertTrue(all(path.startswith("event.") for path in paths))
                self.assertFalse(any(path.startswith("event.data.") for path in paths))

    def test_template_field_schemas_are_detached_from_catalogue_constants(self):
        first = get_trigger_catalogue()
        guest_star = next(item for item in first if item["type"] == "channel.guest_star")
        guest_star["template_fields"][0][0] = "event.corrupted"
        second = get_trigger_catalogue()
        clean = next(item for item in second if item["type"] == "channel.guest_star")
        self.assertNotEqual(clean["template_fields"][0][0], "event.corrupted")
        self.assertTrue(clean["template_fields"][0][0].startswith("event."))


class NativeSubscriptionCatalogueEventTypeTests(unittest.TestCase):
    def test_subscription_catalogue_lists_only_native_normalized_event_variants(self):
        items = {item["type"]: item for item in get_trigger_catalogue()}
        subscription = items["channel.subscription"]
        event_types = next(
            field["choices"] for field in subscription["fields"]
            if field["key"] == "event_types"
        )
        self.assertEqual(event_types, [
            "channel.subscribe",
            "channel.subscription.gift",
            "channel.subscription.message",
            "channel.subscription.end",
        ])
        self.assertNotIn("channel.subscription.community_gift", event_types)
        self.assertNotIn("channel.subscription.gift_upgrade", event_types)
        self.assertNotIn("channel.subscription.prime_upgrade", event_types)

class AutoModTriggerCatalogueContractTests(unittest.TestCase):
    def test_automod_catalogue_filters_match_hold_and_update_router_contracts(self):
        items = {item["type"]: item for item in get_trigger_catalogue()}
        hold = items["twitch.automod.message.hold"]
        update = items["twitch.automod.message.update"]
        hold_fields = {field["key"] for field in hold["fields"]}
        update_fields = {field["key"] for field in update["fields"]}
        shared = {
            "broadcaster_user_id", "broadcaster_user_login", "user_id",
            "user_login", "user_name", "message_contains", "message_equals",
            "message_starts_with", "message_ends_with", "message_not_contains",
        }
        self.assertTrue(shared.issubset(hold_fields))
        self.assertTrue(shared.issubset(update_fields))
        self.assertTrue({"category", "level"}.issubset(hold_fields))
        self.assertNotIn("status", hold_fields)
        self.assertEqual(update_fields & {"status", "category", "level"}, {"status"})
        update_paths = {path for path, _label in update["template_fields"]}
        self.assertIn("event.message", update_paths)
        self.assertIn("event.status", update_paths)
        self.assertNotIn("event.category", update_paths)
        self.assertNotIn("event.level", update_paths)
