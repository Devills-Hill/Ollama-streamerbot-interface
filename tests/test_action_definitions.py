from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import action_definitions

from action_definitions import ActionDefinitionStore, validate_action_definition


def sample_action():
    return {
        "schema_version": 1, "id": "welcome", "name": "Welcome", "group": "Chat",
        "description": "A safe draft workflow", "enabled": False,
        "options": {"enabled": False, "concurrent": False, "always_run": False,
                    "exclude_from_history": False, "random_weight": 2, "queue": "default"},
        "triggers": [{"id": "chat-trigger", "type": "chat.message", "enabled": True,
                      "config": {"contains": "!hello"}}],
        "subactions": [
            {"id": "delay-1", "type": "delay", "enabled": True,
             "name": "Wait", "config": {"milliseconds": 250}},
            {"id": "random-1", "type": "random.number", "enabled": True,
             "name": "Pick", "config": {"minimum": 1, "maximum": 10}},
        ],
    }


class ActionDefinitionTests(unittest.TestCase):
    def test_pay_it_forward_trigger_accepts_only_common_channel_filters(self):
        item = sample_action()
        item["triggers"] = [{"id": "forward", "type": "channel.subscription.pay_it_forward",
                             "enabled": True, "config": {"channel_id": "100", "account_id": "broadcaster"}}]
        config = validate_action_definition(item)["triggers"][0]["config"]
        self.assertEqual(config["channel_id"], "100")
        invalid = sample_action()
        invalid["triggers"] = [{"id": "forward", "type": "channel.subscription.pay_it_forward",
                                "enabled": True, "config": {"notice_type": "sub"}}]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_subscription_trigger_validates_recipient_and_gifter_identity_filters(self):
        item = sample_action()
        item["triggers"] = [{
            "id": "gift", "type": "channel.subscription", "enabled": True,
            "config": {"recipient_user_id": "12345",
                       "recipient_user_login": "recipient",
                       "subscriber_user_name": "Subscriber",
                       "gifter_user_id": "67890",
                       "gifter_user_login": "gifter",
                       "gifter_user_name": "Gift Sender"},
        }]
        config = validate_action_definition(item)["triggers"][0]["config"]
        self.assertEqual(config["gifter_user_id"], "67890")
        for key, value in (("gifter_user_id", "not-numeric"),
                           ("recipient_user_login", "bad login"),
                           ("subscriber_user_id", "bad-id")):
            invalid = sample_action()
            invalid["triggers"] = [{
                "id": "gift", "type": "channel.subscription", "enabled": True,
                "config": {key: value},
            }]
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_chat_notification_trigger_validates_subscription_notice_filters(self):
        item = sample_action()
        item["triggers"] = [{
            "id": "notice", "type": "channel.chat.notification", "enabled": True,
            "config": {"notice_types": ["sub_gift"], "tier": "1000",
                       "is_gift": True, "is_upgrade": False,
                       "gifter_user_id": "67890", "gifter_user_login": "gifter",
                       "subscriber_user_id": "12345", "subscriber_user_login": "viewer"},
        }]
        config = validate_action_definition(item)["triggers"][0]["config"]
        self.assertEqual(config["gifter_user_id"], "67890")
        for key, value in (("tier", "4000"), ("is_gift", "true"),
                           ("upgrade_type", "unknown"), ("tier", ["1000"]),
                           ("upgrade_type", ["paid"]), ("gifter_user_id", "bad-id"),
                           ("subscriber_user_login", "bad login")):
            invalid = sample_action()
            invalid["triggers"] = [{
                "id": "notice", "type": "channel.chat.notification", "enabled": True,
                "config": {key: value},
            }]
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_chat_notification_accepts_all_native_notice_subtypes(self):
        supported = [
            "unraid", "announcement", "bits_badge_tier", "charity_donation",
            "watch_streak", "modiversary", "gifted_drops_summary", "raid",
            "shared_chat_announcement", "shared_chat_modiversary",
            "shared_chat_gifted_drops_summary",
        ]
        item = sample_action()
        item["triggers"] = [{
            "id": "notice", "type": "channel.chat.notification", "enabled": True,
            "config": {"notice_types": supported},
        }]
        config = validate_action_definition(item)["triggers"][0]["config"]
        self.assertEqual(config["notice_types"], supported)

    def test_dedicated_gift_subscription_and_gift_bomb_trigger_contracts(self):
        item = sample_action()
        item["triggers"] = [
            {"id": "gift-sub", "type": "channel.subscription.gift_subscription",
             "enabled": True, "config": {"recipient_user_id": "12345",
                                           "recipient_user_login": "recipient",
                                           "tier": "1000"}},
            {"id": "gift-bomb", "type": "channel.subscription.gift_bomb",
             "enabled": True, "config": {"gifter_user_id": "67890",
                                           "minimum_gifts": 5, "maximum_gifts": 20}},
        ]
        configs = [trigger["config"] for trigger in validate_action_definition(item)["triggers"]]
        self.assertEqual(configs[0]["event_types"], ["channel.subscribe"])
        self.assertIs(configs[0]["is_gift"], True)
        self.assertEqual(configs[1]["event_types"], ["channel.subscription.gift"])
        self.assertEqual(configs[1]["minimum_gifts"], 5)
        default_bomb = sample_action()
        default_bomb["triggers"] = [{"id": "bomb", "type": "channel.subscription.gift_bomb",
                                     "enabled": True, "config": {}}]
        self.assertEqual(
            validate_action_definition(default_bomb)["triggers"][0]["config"]["minimum_gifts"], 2
        )
        invalid = sample_action()
        invalid["triggers"] = [{"id": "bomb", "type": "channel.subscription.gift_bomb",
                                "enabled": True, "config": {"recipient_user_id": "12345"}}]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_subscription_trigger_validates_resubscription_month_filters(self):
        item = sample_action()
        item["triggers"] = [{"id": "resub", "type": "channel.subscription", "enabled": True,
                             "config": {"minimum_cumulative_months": 6,
                                        "maximum_cumulative_months": 24,
                                        "minimum_duration_months": 3,
                                        "minimum_streak_months": 4}}]
        config = validate_action_definition(item)["triggers"][0]["config"]
        self.assertEqual(config["minimum_cumulative_months"], 6)
        for invalid_value in (True, 0, 10_000_001, "6"):
            invalid = sample_action()
            invalid["triggers"] = [{"id": "resub", "type": "channel.subscription",
                                    "enabled": True, "config": {"minimum_duration_months": invalid_value}}]
            with self.subTest(invalid_value=invalid_value), self.assertRaises(ValueError):
                validate_action_definition(invalid)
        invalid = sample_action()
        invalid["triggers"] = [{"id": "resub", "type": "channel.subscription", "enabled": True,
                                "config": {"minimum_cumulative_months": 25,
                                           "maximum_cumulative_months": 12}}]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_sub_counter_rollover_trigger_validates_crossing_filters(self):
        item = sample_action()
        item["triggers"] = [{"id": "rollover", "type": "sub_counter.rollover", "enabled": True,
                             "config": {"channel_id": "100", "minimum_crossings": 2,
                                        "maximum_crossings": 4, "minimum_rollover_count": 3}}]
        validated = validate_action_definition(item)
        self.assertEqual(validated["triggers"][0]["config"]["minimum_crossings"], 2)
        invalid = sample_action()
        invalid["triggers"] = [{"id": "rollover", "type": "sub_counter.rollover", "enabled": True,
                                "config": {"minimum_crossings": 5, "maximum_crossings": 2}}]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_subscription_trigger_accepts_gift_bomb_and_upgrade_event_filters(self):
        event_types = [
            "channel.subscribe", "channel.subscription.gift",
            "channel.subscription.message", "channel.subscription.end",
            "channel.subscription.community_gift",
            "channel.subscription.gift_upgrade",
            "channel.subscription.prime_upgrade",
        ]
        item = sample_action()
        item["triggers"] = [{
            "id": "subscriptions", "type": "channel.subscription", "enabled": True,
            "config": {"event_types": event_types},
        }]
        self.assertEqual(
            validate_action_definition(item)["triggers"][0]["config"]["event_types"],
            event_types,
        )
        invalid = sample_action()
        invalid["triggers"] = [{
            "id": "subscriptions", "type": "channel.subscription", "enabled": True,
            "config": {"event_types": ["channel.subscription.community_gift", "unknown"]},
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_membership_member_actions_require_only_group_id(self):
        item = sample_action()
        item["subactions"] = [
            {"id": "add-member", "type": "membership.group.add_member", "enabled": True,
             "config": {"group_id": "group_1"}},
            {"id": "remove-member", "type": "membership.group.remove_member", "enabled": True,
             "config": {"group_id": "group_1"}},
        ]
        normalized = validate_action_definition(item)
        self.assertEqual(
            [step["type"] for step in normalized["subactions"]],
            ["membership.group.add_member", "membership.group.remove_member"],
        )
        invalid = sample_action()
        invalid["subactions"] = [{
            "id": "unsafe-member", "type": "membership.group.add_member", "enabled": True,
            "config": {"group_id": "group_1", "user_id": "caller-controlled"},
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_membership_group_management_actions_validate_persisted_configs(self):
        item = sample_action()
        item["subactions"] = [
            {"id": "list-groups", "type": "membership.group.list", "enabled": True,
             "config": {}},
            {"id": "create-group", "type": "membership.group.create", "enabled": True,
             "config": {"name": "VIP"}},
            {"id": "rename-group", "type": "membership.group.rename", "enabled": True,
             "config": {"group_id": "group_1", "name": "Founders"}},
            {"id": "delete-group", "type": "membership.group.delete", "enabled": True,
             "config": {"group_id": "group_1"}},
        ]
        normalized = validate_action_definition(item)
        self.assertEqual(
            [step["type"] for step in normalized["subactions"]],
            [step["type"] for step in item["subactions"]],
        )
        invalid = sample_action()
        invalid["subactions"] = [{
            "id": "bad-group", "type": "membership.group.delete", "enabled": True,
            "config": {"group_id": "group_1", "unexpected": True},
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_twitch_stream_marker_validates_persisted_config(self):
        item=sample_action()
        item["subactions"]=[{"id":"marker","type":"twitch.stream_marker.create","enabled":True,"config":{"broadcaster_id":"123","description":"Milestone"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["description"],"Milestone")
        for config in ({"broadcaster_id":"x"},{"description":"x"*141},{"description":"bad\ntext"},{"unexpected":True}):
            invalid=sample_action();invalid["subactions"]=[{"id":"marker","type":"twitch.stream_marker.create","enabled":True,"config":config}]
            with self.subTest(config=config),self.assertRaises(ValueError): validate_action_definition(invalid)

    def test_twitch_clip_create_validates_persisted_config(self):
        item=sample_action()
        item["subactions"]=[{"id":"clip","type":"twitch.clip.create","enabled":True,"config":{"broadcaster_id":"123","has_delay":True}}]
        self.assertTrue(validate_action_definition(item)["subactions"][0]["config"]["has_delay"])
        for config in ({"broadcaster_id":"x"},{"has_delay":"yes"},{"unexpected":True}):
            invalid=sample_action()
            invalid["subactions"]=[{"id":"clip","type":"twitch.clip.create","enabled":True,"config":config}]
            with self.subTest(config=config),self.assertRaises(ValueError): validate_action_definition(invalid)

    def test_twitch_channel_category_validates_persisted_config(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "set-category", "type": "twitch.channel.set_category", "enabled": True,
            "config": {"broadcaster_id": "123", "game": "Just Chatting"},
        }]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"], {
            "broadcaster_id": "123", "game": "Just Chatting",
        })
        for config in (
            {"broadcaster_id": "bad", "game": "Just Chatting"},
            {"broadcaster_id": "123", "game": "bad\nname"},
            {"broadcaster_id": "123", "game": "x" * 101},
            {"broadcaster_id": "123", "game": "Game", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "set-category", "type": "twitch.channel.set_category", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_twitch_branded_content_requires_explicit_boolean(self):
        item=sample_action();item["subactions"]=[{"id":"brand","type":"twitch.channel.set_branded_content","enabled":True,"config":{"enabled":False}}]
        self.assertIs(validate_action_definition(item)["subactions"][0]["config"]["enabled"],False)
        for config in ({"enabled":"false"},{"enabled":True,"extra":1},{"broadcaster_id":"x","enabled":True}):
            invalid=sample_action();invalid["subactions"]=[{"id":"brand","type":"twitch.channel.set_branded_content","enabled":True,"config":config}]
            with self.subTest(config=config),self.assertRaises(ValueError): validate_action_definition(invalid)

    def test_twitch_content_classification_labels_validate_persisted_config(self):
        item = sample_action()
        labels = {"DrugsIntoxication": True, "Profanity": False}
        item["subactions"] = [{
            "id": "set-labels", "type": "twitch.channel.set_content_classification_labels",
            "enabled": True, "config": {"broadcaster_id": "123", "labels": labels},
        }]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"], {
            "broadcaster_id": "123", "labels": labels,
        })
        clear_labels = sample_action()
        clear_labels["subactions"] = [{
            "id": "clear-labels", "type": "twitch.channel.set_content_classification_labels",
            "enabled": True, "config": {"labels": {}},
        }]
        self.assertEqual(
            validate_action_definition(clear_labels)["subactions"][0]["config"],
            {"labels": {}},
        )
        for config in (
            {"labels": {"Unknown": True}},
            {"labels": {"Profanity": 1}},
            {"labels": {"Profanity": True}, "extra": 1},
            {"broadcaster_id": "bad", "labels": {"Profanity": True}},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "set-labels", "type": "twitch.channel.set_content_classification_labels",
                "enabled": True, "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_twitch_poll_end_requires_only_poll_id(self):
        item = sample_action()
        item["subactions"] = [{"id": "end-poll", "type": "twitch.poll.end", "enabled": True,
            "config": {"poll_id": "poll-123"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"], {"poll_id": "poll-123"})
        for config in ({}, {"poll_id": ""}, {"poll_id": "bad\nvalue"}, {"poll_id": "poll-123", "extra": True}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "end-poll", "type": "twitch.poll.end", "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


    def test_twitch_poll_create_validates_question_choices_and_duration(self):
        item = sample_action()
        item["subactions"] = [{"id": "poll", "type": "twitch.poll.create", "enabled": True,
            "config": {"title": "Choose", "choices": ["A", "B"], "duration_seconds": 90}}]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"], {
            "title": "Choose", "choices": ["A", "B"], "duration_seconds": 90})
        for config in ({"title": "x", "choices": ["A"]},
                       {"title": "x", "choices": ["A", "A"]},
                       {"title": "x", "choices": ["A", "B"], "duration_seconds": 14},
                       {"title": "x" * 61, "choices": ["A", "B"]},
                       {"title": "x", "choices": ["A", "B"], "unexpected": True}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "poll", "type": "twitch.poll.create",
                "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


    def test_twitch_channel_title_update_validates_persisted_config(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "set-title", "type": "twitch.channel.set_title", "enabled": True,
            "config": {"broadcaster_id": "123", "title": "Launch night"},
        }]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"], {
            "broadcaster_id": "123", "title": "Launch night",
        })
        for config in (
            {"broadcaster_id": "not-numeric", "title": "Launch night"},
            {"broadcaster_id": "123", "title": "bad\nvalue"},
            {"broadcaster_id": "123", "title": "x" * 141},
            {"broadcaster_id": "123", "title": "Launch night", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "set-title", "type": "twitch.channel.set_title", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_core_scope_action_types_are_valid_persisted_subactions(self):
        item = sample_action()
        item["subactions"] = [
            {"id": "get-variable", "type": "core.variables.get", "enabled": True,
             "config": {"name": "count", "variable_name": "savedCount"}},
            {"id": "get-argument", "type": "core.arguments.get-argument", "enabled": True,
             "config": {"name": "viewer", "variable_name": "savedViewer"}},
            {"id": "clear-arguments", "type": "core.arguments.clear-arguments", "enabled": True,
             "config": {}},
            {"id": "copy-argument", "type": "core.arguments.copy-argument", "enabled": True,
             "config": {"source_name": "source", "target_name": "destination"}},
            {"id": "set-variable", "type": "core.variables.set", "enabled": True,
             "config": {"name": "greeting", "value": "hello"}},
            {"id": "increment-variable", "type": "core.variables.increment", "enabled": True,
             "config": {"name": "count", "amount": 1}},
            {"id": "delete-variable", "type": "core.variables.delete", "enabled": True,
             "config": {"name": "temporary"}},
            {"id": "clear-variables", "type": "core.variables.clear", "enabled": True,
             "config": {}},
            {"id": "copy-variable", "type": "core.variables.copy", "enabled": True,
             "config": {"source_name": "source", "target_name": "destination"}},
            {"id": "json-path", "type": "core.json.get-path", "enabled": True,
             "config": {"source_name": "payload", "path": "user.name", "variable_name": "name"}},
            {"id": "json-delete-path", "type": "core.json.delete-path", "enabled": True,
             "config": {"source_name": "payload", "target_name": "updated", "path": "user.name"}},
            {"id": "json-set-path", "type": "core.json.set-path", "enabled": True,
             "config": {"source_name": "payload", "target_name": "updated", "path": "user.name", "value": "Alice"}},
            {"id": "array-append", "type": "core.json.array-append", "enabled": True,
             "config": {"source_name": "items", "target_name": "updated", "value": "new"}},
            {"id": "object-keys", "type": "core.json.object-keys", "enabled": True,
             "config": {"source_name": "payload", "target_name": "keys"}},
            {"id": "object-from-entries", "type": "core.json.object-from-entries", "enabled": True,
             "config": {"source_name": "entries", "target_name": "payload"}},
            {"id": "object-values", "type": "core.json.object-values", "enabled": True,
             "config": {"source_name": "payload", "target_name": "values"}},
            {"id": "object-size", "type": "core.json.object-size", "enabled": True,
             "config": {"source_name": "payload", "target_name": "size"}},
            {"id": "object-has-key", "type": "core.json.object-has-key", "enabled": True,
             "config": {"source_name": "payload", "key": "active", "target_name": "hasActive"}},
            {"id": "object-rename", "type": "core.json.object-rename", "enabled": True,
             "config": {"source_name": "payload", "key": "oldKey", "new_key": "newKey", "target_name": "renamed"}},
            {"id": "object-defaults", "type": "core.json.object-defaults", "enabled": True,
             "config": {"source_name": "profile", "defaults_name": "fallbacks", "target_name": "resolved"}},
            {"id": "object-merge", "type": "core.json.object-merge", "enabled": True,
             "config": {"source_name": "base", "overlay_name": "overlay", "target_name": "merged"}},
            {"id": "object-omit", "type": "core.json.object-omit", "enabled": True,
             "config": {"source_name": "payload", "keys_name": "excludedKeys", "target_name": "filtered"}},
            {"id": "object-pick", "type": "core.json.object-pick", "enabled": True,
             "config": {"source_name": "payload", "keys_name": "selectedKeys", "target_name": "picked"}},
            {"id": "object-values-2", "type": "core.json.object-values", "enabled": True,
             "config": {"source_name": "payload", "target_name": "values"}},
            {"id": "object-entries", "type": "core.json.object-entries", "enabled": True,
             "config": {"source_name": "payload", "target_name": "entries"}},
            {"id": "array-index-of", "type": "core.json.array-index-of", "enabled": True,
             "config": {"source_name": "items", "target_name": "itemIndex", "value": "x"}},
            {"id": "array-count", "type": "core.json.array-count", "enabled": True,
             "config": {"source_name": "items", "target_name": "count", "value": "x"}},
            {"id": "array-contains", "type": "core.json.array-contains", "enabled": True,
             "config": {"source_name": "items", "target_name": "found", "value": "x"}},
            {"id": "array-unique", "type": "core.json.array-unique", "enabled": True,
             "config": {"source_name": "items", "target_name": "uniqueItems"}},
            {"id": "array-filter", "type": "core.json.array-filter", "enabled": True,
             "config": {"source_name": "items", "target_name": "filtered", "match_value": "x", "keep_matches": True}},
            {"id": "array-sort", "type": "core.json.array-sort", "enabled": True,
             "config": {"source_name": "items", "target_name": "sorted", "order": "ascending"}},
            {"id": "array-reverse", "type": "core.json.array-reverse", "enabled": True,
             "config": {"source_name": "items", "target_name": "reversed"}},
            {"id": "array-flatten", "type": "core.json.array-flatten", "enabled": True,
             "config": {"source_name": "nestedItems", "target_name": "flattened"}},
            {"id": "array-slice", "type": "core.json.array-slice", "enabled": True,
             "config": {"source_name": "items", "target_name": "selected", "start": 0, "end": 1}},
            {"id": "array-concat", "type": "core.json.array-concat", "enabled": True,
             "config": {"source_name": "items", "other_source_name": "more", "target_name": "combined"}},
            {"id": "array-remove", "type": "core.json.array-remove", "enabled": True,
             "config": {"source_name": "items", "target_name": "updated", "index": 0}},
            {"id": "array-replace", "type": "core.json.array-replace", "enabled": True,
             "config": {"source_name": "items", "target_name": "updated", "index": 0, "value": "x"}},
            {"id": "toggle-variable", "type": "core.variables.toggle", "enabled": True,
             "config": {"name": "enabled"}},
            {"id": "set-argument", "type": "core.arguments.set-argument", "enabled": True,
             "config": {"name": "viewer", "value": "alice"}},
            {"id": "delete-argument", "type": "core.arguments.delete-argument", "enabled": True,
             "config": {"name": "viewer"}},
        ]
        normalized = validate_action_definition(item)
        self.assertEqual(
            [step["type"] for step in normalized["subactions"]],
            [step["type"] for step in item["subactions"]],
        )

    @unittest.skipUnless(__import__("os").name == "posix", "directory fsync is POSIX-specific")
    def test_atomic_store_write_fsyncs_file_and_parent_directory(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            real_fsync = os.fsync
            descriptors = []
            def record_fsync(fd):
                descriptors.append(fd)
                return real_fsync(fd)
            with patch.object(action_definitions.os, "fsync", side_effect=record_fsync):
                store.save(sample_action(), 0)
            self.assertEqual(len(descriptors), 2)
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_atomic_store_write_preserves_previous_file_when_replace_fails(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            store = ActionDefinitionStore(path)
            store.save(sample_action(), 0)
            original = path.read_bytes()
            with patch.object(action_definitions.os, "replace", side_effect=OSError("replace failed")):
                with self.assertRaisesRegex(OSError, "replace failed"):
                    store.save(dict(sample_action(), name="Changed"), 1)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(directory).glob(".native-actions-*")), [])
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_atomic_store_write_preserves_previous_file_when_file_fsync_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            store = ActionDefinitionStore(path)
            store.save(sample_action(), 0)
            original = path.read_bytes()
            with patch.object(action_definitions.os, "fsync", side_effect=OSError("sync failed")):
                with self.assertRaisesRegex(OSError, "sync failed"):
                    store.save(dict(sample_action(), name="Changed"), 1)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(directory).glob(".native-actions-*")), [])
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_store_read_rejects_files_over_configured_byte_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_bytes(b" " * 33)
            store = ActionDefinitionStore(path)
            with patch.object(action_definitions, "MAX_ACTION_STORE_FILE_BYTES", 32):
                with self.assertRaisesRegex(ValueError, "supported file size"):
                    store.snapshot()

    def test_sub_counter_increment_is_a_valid_native_step_type(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "increment", "type": "sub_counter.increment", "enabled": True,
            "name": "Increment sub-counter",
            "config": {"amount": 2, "rollover_at": 10, "variable_name": "subs"},
        }]
        validated = validate_action_definition(action)
        self.assertEqual(validated["subactions"][0]["type"], "sub_counter.increment")
    def test_twitch_follow_age_rejects_non_string_target_source_as_validation_error(self):
        for target_source in ([], {}, 1, True, None):
            item = sample_action()
            item["subactions"] = [{
                "id": "follow-age", "type": "twitch.channel.follow_age", "enabled": True,
                "config": {"target_source": target_source},
            }]
            with self.subTest(target_source=target_source), self.assertRaises(ValueError):
                validate_action_definition(item)

        valid = sample_action()
        valid["subactions"] = [{
            "id": "follow-age", "type": "twitch.channel.follow_age", "enabled": True,
            "config": {"target_source": "variable", "target_variable": "viewer"},
        }]
        self.assertEqual(
            validate_action_definition(valid)["subactions"][0]["config"]["target_source"],
            "variable",
        )

    def test_twitch_latest_follower_accepts_only_bounded_broadcaster_and_variable(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "latest-follower", "type": "twitch.channel.latest_follower",
            "enabled": True, "name": "Latest follower",
            "config": {"broadcaster_id": "12345", "variable_name": "latest"},
        }]
        validated = validate_action_definition(action)
        self.assertEqual(
            validated["subactions"][0]["config"],
            {"broadcaster_id": "12345", "variable_name": "latest"},
        )

        for config in (
            {"broadcaster_id": "not-numeric"},
            {"broadcaster_id": "123", "extra": True},
            {"broadcaster_id": "123", "variable_name": ""},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "latest-follower", "type": "twitch.channel.latest_follower",
                "enabled": True, "name": "Latest follower", "config": config,
            }]
            with self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_membership_group_clear_requires_stable_group_and_explicit_confirmation(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "clear-group", "type": "membership.group.clear", "enabled": True,
            "name": "Clear group", "config": {
                "group_id": "regulars", "confirmation": "CLEAR GROUP MEMBERS",
            },
        }]
        validated = validate_action_definition(action)
        self.assertEqual(validated["subactions"][0]["config"]["group_id"], "regulars")

        for config in (
            {"group_id": "regulars"},
            {"group_id": "regulars", "confirmation": "clear group members"},
            {"group_id": "../regulars", "confirmation": "CLEAR GROUP MEMBERS"},
            {"group_id": "regulars", "confirmation": "CLEAR GROUP MEMBERS", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "clear-group", "type": "membership.group.clear", "enabled": True,
                "name": "Clear group", "config": config,
            }]
            with self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_quote_delete_requires_exact_destructive_confirmation(self):
        valid = sample_action()
        valid["subactions"] = [{
            "id": "delete-quote", "type": "quote.delete", "enabled": True,
            "name": "Delete quote", "config": {
                "quote_id": 12, "confirmation": "DELETE QUOTE",
            },
        }]
        validated = validate_action_definition(valid)
        self.assertEqual(validated["subactions"][0]["config"]["confirmation"], "DELETE QUOTE")
        for config in (
            {"quote_id": 12},
            {"quote_id": 12, "confirmation": "delete quote"},
            {"quote_id": 12, "confirmation": "DELETE QUOTE", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "delete-quote", "type": "quote.delete", "enabled": True,
                "name": "Delete quote", "config": config,
            }]
            with self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_membership_group_condition_schema_requires_group_id_and_membership_operator(self):
        valid = sample_action()
        valid["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Regular viewer",
            "config": {"source": "membership_group", "group_id": "regulars", "operator": "is_member"},
            "children": [],
        }]
        validated = validate_action_definition(valid)
        self.assertEqual(validated["subactions"][0]["config"]["group_id"], "regulars")
        invalid = sample_action()
        invalid["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Invalid membership",
            "config": {"source": "membership_group", "group_id": "regulars", "operator": "equals", "value": True},
            "children": [],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)


    def test_switch_schema_accepts_typed_cases_and_final_default(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "name": "Mode", "config": {"source": "variable", "name": "mode"},
            "children": [
                {"id": "case-one", "type": "logic.case", "enabled": True, "name": "One",
                 "config": {"value": 1}, "children": []},
                {"id": "case-text", "type": "logic.case", "enabled": True, "name": "Text",
                 "config": {"value": "1"}, "children": []},
                {"id": "default", "type": "logic.default", "enabled": True, "name": "Default",
                 "config": {}, "children": []},
            ],
        }]
        validated = validate_action_definition(action)
        self.assertEqual([branch["type"] for branch in validated["subactions"][0]["children"]],
                         ["logic.case", "logic.case", "logic.default"])

    def test_switch_schema_rejects_duplicate_cases_bad_default_and_orphan_branch(self):
        base = sample_action()
        switch = {
            "id": "switch", "type": "logic.switch", "enabled": True, "name": "Mode",
            "config": {"source": "variable", "name": "mode"},
            "children": [
                {"id": "case-a", "type": "logic.case", "enabled": True, "name": "A",
                 "config": {"value": "same"}, "children": []},
                {"id": "case-b", "type": "logic.case", "enabled": True, "name": "B",
                 "config": {"value": "same"}, "children": []},
            ],
        }
        base["subactions"] = [switch]
        with self.assertRaises(ValueError):
            validate_action_definition(base)
        base = sample_action()
        switch["children"] = [
            {"id": "default", "type": "logic.default", "enabled": True, "name": "Default", "config": {}, "children": []},
            {"id": "case-a", "type": "logic.case", "enabled": True, "name": "A", "config": {"value": 1}, "children": []},
        ]
        base["subactions"] = [switch]
        with self.assertRaises(ValueError):
            validate_action_definition(base)
        base = sample_action()
        base["subactions"] = [{
            "id": "orphan", "type": "logic.case", "enabled": True, "name": "Orphan",
            "config": {"value": 1}, "children": [],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(base)

    def test_normalizes_defaults_and_preserves_order(self):
        action = validate_action_definition(sample_action())
        self.assertEqual(action["id"], "welcome")
        self.assertEqual([step["id"] for step in action["subactions"]], ["delay-1", "random-1"])
        self.assertEqual(action["options"]["queue"], "default")

    def test_rejects_unknown_trigger_and_subaction_types(self):
        action = sample_action()
        action["triggers"][0]["type"] = "arbitrary.python"
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action = sample_action()
        action["subactions"][0]["type"] = "shell.execute"
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_rejects_unbounded_or_invalid_delay_and_random_bounds(self):
        action = sample_action()
        action["subactions"][0]["config"]["milliseconds"] = 3_600_001
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action = sample_action()
        action["subactions"][1]["config"] = {"minimum": 10, "maximum": 1}
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_rejects_duplicate_nested_ids_and_unknown_fields(self):
        action = sample_action()
        action["subactions"][1]["id"] = action["subactions"][0]["id"]
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action = sample_action()
        action["arbitrary"] = "not accepted"
        with self.assertRaises(ValueError):
            validate_action_definition(action)


    def test_supports_nested_group_steps_and_rejects_children_on_leaf_steps(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "group-1", "type": "group", "enabled": True, "name": "Nested",
            "config": {}, "children": [{
                "id": "child-1", "type": "delay", "enabled": True,
                "name": "Wait", "config": {"milliseconds": 10}
            }]
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["subactions"][0]["children"][0]["id"], "child-1")
        action["subactions"][0]["type"] = "delay"
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_group_random_selection_requires_boolean(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "group-1", "type": "group", "enabled": True, "name": "Weighted",
            "config": {"random": "yes"}, "children": []
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_action_step_weights_are_bounded_and_round_trip(self):
        action = sample_action()
        action["subactions"][0]["weight"] = 7
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["subactions"][0]["weight"], 7)
        action["subactions"][0]["weight"] = 0
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_random_number_float_mode_is_validated_and_rejects_integer_bounds(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "rng", "type": "random.number", "enabled": True,
            "name": "Random", "config": {"mode": "float"},
        }]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["mode"], "float")
        item["subactions"][0]["config"]["minimum"] = 0
        with self.assertRaises(ValueError):
            validate_action_definition(item)

    def test_validates_increment_amount_and_random_result_variable(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "inc", "type": "variable.increment", "enabled": True,
            "name": "Increment", "config": {"name": "count", "amount": 1.5},
        }]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["config"]["amount"], 1.5)
        for invalid in (True, "2", float("inf"), float("nan")):
            action["subactions"][0]["config"]["amount"] = invalid
            with self.assertRaises(ValueError):
                validate_action_definition(action)
        action["subactions"] = [{
            "id": "rng", "type": "random.number", "enabled": True,
            "name": "Random", "config": {"minimum": 1, "maximum": 2, "variable": ""},
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(action)

    def test_reward_redemption_trigger_filters_are_typed_and_bounded(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "reward-trigger", "type": "channel.reward_redemption", "enabled": True,
            "config": {"reward_id": "92af127c-7326-4483-a52b-b0da0be61c01", "redemption_id": "redemption-123",
                       "status": "unfulfilled", "minimum_cost": 100, "maximum_cost": 500,
                       "user_input_contains": "hello",
                       "user_input_equals": "Hello world",
                       "user_input_starts_with": "Hello",
                       "user_input_ends_with": "world"},
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["triggers"][0]["config"]["minimum_cost"], 100)
        self.assertEqual(normalized["triggers"][0]["config"]["redemption_id"], "redemption-123")
        self.assertEqual(normalized["triggers"][0]["config"]["status"], "UNFULFILLED")
        action["triggers"][0]["config"] = {
            "user_id": "123456789", "user_login": "sample_viewer",
            "user_name": "Sample Viewer",
        }
        identity = validate_action_definition(action)["triggers"][0]["config"]
        self.assertEqual(identity["user_id"], "123456789")
        for config in (
            {"user_input_equals": "e" * 501},
            {"user_input_starts_with": "s" * 501},
            {"user_input_ends_with": "x" * 501},
            {"user_id": "not-a-twitch-id"},
            {"user_id": 123456789},
            {"user_login": ""},
            {"user_login": "invalid login"},
            {"user_login": "u" * 26},
            {"user_name": "n" * 26},
            {"user_name": "n" * 257},
            {"status": "pending"},
            {"status": ["unfulfilled"]},
            {"minimum_cost": True},
            {"maximum_cost": 10_000_001},
            {"minimum_cost": 501, "maximum_cost": 500},
            {"reward_id": ""},
            {"reward_id": "bad id"},
            {"redemption_id": ""},
            {"redemption_id": "bad id"},
            {"redemption_id": "r" * 65},
            {"reward_id": "r" * 65},
            {"reward_title": "t" * 46},
            {"unknown_filter": "x"},
        ):
            action["triggers"][0]["config"] = config
            with self.assertRaises(ValueError, msg=f"Accepted invalid reward-redemption filter: {config!r}"):
                validate_action_definition(action)

    def test_chat_send_requires_bounded_message_and_supported_platform(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "send", "type": "chat.send", "enabled": True,
            "name": "Send", "config": {"message": "Hello ${viewer}", "platform": "twitch"},
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["subactions"][0]["config"]["platform"], "twitch")
        self.assertFalse(normalized["subactions"][0]["config"]["allow_sender_fallback"])
        action["subactions"][0]["config"] = {
            "message": "hello", "bot": True, "allow_sender_fallback": True,
        }
        self.assertTrue(validate_action_definition(action)["subactions"][0]["config"]["allow_sender_fallback"])
        for config in (
            {"message": ""},
            {"message": "x" * 1001},
            {"message": "x" * 501, "platform": "twitch"},
            {"message": "hello", "platform": ["twitch"]},
            {"message": "hello", "platform": "discord"},
            {"message": "hello", "platform": "twitch", "allow_sender_fallback": 1},
            {"message": "hello", "unknown": True},
            {"message": "hello", "bot": "false"},
            {"message": "hello", "allow_sender_fallback": "yes"},
        ):
            action["subactions"][0]["config"] = config
            with self.assertRaises(ValueError):
                validate_action_definition(action)
        action["subactions"][0]["config"] = {"message": "hello", "bot": False}
        self.assertFalse(validate_action_definition(action)["subactions"][0]["config"]["bot"])

    def test_chat_reply_requires_bounded_message_and_no_untrusted_target(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "reply", "type": "chat.reply", "enabled": True,
            "name": "Reply", "config": {"message": "Hello ${viewer}"},
        }]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["type"], "chat.reply")
        self.assertFalse(validate_action_definition(action)["subactions"][0]["config"]["allow_sender_fallback"])
        action["subactions"][0]["config"] = {"message": "hello", "allow_sender_fallback": True}
        self.assertTrue(validate_action_definition(action)["subactions"][0]["config"]["allow_sender_fallback"])
        for config in ({"message": ""}, {"message": "x" * 501},
                       {"message": "hello", "reply_parent_message_id": "forged"},
                       {"message": "hello", "platform": "youtube"},
                       {"message": "hello", "bot": 0},
                       {"message": "hello", "allow_sender_fallback": 1}):
            action["subactions"][0]["config"] = config
            with self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_native_local_subactions_reject_unknown_config_fields(self):
        cases = [
            ("delay", {"milliseconds": 10, "shell": "no"}),
            ("variable.set", {"name": "x", "value": 1, "extra": True}),
            ("variable.increment", {"name": "x", "amount": 1, "extra": True}),
            ("random.number", {"minimum": 1, "maximum": 2, "extra": True}),
            ("action.run", {"action_id": "other", "extra": True}),
        ]
        for kind, config in cases:
            with self.subTest(kind=kind):
                action = sample_action()
                action["subactions"] = [{
                    "id": "step", "type": kind, "enabled": True,
                    "name": kind, "config": config,
                }]
                with self.assertRaises(ValueError):
                    validate_action_definition(action)

    def test_native_local_subaction_typed_values_enforce_numeric_bounds(self):
        cases = [
            ("delay", {"milliseconds": True}),
            ("delay", {"milliseconds": 3_600_001}),
            ("variable.increment", {"name": "x", "amount": float("inf")}),
            ("random.number", {"minimum": 2, "maximum": 1}),
            ("random.number", {"minimum": 0, "maximum": 1, "variable": ""}),
        ]
        for kind, config in cases:
            with self.subTest(kind=kind, config=config):
                action = sample_action()
                action["subactions"] = [{
                    "id": "step", "type": kind, "enabled": True,
                    "name": kind, "config": config,
                }]
                with self.assertRaises(ValueError):
                    validate_action_definition(action)

    def test_log_write_has_bounded_typed_configuration(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "log", "type": "log.write", "enabled": True,
            "name": "Log", "config": {"message": "hello ${viewer}", "level": "warning"},
        }]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["config"]["level"], "warning")
        for config in ({"message": ""}, {"message": "x" * 2001},
                       {"message": "hello", "level": "critical"},
                       {"message": "hello", "level": []},
                       {"message": "hello", "path": "/tmp/file"}):
            action["subactions"][0]["config"] = config
            with self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_chat_message_and_command_trigger_filters_are_typed_and_bounded(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "message", "type": "chat.message", "enabled": True,
            "config": {"message_contains": "hello", "platform": "twitch"},
        }, {
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"command": "!hello", "case_sensitive": True},
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["triggers"][1]["config"]["command"], "!hello")
        self.assertTrue(normalized["triggers"][1]["config"]["case_sensitive"])
        for trigger_type, config in (
            ("chat.message", {"message_contains": "x" * 501}),
            ("chat.message", {"regex": ".*"}),
            ("chat.command", {"command": "hello"}),
            ("chat.command", {"command": "!two words"}),
            ("chat.command", {"command": "!hello", "case_sensitive": "yes"}),
            ("chat.command", {"command": "!hello", "extra": True}),
        ):
            action["triggers"] = [{
                "id": "bad", "type": trigger_type, "enabled": True, "config": config,
            }]
            with self.subTest(trigger_type=trigger_type, config=config):
                with self.assertRaises(ValueError):
                    validate_action_definition(action)

    def test_chat_command_validation_accepts_custom_punctuation_prefixes(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"commands": ["?song", "??music"]},
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["triggers"][0]["config"]["commands"], ["?song", "??music"])
        action["triggers"][0]["config"] = {"command": "????????hello"}
        self.assertEqual(
            validate_action_definition(action)["triggers"][0]["config"]["command"],
            "????????hello",
        )
        for invalid in ("song", "! two", "123hello", "?????????hello", "?" + "x" * 121):
            action["triggers"][0]["config"] = {"command": invalid}
            with self.subTest(command=invalid), self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_chat_command_validates_positional_argument_defaults(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"command": "!song",
                       "positional_argument_defaults": ["search", "Unknown", "high"]},
        }]
        config = validate_action_definition(action)["triggers"][0]["config"]
        self.assertEqual(config["positional_argument_defaults"], ["search", "Unknown", "high"])
        for invalid in (
            "not-a-list",
            [1],
            ["x" * 257],
            ["bad\\nvalue"],
            ["x"] * 21,
        ):
            action["triggers"][0]["config"] = {
                "command": "!song", "positional_argument_defaults": invalid,
            }
            with self.subTest(defaults=invalid), self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_chat_command_validates_named_argument_defaults(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"command": "!song",
                       "named_argument_defaults": {"artist": "Unknown", "quality": "high"}},
        }]
        config = validate_action_definition(action)["triggers"][0]["config"]
        self.assertEqual(config["named_argument_defaults"], {
            "artist": "Unknown", "quality": "high",
        })
        for invalid in (
            {"named_argument_defaults": {"bad key": "x"}},
            {"named_argument_defaults": {"artist": 12}},
            {"named_argument_defaults": {"Artist": "a", "artist": "b"}},
            {"named_argument_defaults": {"artist": "x" * 257}},
            {"named_argument_defaults": {"artist": "a\\nb"}},
            {"named_argument_defaults": {str(index): "x" for index in range(21)}},
        ):
            action["triggers"][0]["config"] = {"command": "!song", **invalid}
            with self.subTest(config=invalid):
                with self.assertRaises(ValueError, msg=f"accepted invalid named defaults: {invalid!r}"):
                    validate_action_definition(action)

    def test_chat_command_validates_named_argument_filters(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"command": "!song",
                "named_argument_equals": {"artist": "Daft Punk"},
                "named_argument_exists": ["album", "limit"]},
        }]
        config = validate_action_definition(action)["triggers"][0]["config"]
        self.assertEqual(config["named_argument_equals"], {"artist": "Daft Punk"})
        self.assertEqual(config["named_argument_exists"], ["album", "limit"])
        for invalid in (
            {"named_argument_equals": {}},
            {"named_argument_equals": {"bad key": "x"}},
            {"named_argument_equals": {"artist": 12}},
            {"named_argument_equals": {"Artist": "a", "artist": "b"}},
            {"named_argument_exists": []},
            {"named_argument_exists": ["bad key"]},
            {"named_argument_exists": ["Album", "album"]},
        ):
            action["triggers"][0]["config"] = {"command": "!song", **invalid}
            with self.subTest(config=invalid), self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_chat_command_aliases_roles_arguments_and_viewer_identity_are_validated(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "command", "type": "chat.command", "enabled": True,
            "config": {"commands": ["!song", "!music"], "required_roles": ["subscriber"],
                "excluded_roles": ["moderator"], "minimum_arguments": 1,
                "argument_index": 0, "argument_equals": "play",
                "user_id": "123456", "user_login": "viewer", "user_name": "Viewer"},
        }]
        config = validate_action_definition(action)["triggers"][0]["config"]
        self.assertEqual(config["commands"], ["!song", "!music"])
        self.assertEqual(config["user_id"], "123456")
        for invalid in (
            {"commands": ["!song", "!SONG"]}, {"commands": ["song"]},
            {"commands": ["!song"], "required_roles": ["unknown"]},
            {"commands": ["!song"], "minimum_arguments": True},
            {"commands": ["!song"], "argument_index": 0},
            {"commands": ["!song"], "user_id": "not-an-id"},
        ):
            action["triggers"][0]["config"] = invalid
            with self.subTest(config=invalid), self.assertRaises(ValueError):
                validate_action_definition(action)

    def test_legacy_chat_message_contains_filter_is_normalized(self):
        action = sample_action()
        action["triggers"] = [{
            "id": "message", "type": "chat.message", "enabled": True,
            "config": {"contains": "!hello"},
        }]
        normalized = validate_action_definition(action)
        self.assertEqual(normalized["triggers"][0]["config"], {"message_contains": "!hello"})

    def test_store_save_many_commits_all_drafts_in_one_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            first = sample_action()
            second = sample_action()
            second["id"] = "goodbye"
            second["name"] = "Goodbye"
            store.save(first, 0)
            changed_first = dict(first, name="Welcome updated")
            changed_second = dict(second, enabled=True)
            result = store.save_many([changed_first, changed_second], 1)
            self.assertEqual(result["revision"], 2)
            self.assertEqual([item["name"] for item in result["actions"]],
                             ["Welcome updated", "Goodbye"])
            self.assertTrue(result["actions"][1]["enabled"])

    def test_store_save_many_is_atomic_for_invalid_or_duplicate_drafts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            store = ActionDefinitionStore(path)
            store.save(sample_action(), 0)
            before = path.read_bytes()
            invalid = sample_action()
            invalid["subactions"] = [{"id": "bad", "type": "not-supported",
                                      "enabled": True, "config": {}}]
            with self.assertRaises(ValueError):
                store.save_many([dict(sample_action(), name="Would change"), invalid], 1)
            with self.assertRaisesRegex(ValueError, "duplicate IDs"):
                store.save_many([sample_action(), dict(sample_action())], 1)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_store_save_many_rejects_stale_revision_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            store = ActionDefinitionStore(path)
            store.save(sample_action(), 0)
            before = path.read_bytes()
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.save_many([dict(sample_action(), name="stale")], 0)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_store_revision_checked_create_update_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            initial = store.snapshot()
            self.assertEqual(initial["revision"], 0)
            created = store.save(sample_action(), 0)
            self.assertEqual(created["revision"], 1)
            updated_action = sample_action()
            updated_action["name"] = "Welcome updated"
            updated = store.save(updated_action, 1)
            self.assertEqual(updated["revision"], 2)
            self.assertEqual(updated["actions"][0]["name"], "Welcome updated")
            with self.assertRaises(RuntimeError):
                store.save(sample_action(), 1)
            deleted = store.delete("welcome", 2)
            self.assertEqual(deleted["revision"], 3)
            self.assertEqual(deleted["actions"], [])

    def test_store_duplicate_creates_disabled_copy_with_fresh_id_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            source = sample_action()
            source["enabled"] = True
            source["options"]["enabled"] = True
            source["triggers"] = [{"id": "manual-trigger", "type": "manual", "enabled": True, "config": {}}]
            source["subactions"] = [{"id": "step-1", "type": "log.write", "enabled": True,
                                     "config": {"message": "keep this step"}}]
            store.save(source, 0)
            duplicated = store.duplicate("welcome", "welcome-copy", 1)
            self.assertEqual(duplicated["revision"], 2)
            original, copied = duplicated["actions"]
            self.assertEqual(original["id"], "welcome")
            self.assertTrue(original["enabled"])
            self.assertEqual(copied["id"], "welcome-copy")
            self.assertEqual(copied["name"], "Welcome (Copy)")
            self.assertFalse(copied["enabled"])
            self.assertFalse(copied["options"]["enabled"])
            self.assertEqual(copied["triggers"], original["triggers"])
            self.assertEqual(copied["subactions"], original["subactions"])

    def test_store_duplicate_rejects_stale_revision_missing_source_and_duplicate_id(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.duplicate("welcome", "copy", 0)
            with self.assertRaises(KeyError):
                store.duplicate("missing", "copy", 1)
            with self.assertRaisesRegex(ValueError, "already in use"):
                store.duplicate("welcome", "welcome", 1)
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_store_rejects_corrupt_document(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_text(json.dumps({"schema_version": 99, "revision": 0, "actions": []}))
            with self.assertRaises(ValueError):
                ActionDefinitionStore(path).snapshot()

    def test_store_rejects_excessively_nested_json_as_unreadable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            nested = "[" * 10_000 + "0" + "]" * 10_000
            path.write_text(
                '{"schema_version":1,"revision":0,"actions":[],"unexpected":' + nested + "}",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unreadable"):
                ActionDefinitionStore(path).snapshot()


    def test_action_config_normalizes_unencodable_unicode(self):
        definition = sample_action()
        definition["subactions"][0]["config"] = {"invalid": chr(0xD800)}
        with self.assertRaisesRegex(ValueError, "JSON-compatible values"):
            validate_action_definition(definition)


    def test_action_config_normalizes_excessive_json_nesting(self):
        nested = []
        current = nested
        for _ in range(10_000):
            child = []
            current.append(child)
            current = child
        definition = sample_action()
        definition["subactions"][0]["config"] = {"unexpected": nested}
        with self.assertRaisesRegex(ValueError, "JSON-compatible values"):
            validate_action_definition(definition)


    def test_chat_message_trigger_accepts_bounded_viewer_identity_filters(self):
        from action_definitions import _validate_trigger_config
        config = _validate_trigger_config("chat.message", {
            "user_id": "12345", "user_login": "viewer", "user_name": "Viewer"
        })
        self.assertEqual(config["user_login"], "viewer")
        for value in ("", "x" * 33, ["12345"]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    _validate_trigger_config("chat.message", {"user_id": value})

    def test_chat_command_trigger_validates_aliases_roles_and_argument_filters(self):
        from action_definitions import _validate_trigger_config
        normalized = _validate_trigger_config("chat.command", {
            "commands": ["!hello", "!hi"], "required_roles": ["moderator"],
            "excluded_roles": ["subscriber"], "arguments_contains": "please",
            "minimum_arguments": 1, "maximum_arguments": 3,
            "argument_index": 0, "argument_equals": "please",
        })
        self.assertEqual(normalized["commands"], ["!hello", "!hi"])
        invalid_configs = (
            {"command": "!hello", "commands": ["!hi"]},
            {"commands": ["!hello", "!HELLO"]},
            {"commands": ["hello"]},
            {"command": "!hello", "required_roles": ["owner"]},
            {"command": "!hello", "excluded_roles": ["vip", "vip"]},
            {"command": "!hello", "minimum_arguments": 4, "maximum_arguments": 2},
            {"command": "!hello", "argument_index": 0},
            {"command": "!hello", "argument_equals": "x"},
            {"command": "!hello", "minimum_arguments": True},
            {"command": "!hello", "arguments_contains": ""},
        )
        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    _validate_trigger_config("chat.command", config)

    def test_chat_message_trigger_validates_all_runtime_filters(self):
        from action_definitions import _validate_trigger_config
        normalized = _validate_trigger_config("chat.message", {
            "message_starts_with": "!hello", "message_not_contains": "spam",
            "minimum_bits": 10, "maximum_bits": 100, "first_message": True,
            "required_roles": ["moderator"], "excluded_roles": ["subscriber"],
            "minimum_length": 2, "maximum_length": 100,
            "minimum_words": 1, "maximum_words": 10,
            "user_id": "12345", "user_login": "viewer", "user_name": "Viewer",
        })
        self.assertEqual(normalized["message_starts_with"], "!hello")
        invalid_configs = (
            {"minimum_bits": -1}, {"minimum_bits": 10, "maximum_bits": 2},
            {"first_message": 1}, {"required_roles": []},
            {"required_roles": ["owner"]}, {"excluded_roles": ["vip", "vip"]},
            {"minimum_length": True}, {"minimum_words": 2049},
            {"message_equals": ""}, {"user_login": "x" * 26},
        )
        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    _validate_trigger_config("chat.message", config)

if __name__ == "__main__":
    unittest.main()

    def test_schema_version_must_be_an_integer_not_boolean(self):
        for version in (True, False, 1.0, "1"):
            with self.subTest(version=version):
                definition = sample_action()
                definition["schema_version"] = version
                with self.assertRaisesRegex(ValueError, "schema version"):
                    validate_action_definition(definition)

    def test_subaction_ids_are_unique_case_insensitively(self):
        definition = sample_action()
        definition["subactions"] = [
            {"id": "StepOne", "type": "comment", "enabled": True,
             "name": "First", "config": {"text": "first"}, "weight": 1,
             "children": []},
            {"id": "stepone", "type": "comment", "enabled": True,
             "name": "Second", "config": {"text": "second"}, "weight": 1,
             "children": []},
        ]
        with self.assertRaisesRegex(ValueError, "case-insensitive"):
            validate_action_definition(definition)

    def test_subaction_ids_must_be_unique_across_nested_branches(self):
        definition = sample_action()
        definition["subactions"] = [
            {"id": "group", "type": "group", "enabled": True, "name": "Group",
             "config": {}, "weight": 1, "children": [
                 {"id": "duplicate", "type": "comment", "enabled": True,
                  "name": "Nested", "config": {"text": "inside"}, "weight": 1,
                  "children": []}
             ]},
            {"id": "duplicate", "type": "comment", "enabled": True,
             "name": "Sibling", "config": {"text": "outside"}, "weight": 1,
             "children": []},
        ]
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_action_definition(definition)

    def test_switch_rejects_padded_input_name(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "name": "Switch", "config": {"source": "variable", "name": " choice "},
            "weight": 1,
            "children": [{
                "id": "case", "type": "logic.case", "enabled": True,
                "name": "Case", "config": {"value": "yes"}, "weight": 1,
                "children": [],
            }],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(definition)


class SandboxedFileExistenceDefinitionTests(unittest.TestCase):
    def test_file_and_folder_existence_schemas_normalize_paths_and_defaults(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "file", "type": "file.exists", "enabled": True,
            "name": "Check file", "config": {"path": r"assets\welcome.txt"},
        }]
        validated = validate_action_definition(action)
        self.assertEqual(validated["subactions"][0]["config"], {
            "path": "assets/welcome.txt", "variable_name": "fileExists",
        })

        action["subactions"] = [{
            "id": "folder", "type": "folder.exists", "enabled": True,
            "name": "Check folder", "config": {"path": "assets", "variable_name": "hasAssets"},
        }]
        validated = validate_action_definition(action)
        self.assertEqual(validated["subactions"][0]["config"]["variable_name"], "hasAssets")

    def test_file_and_folder_existence_schemas_reject_escape_paths_and_unknown_fields(self):
        for kind, path in (
            ("file.exists", "../secret.txt"),
            ("folder.exists", "/etc"),
            ("file.exists", "C:/Windows"),
            ("folder.exists", "assets/../../secret"),
        ):
            with self.subTest(kind=kind, path=path):
                action = sample_action()
                action["subactions"] = [{
                    "id": "check", "type": kind, "enabled": True,
                    "name": "Check", "config": {"path": path},
                }]
                with self.assertRaises(ValueError):
                    validate_action_definition(action)

        action = sample_action()
        action["subactions"] = [{
            "id": "check", "type": "file.exists", "enabled": True,
            "name": "Check", "config": {"path": "safe.txt", "arbitrary": True},
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(action)


class NativeSubscriptionTriggerConfigTests(unittest.TestCase):
    def test_subscription_trigger_accepts_bounded_tier_and_gift_filters(self):
        from action_definitions import validate_action_definition
        definition = {"id": "subscription-filter", "name": "Subscription filter",
            "enabled": True, "options": {"enabled": True},
            "triggers": [{"id": "sub-trigger", "type": "channel.subscription",
                "enabled": True, "config": {"tier": "2000", "is_gift": True}}],
            "subactions": []}
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["triggers"][0]["config"]["tier"], "2000")
        self.assertIs(normalized["triggers"][0]["config"]["is_gift"], True)

    def test_subscription_trigger_rejects_invalid_tier_gift_and_unknown_fields(self):
        from action_definitions import validate_action_definition
        for config in ({"tier": "4000"}, {"tier": True}, {"is_gift": "yes"}, {"unknown": 1}):
            definition = {"id": "subscription-filter", "name": "Subscription filter",
                "enabled": True, "options": {"enabled": True},
                "triggers": [{"id": "sub-trigger", "type": "channel.subscription",
                    "enabled": True, "config": config}], "subactions": []}
            with self.assertRaises(ValueError):
                validate_action_definition(definition)


class FollowRaidTriggerConfigTests(unittest.TestCase):
    def _definition(self, trigger_type, config):
        return {"id": "event-filter", "name": "Event filter", "enabled": True,
            "options": {"enabled": True}, "triggers": [{"id": "event-trigger",
            "type": trigger_type, "enabled": True, "config": config}], "subactions": []}

    def test_follow_accepts_only_common_identity_filters(self):
        action = self._definition("channel.follow", {"channel_id": "channel-1", "actor_id": "viewer-1"})
        self.assertEqual(validate_action_definition(action)["triggers"][0]["config"], action["triggers"][0]["config"])
        with self.assertRaises(ValueError):
            validate_action_definition(self._definition("channel.follow", {"minimum_viewers": 5}))

    def test_raid_viewer_bounds_and_source_channel_are_validated(self):
        config = {"source_channel_id": "123456", "minimum_viewers": 5, "maximum_viewers": 50}
        action = self._definition("channel.raid", config)
        self.assertEqual(validate_action_definition(action)["triggers"][0]["config"], config)
        for invalid in ({"minimum_viewers": True}, {"maximum_viewers": -1},
                        {"minimum_viewers": 9, "maximum_viewers": 2},
                        {"source_channel_id": ""}, {"source_channel_id": "not-numeric"},
                        {"unknown": 1}):
            with self.assertRaises(ValueError):
                validate_action_definition(self._definition("channel.raid", invalid))


class StreamLifecycleTriggerConfigTests(unittest.TestCase):
    def test_stream_lifecycle_accepts_only_bounded_identity_filters(self):
        for trigger_type in ("stream.online", "stream.offline"):
            definition = {"id": "stream-filter", "name": "Stream filter",
                "enabled": True, "options": {"enabled": True},
                "triggers": [{"id": "stream-trigger", "type": trigger_type,
                    "enabled": True, "config": {"platform": "twitch", "channel_id": "channel-1"}}],
                "subactions": []}
            normalized = validate_action_definition(definition)
            self.assertEqual(normalized["triggers"][0]["config"]["channel_id"], "channel-1")

    def test_stream_lifecycle_rejects_unknown_and_invalid_identity_filters(self):
        for trigger_type in ("stream.online", "stream.offline"):
            for config in ({"unexpected": "value"}, {"channel_id": ""}, {"platform": 42}):
                definition = {"id": "stream-filter", "name": "Stream filter",
                    "enabled": True, "options": {"enabled": True},
                    "triggers": [{"id": "stream-trigger", "type": trigger_type,
                        "enabled": True, "config": config}], "subactions": []}
                with self.assertRaises(ValueError):
                    validate_action_definition(definition)


class OfflineSafeOptionTests(unittest.TestCase):
    def test_offline_safe_defaults_false_and_requires_boolean(self):
        action = sample_action()
        normalized = validate_action_definition(action)
        self.assertIs(normalized["options"]["offline_safe"], False)
        action["options"]["offline_safe"] = True
        self.assertIs(validate_action_definition(action)["options"]["offline_safe"], True)
        action["options"]["offline_safe"] = "yes"
        with self.assertRaises(ValueError):
            validate_action_definition(action)


class ModerationTimeoutDefinitionTests(unittest.TestCase):
    def test_timeout_schema_bounds_duration_and_rejects_arbitrary_target(self):
        action = sample_action()
        action["subactions"] = [{"id": "timeout", "type": "moderation.timeout", "enabled": True,
            "name": "Timeout", "config": {"duration_seconds": 300, "reason": "Rule violation"}}]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["config"]["duration_seconds"], 300)
        for config in ({"duration_seconds": 0}, {"duration_seconds": 1_209_601},
                       {"duration_seconds": True}, {"duration_seconds": 60, "user_id": "arbitrary"}):
            action["subactions"][0]["config"] = config
            with self.assertRaises(ValueError):
                validate_action_definition(action)


class ModerationBanDefinitionTests(unittest.TestCase):
    def test_ban_reason_is_bounded_and_unban_rejects_configuration(self):
        action = sample_action()
        action["triggers"] = [{"id": "ban-command", "type": "chat.command", "enabled": True,
            "config": {"command": "!ban"}}]
        action["subactions"] = [{"id": "ban", "type": "moderation.ban", "enabled": True,
            "name": "Ban", "config": {"reason": "Repeated harassment", "operator_confirmed": True}}]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["config"]["reason"],
                         "Repeated harassment")
        action["subactions"][0]["config"] = {"reason": "x" * 501, "operator_confirmed": True}
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action["subactions"] = [{"id": "ban", "type": "moderation.ban", "enabled": True,
            "name": "Ban", "config": {"reason": "", "operator_confirmed": False}}]
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action["subactions"] = [{"id": "unban", "type": "moderation.unban", "enabled": True,
            "name": "Unban", "config": {}}]
        self.assertEqual(validate_action_definition(action)["subactions"][0]["config"], {})
        action["subactions"][0]["config"] = {"user_id": "untrusted"}
        with self.assertRaises(ValueError):
            validate_action_definition(action)


class PermanentBanTriggerScopeTests(unittest.TestCase):
    def test_permanent_ban_rejects_broad_event_and_missing_command_triggers(self):
        action = sample_action()
        action["subactions"] = [{"id": "ban", "type": "moderation.ban", "enabled": True,
            "name": "Ban", "config": {"reason": "", "operator_confirmed": True}}]
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action["triggers"] = [{"id": "broad", "type": "chat.message", "enabled": True,
            "config": {}}]
        with self.assertRaises(ValueError):
            validate_action_definition(action)
        action["triggers"] = [{"id": "command", "type": "chat.command", "enabled": True,
            "config": {"command": "!ban"}},
            {"id": "follow", "type": "channel.follow", "enabled": True, "config": {}}]
        with self.assertRaises(ValueError):
            validate_action_definition(action)


    def test_backup_validation_rejects_non_integer_schema_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            for version in (True, 1.0, "1"):
                altered = dict(backup, schema_version=version)
                with self.subTest(version=version), self.assertRaises(ValueError):
                    action_definitions._validated_action_store_backup(altered)

    def test_store_read_rejects_duplicate_json_object_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            payloads = [
                '{"schema_version":1,"schema_version":1,"revision":0,"actions":[]}',
                '{"schema_version":1,"revision":0,"actions":[],"options":{"enabled":false,"enabled":true}}',
            ]
            for payload in payloads:
                path.write_text(payload, encoding="utf-8")
                with self.subTest(payload=payload):
                    with self.assertRaisesRegex(ValueError, "unreadable"):
                        ActionDefinitionStore(path).snapshot()

    def test_state_mutations_reject_non_string_and_unhashable_values(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            operations = [
                (store.set_action_state, ("action",)),
                (store.set_action_group_state, ("group",)),
                (store.set_subaction_state, ("action", "step")),
                (store.set_trigger_state, ("action", "trigger")),
                (store.set_timer_state, ("action", "trigger")),
                (store.set_file_tail_state, ("action", "trigger")),
            ]
            for method, prefix in operations:
                for state in ([], {}, {"Enabled": True}, 1, None):
                    with self.subTest(method=method.__name__, state=state):
                        with self.assertRaisesRegex(ValueError, "state must be"):
                            method(*prefix, state)

    def test_store_read_rejects_nonstandard_json_numeric_constants(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            payloads = [
                '{"schema_version":1,"revision":0,"actions":[],"extra":NaN}',
                '{"schema_version":1,"revision":0,"actions":[],"extra":Infinity}',
                '{"schema_version":1,"revision":0,"actions":[],"extra":-Infinity}',
                '{"schema_version":1,"revision":0,"actions":[{"config":{"value":NaN}}]}',
            ]
            for payload in payloads:
                path.write_text(payload, encoding="utf-8")
                with self.subTest(payload=payload):
                    with self.assertRaisesRegex(ValueError, "unreadable"):
                        ActionDefinitionStore(path).snapshot()

    def test_store_read_rejects_boolean_and_float_schema_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            for version in (True, 1.0):
                path.write_text(json.dumps({
                    "schema_version": version, "revision": 0, "actions": []
                }), encoding="utf-8")
                with self.subTest(version=version):
                    with self.assertRaisesRegex(ValueError, "invalid"):
                        ActionDefinitionStore(path).snapshot()

    def test_backup_restore_preview_verifies_checksum_and_does_not_mutate_store(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            enabled_action = sample_action()
            enabled_action["enabled"] = True
            enabled_action["options"]["enabled"] = True
            store.save(enabled_action, 0)
            backup = store.export_backup()
            store.save(dict(sample_action(), id="later", name="Later"), 1)
            before = store.snapshot()
            preview = store.preview_backup_restore(backup, 2)
            self.assertTrue(preview["valid"])
            self.assertTrue(preview["integrity_verified"])
            self.assertEqual(preview["backup_revision"], 1)
            self.assertEqual(preview["current_revision"], 2)
            self.assertEqual(preview["action_count"], 1)
            self.assertEqual(preview["enabled_count"], 1)
            self.assertEqual(preview["groups"], [{"name": "Chat", "count": 1}])
            self.assertEqual(store.snapshot(), before)

    def test_backup_restore_preview_rejects_tampering_and_stale_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            store.save(dict(sample_action(), id="later", name="Later"), 1)
            altered = json.loads(json.dumps(backup))
            altered["actions"][0]["name"] = "tampered"
            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                store.preview_backup_restore(altered, 2)
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.preview_backup_restore(backup, 1)

class ActionStoreBackupRestoreTests(unittest.TestCase):
    def test_restore_backup_replaces_store_and_advances_current_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            store.save(dict(sample_action(), id="later", name="Later"), 1)
            restored = store.restore_backup(backup, 2)
            self.assertEqual(restored["revision"], 3)
            self.assertEqual([item["id"] for item in restored["actions"]], ["welcome"])

    def test_restore_rejects_tampering_and_stale_revision_without_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            store.save(dict(sample_action(), id="later", name="Later"), 1)
            before = store.snapshot()
            altered = json.loads(json.dumps(backup))
            altered["actions"][0]["name"] = "tampered"
            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                store.restore_backup(altered, 2)
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.restore_backup(backup, 1)
            self.assertEqual(store.snapshot(), before)

    def test_backup_size_limit_includes_integrity_envelope_on_export_and_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            full_size = len(json.dumps(backup, ensure_ascii=False, sort_keys=True,
                                       separators=(",", ":"), allow_nan=False).encode("utf-8"))
            with patch.object(action_definitions, "MAX_ACTION_STORE_BACKUP_BYTES", full_size - 1):
                with self.assertRaisesRegex(ValueError, "exceeds the supported export size"):
                    store.export_backup()
                with self.assertRaisesRegex(ValueError, "exceeds the supported size"):
                    store.preview_backup_restore(backup, 1)
                with self.assertRaisesRegex(ValueError, "exceeds the supported size"):
                    store.restore_backup(backup, 1)
            self.assertEqual(store.snapshot()["revision"], 1)


class ActionGroupImportPreviewTests(unittest.TestCase):
    def test_preview_reports_add_replace_skip_without_mutating_store(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            bundle = store.export_group("Chat")
            before = store.snapshot()
            preview = store.preview_group_import(bundle, conflict="replace", target_group="Imported")
            self.assertTrue(preview["valid"])
            self.assertEqual(preview["revision"], before["revision"])
            self.assertEqual(preview["imported"], 0)
            self.assertEqual(preview["replaced"], 1)
            self.assertEqual(preview["actions"][0]["outcome"], "replace")
            self.assertEqual(store.snapshot(), before)

    def test_preview_rejects_invalid_package_without_creating_store(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            bundle = {"format": "native-action-group", "schema_version": 1,
                      "group": "Chat", "actions": [sample_action()]}
            bundle["actions"][0]["subactions"][0]["type"] = "arbitrary.code"
            with self.assertRaises(ValueError):
                store.preview_group_import(bundle)
            self.assertFalse(store.path.exists())

    def test_exported_package_detects_tampering_and_legacy_packages_remain_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            package = store.export_group("Chat")
            self.assertEqual(package["integrity"]["algorithm"], "sha256")
            verified = store.preview_group_import(package)
            self.assertTrue(verified["integrity_verified"])
            tampered = json.loads(json.dumps(package))
            tampered["actions"][0]["name"] = "Changed after export"
            with self.assertRaisesRegex(ValueError, "integrity check failed"):
                store.preview_group_import(tampered)
            legacy = dict(package)
            legacy.pop("integrity")
            preview = store.preview_group_import(legacy)
            self.assertFalse(preview["integrity_verified"])
            self.assertEqual(preview["integrity_status"], "legacy_unverified")

    def test_full_store_backup_is_integrity_checked_and_matches_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            backup = store.export_backup()
            self.assertEqual(backup["format"], "native-action-store-backup")
            self.assertEqual(backup["revision"], 1)
            payload = {key: value for key, value in backup.items() if key != "integrity"}
            encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":"), allow_nan=False).encode("utf-8")
            self.assertEqual(backup["integrity"]["digest"], hashlib.sha256(encoded).hexdigest())

    def test_import_package_validators_bound_recursion_errors(self):
        nested = []
        current = nested
        for _ in range(10_000):
            child = []
            current.append(child)
            current = child

        group_package = {
            "format": "native-action-group", "schema_version": 1,
            "group": "Chat", "actions": [nested],
        }
        backup_package = {
            "format": "native-action-store-backup", "schema_version": 1,
            "revision": 0, "actions": [nested],
            "integrity": {"algorithm": "sha256", "digest": "0" * 64},
        }
        with self.assertRaisesRegex(ValueError, "cannot be serialized"):
            action_definitions._validated_group_package(group_package)
        with self.assertRaisesRegex(ValueError, "cannot be serialized"):
            action_definitions._validated_action_store_backup(backup_package)

    def test_preview_rejects_unknown_conflict_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            bundle = {"format": "native-action-group", "schema_version": 1,
                      "group": "Chat", "actions": [sample_action()]}
            with self.assertRaisesRegex(ValueError, "Conflict policy"):
                store.preview_group_import(bundle, conflict="merge")
            with self.assertRaisesRegex(ValueError, "Conflict policy"):
                store.preview_group_import(bundle, conflict=[])
            with self.assertRaisesRegex(ValueError, "schema version"):
                store.preview_group_import(dict(bundle, schema_version=True))


    def test_group_import_and_export_enforce_package_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            package = store.export_group("Chat")
            complete_size = len(json.dumps(
                package, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False,
            ).encode("utf-8"))
            with patch.object(
                action_definitions, "MAX_ACTION_GROUP_PACKAGE_BYTES", complete_size - 1,
            ):
                with self.assertRaisesRegex(ValueError, "2 MiB size"):
                    store.preview_group_import(package)
                with self.assertRaisesRegex(ValueError, "2 MiB export size"):
                    store.export_group("Chat")


class ActionGroupPortabilityTests(unittest.TestCase):
    def test_group_export_import_round_trip_and_retarget(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(sample_action(), 0)
            bundle = store.export_group("Chat")
            self.assertEqual(bundle["format"], "native-action-group")
            self.assertEqual(len(bundle["actions"]), 1)
            target = store.import_group(bundle, 1, target_group="Imported", conflict="skip")
            self.assertEqual(target["imported"], 0)
            self.assertEqual(target["skipped"], 1)
            self.assertEqual(target["revision"], 1)
            replacement = store.import_group(bundle, 1, target_group="Imported", conflict="replace")
            self.assertEqual(replacement["replaced"], 1)
            self.assertEqual(replacement["actions"][0]["group"], "Imported")
            self.assertEqual(replacement["revision"], 2)

    def test_import_rejects_malformed_or_mixed_group_package_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            before = store.snapshot()
            bundle = {"format": "native-action-group", "schema_version": 1,
                      "group": "Chat", "actions": [sample_action()]}
            bundle["actions"][0]["group"] = "Other"
            with self.assertRaises(ValueError):
                store.import_group(bundle, 0)
            self.assertEqual(store.snapshot(), before)

    def test_import_checks_revision_and_unknown_conflict_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            bundle = {"format": "native-action-group", "schema_version": 1,
                      "group": "Chat", "actions": [sample_action()]}
            with self.assertRaisesRegex(RuntimeError, "conflict"):
                store.import_group(bundle, 1)
            with self.assertRaisesRegex(ValueError, "Conflict policy"):
                store.import_group(bundle, 0, conflict="merge")


class ConditionalActionDefinitionTests(unittest.TestCase):
    def test_validates_typed_condition_group(self):
        action = sample_action()
        action["subactions"] = [{
            "id": "condition-1", "type": "condition", "enabled": True,
            "name": "Viewer level", "config": {
                "source": "variable", "name": "viewer_level",
                "operator": "greater_or_equal", "value": 10,
            },
            "children": [{"id": "inside", "type": "log.write", "enabled": True,
                          "name": "Inside", "config": {"message": "matched", "level": "info"}}],
        }]
        validated = validate_action_definition(action)
        self.assertEqual(validated["subactions"][0]["type"], "condition")
        self.assertEqual(validated["subactions"][0]["children"][0]["id"], "inside")

    def test_argument_set_accepts_bounded_json_values_and_rejects_unknown_fields(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "set-argument", "type": "argument.set", "enabled": True,
            "config": {"name": "viewer", "value": "alice"},
        }]
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["subactions"][0]["config"]["value"], "alice")
        definition["subactions"][0]["config"]["extra"] = True
        with self.assertRaises(ValueError):
            validate_action_definition(definition)
        definition["subactions"][0]["config"] = {"name": "viewer"}
        with self.assertRaises(ValueError):
            validate_action_definition(definition)

    def test_rejects_invalid_condition_source_operator_value_and_children(self):
        base = {"id": "condition-1", "type": "condition", "enabled": True,
                "name": "Check", "config": {"source": "variable", "name": "x",
                "operator": "equals", "value": 1}, "children": []}
        for change in (
            {"config": {"source": "environment", "name": "x", "operator": "equals", "value": 1}},
            {"config": {"source": "variable", "name": "x", "operator": "execute", "value": 1}},
            {"config": {"source": "variable", "name": "x", "operator": "equals", "value": {"secret": 1}}},
            {"config": {"source": "variable", "name": "x", "operator": "truthy", "value": True}},
            {"children": None},
        ):
            action = sample_action()
            step = dict(base)
            step.update(change)
            action["subactions"] = [step]
            with self.assertRaises((ValueError, TypeError)):
                validate_action_definition(action)

class ConditionalCaseInsensitiveOperatorSchemaTests(unittest.TestCase):
    def test_case_insensitive_equality_operators_are_validated(self):
        for operator in ("equals_ignore_case", "not_equals_ignore_case"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Case insensitive",
                "config": {"source": "variable", "name": "value",
                           "operator": operator, "value": "HELLO"},
                "children": [],
            }]
            self.assertEqual(validate_action_definition(definition)["subactions"][0]["config"]["operator"], operator)

    def test_case_insensitive_equality_rejects_non_text_comparisons(self):
        for operator in ("equals_ignore_case", "not_equals_ignore_case"):
            for value in (1, True, None):
                with self.subTest(operator=operator, value=value):
                    definition = sample_action()
                    definition["subactions"] = [{
                        "id": "condition", "type": "condition", "enabled": True,
                        "name": "Case insensitive",
                        "config": {"source": "variable", "name": "value",
                                   "operator": operator, "value": value},
                        "children": [],
                    }]
                    with self.assertRaises(ValueError):
                        validate_action_definition(definition)


class ConditionalRegexSchemaTests(unittest.TestCase):
    def _definition(self, pattern):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Regex condition",
            "config": {"source": "variable", "name": "message",
                       "operator": "regex_match", "value": pattern},
            "children": [],
        }]
        return definition

    def test_regex_schema_accepts_safe_pattern(self):
        validated = validate_action_definition(self._definition(r"(?P<word>[a-z]+)"))
        self.assertEqual(validated["subactions"][0]["config"]["value"], r"(?P<word>[a-z]+)")

    def test_regex_schema_rejects_unsafe_or_invalid_patterns(self):
        patterns = (r"(a)\1", r"(?=a)", r"(a)+", r"(")
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                with self.assertRaises(ValueError, msg=f"Accepted unsafe regex pattern: {pattern!r}"):
                    validate_action_definition(self._definition(pattern))

    def test_regex_schema_rejects_more_than_32_capture_groups(self):
        pattern = "".join("(a)" for _ in range(33))
        with self.assertRaises(ValueError):
            validate_action_definition(self._definition(pattern))


    def test_regex_schema_rejects_backreferences_and_lookarounds(self):
        patterns = (r"(a)\\1", r"(?=a)", r"(?!a)", r"(?<=a)", r"(?>a)")
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                with self.assertRaises(ValueError):
                    validate_action_definition(self._definition(pattern))

    def test_regex_schema_accepts_dotnet_named_capture_syntax(self):
        for pattern in (r"(?<word>[a-z]+)", r"(?'word'[a-z]+)",
                        r"(?<word>[a-z]+)-(?'digits'[0-9]+)"):
            with self.subTest(pattern=pattern):
                validated = validate_action_definition(self._definition(pattern))
                self.assertEqual(validated["subactions"][0]["config"]["value"], pattern)


class ConditionalStringOperatorSchemaTests(unittest.TestCase):
    def test_starts_with_and_ends_with_are_valid_condition_operators(self):
        for operator in ("starts_with", "ends_with"):
            with self.subTest(operator=operator):
                definition = sample_action()
                definition["subactions"] = [{
                    "id": "condition", "type": "condition", "enabled": True,
                    "name": "Condition",
                    "config": {"source": "variable", "name": "message",
                               "operator": operator, "value": "hello"},
                    "children": [],
                }]
                normalized = validate_action_definition(definition)
                self.assertEqual(normalized["subactions"][0]["config"]["operator"], operator)

class ConditionalEmptyOperatorSchemaTests(unittest.TestCase):
    def test_empty_operators_do_not_require_comparison_value(self):
        for operator in ("is_empty", "is_not_empty"):
            with self.subTest(operator=operator):
                definition = sample_action()
                definition["subactions"] = [{
                    "id": "condition", "type": "condition", "enabled": True,
                    "name": "Empty check",
                    "config": {"source": "variable", "name": "value", "operator": operator},
                    "children": [],
                }]
                normalized = validate_action_definition(definition)
                self.assertEqual(normalized["subactions"][0]["config"]["operator"], operator)

    def test_empty_operators_reject_unexpected_comparison_value(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Empty check",
            "config": {"source": "variable", "name": "value", "operator": "is_empty", "value": ""},
            "children": [],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(definition)


class ConditionalExistenceOperatorSchemaTests(unittest.TestCase):
    def test_existence_operators_do_not_require_comparison_value(self):
        for operator in ("exists", "not_exists"):
            with self.subTest(operator=operator):
                definition = sample_action()
                definition["subactions"] = [{
                    "id": "condition", "type": "condition", "enabled": True,
                    "name": "Optional value",
                    "config": {"source": "variable", "name": "optional", "operator": operator},
                    "children": [],
                }]
                normalized = validate_action_definition(definition)
                self.assertEqual(normalized["subactions"][0]["config"]["operator"], operator)

    def test_existence_operators_reject_comparison_value(self):
        for operator in ("exists", "not_exists"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Optional value",
                "config": {"source": "variable", "name": "optional", "operator": operator, "value": None},
                "children": [],
            }]
            with self.subTest(operator=operator), self.assertRaises(ValueError):
                validate_action_definition(definition)


class ConditionalMembershipOperatorSchemaTests(unittest.TestCase):
    def test_membership_operators_accept_bounded_scalar_lists(self):
        for operator in ("one_of", "not_one_of"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Membership",
                "config": {"source": "variable", "name": "role", "operator": operator,
                           "value": ["vip", "moderator", None, 2, False]},
                "children": [],
            }]
            normalized = validate_action_definition(definition)
            self.assertEqual(normalized["subactions"][0]["config"]["value"],
                             ["vip", "moderator", None, 2, False])

    def test_membership_operators_reject_nested_values_and_oversized_lists(self):
        for value in ([{"role": "vip"}], [["vip"]], list(range(101))):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Membership",
                "config": {"source": "variable", "name": "role", "operator": "one_of",
                           "value": value},
                "children": [],
            }]
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_action_definition(definition)


    def test_case_insensitive_membership_operators_accept_text_lists(self):
        for operator in ("one_of_ignore_case", "not_one_of_ignore_case"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Case-insensitive membership",
                "config": {"source": "variable", "name": "role", "operator": operator,
                           "value": ["VIP", "Moderator"]},
                "children": [],
            }]
            normalized = validate_action_definition(definition)
            self.assertEqual(normalized["subactions"][0]["config"]["value"], ["VIP", "Moderator"])

    def test_case_insensitive_membership_operators_reject_non_text_items(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Case-insensitive membership",
            "config": {"source": "variable", "name": "role", "operator": "one_of_ignore_case",
                       "value": ["VIP", 7]},
            "children": [],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(definition)

    def test_case_insensitive_string_operators_are_valid(self):
        for operator in ("contains_ignore_case", "starts_with_ignore_case", "ends_with_ignore_case"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Case-insensitive text",
                "config": {"source": "variable", "name": "message", "operator": operator,
                           "value": "hello"},
                "children": [],
            }]
            normalized = validate_action_definition(definition)
            self.assertEqual(normalized["subactions"][0]["config"]["operator"], operator)


    def test_case_insensitive_string_operators_reject_empty_values(self):
        for operator in ("contains_ignore_case", "starts_with_ignore_case", "ends_with_ignore_case"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "condition", "type": "condition", "enabled": True,
                "name": "Case-insensitive text",
                "config": {"source": "variable", "name": "message", "operator": operator,
                           "value": ""},
                "children": [],
            }]
            with self.subTest(operator=operator), self.assertRaises(ValueError):
                validate_action_definition(definition)


class ConditionalElseBranchSchemaTests(unittest.TestCase):
    def test_else_branch_is_validated_and_normalized_recursively(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "name": "Branch",
            "config": {"source": "variable", "name": "flag", "operator": "truthy"},
            "children": [{"id": "yes", "type": "log.write", "enabled": True,
                          "name": "Yes", "config": {"message": "yes"}}],
            "else_children": [{"id": "no", "type": "log.write", "enabled": True,
                               "name": "No", "config": {"message": "no"}}],
        }]
        normalized = validate_action_definition(definition)
        condition = normalized["subactions"][0]
        self.assertEqual(condition["children"][0]["id"], "yes")
        self.assertEqual(condition["else_children"][0]["id"], "no")

    def test_else_branch_is_rejected_on_non_condition_steps(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "group", "type": "group", "enabled": True, "name": "Group",
            "config": {"random": False}, "children": [], "else_children": [],
        }]
        with self.assertRaises(ValueError):
            validate_action_definition(definition)


class ConditionalElseBranchSafetyTests(unittest.TestCase):
    def _condition(self, true_steps, else_steps):
        return {
            "id": "branch", "type": "condition", "enabled": True,
            "name": "Branch",
            "config": {"source": "variable", "name": "flag", "operator": "truthy"},
            "children": true_steps, "else_children": else_steps,
        }

    def test_permanent_ban_in_else_branch_still_requires_command_only_trigger(self):
        definition = sample_action()
        definition["subactions"] = [self._condition([], [{
            "id": "ban", "type": "moderation.ban", "enabled": True,
            "name": "Ban", "config": {"operator_confirmed": True},
        }])]
        with self.assertRaisesRegex(ValueError, "chat-command triggers only"):
            validate_action_definition(definition)

    def test_ids_must_be_unique_across_true_and_else_branches(self):
        definition = sample_action()
        definition["subactions"] = [self._condition(
            [{"id": "shared", "type": "log.write", "enabled": True,
              "name": "True", "config": {"message": "true"}}],
            [{"id": "shared", "type": "log.write", "enabled": True,
              "name": "Else", "config": {"message": "else"}}],
        )]
        with self.assertRaisesRegex(ValueError, "(?i)ids must be unique"):
            validate_action_definition(definition)


class AccountScopedTriggerFilterDefinitionTests(unittest.TestCase):
    def test_account_id_filter_is_validated_and_preserved_for_trigger_families(self):
        for trigger_type in ("chat.message", "chat.command", "channel.follow", "channel.subscription", "channel.raid", "channel.reward_redemption", "channel.reward_redemption_update", "channel.ad_break.begin", "stream.online", "stream.offline"):
            config = {"account_id": "account-123"}
            if trigger_type == "chat.command": config["command"] = "!hello"
            definition = sample_action()
            definition["triggers"] = [{"id":"account-filter","type":trigger_type,"enabled":True,"config":config}]
            with self.subTest(trigger_type=trigger_type):
                normalized = validate_action_definition(definition)
                self.assertEqual(normalized["triggers"][0]["config"]["account_id"], "account-123")

    def test_account_id_filter_rejects_blank_and_oversized_values(self):
        for account_id in ("", "x" * 257):
            definition = sample_action()
            definition["triggers"] = [{"id":"account-filter","type":"channel.follow","enabled":True,"config":{"account_id":account_id}}]
            with self.subTest(account_id=account_id), self.assertRaises(ValueError):
                validate_action_definition(definition)


class AdBreakTriggerDefinitionTests(unittest.TestCase):
    def test_ad_break_trigger_accepts_optional_identity_filters(self):
        definition = sample_action()
        definition["triggers"] = [{"id":"ad-break","type":"channel.ad_break.begin","enabled":True,
                                   "config":{"platform":"twitch","channel_id":"broadcaster-1","actor_id":"requester-1"}}]
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["triggers"][0]["config"],
                         {"platform":"twitch","channel_id":"broadcaster-1","actor_id":"requester-1"})

    def test_ad_break_trigger_rejects_unsupported_filters(self):
        definition = sample_action()
        definition["triggers"] = [{"id":"ad-break","type":"channel.ad_break.begin","enabled":True,
                                   "config":{"duration_seconds":30}}]
        with self.assertRaisesRegex(ValueError, "Ad-break trigger config contains unsupported fields"):
            validate_action_definition(definition)


class RewardRedemptionUpdateTriggerDefinitionTests(unittest.TestCase):
    def test_reward_update_trigger_reuses_bounded_redemption_filters(self):
        definition = sample_action()
        definition["triggers"] = [{
            "id": "reward-update", "type": "channel.reward_redemption_update", "enabled": True,
            "config": {"reward_id": "123456", "redemption_id": "654321",
                       "status": "fulfilled", "minimum_cost": 10},
        }]
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["triggers"][0]["config"],
                         {"reward_id": "123456", "redemption_id": "654321",
                          "status": "FULFILLED", "minimum_cost": 10})

    def test_reward_update_trigger_rejects_invalid_status_and_unknown_fields(self):
        for config in ({"status": "pending"}, {"unsupported_filter": "value"}):
            definition = sample_action()
            definition["triggers"] = [{"id": "reward-update",
                "type": "channel.reward_redemption_update", "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(definition)



class SubscriptionEventTypeFilterDefinitionTests(unittest.TestCase):
    def test_subscription_trigger_accepts_supported_event_subtypes(self):
        definition = sample_action()
        definition["triggers"] = [{
            "id": "subscription", "type": "channel.subscription", "enabled": True,
            "config": {"event_types": ["channel.subscription.gift", "channel.subscription.end"]},
        }]
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["triggers"][0]["config"]["event_types"],
                         ["channel.subscription.gift", "channel.subscription.end"])

    def test_subscription_trigger_rejects_empty_duplicate_and_unknown_subtypes(self):
        for event_types in ([], ["channel.subscribe", "channel.subscribe"], ["channel.cheer"], "channel.subscribe"):
            definition = sample_action()
            definition["triggers"] = [{
                "id": "subscription", "type": "channel.subscription", "enabled": True,
                "config": {"event_types": event_types},
            }]
            with self.subTest(event_types=event_types), self.assertRaisesRegex(ValueError, "event_types"):
                validate_action_definition(definition)


class NativeActionFlowControlDefinitionTests(unittest.TestCase):
    def test_stop_flow_step_is_valid_without_configuration(self):
        from action_definitions import validate_action_definition
        definition = {"id": "stop-flow", "name": "Stop flow", "enabled": True,
            "options": {"enabled": True}, "triggers": [],
            "subactions": [{"id": "stop", "type": "flow.stop", "enabled": True, "config": {}}]}
        normalized = validate_action_definition(definition)
        self.assertEqual(normalized["subactions"][0]["type"], "flow.stop")

    def test_stop_flow_rejects_configuration(self):
        from action_definitions import validate_action_definition
        definition = {"id": "stop-flow", "name": "Stop flow", "enabled": True,
            "options": {"enabled": True}, "triggers": [],
            "subactions": [{"id": "stop", "type": "flow.stop", "enabled": True,
                            "config": {"target": "other"}}]}
        with self.assertRaises(ValueError):
            validate_action_definition(definition)


class NativeLoopControlDefinitionTests(unittest.TestCase):
    def test_loop_controls_are_allowlisted_and_accept_empty_config(self):
        for kind in ("logic.loop-break", "logic.loop-continue"):
            definition = {"id":"loop-control","name":"Loop control","enabled":True,
                "options":{"enabled":True},"triggers":[],
                "subactions":[{"id":"step","type":kind,"enabled":True,"config":{}}]}
            normalized = validate_action_definition(definition)
            self.assertEqual(normalized["subactions"][0]["type"], kind)

    def test_loop_controls_reject_configuration(self):
        for kind in ("logic.loop-break", "logic.loop-continue"):
            definition = {"id":"loop-control","name":"Loop control","enabled":True,
                "options":{"enabled":True},"triggers":[],
                "subactions":[{"id":"step","type":kind,"enabled":True,"config":{"target":"outer"}}]}
            with self.assertRaises(ValueError):
                validate_action_definition(definition)


class NativeQueueControlDefinitionTests(unittest.TestCase):
    def test_queue_control_steps_accept_named_or_all_queue(self):
        from action_definitions import validate_action_definition
        for kind in ("queue.pause", "queue.resume", "queue.clear"):
            for queue_id in ("default", "secondary.queue-1", "all"):
                definition = {"id": "queue-control", "name": "Queue control",
                    "enabled": True, "options": {"enabled": True}, "triggers": [],
                    "subactions": [{"id": "step", "type": kind, "enabled": True,
                                    "config": {"queue_id": queue_id}}]}
                normalized = validate_action_definition(definition)
                self.assertEqual(normalized["subactions"][0]["config"]["queue_id"], queue_id)

    def test_queue_control_rejects_invalid_or_extra_configuration(self):
        from action_definitions import validate_action_definition
        for config in ({"queue_id": ""}, {"queue_id": "bad id"},
                       {"queue_id": "default", "force": True}):
            definition = {"id": "queue-control", "name": "Queue control",
                "enabled": True, "options": {"enabled": True}, "triggers": [],
                "subactions": [{"id": "step", "type": "queue.clear", "enabled": True,
                                "config": config}]}
            with self.assertRaises(ValueError):
                validate_action_definition(definition)

 
class TwitchRecentChannelLookupDefinitionTests(unittest.TestCase):
    def test_recent_followers_and_subscribers_validate_pagination_configuration(self):
        for kind, default_name in (
            ("twitch.channel.recent_followers", "twitchRecentFollowers"),
            ("twitch.channel.recent_subscribers", "twitchRecentSubscribers"),
        ):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "recent-lookup", "type": kind, "enabled": True,
                "name": "Recent Twitch lookup", "config": {"first": "25", "after": "cursor-1"},
            }]
            with self.subTest(kind=kind):
                config = validate_action_definition(definition)["subactions"][0]["config"]
                self.assertEqual(config["first"], 25)
                self.assertEqual(config["after"], "cursor-1")
                self.assertEqual(config["variable_name"], default_name)

    def test_recent_lookup_rejects_invalid_pagination_and_unknown_fields(self):
        for kind in ("twitch.channel.recent_followers", "twitch.channel.recent_subscribers"):
            for config in (
                {"first": 0}, {"first": 101}, {"first": True},
                {"after": "bad cursor"}, {"after": "x" * 513},
                {"broadcaster_id": "not-numeric"}, {"unexpected": True},
            ):
                definition = sample_action()
                definition["subactions"] = [{
                    "id": "recent-lookup", "type": kind, "enabled": True,
                    "name": "Recent Twitch lookup", "config": config,
                }]
                with self.subTest(kind=kind, config=config), self.assertRaises(ValueError, msg=f"Accepted invalid pinned-chat config for {kind}: {config!r}"):
                    validate_action_definition(definition)



    def test_recent_followers_and_subscribers_are_persistable(self):
        for kind in ("twitch.channel.recent_followers", "twitch.channel.recent_subscribers"):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "recent-lookup", "type": kind, "enabled": True,
                "name": "Recent Twitch lookup", "config": {},
            }]
            with self.subTest(kind=kind):
                validated = validate_action_definition(definition)
                self.assertEqual(validated["subactions"][0]["type"], kind)


class MalformedSubactionTypeDefinitionTests(unittest.TestCase):
    def test_non_string_subaction_types_raise_value_error(self):
        for kind in (None, 1, True, [], {}, ["log.write"], {"type": "log.write"}):
            definition = sample_action()
            definition["subactions"] = [{
                "id": "malformed-type", "type": kind, "enabled": True,
                "name": "Malformed", "config": {},
            }]
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "Unsupported sub-action type"):
                validate_action_definition(definition)

    def test_valid_string_subaction_type_remains_supported(self):
        definition = sample_action()
        definition["subactions"] = [{
            "id": "valid-type", "type": "log.write", "enabled": True,
            "name": "Log", "config": {"message": "hello"},
        }]
        self.assertEqual(validate_action_definition(definition)["subactions"][0]["type"], "log.write")

 
class MalformedTriggerTypeDefinitionTests(unittest.TestCase):
    def test_non_string_trigger_types_raise_value_error(self):
        for trigger_type in (None, 1, True, [], {}, ["chat.message"], {"type": "chat.message"}):
            definition = sample_action()
            definition["triggers"] = [{
                "id": "malformed-trigger", "type": trigger_type,
                "enabled": True, "config": {},
            }]
            with self.subTest(trigger_type=trigger_type), self.assertRaisesRegex(ValueError, "Unsupported trigger type"):
                validate_action_definition(definition)

    def test_valid_string_trigger_type_remains_supported(self):
        definition = sample_action()
        definition["triggers"] = [{
            "id": "valid-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        self.assertEqual(validate_action_definition(definition)["triggers"][0]["type"], "chat.message")


class TwitchPredictionDefinitionTests(unittest.TestCase):
    def _validate_step(self, kind, config):
        item = sample_action()
        item["subactions"] = [{"id": "prediction", "type": kind, "enabled": True, "config": config}]
        return validate_action_definition(item)["subactions"][0]["config"]

    def test_prediction_create_normalizes_defaults_and_rejects_bad_values(self):
        self.assertEqual(self._validate_step("twitch.prediction.create", {
            "title": "Will it happen?", "outcomes": [" Yes ", "No"],
        }), {"title": "Will it happen?", "outcomes": ["Yes", "No"], "prediction_window": 300})
        invalid = [
            {"title": "", "outcomes": ["Yes", "No"]},
            {"title": "Question", "outcomes": ["Yes"]},
            {"title": "Question", "outcomes": ["Yes", " yes "]},
            {"title": "Question", "outcomes": ["Yes", "No"], "prediction_window": True},
            {"title": "Question", "outcomes": ["Yes", "No"], "prediction_window": 29},
            {"title": "Question", "outcomes": ["Yes", "No"], "unexpected": True},
        ]
        for config in invalid:
            with self.subTest(config=config), self.assertRaises(ValueError):
                self._validate_step("twitch.prediction.create", config)

    def test_prediction_resolve_and_cancel_require_exact_identifiers(self):
        self.assertEqual(self._validate_step("twitch.prediction.resolve", {
            "prediction_id": "prediction-1", "winning_outcome_id": "outcome-1",
        }), {"prediction_id": "prediction-1", "winning_outcome_id": "outcome-1"})
        self.assertEqual(self._validate_step("twitch.prediction.cancel", {
            "prediction_id": "prediction-1",
        }), {"prediction_id": "prediction-1"})
        for kind, config in (
            ("twitch.prediction.resolve", {"prediction_id": "prediction-1"}),
            ("twitch.prediction.resolve", {"prediction_id": "prediction-1", "winning_outcome_id": "outcome-1", "cancel": True}),
            ("twitch.prediction.cancel", {"prediction_id": "prediction-1", "winning_outcome_id": "outcome-1"}),
            ("twitch.prediction.cancel", {"prediction_id": ""}),
        ):
            with self.subTest(kind=kind, config=config), self.assertRaises(ValueError):
                self._validate_step(kind, config)


class TwitchStreamScheduleDefinitionTests(unittest.TestCase):
    def test_schedule_action_validates_optional_cursor_and_output_prefix(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "schedule", "type": "twitch.channel.schedule", "enabled": True,
            "config": {"broadcaster_id": "123", "cursor": "opaque-cursor_1",
                       "variable_name": "nextSchedule"},
        }]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"]["cursor"], "opaque-cursor_1")
        self.assertEqual(normalized["subactions"][0]["config"]["variable_name"], "nextSchedule")
        for config in (
            {"broadcaster_id": "abc"},
            {"cursor": "contains whitespace"},
            {"cursor": "x" * 513},
            {"unexpected": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "bad-schedule", "type": "twitch.channel.schedule", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


class TwitchChannelLanguageDefinitionTests(unittest.TestCase):
    def test_channel_language_accepts_valid_configuration_and_rejects_invalid_values(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "set-language", "type": "twitch.channel.set_language", "enabled": True,
            "config": {"broadcaster_id": "123", "language": "en"},
        }]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"],
                         {"broadcaster_id": "123", "language": "en"})
        for config in ({"language": "EN"}, {"language": "english"}, {"language": "e"}, {"language": " en"},
                       {"language": "en", "extra": True}, {"broadcaster_id": "bad", "language": "en"}):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "set-language", "type": "twitch.channel.set_language", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


class TwitchChannelTagsDefinitionTests(unittest.TestCase):
    def test_channel_tags_accept_valid_configuration_and_reject_invalid_values(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "set-tags", "type": "twitch.channel.set_tags", "enabled": True,
            "config": {"broadcaster_id": "123", "tags": ["English", "Cozy"]},
        }]
        self.assertEqual(
            validate_action_definition(item)["subactions"][0]["config"],
            {"broadcaster_id": "123", "tags": ["English", "Cozy"]},
        )
        clear_tags = sample_action()
        clear_tags["subactions"] = [{
            "id": "set-tags", "type": "twitch.channel.set_tags", "enabled": True,
            "config": {"tags": []},
        }]
        self.assertEqual(
            validate_action_definition(clear_tags)["subactions"][0]["config"],
            {"tags": []},
        )
        for config in (
            {"tags": [" "]}, {"tags": ["x" * 26]},
            {"tags": ["English", "english"]}, {"tags": ["one"] * 11},
            {"tags": ["bad\nvalue"]}, {"tags": ["ok"], "extra": True},
            {"broadcaster_id": "bad", "tags": ["ok"]},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "set-tags", "type": "twitch.channel.set_tags", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


class TwitchPinnedChatDefinitionTests(unittest.TestCase):
    def test_get_pinned_message_has_no_configuration(self):
        item = sample_action()
        item["subactions"] = [{"id": "get-pin", "type": "twitch.chat.pin.get", "enabled": True, "config": {}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"], {"variable_name": "twitchPinnedMessage"})
        item["subactions"][0]["config"] = {"broadcaster_id": "1001"}
        with self.assertRaises(ValueError):
            validate_action_definition(item)
        item["subactions"][0]["config"] = {"variable_name": "bad-name"}
        with self.assertRaises(ValueError):
            validate_action_definition(item)


    def test_pin_and_duration_update_accept_bounded_duration(self):
        for kind in ("twitch.chat.pin", "twitch.chat.pin_duration.update"):
            item = sample_action()
            item["subactions"] = [{
                "id": "pin-message", "type": kind, "enabled": True,
                "config": {"message_id": "msg-abc", "duration_seconds": 300},
            }]
            config = validate_action_definition(item)["subactions"][0]["config"]
            self.assertEqual(config["duration_seconds"], 300)

    def test_pinned_message_actions_reject_invalid_ids_and_durations(self):
        cases = [
            ("twitch.chat.pin", {"message_id": "bad\n", "duration_seconds": 300}),
            ("twitch.chat.pin", {"message_id": "msg", "duration_seconds": True}),
            ("twitch.chat.pin_duration.update", {"message_id": "msg", "duration_seconds": 29}),
            ("twitch.chat.unpin", {"message_id": "msg", "duration_seconds": 30}),
        ]
        for kind, config in cases:
            item = sample_action()
            item["subactions"] = [{"id": "pin-message", "type": kind, "enabled": True, "config": config}]
            with self.subTest(kind=kind, config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


class TwitchChatClearDefinitionTests(unittest.TestCase):
    def test_chat_clear_requires_explicit_confirmation(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "clear-chat", "type": "twitch.chat.clear", "enabled": True,
            "config": {"confirm": True},
        }]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"], {"confirm": True})

    def test_chat_clear_rejects_missing_or_malformed_confirmation(self):
        for config in ({}, {"confirm": False}, {"confirm": 1}, {"confirm": True, "extra": "x"}):
            item = sample_action()
            item["subactions"] = [{
                "id": "clear-chat", "type": "twitch.chat.clear", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


class TwitchChatAnnouncementDefinitionTests(unittest.TestCase):
    def test_announcement_accepts_message_and_supported_color(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "announcement", "type": "twitch.chat.announcement.send", "enabled": True,
            "config": {"message": "Hello chat", "color": "purple"},
        }]
        normalized = validate_action_definition(item)
        self.assertEqual(normalized["subactions"][0]["config"],
                         {"message": "Hello chat", "color": "purple"})

    def test_announcement_defaults_color_and_rejects_invalid_configuration(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "announcement", "type": "twitch.chat.announcement.send", "enabled": True,
            "config": {"message": "Hello chat"},
        }]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["color"], "primary")
        for config in (
            {"message": ""},
            {"message": "x" * 501},
            {"message": "bad\nmessage"},
            {"message": "hello", "color": "yellow"},
            {"message": "hello", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{
                "id": "announcement", "type": "twitch.chat.announcement.send", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


class TwitchChannelPointsActionDefinitionTests(unittest.TestCase):
    def test_reward_lookup_accepts_defaults_and_manageable_filter(self):
        item = sample_action()
        item["subactions"] = [{"id": "rewards", "type": "twitch.channel_points.rewards.get",
                               "enabled": True, "config": {"manageable_only": True, "variable_name": "myRewards"}}]
        config = validate_action_definition(item)["subactions"][0]["config"]
        self.assertEqual(config, {"manageable_only": True, "variable_name": "myRewards"})

    def test_reward_lookup_rejects_malformed_configuration(self):
        for config in ({"manageable_only": "yes"}, {"variable_name": "bad-name"}, {"extra": True}):
            item = sample_action()
            item["subactions"] = [{"id": "rewards", "type": "twitch.channel_points.rewards.get",
                                   "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(item)

    def test_redemption_lookup_validates_page_and_output_configuration(self):
        item = sample_action()
        item["subactions"] = [{"id": "redemptions", "type": "twitch.channel_points.redemptions.get",
            "enabled": True, "config": {"reward_id": "123456", "status": "FULFILLED",
            "first": 25, "after": "cursor", "variable_name": "history"}}]
        config = validate_action_definition(item)["subactions"][0]["config"]
        self.assertEqual(config["status"], "FULFILLED")
        self.assertEqual(config["first"], 25)
        self.assertEqual(config["variable_name"], "history")
        for config in (
            {"reward_id": ""},
            {"reward_id": "123456", "status": "PENDING"},
            {"reward_id": "123456", "status": ["FULFILLED"]},
            {"reward_id": "123456", "first": 0},
            {"reward_id": "123456", "first": True},
            {"reward_id": "123456", "after": ""},
            {"reward_id": "123456", "variable_name": "bad-name"},
            {"reward_id": "123456", "extra": True},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "redemptions", "type": "twitch.channel_points.redemptions.get",
                "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_reward_delete_requires_one_valid_reward_id(self):
        item = sample_action()
        item["subactions"] = [{"id": "delete", "type": "twitch.channel_points.reward.delete",
                               "enabled": True, "config": {"reward_id": "123456"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"],
                         {"reward_id": "123456"})
        for config in ({}, {"reward_id": ""}, {"reward_id": "bad id"},
                       {"reward_id": "123456", "extra": True}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "delete", "type": "twitch.channel_points.reward.delete",
                                      "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_reward_update_requires_reward_and_nonempty_updates(self):
        item = sample_action()
        item["subactions"] = [{"id": "edit", "type": "twitch.channel_points.reward.update",
                               "enabled": True, "config": {"reward_id": "123456", "updates": {"cost": 250}}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["updates"], {"cost": 250})
        for config in ({"reward_id": "123456", "updates": {}},
                       {"reward_id": "", "updates": {"cost": 250}},
                       {"reward_id": "123456", "updates": {"cost": 250}, "extra": True}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "edit", "type": "twitch.channel_points.reward.update",
                                      "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_redemption_exact_lookup_preserves_status_agnostic_configuration(self):
        item = sample_action()
        item["subactions"] = [{"id": "lookup", "type": "twitch.channel_points.redemptions.get",
            "enabled": True, "config": {"reward_id": "123456", "redemption_id": "654321"}}]
        config = validate_action_definition(item)["subactions"][0]["config"]
        self.assertEqual(config["redemption_id"], "654321")
        self.assertNotIn("status", config)
        self.assertEqual(config["first"], 50)
        invalid = sample_action()
        invalid["subactions"] = [{"id": "lookup", "type": "twitch.channel_points.redemptions.get",
            "enabled": True, "config": {"reward_id": "123456", "redemption_id": "bad id"}}]
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_redemption_reconcile_requires_exact_identity_and_terminal_state(self):
        item = sample_action()
        item["subactions"] = [{"id": "reconcile", "type": "twitch.channel_points.redemption.reconcile",
            "enabled": True, "config": {"reward_id": "123456", "redemption_id": "654321",
                                       "status": "FULFILLED"}}]
        config = validate_action_definition(item)["subactions"][0]["config"]
        self.assertEqual(config["status"], "FULFILLED")
        for config in (
            {"reward_id": "123456", "redemption_id": "654321", "status": "UNFULFILLED"},
            {"reward_id": "123456", "redemption_id": "bad id", "status": "FULFILLED"},
            {"reward_id": "123456", "status": "FULFILLED"},
        ):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "reconcile", "type": "twitch.channel_points.redemption.reconcile",
                "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_redemption_update_only_accepts_terminal_status(self):
        item = sample_action()
        item["subactions"] = [{"id": "redeem", "type": "twitch.channel_points.redemption.update",
                               "enabled": True, "config": {"reward_id": "123456",
                               "redemption_id": "654321", "status": "FULFILLED"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["status"], "FULFILLED")
        for status in ("UNFULFILLED", "unknown", ["FULFILLED"]):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "redeem", "type": "twitch.channel_points.redemption.update",
                                      "enabled": True, "config": {"reward_id": "123456",
                                      "redemption_id": "654321", "status": status}}]
            with self.subTest(status=status), self.assertRaises(ValueError):
                validate_action_definition(invalid)


    def test_reward_create_rejects_invalid_optional_field_types_and_values(self):
        invalid_rewards = (
            {"title": "Bonus", "cost": 10, "prompt": "bad\ntext"},
            {"title": "Bonus", "cost": 10, "prompt": "x" * 201},
            {"title": "Bonus", "cost": 10, "background_color": "blue"},
            {"title": "Bonus", "cost": 10, "is_enabled": 1},
            {"title": "Bonus", "cost": 10, "max_per_stream": True},
            {"title": "Bonus", "cost": 10, "global_cooldown_seconds": -1},
        )
        for reward in invalid_rewards:
            invalid = sample_action()
            invalid["subactions"] = [{"id": "create", "type": "twitch.channel_points.reward.create",
                "enabled": True, "config": {"reward": reward}}]
            with self.subTest(reward=reward), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_reward_create_requires_valid_title_cost_and_supported_fields(self):
        item = sample_action()
        item["subactions"] = [{"id": "create", "type": "twitch.channel_points.reward.create",
            "enabled": True, "config": {"reward": {"title": "Bonus", "cost": 100}}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["reward"]["cost"], 100)
        for reward in ({"title": "", "cost": 100}, {"title": "Bonus", "cost": True},
                       {"title": "Bonus", "cost": 0}, {"title": "Bonus", "cost": 100, "unknown": 1}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "create", "type": "twitch.channel_points.reward.create",
                "enabled": True, "config": {"reward": reward}}]
            with self.subTest(reward=reward), self.assertRaises(ValueError):
                validate_action_definition(invalid)

    def test_twitch_shoutout_requires_numeric_target_user_id(self):
        item = sample_action()
        item["subactions"] = [{"id": "shout", "type": "twitch.shoutout.create",
                               "enabled": True, "config": {"user_id": "123456"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"]["user_id"], "123456")
        for config in ({"user_id": ""}, {"user_id": "abc"}, {"user_id": "12 34"},
                       {"user_id": "1" * 33}, {"user_id": "123", "extra": True}):
            invalid = sample_action()
            invalid["subactions"] = [{"id": "shout", "type": "twitch.shoutout.create",
                                      "enabled": True, "config": config}]
            with self.subTest(config=config):
                with self.assertRaises(ValueError, msg=f"accepted invalid shoutout config: {config!r}"):
                    validate_action_definition(invalid)


class TwitchChatMessageDeleteDefinitionTests(unittest.TestCase):
    def test_chat_message_delete_accepts_opaque_message_id(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "delete-message", "type": "twitch.chat.message.delete", "enabled": True,
            "config": {"message_id": "01J4K8M2-opaque-message-id"},
        }]
        self.assertEqual(
            validate_action_definition(item)["subactions"][0]["config"],
            {"message_id": "01J4K8M2-opaque-message-id"},
        )

    def test_chat_message_delete_rejects_missing_non_numeric_and_extra_fields(self):
        for config in ({}, {"message_id": "12 34"}, {"message_id": "bad\nidentifier"},
                       {"message_id": "1" * 257}, {"message_id": "123", "reason": "x"}):
            item = sample_action()
            item["subactions"] = [{
                "id": "delete-message", "type": "twitch.chat.message.delete", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


class TwitchChatSlowModeDefinitionTests(unittest.TestCase):
    def test_slow_mode_validates_enabled_state_and_wait_time(self):
        for enabled, wait_time in ((True, 3), (False, 120)):
            item = sample_action()
            item["subactions"] = [{
                "id": "slow-mode", "type": "twitch.chat.slow_mode.set", "enabled": True,
                "config": {"enabled": enabled, "wait_time": wait_time},
            }]
            self.assertEqual(
                validate_action_definition(item)["subactions"][0]["config"],
                {"enabled": enabled, "wait_time": wait_time},
            )

    def test_slow_mode_rejects_invalid_or_extra_configuration(self):
        for config in (
            {"enabled": "true", "wait_time": 30},
            {"enabled": True, "wait_time": 2},
            {"enabled": True, "wait_time": 121},
            {"enabled": True, "wait_time": True},
            {"enabled": True, "wait_time": 30, "extra": 1},
            {"wait_time": 30},
        ):
            item = sample_action()
            item["subactions"] = [{
                "id": "slow-mode", "type": "twitch.chat.slow_mode.set", "enabled": True,
                "config": config,
            }]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


class TwitchChatAccessModeDefinitionTests(unittest.TestCase):
    def test_follower_mode_accepts_bounded_duration(self):
        item = sample_action()
        item["subactions"] = [{
            "id": "followers", "type": "twitch.chat.follower_mode.set", "enabled": True,
            "config": {"enabled": True, "duration": 60},
        }]
        self.assertEqual(
            validate_action_definition(item)["subactions"][0]["config"],
            {"enabled": True, "duration": 60},
        )

    def test_subscriber_and_shield_modes_accept_boolean_state(self):
        for kind in ("twitch.chat.subscriber_mode.set", "twitch.shield_mode.set"):
            item = sample_action()
            item["subactions"] = [{
                "id": "mode", "type": kind, "enabled": True, "config": {"enabled": False},
            }]
            self.assertEqual(
                validate_action_definition(item)["subactions"][0]["config"],
                {"enabled": False},
            )

    def test_chat_access_modes_reject_invalid_configuration(self):
        cases = [
            ("twitch.chat.follower_mode.set", {"enabled": True, "duration": -1}),
            ("twitch.chat.follower_mode.set", {"enabled": True, "duration": 129601}),
            ("twitch.chat.follower_mode.set", {"enabled": True, "duration": True}),
            ("twitch.chat.follower_mode.set", {"enabled": "yes", "duration": 10}),
            ("twitch.chat.subscriber_mode.set", {"enabled": True, "duration": 0}),
            ("twitch.shield_mode.set", {"enabled": 1}),
        ]
        for kind, config in cases:
            item = sample_action()
            item["subactions"] = [{
                "id": "mode", "type": kind, "enabled": True, "config": config,
            }]
            with self.subTest(kind=kind, config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


class TwitchChatAdditionalModeDefinitionTests(unittest.TestCase):
    def test_emote_and_unique_chat_modes_accept_boolean_state(self):
        for kind in ("twitch.chat.emote_mode.set", "twitch.chat.unique_chat_mode.set"):
            item = sample_action()
            item["subactions"] = [{
                "id": "mode", "type": kind, "enabled": True, "config": {"enabled": True},
            }]
            self.assertEqual(
                validate_action_definition(item)["subactions"][0]["config"], {"enabled": True},
            )

    def test_non_moderator_delay_accepts_supported_durations(self):
        for duration in (2, 4, 6):
            item = sample_action()
            item["subactions"] = [{
                "id": "delay", "type": "twitch.chat.non_moderator_delay.set", "enabled": True,
                "config": {"enabled": True, "duration": duration},
            }]
            self.assertEqual(
                validate_action_definition(item)["subactions"][0]["config"],
                {"enabled": True, "duration": duration},
            )

    def test_chat_color_accepts_supported_named_color_and_rejects_invalid_values(self):
        item = sample_action()
        item["subactions"] = [{"id": "color", "type": "twitch.chat.color.set", "enabled": True,
                               "config": {"color": "hot_pink"}}]
        self.assertEqual(validate_action_definition(item)["subactions"][0]["config"], {"color": "hot_pink"})
        for config in ({"color": "#ff00ff"}, {"color": "purple"}, {"color": "red", "extra": True}, {"color": 1}):
            item["subactions"] = [{"id": "color", "type": "twitch.chat.color.set", "enabled": True, "config": config}]
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_action_definition(item)

    def test_additional_chat_modes_reject_invalid_configuration(self):
        cases = [
            ("twitch.chat.emote_mode.set", {"enabled": True, "duration": 2}),
            ("twitch.chat.unique_chat_mode.set", {"enabled": "true"}),
            ("twitch.chat.non_moderator_delay.set", {"enabled": True, "duration": 3}),
            ("twitch.chat.non_moderator_delay.set", {"enabled": True, "duration": True}),
            ("twitch.chat.non_moderator_delay.set", {"enabled": 1, "duration": 2}),
            ("twitch.chat.non_moderator_delay.set", {"enabled": True, "duration": 4, "extra": 1}),
        ]
        for kind, config in cases:
            item = sample_action()
            item["subactions"] = [{
                "id": "mode", "type": kind, "enabled": True, "config": config,
            }]
            with self.subTest(kind=kind, config=config), self.assertRaises(ValueError):
                validate_action_definition(item)



class TwitchModerationDefinitionTests(unittest.TestCase):
    def _validate(self, kind, config):
        item = sample_action()
        item["subactions"] = [{"id": "moderation", "type": kind, "enabled": True, "config": config}]
        return validate_action_definition(item)["subactions"][0]["config"]

    def test_blocked_term_add_and_remove(self):
        self.assertEqual(self._validate("twitch.moderation.blocked_term.add", {"term": "spoiler"}), {"term": "spoiler"})
        self.assertEqual(self._validate("twitch.moderation.blocked_term.remove", {"term_id": "term-123"}), {"term_id": "term-123"})

    def test_blocked_terms_reject_empty_control_and_extra_fields(self):
        for kind, config in (
            ("twitch.moderation.blocked_term.add", {"term": " "}),
            ("twitch.moderation.blocked_term.add", {"term": "bad\\nterm"}),
            ("twitch.moderation.blocked_term.remove", {"term_id": "id", "term": "x"}),
            ("twitch.moderation.blocked_term.remove", {}),
        ):
            with self.subTest(kind=kind, config=config), self.assertRaises(ValueError):
                self._validate(kind, config)

    def test_automod_held_message_decision(self):
        self.assertEqual(self._validate("twitch.moderation.automod_message.manage",
                         {"message_id": "held-123", "decision": "ALLOW"}),
                         {"message_id": "held-123", "decision": "ALLOW"})
        for config in ({"message_id": "held", "decision": "approve"},
                       {"message_id": "held"}, {"message_id": "held", "decision": "DENY", "extra": 1}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self._validate("twitch.moderation.automod_message.manage", config)

    def test_automod_settings_accept_overall_or_complete_categories(self):
        categories = {"disability", "aggression", "sexuality_sex_or_gender", "misogyny",
                      "bullying", "swearing", "race_ethnicity_or_religion", "sex_based_terms"}
        self.assertEqual(self._validate("twitch.moderation.automod_settings.set",
                         {"settings": {"overall_level": 3}}), {"settings": {"overall_level": 3}})
        self.assertEqual(set(self._validate("twitch.moderation.automod_settings.set",
                         {"settings": {key: 2 for key in categories}})["settings"]), categories)

    def test_automod_settings_reject_partial_mixed_and_invalid_levels(self):
        for settings in ({"overall_level": 2, "swearing": 1}, {"disability": 1},
                         {"overall_level": True}, {"overall_level": 5}, {"overall_level": 1.5}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                self._validate("twitch.moderation.automod_settings.set", {"settings": settings})

    def test_subscription_trigger_accepts_and_validates_viewer_identity_filters(self):
        def validate_trigger(config):
            item = sample_action()
            item["triggers"] = [{"id": "subscription", "type": "channel.subscription",
                                 "enabled": True, "config": config}]
            return validate_action_definition(item)["triggers"][0]["config"]

        valid = validate_trigger({"user_id": "123456", "user_login": "SomeViewer"})
        self.assertEqual(valid["user_id"], "123456")
        self.assertEqual(valid["user_login"], "SomeViewer")
        for config in ({"user_id": "１２３"}, {"user_id": "x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                validate_trigger(config)

    def test_native_moderation_triggers_validate_exact_event_and_identity_filters(self):
        cases = (
            ("channel.chat.message_moderation", {
                "event_types": ["channel.chat.user_message_hold"],
                "status": "approved", "user_id": "123", "user_login": "Viewer",
                "message_contains": "blocked",
            }),
            ("channel.chat.message_delete", {
                "target_user_id": "456", "target_user_login": "Target", "message_id": "msg_123",
            }),
            ("channel.chat.clear", {
                "event_types": ["channel.chat.clear_user_messages"], "target_user_id": "456",
            }),
            ("channel.warning", {
                "event_types": ["channel.warning.send"], "user_id": "789",
                "reason_contains": "spam",
            }),
        )
        for trigger_type, config in cases:
            item = sample_action()
            item["triggers"] = [{"id": "moderation", "type": trigger_type,
                                 "enabled": True, "config": config}]
            normalized = validate_action_definition(item)
            self.assertEqual(normalized["triggers"][0]["config"], config)
        invalid_cases = (
            ("channel.chat.message_moderation", {"event_types": ["channel.chat.ban"]}),
            ("channel.chat.message_moderation", {"status": "pending"}),
            ("channel.chat.message_delete", {"target_user_id": "not-numeric"}),
            ("channel.chat.message_delete", {"message_id": "bad id"}),
            ("channel.chat.clear", {"event_types": ["channel.warning.send"]}),
            ("channel.warning", {"event_types": ["channel.warning.ack"]}),
            ("channel.warning", {"user_login": "not a login"}),
        )
        for trigger_type, config in invalid_cases:
            item = sample_action()
            item["triggers"] = [{"id": "moderation", "type": trigger_type,
                                 "enabled": True, "config": config}]
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                validate_action_definition(item)

    def test_twitch_unban_request_validates_dashboard_filters(self):
        item = sample_action()
        config = {
            "event_types": ["channel.unban_request.create", "channel.unban_request.resolve"],
            "user_id": "123", "user_login": "viewer_1",
            "message_contains": "appeal", "resolution_contains": "reviewed",
            "moderator_user_id": "456", "moderator_user_login": "mod_1",
        }
        item["triggers"] = [{"id": "appeal", "type": "channel.unban_request",
                             "enabled": True, "config": config}]
        self.assertEqual(validate_action_definition(item)["triggers"][0]["config"], config)
        invalid_configs = (
            {"event_types": ["created"]},
            {"event_types": ["channel.unban_request.resolve", "channel.unban_request.resolve"]},
            {"user_id": "not-numeric"},
            {"user_login": "bad login"},
            {"moderator_user_id": "not-numeric"},
            {"moderator_user_login": "bad login"},
            {"resolution_contains": "x" * 501},
            {"moderator_user_id": "456", "event_types": ["channel.unban_request.create"]},
            {"unexpected": True},
        )
        for invalid_config in invalid_configs:
            invalid = sample_action()
            invalid["triggers"] = [{"id": "appeal", "type": "channel.unban_request",
                                    "enabled": True, "config": invalid_config}]
            with self.subTest(config=invalid_config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


    def test_twitch_suspicious_user_trigger_validates_identity_and_classification_filters(self):
        item = sample_action()
        config = {"event_types": ["message"],
                  "low_trust_status": "active_monitoring", "user_id": "123",
                  "user_login": "viewer_1", "message_contains": "hello",
                  "classification": "ban_evader",
                  "classifications_any": ["manually_added", "ban_evader"],
                  "classifications_all": ["ban_evader"],
                  "classifications_none": ["banned_in_shared_channel"],
                  "ban_evasion_evaluation": "unknown"}
        item["triggers"] = [{"id": "suspicious", "type": "channel.suspicious_user",
                             "enabled": True, "config": config}]
        self.assertEqual(validate_action_definition(item)["triggers"][0]["config"], config)
        for invalid_config in ({"event_types": ["bad"]}, {"user_id": "x"},
                               {"user_login": "bad login"}, {"low_trust_status": "unknown"},
                               {"classification": "unknown"}, {"message_contains": "x" * 501},
                               {"classifications_any": ["unknown"]},
                               {"classifications_all": ["ban_evader", "ban_evader"]},
                               {"classifications_none": []},
                               {"ban_evasion_evaluation": "unlikely"},
                               {"event_types": ["update"], "message_contains": "hello"},
                               {"event_types": ["update"], "classification": "ban_evader"},
                               {"extra": True}):
            invalid = sample_action()
            invalid["triggers"] = [{"id": "suspicious", "type": "channel.suspicious_user",
                                    "enabled": True, "config": invalid_config}]
            with self.subTest(config=invalid_config):
                try:
                    validate_action_definition(invalid)
                except ValueError:
                    pass
                else:
                    self.fail(f"Invalid suspicious-user trigger config was accepted: {invalid_config!r}")

    def test_twitch_moderator_vip_and_shield_mode_trigger_filters(self):
        cases = (
            ("channel.moderator", {"event_types": ["channel.moderator.add"], "user_id": "123", "user_login": "viewer"}),
            ("channel.vip", {"event_types": ["channel.vip.remove"], "user_id": "123", "user_login": "viewer"}),
            ("channel.shield_mode", {"event_types": ["channel.shield_mode.begin"], "moderator_user_id": "456", "moderator_user_login": "mod"}),
        )
        for trigger_type, config in cases:
            item = sample_action()
            item["triggers"] = [{"id": "lifecycle", "type": trigger_type,
                                 "enabled": True, "config": config}]
            self.assertEqual(validate_action_definition(item)["triggers"][0]["config"], config)
        invalid_cases = (
            ("channel.moderator", {"event_types": ["channel.vip.add"]}),
            ("channel.vip", {"user_id": "not-numeric"}),
            ("channel.shield_mode", {"moderator_user_login": "bad login"}),
            ("channel.shield_mode", {"unexpected": True}),
        )
        for trigger_type, config in invalid_cases:
            item = sample_action()
            item["triggers"] = [{"id": "lifecycle", "type": trigger_type,
                                 "enabled": True, "config": config}]
            with self.subTest(type=trigger_type, config=config), self.assertRaises(ValueError):
                validate_action_definition(item)


    def test_suspicious_user_status_and_event_type_values_match_router_contract(self):
        for status in ("active_monitoring", "restricted", "no_treatment"):
            item = sample_action()
            item["triggers"] = [{"id": "suspicious", "type": "channel.suspicious_user",
                                 "enabled": True, "config": {"low_trust_status": status}}]
            self.assertEqual(validate_action_definition(item)["triggers"][0]["config"]["low_trust_status"], status)
        for status in ("none", "low", "medium", "high", "monitored"):
            item = sample_action()
            item["triggers"] = [{"id": "suspicious", "type": "channel.suspicious_user",
                                 "enabled": True, "config": {"low_trust_status": status}}]
            with self.subTest(status=status), self.assertRaises(ValueError):
                validate_action_definition(item)


    def test_twitch_chat_settings_trigger_validates_boolean_modes_and_durations(self):
        item = sample_action()
        config = {"emote_mode": True, "follower_mode": False,
                  "follower_mode_duration_minutes": 10, "slow_mode": True,
                  "slow_mode_wait_time_seconds": 30, "subscriber_mode": False,
                  "unique_chat_mode": True, "non_moderator_chat_delay": True,
                  "non_moderator_chat_delay_duration_seconds": 5}
        item["triggers"] = [{"id": "chat-settings", "type": "channel.chat_settings",
                             "enabled": True, "config": config}]
        self.assertEqual(validate_action_definition(item)["triggers"][0]["config"], config)
        invalid_configs = (
            {"slow_mode": "true"}, {"follower_mode": 1},
            {"slow_mode_wait_time_seconds": True},
            {"follower_mode_duration_minutes": -1},
            {"non_moderator_chat_delay_duration_seconds": 86401},
            {"unexpected": True},
        )
        for invalid_config in invalid_configs:
            invalid = sample_action()
            invalid["triggers"] = [{"id": "chat-settings", "type": "channel.chat_settings",
                                    "enabled": True, "config": invalid_config}]
            with self.subTest(config=invalid_config), self.assertRaises(ValueError):
                validate_action_definition(invalid)


class NativeTwitchEventTriggerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "native", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_hype_train_poll_prediction_goal_and_charity_filters(self):
        cases = [
            ("channel.hype_train", {"event_types": ["begin", "progress"],
             "minimum_level": 2, "minimum_total": 100, "contribution_user_id": "123",
             "contribution_type": "bits", "minimum_contribution_total": 50}),
            ("channel.poll", {"event_types": ["begin", "end"], "minimum_votes": 10,
             "status": "ACTIVE", "choice_id": "choice-1", "choice_title_contains": "Yes",
             "minimum_choice_votes": 3}),
            ("channel.prediction", {"event_types": ["lock", "end"], "minimum_points": 100,
             "minimum_users": 2, "winning_outcome_id": "outcome-1", "outcome_id": "outcome-2",
             "outcome_title_contains": "Win", "minimum_outcome_points": 20,
             "minimum_outcome_users": 1}),
            ("channel.goal", {"event_types": ["begin", "progress"], "goal_type": "follower",
             "minimum_amount": 10, "minimum_progress_percent": 50}),
            ("channel.charity", {"event_types": ["start", "donate"], "currency": "USD",
             "minimum_amount": 100, "maximum_amount": 500, "user_id": "123", "user_login": "viewer_1"}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_native_event_trigger_filters_reject_invalid_contracts(self):
        cases = [
            ("channel.hype_train", {"event_types": ["started"]}),
            ("channel.hype_train", {"minimum_level": True}),
            ("channel.hype_train", {"contribution_type": "unknown"}),
            ("channel.poll", {"status": "active"}),
            ("channel.poll", {"minimum_votes": -1}),
            ("channel.prediction", {"event_types": ["progress", "progress"]}),
            ("channel.prediction", {"minimum_users": True}),
            ("channel.goal", {"minimum_progress_percent": 101}),
            ("channel.charity", {"currency": "USDX"}),
            ("channel.charity", {"user_login": "not valid"}),
            ("channel.charity", {"minimum_amount": 500, "maximum_amount": 100}),
            ("channel.charity", {"maximum_amount": True}),
            ("channel.charity", {"unexpected": True}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError, msg=f"Accepted invalid native trigger config: {trigger_type} {config!r}"):
                self._validate(trigger_type, config)


class NativeTwitchCollaborationTriggerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "native", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_shared_chat_and_shoutout_filter_schemas(self):
        cases = [
            ("channel.shared_chat", {"event_types": ["begin", "update"],
             "host_broadcaster_user_id": "123", "host_broadcaster_user_login": "host",
             "participant_user_id": "456", "participant_user_login": "guest",
             "minimum_participants": 2}),
            ("channel.shoutout", {"event_types": ["create", "receive"],
             "minimum_viewers": 10, "from_broadcaster_user_id": "123",
             "from_broadcaster_user_login": "source", "to_broadcaster_user_id": "456",
             "to_broadcaster_user_login": "target", "moderator_user_id": "789",
             "moderator_user_login": "mod"}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_shared_chat_and_shoutout_reject_invalid_filters(self):
        cases = [
            ("channel.shared_chat", {"event_types": ["create"]}),
            ("channel.shared_chat", {"host_broadcaster_user_id": "abc"}),
            ("channel.shared_chat", {"participant_user_login": "bad login"}),
            ("channel.shared_chat", {"minimum_participants": 0}),
            ("channel.shoutout", {"event_types": ["begin"]}),
            ("channel.shoutout", {"minimum_viewers": True}),
            ("channel.shoutout", {"to_broadcaster_user_id": "abc"}),
            ("channel.shoutout", {"moderator_user_login": "bad login"}),
            ("channel.shoutout", {"unknown_filter": "x"}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                self._validate(trigger_type, config)


class NativeTwitchChannelMetadataTriggerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "native", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_channel_update_and_stream_marker_schemas(self):
        cases = [
            ("channel.update", {"category_id": "123", "category_name": "Games",
             "language": "en", "title_contains": "Live", "title_equals": "Game",
             "title_starts_with": "Now", "title_ends_with": "Soon",
             "content_label": "mature", "content_labels": ["mature", "violence"]}),
            ("channel.stream_marker", {"description_contains": "boss fight",
             "minimum_position_seconds": 60, "maximum_position_seconds": 3600}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_channel_update_and_stream_marker_reject_invalid_filters(self):
        cases = [
            ("channel.update", {"title_contains": ""}),
            ("channel.update", {"content_labels": []}),
            ("channel.update", {"content_labels": ["mature", "mature"]}),
            ("channel.update", {"content_labels": ["bad\\nlabel"]}),
            ("channel.stream_marker", {"minimum_position_seconds": True}),
            ("channel.stream_marker", {"maximum_position_seconds": 86401}),
            ("channel.stream_marker", {"minimum_position_seconds": 20,
             "maximum_position_seconds": 10}),
            ("channel.stream_marker", {"unknown": "x"}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                self._validate(trigger_type, config)


class NativeActionSwitchSchemaValidationTests(unittest.TestCase):
    def _validate(self, source):
        item = sample_action()
        item["subactions"] = [{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": source, "name": "flag"},
            "children": [{"id": "default", "type": "logic.default", "enabled": True,
                          "config": {}, "children": []}],
        }]
        return validate_action_definition(item)

    def test_switch_rejects_unhashable_source(self):
        for source in ([], {}):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self._validate(source)

    def test_switch_accepts_supported_source(self):
        self.assertEqual(self._validate("variable")["subactions"][0]["config"],
                         {"source": "variable", "name": "flag"})


class NativeActionWhileSchemaValidationTests(unittest.TestCase):
    def _validate(self, config):
        item = sample_action()
        item["subactions"] = [{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": config, "children": [],
        }]
        return validate_action_definition(item)

    def test_while_rejects_unhashable_source_and_operator_values(self):
        base = {"source": "variable", "name": "flag", "operator": "equals", "value": True}
        for field, value in (("source", []), ("source", {}), ("operator", []), ("operator", {})):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self._validate({**base, field: value})

    def test_while_accepts_supported_comparison_configuration(self):
        config = {"source": "variable", "name": "flag", "operator": "equals",
                  "value": True, "max_iterations": 10, "ignore_case": False}
        self.assertEqual(self._validate(config)["subactions"][0]["config"], config)


class NativeTwitchAdModerationRewardTriggerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "native", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_ad_break_ban_and_reward_filters(self):
        cases = [
            ("channel.ad_break.begin", {"minimum_duration_seconds": 30,
             "maximum_duration_seconds": 300, "is_automatic": False}),
            ("channel.ban", {"user_id": "123", "user_login": "viewer",
             "moderator_user_id": "456", "moderator_user_login": "mod",
             "reason_contains": "spam", "is_permanent": True}),
            ("channel.unban", {"user_id": "123", "reason_contains": "appeal"}),
            ("channel.reward_redemption", {"reward_id": "123456",
             "redemption_id": "654321", "reward_title": "Hydrate",
             "status": "UNFULFILLED", "minimum_cost": 10, "maximum_cost": 100,
             "user_input_contains": "water", "user_input_equals": "yes",
             "user_input_starts_with": "hello", "user_input_ends_with": "!",
             "user_id": "789", "user_login": "viewer", "user_name": "Viewer"}),
            ("channel.reward_redemption_update", {"status": "FULFILLED", "minimum_cost": 1}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_ad_break_ban_and_reward_reject_invalid_filters(self):
        cases = [
            ("channel.ad_break.begin", {"minimum_duration_seconds": True}),
            ("channel.ad_break.begin", {"minimum_duration_seconds": 400,
             "maximum_duration_seconds": 100}),
            ("channel.ad_break.begin", {"is_automatic": 1}),
            ("channel.ban", {"user_id": "abc"}),
            ("channel.unban", {"moderator_user_login": "bad login"}),
            ("channel.ban", {"is_permanent": "yes"}),
            ("channel.reward_redemption", {"status": "PENDING"}),
            ("channel.reward_redemption", {"minimum_cost": True}),
            ("channel.reward_redemption", {"minimum_cost": 100, "maximum_cost": 10}),
            ("channel.reward_redemption", {"user_id": "abc"}),
            ("channel.reward_redemption_update", {"unexpected": True}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                self._validate(trigger_type, config)


class NativeTwitchFollowRaidCheerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "native", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_follow_raid_cheer_identity_filters(self):
        cases = [
            ("channel.follow", {"user_id": "123", "user_login": "follower"}),
            ("channel.raid", {"minimum_viewers": 2, "maximum_viewers": 100,
             "source_channel_id": "123", "source_channel_login": "source",
             "target_channel_id": "456", "target_channel_login": "target"}),
            ("channel.cheer", {"minimum_bits": 10, "maximum_bits": 100,
             "message_contains": "gg", "user_id": "789", "user_login": "gifter"}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_follow_raid_cheer_reject_invalid_identity_and_bounds(self):
        cases = [
            ("channel.follow", {"user_id": "not-numeric"}),
            ("channel.follow", {"user_login": "invalid login"}),
            ("channel.raid", {"source_channel_id": "abc"}),
            ("channel.raid", {"target_channel_login": "invalid login"}),
            ("channel.raid", {"minimum_viewers": 100, "maximum_viewers": 10}),
            ("channel.cheer", {"user_id": "bad"}),
            ("channel.cheer", {"user_login": "bad login"}),
            ("channel.cheer", {"minimum_bits": True}),
        ]
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                self._validate(trigger_type, config)


class TwitchChatNotificationTriggerSchemaTests(unittest.TestCase):
    def _validate(self, config):
        item = sample_action()
        item["triggers"] = [{"id": "notice", "type": "channel.chat.notification",
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_notification_filters_accept_valid_values(self):
        config = {"notice_type": "sub", "message_contains": "thanks",
                  "system_message_contains": "subscribed", "anonymous": False}
        result = self._validate(config)
        self.assertEqual(result["triggers"][0]["config"], config)

    def test_notification_filters_reject_invalid_values(self):
        cases = [
            {"notice_type": ""},
            {"notice_type": "x" * 65},
            {"message_contains": ""},
            {"message_contains": "x" * 501},
            {"system_message_contains": ""},
            {"anonymous": 1},
            {"unknown_filter": True},
        ]
        for config in cases:
            with self.subTest(config=config), self.assertRaises(ValueError):
                self._validate(config)


class TwitchStreamLifecycleTriggerSchemaTests(unittest.TestCase):
    def _validate(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{"id": "stream", "type": trigger_type,
                             "enabled": True, "config": config}]
        return validate_action_definition(item)

    def test_stream_lifecycle_filters_accept_valid_values(self):
        cases = (
            ("stream.online", {"stream_id": "stream_123", "stream_type": "live"}),
            ("stream.offline", {"stream_type": "live"}),
        )
        for trigger_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(self._validate(trigger_type, config)["triggers"][0]["config"], config)

    def test_stream_lifecycle_filters_reject_invalid_values(self):
        cases = [
            {"stream_id": ""},
            {"stream_id": "bad stream id"},
            {"stream_type": "unknown"},
            {"stream_type": "x" * 17},
            {"unexpected": True},
        ]
        for trigger_type in ("stream.online", "stream.offline"):
            for config in cases:
                with self.subTest(trigger_type=trigger_type, config=config), self.assertRaises(ValueError):
                    self._validate(trigger_type, config)



class StreamOfflineSchemaRegressionTests(unittest.TestCase):
    def test_stream_offline_rejects_stream_id_filter(self):
        item = sample_action()
        item["triggers"] = [{"id": "offline", "type": "stream.offline",
                             "enabled": True, "config": {"stream_id": "stream_123"}}]
        with self.assertRaisesRegex(ValueError, "do not include a stream ID"):
            validate_action_definition(item)


class TwitchCharityAmountSchemaRegressionTests(unittest.TestCase):
    def test_charity_minimum_amount_upper_bound(self):
        item = sample_action()
        item["triggers"] = [{"id": "charity", "type": "channel.charity",
            "enabled": True, "config": {"minimum_amount": 10_000_000_001}}]
        with self.assertRaises(ValueError):
            validate_action_definition(item)


class TwitchCharityCampaignIdentitySchemaTests(unittest.TestCase):
    def test_campaign_id_filter_is_persisted(self):
        item = sample_action()
        item["triggers"] = [{"id": "charity", "type": "channel.charity",
            "enabled": True, "config": {"campaign_id": "campaign-123"}}]
        validated = validate_action_definition(item)
        self.assertEqual(validated["triggers"][0]["config"]["campaign_id"], "campaign-123")

    def test_campaign_id_filter_rejects_empty_value(self):
        item = sample_action()
        item["triggers"] = [{"id": "charity", "type": "channel.charity",
            "enabled": True, "config": {"campaign_id": "   "}}]
        with self.assertRaises(ValueError):
            validate_action_definition(item)

class AutoModTriggerDefinitionValidationTests(unittest.TestCase):
    def _validate_automod(self, trigger_type, config):
        item = sample_action()
        item["triggers"] = [{
            "id": "automod-trigger", "type": trigger_type,
            "enabled": True, "config": config,
        }]
        return validate_action_definition(item)["triggers"][0]["config"]

    def test_hold_trigger_accepts_only_hold_filters_and_validates_identity(self):
        config = self._validate_automod("twitch.automod.message.hold", {
            "broadcaster_user_id": "12345", "broadcaster_user_login": "mychannel",
            "user_id": "67890", "user_login": "viewer_1", "user_name": "Viewer",
            "category": "sexuality", "level": 50, "message_contains": "hello",
            "message_not_contains": "spam",
        })
        self.assertEqual(config["level"], 50)
        for invalid in (
            {"user_id": "not-numeric"}, {"user_login": "bad login"},
            {"level": True}, {"level": 101}, {"status": "approved"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self._validate_automod("twitch.automod.message.hold", invalid)

    def test_update_trigger_accepts_decisions_and_rejects_hold_only_filters(self):
        config = self._validate_automod("twitch.automod.message.update", {
            "user_id": "67890", "status": "denied", "message_equals": "blocked text",
        })
        self.assertEqual(config["status"], "denied")
        for invalid in (
            {"status": "pending"}, {"category": "sexuality"},
            {"level": 4}, {"broadcaster_user_id": "not-numeric"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self._validate_automod("twitch.automod.message.update", invalid)

class TwitchCharityCampaignSubactionValidationTests(unittest.TestCase):
    def _validate(self, config):
        item = sample_action()
        item["subactions"] = [{
            "id": "charity-campaign", "type": "twitch.charity.campaign.get",
            "enabled": True, "name": "Read charity campaign", "config": config,
        }]
        return validate_action_definition(item)["subactions"][0]["config"]

    def test_accepts_optional_numeric_broadcaster_and_custom_output_prefix(self):
        config = self._validate({"broadcaster_id": "123456", "variable_name": "campaignResult"})
        self.assertEqual(config, {"broadcaster_id": "123456", "variable_name": "campaignResult"})

    def test_defaults_output_prefix_and_rejects_invalid_or_unknown_fields(self):
        self.assertEqual(self._validate({}), {"variable_name": "twitchCharityCampaign"})
        for invalid in (
            {"broadcaster_id": "not-numeric"},
            {"broadcaster_id": "1" * 33},
            {"variable_name": ""},
            {"unexpected": True},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self._validate(invalid)
