"""Tests for fail-closed native dispatch service orchestration."""
import unittest
import tempfile
import threading
import time
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch, PropertyMock

from command_redeem_profiles import EventRollStore
from command_redeem_service import NativeDispatchService, normalize_twitch_command_prefix
from command_redeem_history import CommandRedeemHistoryStore
from command_redeem_dedupe import DurableDispatchDedupeStore
from provider_contracts import DeliveryResult


def valid_profile(**updates):
    value = {
        "schema_version": 1, "id": "command:hello", "kind": "command",
        "display_name": "!hello", "enabled": True, "mode": "fixed_template",
        "template": "Hello!", "cooldown_seconds": 0,
        "per_user_cooldown_seconds": 0, "rate_limit_per_minute": 3,
        "permission": "everyone", "random_values": [],
    }
    value.update(updates)
    return value


class NativeDispatchServiceTests(unittest.TestCase):
    def test_twitch_command_prefix_normalization_matches_dispatch_contract(self):
        for invalid in ("", "invalid", "two words", "é", "a" * 9, None, 7):
            with self.subTest(value=invalid):
                self.assertEqual(normalize_twitch_command_prefix(invalid), "!")
        for valid in ("!", "?", "!!", "$", "~"):
            with self.subTest(value=valid):
                self.assertEqual(normalize_twitch_command_prefix(valid), valid)

    def test_direct_submission_rejects_custom_profile_and_context_mappings(self):
        class HostileDict(dict):
            def get(self, key, default=None):
                raise AssertionError("custom mapping methods must not run")

        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit(
            "custom-profile-mapping", HostileDict(profile),
            {"kind": "command"}), (False, "invalid_profile"))
        self.assertEqual(service.submit(
            "custom-context-mapping", profile,
            HostileDict({"kind": "command"})), (False, "invalid_context"))
        self.assertEqual(service.queue.size, 0)

    def test_submission_freezes_context_as_validated_json_snapshot(self):
        service = NativeDispatchService()
        context = {"kind": "command", "nested": {"value": "before"},
                   "items": ["original"]}
        self.assertEqual(service.submit("context-snapshot", valid_profile(), context),
                         (True, "queued"))
        context["nested"]["value"] = "after"
        context["items"].append("mutated")
        received = []
        self.assertEqual(service.run_one(received.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["nested"]["value"], "before")
        self.assertEqual(received[0].context["items"], ["original"])

    def test_disabled_profiles_are_rejected_at_final_admission_boundary(self):
        service = NativeDispatchService()
        disabled_command = valid_profile(
            id="twitch:12345:command:hello", enabled=False)
        self.assertEqual(service.submit_twitch_chat_command_event(
            "disabled-command-delivery", "!hello",
            {"user_id": "23456", "user": "Viewer", "channel": "12345"},
            [disabled_command]), (False, "profile_disabled"))

        disabled_reward = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", enabled=False)
        self.assertEqual(service.submit_twitch_reward_event(
            "disabled-reward-delivery",
            {"id": "42000", "title": "Hydrate", "cost": 100},
            {"channel": "12345", "provider_redemption_id": "redemption-disabled",
             "redeemer_user_id": "23456"},
            [disabled_reward]), (False, "profile_disabled"))
        self.assertEqual(service.queue.size, 0)

    def test_twitch_chat_command_resolution_rejects_noncanonical_profile_labels(self):
        invalid_labels = (" !hello", "!hello ", "", "x" * 161, "!hel\nlo")
        for index, label in enumerate(invalid_labels):
            with self.subTest(label=repr(label)):
                service = NativeDispatchService()
                profile = valid_profile(
                    id="twitch:12345:command:hello", display_name=label,
                )
                result = service.submit_twitch_chat_command_event(
                    f"noncanonical-label-{index}", "!hello",
                    {"channel": "12345", "user_id": "23456", "user": "Viewer"},
                    [profile],
                )
                self.assertEqual(result, (False, "unmatched_or_ambiguous"))
                self.assertEqual(service.queue.size, 0)

    def test_native_command_and_reward_profiles_are_isolated_by_broadcaster(self):
        service = NativeDispatchService()
        command_profile = valid_profile(
            id="twitch:12345:command:hello", display_name="!hello",
        )
        self.assertEqual(service.submit_twitch_chat_command_event(
            "cross-channel-command", "!hello",
            {"channel": "67890", "user_id": "23456", "user": "Viewer"},
            [command_profile],
        ), (False, "unmatched_or_ambiguous"))

        reward_profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate!",
        )
        self.assertEqual(service.submit_twitch_reward_event(
            "cross-channel-reward",
            {"id": "42000", "title": "Hydrate", "cost": 100},
            {"channel": "67890", "provider_redemption_id": "redemption-1",
             "redeemer_user_id": "23456"},
            [reward_profile],
        ), (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_non_actionable_reward_add_statuses_are_ignored_without_queueing(self):
        for status in ("unknown", "canceled"):
            service = NativeDispatchService()
            event = SimpleNamespace(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="12345", account_id="12345", actor_id="23456",
                delivery_id=f"reward-add-{status}",
                data={
                    "broadcaster_user_id": "12345", "redemption_id": "redemption-1",
                    "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                    "user_input": "", "redeemed_at": "2026-12-29T10:00:00Z",
                    "status": status, "reward": {"id": "42000", "title": "Hydrate", "cost": 100},
                },
            )
            with self.subTest(status=status):
                self.assertEqual(service.submit_normalized_twitch_event(event, []),
                                 (False, "non_actionable_status_ignored"))
                self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_chat_event_routes_to_native_command_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="12345", account_id="12345", delivery_id="eventsub-chat-1",
            data={"broadcaster_user_id": "12345", "message": "!hello world",
                  "user_id": "23456", "user_name": "Viewer",
                  "user_login": "Viewer", "message_id": "chat-message-1", "roles": []},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["provider_delivery_id"], "eventsub-chat-1")
        self.assertEqual(received[0].context["input"], "world")
        self.assertEqual(received[0].context["user_login"], "viewer")
        self.assertEqual(received[0].context["actor_id"], "23456")
        self.assertEqual(received[0].context["broadcaster_user_id"], "12345")
        self.assertEqual(received[0].context["user_name"], "Viewer")
        self.assertEqual(received[0].context["user_role"], "viewer")
        self.assertFalse(received[0].context["user_subscribed"])
        self.assertEqual(received[0].context["event_type"], "channel.chat.message")
        self.assertEqual(received[0].context["command_resource_id"], "twitch:12345:command:hello")
        self.assertEqual(received[0].context["message_id"], "chat-message-1")

    def test_normalized_twitch_events_reject_actor_identity_mismatch(self):
        service = NativeDispatchService()
        command_profile = valid_profile(id="twitch:12345:command:hello")
        redeem_profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate!",
        )
        chat_event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="12345", account_id="12345", actor_id="99999",
            delivery_id="eventsub-chat-spoof",
            data={
                "broadcaster_user_id": "12345", "message": "!hello",
                "user_id": "23456", "user_name": "Viewer",
                "user_login": "viewer", "roles": [],
            },
        )
        reward_event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="12345", account_id="12345", actor_id="99999",
            delivery_id="eventsub-reward-spoof",
            data={
                "broadcaster_user_id": "12345", "redemption_id": "redemption-spoof",
                "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                "user_input": "", "redeemed_at": "",
                "reward": {"id": "42000", "title": "Hydrate", "cost": 100},
            },
        )
        self.assertEqual(
            service.submit_normalized_twitch_event(chat_event, [command_profile]),
            (False, "actor_identity_mismatch"),
        )
        self.assertEqual(
            service.submit_normalized_twitch_event(reward_event, [redeem_profile]),
            (False, "actor_identity_mismatch"),
        )
        self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_chat_rejects_malformed_message_id_before_queueing(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello")
        base = {
            "broadcaster_user_id": "12345", "message": "!hello",
            "user_id": "23456", "user_name": "Viewer",
            "user_login": "viewer", "roles": [],
        }
        for index, invalid_id in enumerate(("bad\nidentity", "x" * 257, 12345)):
            with self.subTest(message_id=repr(invalid_id)):
                event = SimpleNamespace(
                    provider="twitch", platform="twitch",
                    event_type="channel.chat.message", channel_id="12345",
                    account_id="12345", delivery_id=f"invalid-message-id-{index}",
                    data={**base, "message_id": invalid_id},
                )
                self.assertEqual(
                    service.submit_normalized_twitch_event(event, [profile]),
                    (False, "invalid_message_identity"),
                )
                self.assertEqual(service.queue.size, 0)

    def test_normalized_chat_and_reward_events_require_explicit_account_identity(self):
        profile = valid_profile(id="twitch:12345:command:hello")
        for event_type in ("channel.chat.message", "channel.reward_redemption",
                           "channel.reward_redemption_update"):
            with self.subTest(event_type=event_type):
                event = SimpleNamespace(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="12345", account_id=None, delivery_id="delivery-account-missing",
                    data={"broadcaster_user_id": "12345", "message": "!hello",
                          "user_id": "23456", "user_name": "Viewer",
                          "user_login": "viewer", "roles": []},
                )
                service = NativeDispatchService()
                self.assertEqual(service.submit_normalized_twitch_event(event, [profile]),
                                 (False, "account_identity_mismatch"))
                self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_chat_context_rejects_missing_login(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="12345", account_id="12345", delivery_id="eventsub-missing-login",
            data={"broadcaster_user_id": "12345", "message": "!hello",
                  "user_id": "23456", "user_name": "Viewer", "roles": []},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]),
                         (False, "invalid_actor_login"))
        self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_chat_context_rejects_malformed_login(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="12345", account_id="12345", delivery_id="eventsub-invalid-login",
            data={"broadcaster_user_id": "12345", "message": "!hello",
                  "user_id": "23456", "user_name": "Viewer",
                  "user_login": "bad login", "roles": ["subscriber"]},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]),
                         (False, "invalid_actor_login"))
        self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_chat_redacts_contact_details_from_display_name(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="12345", account_id="12345", delivery_id="eventsub-private-name",
            data={"broadcaster_user_id": "12345", "message": "!hello",
                  "user_id": "23456", "user_name": "Viewer@example.com",
                  "user_login": "viewer", "roles": []},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["user"], "[email]")

    def test_twitch_reward_status_sync_accepts_real_uuid_reward_ids(self):
        class StatusStore:
            def __init__(self):
                self.update = None
            def apply_update(self, **kwargs):
                self.update = kwargs
                return "applied"

        store = StatusStore()
        reward_id = "7f8a1b2c-3d4e-4f50-8a9b-0c1d2e3f4a5b"
        self.assertEqual(NativeDispatchService().sync_twitch_reward_status(
            "uuid-status-delivery",
            {"id": reward_id},
            {"channel": "12345", "provider_redemption_id": "opaque-redemption-uuid",
             "status": "fulfilled", "updated_at": "2026-12-29T10:00:00Z"},
            store,
        ), (True, "status_synchronized"))
        self.assertEqual(store.update["reward_id"], reward_id)

    def test_twitch_reward_resolution_accepts_real_uuid_reward_ids(self):
        service = NativeDispatchService()
        reward_id = "7f8a1b2c-3d4e-4f50-8a9b-0c1d2e3f4a5b"
        profile = valid_profile(
            kind="redeem", id=f"twitch:12345:redeem:{reward_id}",
            display_name="Hydrate", template="Hydrate!",
        )
        self.assertEqual(service.submit_twitch_reward_event(
            "uuid-reward-delivery",
            {"id": reward_id, "title": "Hydrate", "cost": 100},
            {"channel": "12345", "provider_redemption_id": "opaque-redemption-uuid",
             "redeemer_user_id": "23456"},
            [profile],
        ), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["reward_resource_id"], reward_id)

    def test_normalized_twitch_reward_event_uses_redemption_identity(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        def make_event(delivery):
            return SimpleNamespace(
                provider="twitch", platform="twitch", event_type="channel.reward_redemption",
                channel_id="12345", account_id="12345", delivery_id=delivery,
                data={"broadcaster_user_id": "12345", "redemption_id": "redemption-1",
                      "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                      "user_input": "blue", "redeemed_at": "2026-12-28T10:00:00Z",
                      "status": "unfulfilled",
                      "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
            )
        self.assertEqual(service.submit_normalized_twitch_event(make_event("delivery-a"), [profile]),
                         (True, "queued"))
        self.assertEqual(service.submit_normalized_twitch_event(make_event("delivery-b"), [profile]),
                         (False, "duplicate"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["event_type"], "channel.reward_redemption")
        self.assertEqual(received[0].context["reward_resource_id"], "42000")
        self.assertEqual(received[0].context["provider_redemption_id"], "redemption-1")
        self.assertEqual(received[0].context["broadcaster_user_id"], "12345")
        self.assertEqual(received[0].context["actor_id"], "23456")
        self.assertEqual(received[0].context["user_id"], "23456")
        self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_reward_rejects_malformed_redeemer_login(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="12345", account_id="12345", delivery_id="delivery-invalid-redeemer-login",
            data={"broadcaster_user_id": "12345", "redemption_id": "redemption-invalid-login",
                  "user_id": "23456", "user_login": "bad login", "user_name": "Viewer",
                  "user_input": "", "redeemed_at": "",
                  "status": "unfulfilled",
                  "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]),
                         (False, "invalid_redeemer_identity"))
        self.assertEqual(service.queue.size, 0)

    def test_normalized_twitch_reward_redacts_redeemer_display_name(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="12345", account_id="12345", delivery_id="delivery-private-redeemer",
            data={"broadcaster_user_id": "12345", "redemption_id": "redemption-private",
                  "user_id": "23456", "user_login": "viewer",
                  "user_name": "Viewer@example.com", "user_input": "blue",
                  "redeemed_at": "2026-12-28T10:00:00Z",
                  "status": "unfulfilled",
                  "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["user"], "[email]")
        self.assertEqual(received[0].context["redeemer_display_name"], "[email]")

    def test_twitch_reward_rejects_mapping_and_string_subclasses(self):
        class RewardDict(dict):
            pass
        class RewardString(str):
            pass

        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        context = {"channel": "12345", "provider_redemption_id": "redemption-typed",
                   "redeemer_user_id": "23456"}
        reward = {"id": "42000", "title": "Hydrate", "cost": 100}
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-typed-a", RewardDict(reward), context, [profile]),
            (False, "invalid_reward"))
        bad_id = dict(reward, id=RewardString("42000"))
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-typed-b", bad_id, context, [profile]),
            (False, "reward_identity_missing"))
        bad_title = dict(reward, title=RewardString("Hydrate"))
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-typed-c", bad_title, context, [profile]),
            (False, "invalid_reward_title"))

    def test_twitch_reward_resolution_rejects_profile_dict_subclasses(self):
        class ProfileDict(dict):
            pass

        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="12345", account_id="12345", delivery_id="delivery-profile-subclass",
            data={"broadcaster_user_id": "12345", "redemption_id": "redemption-profile-subclass",
                  "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                  "user_input": "", "redeemed_at": "2026-12-28T10:00:00Z",
                  "status": "unfulfilled",
                  "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
        )
        self.assertEqual(service.submit_normalized_twitch_event(
            event, [ProfileDict(profile)]), (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_twitch_reward_title_redacts_contact_details_before_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="12345", account_id="12345", delivery_id="delivery-private-title",
            data={"broadcaster_user_id": "12345", "redemption_id": "redemption-private-title",
                  "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                  "user_input": "", "redeemed_at": "2026-12-28T10:00:00Z",
                  "status": "unfulfilled",
                  "reward": {"id": "42000", "title": "Hydrate viewer@example.com", "cost": 100}},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["reward"], "Hydrate [email]")

    def test_normalized_twitch_reward_status_event_updates_store_only(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"
        service, store = NativeDispatchService(), StatusStore()
        event = SimpleNamespace(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update", channel_id="12345",
            account_id="12345", delivery_id="status-delivery",
            occurred_at="2026-12-28T10:01:00Z",
            data={"broadcaster_user_id": "12345", "redemption_id": "redemption-1",
                  "user_id": "23456", "user_login": "viewer", "user_name": "Viewer",
                  "user_input": "", "redeemed_at": "2026-12-28T10:00:00Z",
                  "status": "fulfilled",
                  "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
        )
        self.assertEqual(service.submit_normalized_twitch_event(
            event, [], status_store=store), (True, "status_synchronized"))
        self.assertEqual(service.queue.size, 0)
        self.assertEqual(store.calls[0]["redemption_id"], "redemption-1")
        self.assertEqual(store.calls[0]["status"], "fulfilled")

    def test_reward_status_sync_rejects_custom_reward_identity_types(self):
        class RewardDict(dict):
            pass
        class RewardString(str):
            pass

        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        cases = [
            (RewardDict({"id": "42000"}), {"channel": "12345",
             "provider_redemption_id": "redemption-typed", "status": "fulfilled"}),
            ({"id": RewardString("42000")}, {"channel": "12345",
             "provider_redemption_id": "redemption-typed", "status": "fulfilled"}),
            ({"id": "42000"}, {"channel": RewardString("12345"),
             "provider_redemption_id": "redemption-typed", "status": "fulfilled"}),
        ]
        for reward, context in cases:
            with self.subTest(reward=type(reward), channel=type(context["channel"])):
                store = StatusStore()
                self.assertEqual(NativeDispatchService().sync_twitch_reward_status(
                    "status-typed", reward, context, store),
                    (False, "invalid_reward") if type(reward) is not dict
                    else (False, "reward_identity_missing") if type(reward.get("id")) is not str
                    else (False, "account_identity_missing"))
                self.assertEqual(store.calls, [])

    def test_normalized_twitch_event_router_fails_closed(self):
        service = NativeDispatchService()
        base = dict(provider="twitch", platform="twitch",
                    event_type="channel.chat.message", channel_id="12345",
                    account_id="12345", delivery_id="delivery",
                    data={"broadcaster_user_id": "12345", "message": "!hello",
                          "user_id": "23456", "user_name": "Viewer", "roles": []})
        wrong_channel = SimpleNamespace(**{**base, "data": {
            **base["data"], "broadcaster_user_id": "99999"}})
        self.assertEqual(service.submit_normalized_twitch_event(wrong_channel, []),
                         (False, "broadcaster_identity_mismatch"))
        unknown = SimpleNamespace(**{**base, "event_type": "channel.follow"})
        self.assertEqual(service.submit_normalized_twitch_event(unknown, []),
                         (False, "unsupported_event_type"))
        malformed = SimpleNamespace(**{**base, "delivery_id": ""})
        self.assertEqual(service.submit_normalized_twitch_event(malformed, []),
                         (False, "invalid_normalized_event"))
        self.assertEqual(service.queue.size, 0)


    def test_reward_status_sync_rejects_overlong_redemption_identity_before_storage(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        store = StatusStore()
        context = {
            "channel": "12345",
            "provider_redemption_id": "r" * 240,
            "status": "fulfilled",
            "updated_at": "2026-12-28T10:00:00Z",
        }
        self.assertEqual(NativeDispatchService().sync_twitch_reward_status(
            "status-overlong-redemption",
            {"id": "42000"}, context, store,
        ), (False, "redemption_identity_missing"))
        self.assertEqual(store.calls, [])

    def test_reward_status_sync_rejects_malformed_status_before_storage(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        for status in (["fulfilled"], {"status": "fulfilled"}, None, "pending"):
            with self.subTest(status=status):
                store = StatusStore()
                service = NativeDispatchService()
                context = {
                    "channel": "12345", "provider_redemption_id": "redemption-1",
                    "status": status, "updated_at": "2026-12-28T10:01:00Z",
                }
                self.assertEqual(service.sync_twitch_reward_status(
                    "status-delivery", {"id": "42000"}, context, store),
                    (False, "invalid_redemption_update"))
                self.assertEqual(store.calls, [])



    def test_reward_status_sync_persists_all_documented_statuses(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        for status in ("unknown", "unfulfilled", "fulfilled", "canceled"):
            store = StatusStore()
            service = NativeDispatchService()
            context = {
                "channel": "12345", "provider_redemption_id": "redemption-1",
                "status": status, "updated_at": "2026-12-28T10:01:00Z",
            }
            with self.subTest(status=status):
                self.assertEqual(service.sync_twitch_reward_status(
                    "status-delivery", {"id": "42000"}, context, store),
                    (True, "status_synchronized"))
                self.assertEqual(store.calls[0]["status"], status)

    def test_reward_status_sync_requires_rfc3339_timestamp_shape(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        for timestamp in (
            "2026-12-28 10:01:00Z", "2026-W52-1T10:01:00Z",
            "2026-12-28T10:01:00+01:00:30", "2026-12-28t10:01:00Z",
            "2026-12-28T10:01:00z", "2026-12-28T10:01Z",
        ):
            with self.subTest(timestamp=timestamp):
                store = StatusStore()
                context = {
                    "channel": "12345", "provider_redemption_id": "redemption-1",
                    "status": "fulfilled", "updated_at": timestamp,
                }
                self.assertEqual(NativeDispatchService().sync_twitch_reward_status(
                    "status-rfc3339", {"id": "42000"}, context, store),
                    (False, "invalid_redemption_update"))
                self.assertEqual(store.calls, [])

        store = StatusStore()
        context = {
            "channel": "12345", "provider_redemption_id": "redemption-1",
            "status": "fulfilled", "updated_at": "2026-12-28T10:01:00.123+01:00",
        }
        self.assertEqual(NativeDispatchService().sync_twitch_reward_status(
            "status-rfc3339-valid", {"id": "42000"}, context, store),
            (True, "status_synchronized"))
        self.assertEqual(len(store.calls), 1)


    def test_reward_status_sync_rejects_malformed_timestamp_before_storage(self):
        class StatusStore:
            def __init__(self):
                self.calls = []
            def apply_update(self, **kwargs):
                self.calls.append(kwargs)
                return "applied"

        for timestamp in (None, 42, "x" * 65, "bad\\nvalue", "\ud800",
                          "not-a-timestamp", "2026-12-28T10:01:00",
                          "2026-12-28"):
            with self.subTest(timestamp=repr(timestamp)):
                store = StatusStore()
                service = NativeDispatchService()
                context = {
                    "channel": "12345", "provider_redemption_id": "redemption-1",
                    "status": "fulfilled", "updated_at": timestamp,
                }
                self.assertEqual(service.sync_twitch_reward_status(
                    "status-delivery", {"id": "42000"}, context, store),
                    (False, "invalid_redemption_update"))
                self.assertEqual(store.calls, [])


    def test_twitch_status_update_is_persisted_without_dispatching_redeem(self):
        from twitch_redemption_status import TwitchRedemptionStatusStore

        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "redemptions.json")
            service = NativeDispatchService()
            context = {
                "channel": "123", "provider_redemption_id": "redemption-1",
                "status": "fulfilled", "updated_at": "2026-12-26T10:00:00Z",
            }
            reward = {"id": "456"}
            self.assertEqual(service.sync_twitch_reward_status(
                "eventsub-update-1", reward, context, store),
                (True, "status_synchronized"))
            self.assertEqual(service.queue.size, 0)
            self.assertEqual(store.get("123", "redemption-1")["status"], "fulfilled")
            self.assertEqual(service.sync_twitch_reward_status(
                "eventsub-update-1", reward, context, store),
                (False, "duplicate"))

    def test_unordered_twitch_status_update_is_acknowledged_without_regression(self):
        from twitch_redemption_status import TwitchRedemptionStatusStore

        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "redemptions.json")
            service = NativeDispatchService()
            self.assertEqual(store.apply_update(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="fulfilled", delivery_id="delivery-newer",
                updated_at="2026-12-26T10:05:00Z"), "applied")
            result = service.sync_twitch_reward_status(
                "delivery-unordered", {"id": "456"},
                {"channel": "123", "provider_redemption_id": "r-1",
                 "status": "canceled", "updated_at": ""}, store)
            self.assertEqual(result, (True, "unordered_update_ignored"))
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "fulfilled",
                "updated_at": "2026-12-26T10:05:00Z",
            })
            self.assertTrue(store.has_delivery("delivery-unordered"))
            self.assertEqual(service.queue.size, 0)

    def test_twitch_status_update_rejects_creation_status(self):
        from twitch_redemption_status import TwitchRedemptionStatusStore

        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "redemptions.json")
            service = NativeDispatchService()
            self.assertEqual(service.sync_twitch_reward_status(
                "eventsub-update-2", {"id": "456"},
                {"channel": "123", "provider_redemption_id": "r",
                 "status": "unfulfilled"}, store),
                (False, "invalid_redemption_update"))
            self.assertEqual(store.snapshot()["revision"], 0)

    def test_submit_rejects_excessively_nested_context_without_raising(self):
        service = NativeDispatchService()
        context = {"kind": "command"}
        nested = []
        cursor = nested
        for _ in range(1500):
            child = []
            cursor.append(child)
            cursor = child
        context["untrusted"] = nested
        self.assertEqual(service.submit("deep-context-event", valid_profile(), context),
                         (False, "invalid_context"))
        self.assertEqual(service.queue.size, 0)

    def test_durable_delivery_claim_suppresses_replay_after_service_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            first = NativeDispatchService(
                dedupe_store=DurableDispatchDedupeStore(path))
            self.assertEqual(first.submit(
                "durable-event", valid_profile(), {"kind": "command"}),
                (True, "queued"))
            received = []
            self.assertEqual(first.run_one(received.append),
                             (True, "dispatched_to_handler"))

            restarted = NativeDispatchService(
                dedupe_store=DurableDispatchDedupeStore(path))
            self.assertEqual(restarted.submit(
                "durable-event", valid_profile(), {"kind": "command"}),
                (False, "duplicate"))
            self.assertEqual(restarted.queue.size, 0)

    def test_delivery_identity_is_bounded_by_utf8_bytes(self):
        service = NativeDispatchService()
        accepted_id = "😀" * 64  # Exactly 256 UTF-8 bytes.
        rejected_id = "😀" * 65
        self.assertEqual(service.submit(
            accepted_id, valid_profile(), {"kind": "command"}),
            (True, "queued"))
        self.assertEqual(service.submit(
            rejected_id, valid_profile(), {"kind": "command"}),
            (False, "delivery_identity_missing"))
        self.assertEqual(service.queue.size, 1)

    def test_delivery_identity_rejects_non_utf8_surrogates_before_dedupe(self):
        class RecordingStore:
            def __init__(self):
                self.claims = []

            def claim(self, event_id):
                self.claims.append(event_id)
                return True

        store = RecordingStore()
        service = NativeDispatchService(dedupe_store=store)
        self.assertEqual(service.submit(
            "invalid-\ud800-delivery", valid_profile(), {"kind": "command"}),
            (False, "delivery_identity_missing"))
        self.assertEqual(store.claims, [])
        self.assertEqual(service.queue.size, 0)

    def test_context_with_unpaired_surrogate_is_rejected_without_exception(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "valid-delivery", valid_profile(),
            {"kind": "command", "input": "\ud800"}),
            (False, "invalid_context"))
        self.assertEqual(service.queue.size, 0)

    def test_durable_dedupe_read_failure_prevents_queue_admission(self):
        class BrokenStore:
            def claim(self, event_id):
                raise OSError("storage unavailable")

        service = NativeDispatchService(dedupe_store=BrokenStore())
        self.assertEqual(service.submit(
            "unavailable-event", valid_profile(), {"kind": "command"}),
            (False, "durable_dedupe_unavailable"))
        self.assertEqual(service.queue.size, 0)

    def test_ambiguous_fatal_claim_failure_releases_committed_claim(self):
        class AmbiguousClaimStore:
            def __init__(self):
                self.claims = set()
                self.fail_once = True

            def claim(self, event_id):
                if event_id in self.claims:
                    return False
                self.claims.add(event_id)
                if self.fail_once:
                    self.fail_once = False
                    raise SystemExit("failure after durable commit")
                return True

            def release(self, event_id):
                self.claims.discard(event_id)
                return True

            def snapshot(self):
                return {"revision": 2, "retained": len(self.claims),
                        "retention_limit": 10}

        store = AmbiguousClaimStore()
        service = NativeDispatchService(dedupe_store=store)
        profile = valid_profile()
        self.assertEqual(service.submit(
            "ambiguous-fatal-claim", profile, {"kind": "command"}),
            (False, "durable_dedupe_unavailable"))
        self.assertNotIn("ambiguous-fatal-claim", store.claims)
        self.assertEqual(service.queue.size, 0)
        # The next provider retry can claim and enqueue the same delivery.
        self.assertEqual(service.submit(
            "ambiguous-fatal-claim", profile, {"kind": "command"}),
            (True, "queued"))
        self.assertEqual(service.queue.size, 1)
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "degraded")

    def test_snapshot_failure_releases_durable_claim_for_safe_retry(self):
        class UncopyableContext(dict):
            def __deepcopy__(self, _memo):
                raise RuntimeError("snapshot unavailable")

        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            service = NativeDispatchService(dedupe_store=store)
            context = UncopyableContext(kind="command")
            self.assertEqual(service.submit(
                "snapshot-retry", valid_profile(), context),
                (False, "invalid_context"))
            self.assertEqual(service.queue.size, 0)
            self.assertEqual(service.submit(
                "snapshot-retry", valid_profile(), {"kind": "command"}),
                (True, "queued"))

    def test_queue_full_releases_durable_claim_for_safe_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            service = NativeDispatchService(queue_size=1, dedupe_store=store)
            self.assertEqual(service.submit(
                "first-event", valid_profile(), {"kind": "command"}),
                (True, "queued"))
            self.assertEqual(service.submit(
                "second-event", valid_profile(), {"kind": "command"}),
                (False, "queue_full"))
            self.assertTrue(store.claim("second-event"))

    def test_command_event_resolves_catalog_profile_and_enters_native_queue(self):
        service = NativeDispatchService()
        event = {
            "id": "provider-command-id", "command": "!hello", "message": "world",
            "user": {"id": "viewer-7", "name": "viewer", "display": "Viewer"},
        }
        catalog = [{"id": "provider-command-id", "name": "!hello"}]
        profiles = [valid_profile(id="streamerbot:command:provider-command-id")]
        self.assertEqual(service.submit_command_event(
            "eventsub-delivery-7", event, catalog, profiles), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].profile["id"], "streamerbot:command:provider-command-id")
        self.assertEqual(received[0].context["user_id"], "viewer-7")
        self.assertEqual(received[0].context["command_resource_id"], "provider-command-id")
        self.assertEqual(received[0].context["input"], "world")
        self.assertEqual(received[0].context["provider_delivery_id"], "eventsub-delivery-7")

    def test_command_event_never_uses_resource_id_as_delivery_identity(self):
        service = NativeDispatchService()
        event = {"id": "provider-command-id", "command": "!hello"}
        catalog = [{"id": "provider-command-id", "name": "!hello"}]
        profiles = [valid_profile(id="streamerbot:command:provider-command-id")]
        self.assertEqual(service.submit_command_event(
            "", event, catalog, profiles), (False, "delivery_identity_missing"))
        self.assertEqual(service.queue.size, 0)

    def test_command_event_rejects_unmatched_or_ambiguous_catalog_without_queueing(self):
        service = NativeDispatchService()
        event = {"command": "!hello"}
        catalog = [
            {"id": "provider-command-id", "name": "!hello"},
            {"id": "other-id", "name": "!hello"},
        ]
        profiles = [valid_profile(id="streamerbot:command:provider-command-id")]
        self.assertEqual(service.submit_command_event(
            "delivery-unique", event, catalog, profiles),
            (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_dedupe_diagnostics_propagate_process_control_exceptions(self):
        class FatalDedupe:
            def snapshot(self):
                raise SystemExit("stop diagnostics")
        service = NativeDispatchService(dedupe_store=FatalDedupe())
        with self.assertRaises(SystemExit):
            service.diagnostics_snapshot()

    def test_worker_does_not_swallow_process_control_exceptions(self):
        service = NativeDispatchService()
        service._worker_handler = lambda *_: (_ for _ in ()).throw(SystemExit("stop worker"))
        service.submit("worker-fatal-handler", valid_profile(), {"kind": "command"})
        worker = threading.Thread(target=service._worker_loop)
        worker.start()
        worker.join(timeout=1.0)
        self.assertFalse(worker.is_alive())
        diagnostics = service.diagnostics_snapshot()
        self.assertEqual(diagnostics["worker_error_count"], 1)
        self.assertEqual(diagnostics["worker_health"], "degraded")

    def test_successful_sibling_dispatch_does_not_mask_fatal_worker_exit(self):
        service = NativeDispatchService()
        first_started = threading.Event()
        allow_fatal_exit = threading.Event()
        completed = []
        original_run_one = service.run_one
        first_call_lock = threading.Lock()
        first_call = [True]

        def controlled_run_one(handler, **kwargs):
            with first_call_lock:
                should_fail = first_call[0]
                first_call[0] = False
            if should_fail:
                first_started.set()
                self.assertTrue(allow_fatal_exit.wait(2))
                raise SystemExit("worker exited unexpectedly")
            return original_run_one(handler, **kwargs)

        service.run_one = controlled_run_one
        self.assertEqual(service.start_workers(
            lambda envelope: completed.append(envelope.provider_event_id),
            workers=2), 2)
        profile = valid_profile()
        self.assertEqual(service.submit(
            "worker-lost-first", profile, {"kind": "command"}), (True, "queued"))
        self.assertTrue(first_started.wait(1))
        self.assertEqual(service.submit(
            "worker-sibling-success", profile, {"kind": "command"}), (True, "queued"))
        allow_fatal_exit.set()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and "worker-sibling-success" not in completed:
            time.sleep(0.01)
        self.assertIn("worker-sibling-success", completed)
        diagnostics = service.diagnostics_snapshot()
        self.assertEqual(diagnostics["worker_count"], 1)
        self.assertEqual(diagnostics["worker_health"], "degraded")
        self.assertTrue(service.stop_workers(timeout=2))

    def test_managed_workers_serialize_same_profile_without_dropping_events(self):
        service = NativeDispatchService()
        first_started = threading.Event()
        release_first = threading.Event()
        completed = []
        completed_lock = threading.Lock()

        def handler(envelope):
            if envelope.provider_event_id == "same-profile-first":
                first_started.set()
                self.assertTrue(release_first.wait(2))
            with completed_lock:
                completed.append(envelope.provider_event_id)

        self.assertEqual(service.start_workers(handler, workers=2), 2)
        profile = valid_profile()
        self.assertEqual(service.submit(
            "same-profile-first", profile, {"kind": "command"}), (True, "queued"))
        self.assertTrue(first_started.wait(2))
        self.assertEqual(service.submit(
            "same-profile-second", profile, {"kind": "command"}), (True, "queued"))
        # The scheduler leaves same-profile work queued until its predecessor
        # completes instead of consuming it as gate.in_flight.
        release_first.set()
        deadline = time.monotonic() + 2
        while len(completed) < 2 and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(service.stop_workers(timeout=2))
        self.assertCountEqual(completed, ["same-profile-first", "same-profile-second"])

    def test_managed_workers_keep_different_profiles_concurrent(self):
        service = NativeDispatchService()
        first_started = threading.Event()
        second_started = threading.Event()
        release_first = threading.Event()

        def handler(envelope):
            if envelope.provider_event_id == "profile-one":
                first_started.set()
                self.assertTrue(release_first.wait(2))
            else:
                second_started.set()

        self.assertEqual(service.start_workers(handler, workers=2), 2)
        self.assertEqual(service.submit(
            "profile-one", valid_profile(id="command:one"), {"kind": "command"}),
            (True, "queued"))
        self.assertTrue(first_started.wait(2))
        self.assertEqual(service.submit(
            "profile-two", valid_profile(id="command:two"), {"kind": "command"}),
            (True, "queued"))
        # A lock held by one profile must not serialize an unrelated profile.
        self.assertTrue(second_started.wait(1))
        release_first.set()
        self.assertTrue(service.stop_workers(timeout=2))

    def test_worker_shutdown_drains_same_profile_backlog_after_active_handler(self):
        service = NativeDispatchService()
        first_started = threading.Event()
        release_first = threading.Event()
        handled = []
        handled_lock = threading.Lock()

        def handler(envelope):
            if envelope.provider_event_id == "drain-first":
                first_started.set()
                self.assertTrue(release_first.wait(3))
            with handled_lock:
                handled.append(envelope.provider_event_id)

        profile = valid_profile()
        self.assertEqual(service.start_workers(handler, workers=2), 2)
        self.assertEqual(service.submit(
            "drain-first", profile, {"kind": "command"}), (True, "queued"))
        self.assertTrue(first_started.wait(2))
        self.assertEqual(service.submit(
            "drain-second", profile, {"kind": "command"}), (True, "queued"))

        stop_result = []
        stopper = threading.Thread(
            target=lambda: stop_result.append(service.stop_workers(timeout=3)))
        stopper.start()
        # Shutdown must remain in its drain phase while the first handler owns
        # the profile and the second event remains queued.
        time.sleep(0.05)
        self.assertTrue(stopper.is_alive())
        release_first.set()
        stopper.join(timeout=3)
        self.assertFalse(stopper.is_alive())
        self.assertEqual(stop_result, [True])
        self.assertCountEqual(handled, ["drain-first", "drain-second"])
        self.assertEqual(service.queue.size, 0)

    def test_partial_worker_start_failure_marks_pool_health_degraded(self):
        service = NativeDispatchService()
        original_start = threading.Thread.start
        starts = {"count": 0}

        def fail_second_start(thread):
            starts["count"] += 1
            if starts["count"] == 2:
                raise RuntimeError("simulated thread startup failure")
            return original_start(thread)

        with patch.object(threading.Thread, "start", fail_second_start):
            with self.assertRaisesRegex(RuntimeError, "simulated thread startup failure"):
                service.start_workers(lambda _envelope: None, workers=2)

        diagnostics = service.diagnostics_snapshot()
        self.assertEqual(diagnostics["worker_health"], "degraded")
        self.assertEqual(diagnostics["worker_error_count"], 1)
        self.assertEqual(service.worker_count, 0)
        self.assertFalse(service._worker_draining)

        # A successful one-off dispatch cannot clear a failed pool generation;
        # only an explicit replacement-pool startup is recovery.
        service.submit("after-partial-start", valid_profile(), {"kind": "command"})
        self.assertEqual(service.run_one(lambda _envelope: None), (True, "dispatched_to_handler"))
        self.assertEqual(service.diagnostics_snapshot()["worker_health"], "degraded")

    def test_managed_workers_dispatch_admitted_events_and_stop_cleanly(self):
        service = NativeDispatchService()
        received = []
        completed = threading.Event()

        def handler(envelope):
            received.append(envelope)
            completed.set()

        self.assertEqual(service.start_workers(handler, workers=2), 2)
        self.assertEqual(service.submit(
            "worker-delivery", valid_profile(), {"kind": "command"}), (True, "queued"))
        self.assertTrue(completed.wait(2))
        self.assertTrue(service.stop_workers(timeout=2))
        self.assertEqual(service.worker_count, 0)
        self.assertEqual([item.provider_event_id for item in received], ["worker-delivery"])

    def test_shutdown_without_workers_reports_queued_work_as_undrained(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "queued-before-start", valid_profile(), {"kind": "command"}), (True, "queued"))
        self.assertFalse(service.stop_workers(timeout=0))
        self.assertEqual(service.queue.size, 1)
        received = []
        service.start_workers(received.append)
        deadline = time.monotonic() + 1
        while service.queue.size and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertEqual([item.provider_event_id for item in received], ["queued-before-start"])
        self.assertTrue(service.stop_workers(timeout=1))

    def test_worker_handler_can_request_shutdown_without_self_join_error(self):
        service = NativeDispatchService()
        completed = threading.Event()
        outcomes = []

        def handler(_envelope):
            outcomes.append(service.stop_workers(timeout=1))
            completed.set()

        service.start_workers(handler)
        self.assertEqual(service.submit(
            "self-stop-delivery", valid_profile(), {"kind": "command"}), (True, "queued"))
        self.assertTrue(completed.wait(1))
        self.assertEqual(outcomes, [False])
        deadline = time.monotonic() + 1
        while service.worker_count and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertEqual(service.worker_count, 0)
        self.assertTrue(service.stop_workers(timeout=1))
        self.assertEqual(service.diagnostics_snapshot()["worker_status"], "stopped")

    def test_worker_shutdown_rejects_non_finite_and_invalid_timeouts(self):
        service = NativeDispatchService()
        for timeout in (True, -1, float("inf"), float("-inf"), float("nan"), "1"):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    service.stop_workers(timeout=timeout)

    def test_worker_shutdown_clamps_large_finite_timeout(self):
        service = NativeDispatchService()
        self.assertTrue(service.stop_workers(timeout=10 ** 1000))

    def test_worker_diagnostics_remain_stopping_after_join_timeout(self):
        service = NativeDispatchService()
        entered = threading.Event()
        release = threading.Event()

        def handler(_envelope):
            entered.set()
            release.wait(2)

        service.start_workers(handler)
        service.submit("slow-worker-delivery", valid_profile(), {"kind": "command"})
        self.assertTrue(entered.wait(1))
        self.assertFalse(service.stop_workers(timeout=0))
        self.assertEqual(service.diagnostics_snapshot()["worker_status"], "stopping")
        release.set()
        deadline = time.monotonic() + 1
        while service.worker_count and time.monotonic() < deadline:
            time.sleep(0.005)
        # A timed-out shutdown still owns cleanup and admission remains fenced.
        self.assertEqual(service.diagnostics_snapshot()["worker_status"], "stopping")
        self.assertEqual(service.submit(
            "after-timeout", valid_profile(), {"kind": "command"}),
            (False, "workers_stopping"))
        self.assertTrue(service.stop_workers(timeout=1))
        self.assertEqual(service.diagnostics_snapshot()["worker_status"], "stopped")

    def test_worker_shutdown_pending_tracks_draining_generation_after_thread_exit(self):
        class FinishedWorker:
            def is_alive(self):
                return False
            def join(self, timeout=None):
                return None

        service = NativeDispatchService()
        service._workers = [FinishedWorker()]
        service._worker_draining = True
        self.assertTrue(service.worker_shutdown_pending)
        self.assertTrue(service.stop_workers(timeout=0.0))
        self.assertFalse(service.worker_shutdown_pending)

    def test_stop_workers_reports_stranded_backlog_after_all_consumers_exit(self):
        class FinishedWorker:
            def is_alive(self):
                return False
            def join(self, timeout=None):
                return None

        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "stranded-after-crash", valid_profile(), {"kind": "command"}
        ), (True, "queued"))
        service._workers = [FinishedWorker()]
        self.assertFalse(service.stop_workers(timeout=0.0))
        self.assertTrue(service.worker_shutdown_pending)
        received = []
        self.assertEqual(service.start_workers(received.append), 1)
        deadline = time.monotonic() + 1.0
        while not received and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual([item.provider_event_id for item in received], ["stranded-after-crash"])
        self.assertTrue(service.stop_workers(timeout=1.0))

    def test_worker_generation_shutdown_pending_excludes_stopped_backlog(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "queued-before-workers", valid_profile(), {"kind": "command"}
        ), (True, "queued"))
        self.assertTrue(service.worker_shutdown_pending)
        self.assertFalse(service.worker_generation_shutdown_pending)

    def test_start_workers_resumes_admitted_backlog_without_prior_consumers(self):
        service = NativeDispatchService()
        entered = threading.Event()
        seen = []
        self.assertEqual(service.submit(
            "queued-before-workers", valid_profile(), {"kind": "command"}
        ), (True, "queued"))

        def handler(envelope):
            seen.append(envelope.provider_event_id)
            entered.set()

        self.assertEqual(service.start_workers(handler), 1)
        self.assertTrue(entered.wait(1))
        self.assertTrue(service.stop_workers(timeout=1))
        self.assertEqual(seen, ["queued-before-workers"])

    def test_worker_shutdown_pending_tracks_admitted_backlog_without_consumers(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "pending-without-worker", valid_profile(), {"kind": "command"}
        ), (True, "queued"))
        self.assertTrue(service.worker_shutdown_pending)
        self.assertFalse(service.stop_workers(timeout=0.0))
        self.assertTrue(service.worker_shutdown_pending)

    def test_worker_restart_waits_for_timed_out_shutdown_finalization(self):
        service = NativeDispatchService()
        entered = threading.Event()
        release = threading.Event()

        def handler(_envelope):
            entered.set()
            release.wait(2)

        service.start_workers(handler)
        service.submit("restart-fence", valid_profile(), {"kind": "command"})
        self.assertTrue(entered.wait(1))
        self.assertFalse(service.stop_workers(timeout=0))
        release.set()
        deadline = time.monotonic() + 1
        while service.worker_count and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertEqual(service.worker_count, 0)
        # A dead thread does not itself finalize the timed-out shutdown.
        with self.assertRaisesRegex(RuntimeError, "stopping"):
            service.start_workers(lambda _envelope: None)
        self.assertTrue(service._worker_draining)
        self.assertTrue(service.stop_workers(timeout=1))
        self.assertEqual(service.start_workers(lambda _envelope: None), 1)
        self.assertTrue(service.stop_workers(timeout=1))

    def test_worker_shutdown_fences_new_admissions_until_restart(self):
        service = NativeDispatchService()
        entered = threading.Event()
        release = threading.Event()

        def handler(_envelope):
            entered.set()
            release.wait(2)

        service.start_workers(handler)
        self.assertEqual(service.submit(
            "drain-fence-first", valid_profile(), {"kind": "command"}), (True, "queued"))
        self.assertTrue(entered.wait(1))
        stopped = []
        stopper = threading.Thread(target=lambda: stopped.append(service.stop_workers(timeout=2)))
        stopper.start()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            with service._worker_lock:
                draining = service._worker_draining
            if draining:
                break
            time.sleep(0.005)
        self.assertTrue(draining)
        self.assertEqual(service.submit(
            "drain-fence-late", valid_profile(), {"kind": "command"}), (False, "workers_stopping"))
        release.set()
        stopper.join(2)
        self.assertEqual(stopped, [True])
        self.assertEqual(service.submit(
            "drain-fence-after-stop", valid_profile(), {"kind": "command"}), (True, "queued"))
        service.start_workers(lambda _envelope: None)
        self.assertTrue(service.stop_workers(timeout=2))

    def test_managed_worker_shutdown_drains_already_queued_events(self):
        service = NativeDispatchService()
        entered = threading.Event()
        release = threading.Event()
        received = []

        def handler(envelope):
            entered.set()
            release.wait(2)
            received.append(envelope.provider_event_id)

        service.submit("first", valid_profile(), {"kind": "command"})
        service.submit("second", valid_profile(), {"kind": "command"})
        service.start_workers(handler)
        self.assertTrue(entered.wait(2))
        stopped = []
        stopper = threading.Thread(
            target=lambda: stopped.append(service.stop_workers(timeout=2)))
        stopper.start()
        release.set()
        stopper.join(3)
        self.assertFalse(stopper.is_alive())
        self.assertEqual(stopped, [True])
        self.assertEqual(set(received), {"first", "second"})
        self.assertEqual(service.queue.size, 0)

    def test_partial_worker_start_failure_rolls_back_started_consumers(self):
        service = NativeDispatchService()
        original_start = threading.Thread.start
        starts = {"count": 0}

        def fail_second_start(worker):
            starts["count"] += 1
            if starts["count"] == 2:
                raise RuntimeError("thread start failed")
            return original_start(worker)

        with patch.object(threading.Thread, "start", fail_second_start):
            with self.assertRaisesRegex(RuntimeError, "thread start failed"):
                service.start_workers(lambda _envelope: None, workers=3)

        self.assertEqual(starts["count"], 2)
        self.assertEqual(service.worker_count, 0)
        self.assertEqual(service._workers, [])
        self.assertTrue(service._worker_stop.is_set())
        self.assertFalse(service._worker_draining)
        self.assertIsNone(service._worker_handler)
        self.assertIsNone(service._worker_permission_resolver)
        # Rollback must leave the service immediately restartable.
        self.assertEqual(service.start_workers(lambda _envelope: None), 1)
        self.assertTrue(service.stop_workers(timeout=2))

    def test_worker_thread_construction_failure_restores_stopped_state(self):
        service = NativeDispatchService()
        handler = lambda _envelope: None
        with patch("command_redeem_service.threading.Thread",
                   side_effect=RuntimeError("thread construction failed")):
            with self.assertRaisesRegex(RuntimeError, "thread construction failed"):
                service.start_workers(handler, workers=3)
        self.assertEqual(service.worker_count, 0)
        self.assertEqual(service._workers, [])
        self.assertTrue(service._worker_stop.is_set())
        self.assertFalse(service._worker_draining)
        self.assertIsNone(service._worker_handler)
        self.assertIsNone(service._worker_permission_resolver)
        # A subsequent start must be cleanly admitted.
        self.assertEqual(service.start_workers(handler), 1)
        self.assertTrue(service.stop_workers(timeout=2))

    def test_managed_workers_reject_invalid_configuration_and_duplicate_start(self):
        service = NativeDispatchService()
        with self.assertRaises(ValueError):
            service.start_workers(lambda _: None, workers=0)
        service.start_workers(lambda _: None)
        with self.assertRaises(RuntimeError):
            service.start_workers(lambda _: None)
        self.assertTrue(service.stop_workers(timeout=2))
        with self.assertRaises(ValueError):
            service.stop_workers(timeout=-1)

    def test_twitch_profile_resolution_rejects_string_subclass_identity_fields(self):
        class ProfileString(str):
            pass

        command_service = NativeDispatchService()
        command_profile = valid_profile(
            id="twitch:12345:command:hello", display_name="!hello")
        command_profile["id"] = ProfileString(command_profile["id"])
        self.assertEqual(command_service.submit_twitch_chat_command_event(
            "typed-command-profile", "!hello",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            [command_profile]), (False, "unmatched_or_ambiguous"))
        self.assertEqual(command_service.queue.size, 0)

        reward_service = NativeDispatchService()
        reward_profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate!")
        reward_profile["kind"] = ProfileString("redeem")
        event = SimpleNamespace(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="12345",
            account_id="12345", delivery_id="typed-reward-profile",
            data={"broadcaster_user_id": "12345",
                  "redemption_id": "typed-reward-redemption",
                  "user_id": "23456", "user_login": "viewer",
                  "user_name": "Viewer", "user_input": "",
                  "redeemed_at": "2026-12-28T10:00:00Z",
                  "status": "unfulfilled",
                  "reward": {"id": "42000", "title": "Hydrate", "cost": 100}},
        )
        self.assertEqual(reward_service.submit_normalized_twitch_event(
            event, [reward_profile]), (False, "unmatched_or_ambiguous"))
        self.assertEqual(reward_service.queue.size, 0)

    def test_twitch_chat_command_resolution_rejects_profile_dict_subclasses(self):
        class ProfileDict(dict):
            def get(self, key, default=None):
                raise AssertionError("custom profile mapping must not be inspected")

        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "delivery-profile-subclass", "!hello",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            [ProfileDict(profile)]), (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_chat_command_uses_eventsub_delivery_identity(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "eventsub-message-1", "!HELLO there viewer",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            [profile],
        ), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["command"], "!HELLO")
        self.assertEqual(received[0].context["input"], "there viewer")
        # Viewer-supplied links and contact details are not copied into prompts/history.
        redacted = NativeDispatchService()
        self.assertEqual(redacted.submit_twitch_chat_command_event(
            "eventsub-message-2", "!hello visit https://example.com or a@b.com",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            [profile],
        ), (True, "queued"))
        captured = []
        self.assertEqual(redacted.run_one(captured.append), (True, "dispatched_to_handler"))
        self.assertEqual(captured[0].context["input"], "visit [link] or [email]")
        self.assertEqual(received[0].context["provider_delivery_id"], "eventsub-message-1")

    def test_native_twitch_commands_dedupe_only_by_eventsub_message_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeDispatchService(
                dedupe_store=DurableDispatchDedupeStore(Path(directory) / "command-dedupe.json"))
            profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
            context = {"user_id": "123456", "user": "Viewer", "channel": "12345"}

            # A repeated EventSub message ID is the same delivery and must be
            # rejected even if the transport retries it.
            self.assertEqual(service.submit_twitch_chat_command_event(
                "eventsub-message-1", "!hello same text", context, [profile]),
                (True, "queued"))
            self.assertEqual(service.submit_twitch_chat_command_event(
                "eventsub-message-1", "!hello same text", context, [profile]),
                (False, "duplicate"))

            # Different message IDs are distinct user actions; message text is
            # never used as a global idempotency key.
            self.assertEqual(service.submit_twitch_chat_command_event(
                "eventsub-message-2", "!hello same text", context, [profile]),
                (True, "queued"))
            self.assertEqual(service.queue.size, 2)
            received = []
            self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
            self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
            self.assertEqual(
                [item.context["provider_delivery_id"] for item in received],
                ["eventsub-message-1", "eventsub-message-2"],
            )

    def test_twitch_chat_command_dispatch_enforces_per_user_cooldown_and_rate_limit(self):
        service = NativeDispatchService()
        configured = valid_profile(
            id="twitch:12345:command:hello",
            display_name="?hello",
            per_user_cooldown_seconds=60,
            rate_limit_per_minute=2,
        )
        profiles = [configured]

        def submit(delivery_id, actor_id):
            return service.submit_twitch_chat_command_event(
                delivery_id, "?hello", {
                    "channel": "12345", "user_id": actor_id, "user": "Viewer",
                    "roles": [],
                }, profiles, command_prefix="?",
            )

        self.assertEqual(submit("twitch-message-1", "234567"), (True, "queued"))
        reached = []
        self.assertEqual(service.run_one(lambda envelope: reached.append(envelope) or True),
                         (True, "dispatched_to_handler"))
        self.assertEqual(submit("twitch-message-2", "234567"), (True, "queued"))
        self.assertEqual(service.run_one(lambda envelope: reached.append(envelope) or True),
                         (False, "per_user_cooldown"))
        self.assertEqual(submit("twitch-message-3", "345678"), (True, "queued"))
        self.assertEqual(service.run_one(lambda envelope: reached.append(envelope) or True),
                         (True, "dispatched_to_handler"))
        self.assertEqual(submit("twitch-message-4", "456789"), (True, "queued"))
        self.assertEqual(service.run_one(lambda envelope: reached.append(envelope) or True),
                         (False, "rate_limit"))
        self.assertEqual(len(reached), 2)
        self.assertEqual(
            [item.context["provider_delivery_id"] for item in reached],
            ["twitch-message-1", "twitch-message-3"],
        )

    def test_native_twitch_chat_command_rejects_oversized_profile_catalog(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        profiles = [profile] * 2001
        self.assertEqual(service.submit_twitch_chat_command_event(
            "oversized-command-catalog", "!hello",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            profiles), (False, "invalid_profiles"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_chat_command_rejects_unhashable_profile_modes(self):
        for mode in ([], {}, {"unexpected": True}):
            with self.subTest(mode=mode):
                service = NativeDispatchService()
                profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
                profile["mode"] = mode
                self.assertEqual(service.submit_twitch_chat_command_event(
                    "eventsub-malformed-mode", "!hello",
                    {"user_id": "123456", "user": "Viewer", "channel": "12345"},
                    [profile]), (False, "unsupported_mode"))
                self.assertEqual(service.queue.size, 0)

    def test_native_twitch_chat_command_supports_configured_prefix(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="?hello")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "custom-prefix-delivery", "?HELLO there",
            {"user_id": "123456", "user": "Viewer", "channel": "12345"},
            [profile], command_prefix="?"), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["command"], "?HELLO")
        self.assertEqual(received[0].context["input"], "there")

    def test_native_twitch_chat_command_rejects_unsafe_prefix_configuration(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        context = {"user_id": "123456", "user": "Viewer", "channel": "12345"}
        for prefix in ("", " ", "!", "abc", "\\n", "🔥", "x" * 9):
            if prefix == "!":
                continue
            with self.subTest(prefix=repr(prefix)):
                self.assertEqual(service.submit_twitch_chat_command_event(
                    "invalid-prefix-" + str(len(prefix)), "!hello", context,
                    [profile], command_prefix=prefix),
                    (False, "invalid_command_prefix"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_chat_command_rejects_control_and_surrogate_characters(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        context = {"user_id": "123456", "user": "Viewer", "channel": "12345"}
        for suffix in ("line\nbreak", "nul\x00byte", "delete\x7f", "surrogate\ud800"):
            with self.subTest(suffix=repr(suffix)):
                self.assertEqual(service.submit_twitch_chat_command_event(
                    "eventsub-invalid-text-" + str(len(suffix)), "!hello " + suffix,
                    context, [profile]), (False, "invalid_message"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_chat_context_is_allowlisted_before_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        context = {
            "user_id": "123456", "user": "Viewer", "channel": "12345",
            "roles": ["subscriber", "subscriber"], "runtime_generation": 7,
            "access_token": "must-not-enter-dispatch",
            "provider_debug": {"secret": "must-not-enter-dispatch"},
        }
        self.assertEqual(service.submit_twitch_chat_command_event(
            "eventsub-allowlist", "!hello world", context, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        dispatched = received[0].context
        self.assertEqual(dispatched["roles"], ["subscriber"])
        self.assertEqual(dispatched["runtime_generation"], 7)
        self.assertNotIn("access_token", dispatched)
        self.assertNotIn("provider_debug", dispatched)

    def test_native_twitch_chat_rejects_malformed_actor_metadata(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        base = {"user_id": "123456", "user": "Viewer", "channel": "12345"}
        for update, expected in (
            ({"user": "bad\ud800"}, "invalid_actor_name"),
            ({"runtime_generation": True}, "invalid_runtime_generation"),
            ({"roles": ["moderator", "root"]}, "invalid_actor_roles"),
        ):
            context = {**base, **update}
            with self.subTest(expected=expected):
                self.assertEqual(service.submit_twitch_chat_command_event(
                    "eventsub-invalid-" + expected, "!hello", context, [profile]),
                    (False, expected))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_numeric_identities_require_ascii_digits(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        for channel, actor in [("１２３４５", "viewer"), ("12345", "１２３")]:
            with self.subTest(channel=channel, actor=actor):
                self.assertNotEqual(service.submit_twitch_chat_command_event(
                    "delivery-ascii-check", "!hello",
                    {"user_id": actor, "channel": channel}, [profile]),
                    (True, "queued"))
        reward_profile = valid_profile(
            id="twitch:12345:redeem:42000", kind="redeem", display_name="Hydrate")
        base = {
            "user_id": "123", "channel": "12345",
            "provider_redemption_id": "redemption-1",
            "redeemer_user_id": "123",
        }
        self.assertEqual(service.submit_twitch_reward_event(
            "reward-delivery", {"id": "４２０００", "title": "Hydrate", "cost": 100},
            base, [reward_profile]), (False, "reward_identity_missing"))
        self.assertEqual(service.submit_twitch_reward_event(
            "unicode-channel-delivery", {"id": "42000", "title": "Hydrate", "cost": 100},
            {**base, "channel": "１２３４５", "provider_redemption_id": "redemption-2",
             "redeemer_user_id": "123"}, [reward_profile]),
            (False, "account_identity_missing"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_command_rejects_missing_identity_and_ambiguous_profiles(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello", display_name="!hello")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "", "!hello", {"user_id": "123457", "channel": "12345"}, [profile]),
            (False, "delivery_identity_missing"))
        self.assertEqual(service.submit_twitch_chat_command_event(
            "delivery-1", "!hello", {"user_id": "123456", "channel": "12345"},
            [profile, valid_profile(id="twitch:12345:command:hello", display_name="!hello")]),
            (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_uses_canonical_reward_identity(self):
        service = NativeDispatchService()
        profile = valid_profile(
            id="twitch:12345:redeem:42000", kind="redeem",
            display_name="Hydrate", template="Hydrate {user}!",
        )
        self.assertEqual(service.submit_twitch_reward_event(
            "eventsub-message-2", {"id": "42000", "title": "Hydrate", "cost": 100},
            {
                "user_id": "234567", "user": "Viewer", "input": "blue", "channel": "12345",
                "redeemer_user_id": "234567", "redeemer_login": "viewer_login",
                "redeemer_display_name": "Viewer", "provider_redemption_id": "redemption-uuid-2",
                "redeemed_at": "2026-12-24T12:00:00Z",
            },
            [profile],
        ), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
        self.assertEqual(received[0].profile["id"], "twitch:12345:redeem:42000")
        self.assertEqual(received[0].context["reward"], "Hydrate")
        self.assertEqual(received[0].context["reward_cost"], 100)
        self.assertEqual(received[0].context["input"], "blue")
        self.assertEqual(received[0].context["provider_redemption_id"], "redemption-uuid-2")
        self.assertEqual(received[0].context["provider_delivery_id"], "eventsub-message-2")
        self.assertEqual(received[0].context["redeemer_user_id"], "234567")
        self.assertEqual(received[0].context["redeemer_login"], "viewer_login")
        self.assertEqual(received[0].context["redeemer_display_name"], "Viewer")
        self.assertEqual(received[0].context["redeemed_at"], "2026-12-24T12:00:00Z")

    def test_native_twitch_reward_rejects_unhashable_profile_modes(self):
        for mode in ([], {}, {"unexpected": True}):
            with self.subTest(mode=mode):
                service = NativeDispatchService()
                profile = valid_profile(
                    id="twitch:12345:redeem:42000", kind="redeem",
                    display_name="Hydrate", template="Hydrate {user}!",
                )
                profile["mode"] = mode
                self.assertEqual(service.submit_twitch_reward_event(
                    "eventsub-reward-malformed-mode",
                    {"id": "42000", "title": "Hydrate", "cost": 100},
                    {"channel": "12345", "provider_redemption_id": "redemption-uuid",
                     "redeemer_user_id": "234567"},
                    [profile]), (False, "unsupported_mode"))
                self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_dedupes_by_redemption_across_transport_redeliveries(self):
        with tempfile.TemporaryDirectory() as directory:
            from command_redeem_dedupe import DurableDispatchDedupeStore

            service = NativeDispatchService(
                dedupe_store=DurableDispatchDedupeStore(Path(directory) / "dedupe.json"))
            profile = valid_profile(
                id="twitch:12345:redeem:42000", kind="redeem",
                display_name="Hydrate", template="Hydrate {user}!",
            )
            reward = {"id": "42000", "title": "Hydrate", "cost": 100}
            context = {
                "channel": "12345", "provider_redemption_id": "opaque-redemption-7",
                "redeemer_user_id": "234567", "user_id": "234567",
            }
            self.assertEqual(service.submit_twitch_reward_event(
                "eventsub-delivery-first", reward, context, [profile]), (True, "queued"))
            self.assertEqual(service.submit_twitch_reward_event(
                "eventsub-delivery-retry", reward, context, [profile]), (False, "duplicate"))
            self.assertEqual(service.queue.size, 1)
            received = []
            self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0].context["provider_delivery_id"],
                             "eventsub-delivery-first")

    def test_native_twitch_admission_accepts_ai_and_allowlisted_builtin_profiles(self):
        service = NativeDispatchService()
        ai_profile = valid_profile(id="twitch:12345:command:hello",
                                   display_name="!hello", mode="ai_prompt",
                                   prompt="Respond")
        builtin_profile = valid_profile(id="twitch:12345:command:greet",
                                        display_name="!greet", mode="built_in",
                                        handler="greet_user")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "delivery-ai", "!hello", {"user_id": "123456", "channel": "12345"},
            [ai_profile]), (True, "queued"))
        self.assertEqual(service.submit_twitch_chat_command_event(
            "delivery-built-in", "!greet", {"user_id": "123457", "channel": "12345"},
            [builtin_profile]), (True, "queued"))
        self.assertEqual(service.queue.size, 2)

    def test_native_twitch_admission_rejects_observe_only_profiles(self):
        service = NativeDispatchService()
        profile = valid_profile(id="twitch:12345:command:hello",
                                display_name="!hello", mode="observe_only")
        self.assertEqual(service.submit_twitch_chat_command_event(
            "delivery-observe", "!hello", {"user_id": "123456", "channel": "12345"},
            [profile]), (False, "unsupported_mode"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_requires_documented_redemption_and_redeemer_identity(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate {user}!")
        base = {"user_id": "viewer-2", "user": "Viewer", "channel": "12345"}
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-no-redemption-id", {"id": "42000", "title": "Hydrate", "cost": 100},
            {**base, "provider_redemption_id": "", "redeemer_user_id": "viewer-2"}, [profile]),
            (False, "redemption_identity_missing"))
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-no-redeemer", {"id": "42000", "title": "Hydrate", "cost": 100},
            {**base, "provider_redemption_id": "redemption-1"}, [profile]),
            (False, "redeemer_identity_missing"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_rejects_noncanonical_redemption_ids(self):
        service = NativeDispatchService()
        profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate {user}!",
        )
        base = {
            "user_id": "234567", "user": "Viewer", "channel": "12345",
            "redeemer_user_id": "234567",
        }
        invalid_ids = (
            " redemption-1", "redemption-1 ", "redemption\n1",
            "redemption\x7f", "redemption\ud800",
            "x" * 257,
        )
        for redemption_id in invalid_ids:
            with self.subTest(redemption_id=repr(redemption_id)):
                self.assertEqual(service.submit_twitch_reward_event(
                    "delivery-" + str(len(invalid_ids)),
                    {"id": "42000", "title": "Hydrate", "cost": 100},
                    {**base, "provider_redemption_id": redemption_id},
                    [profile],
                ), (False, "redemption_identity_missing"))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_preserves_canonical_redemption_id_exactly(self):
        service = NativeDispatchService()
        profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate {user}!",
        )
        redemption_id = "redemption:opaque/CaseSensitive-01"
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-canonical",
            {"id": "42000", "title": "Hydrate", "cost": 100},
            {
                "user_id": "234567", "channel": "12345",
                "provider_redemption_id": redemption_id,
                "redeemer_user_id": "234567",
            },
            [profile],
        ), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(
            received[0].context["provider_redemption_id"], redemption_id)

    def test_native_twitch_reward_context_is_allowlisted_before_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate {user}!",
        )
        context = {
            "user_id": "234567", "user": "Viewer", "input": "see https://example.com and example.org/path; email me at viewer@example.com",
            "channel": "12345", "redeemer_user_id": "234567",
            "redeemer_login": "viewer_login", "redeemer_display_name": "Viewer",
            "provider_redemption_id": "redemption-allowlist",
            "redeemed_at": "2026-12-24T12:00:00Z", "runtime_generation": 7,
            "access_token": "secret-token", "raw_payload": {"private": "data"},
            "provider_debug": "must-not-propagate",
        }
        self.assertEqual(service.submit_twitch_reward_event(
            "eventsub-allowlist", {"id": "42000", "title": "Hydrate", "cost": 100},
            context, [profile]), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append),
                         (True, "dispatched_to_handler"))
        dispatched = received[0].context
        self.assertEqual(dispatched["input"], "see [link] and [link]; email me at [email]")
        self.assertEqual(dispatched["runtime_generation"], 7)
        self.assertEqual(dispatched["channel"], "12345")
        for key in ("access_token", "raw_payload", "provider_debug"):
            self.assertNotIn(key, dispatched)
        self.assertNotIn("secret-token", repr(dispatched))
        self.assertNotIn("must-not-propagate", repr(dispatched))

    def test_native_twitch_reward_requires_rfc3339_timestamp_shape(self):
        service = NativeDispatchService()
        profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate!",
        )
        base = {
            "channel": "12345", "redeemer_user_id": "234567",
            "provider_redemption_id": "redemption-rfc3339",
        }
        for timestamp in (
            "2026-12-28 10:00:00Z", "2026-W52-1T10:00:00Z",
            "2026-12-28T10:00:00+01:00:30", "2026-12-28t10:00:00Z",
            "2026-12-28T10:00:00z", "2026-12-28T10:00Z",
        ):
            with self.subTest(timestamp=timestamp):
                self.assertEqual(service.submit_twitch_reward_event(
                    "delivery-rfc3339", {"id": "42000", "title": "Hydrate", "cost": 100},
                    {**base, "redeemed_at": timestamp}, [profile]),
                    (False, "invalid_redemption_timestamp"))
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-rfc3339-valid", {"id": "42000", "title": "Hydrate", "cost": 100},
            {**base, "provider_redemption_id": "redemption-rfc3339-valid",
             "redeemed_at": "2026-12-28T10:00:00.123+01:00"}, [profile]),
            (True, "queued"))

    def test_native_twitch_reward_rejects_malformed_allowlisted_context(self):
        service = NativeDispatchService()
        profile = valid_profile(
            kind="redeem", id="twitch:12345:redeem:42000",
            display_name="Hydrate", template="Hydrate {user}!",
        )
        base = {
            "channel": "12345", "redeemer_user_id": "234567",
            "user_id": "234567", "provider_redemption_id": "redemption-invalid",
        }
        for patch, expected in (
            ({"redeemer_display_name": "Viewer\ud800"}, "invalid_redeemer_identity"),
            ({"redeemer_login": "bad\x7f"}, "invalid_redeemer_identity"),
            ({"input": "x" * 501}, "invalid_redemption_input"),
            ({"input": "bad\ud800"}, "invalid_redemption_input"),
            ({"redeemed_at": "bad\ud800"}, "invalid_redemption_timestamp"),
            ({"redeemed_at": "not-a-timestamp"}, "invalid_redemption_timestamp"),
            ({"redeemed_at": "2026-12-28T10:00:00"}, "invalid_redemption_timestamp"),
            ({"redeemed_at": "2026-12-28"}, "invalid_redemption_timestamp"),
            ({"runtime_generation": True}, "invalid_runtime_generation"),
        ):
            with self.subTest(patch=patch):
                self.assertEqual(service.submit_twitch_reward_event(
                    "event-" + str(len(patch)) + expected,
                    {"id": "42000", "title": "Hydrate", "cost": 100},
                    {**base, **patch}, [profile]), (False, expected))
        self.assertEqual(service.queue.size, 0)

    def test_native_twitch_reward_never_falls_back_to_display_name(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", display_name="Hydrate")
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-1", {"id": "42000", "title": "Hydrate", "cost": 100},
            {"user_id": "viewer", "channel": "12345"}, [profile]),
            (False, "unmatched_or_ambiguous"))
        self.assertEqual(service.queue.size, 0)

    def test_concurrent_history_writes_do_not_erase_newer_failure(self):
        class ConcurrentHistoryStore:
            def __init__(self):
                self.success_started = threading.Event()
                self.release_success = threading.Event()

            def append(self, _profile, event_id, _outcome):
                if event_id == "history-slow-success":
                    self.success_started.set()
                    self.release_success.wait(2)
                    return
                raise OSError("history write failed")

        store = ConcurrentHistoryStore()
        service = NativeDispatchService(history_store=store)
        profile = valid_profile()
        results = []
        first = threading.Thread(target=lambda: results.append(service.submit(
            "history-slow-success", profile, {"kind": "command"})))
        second = threading.Thread(target=lambda: results.append(service.submit(
            "history-failure", profile, {"kind": "command"})))
        first.start()
        self.assertTrue(store.success_started.wait(1))
        second.start()
        # The second write must wait for the in-flight successful append and
        # then publish its failure; it cannot be overwritten by the older call.
        store.release_success.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(len(results), 2)
        self.assertEqual(service.diagnostics_snapshot()["history_status"], "degraded")

    def test_fatal_history_store_failure_does_not_hide_accepted_admission(self):
        class FatalHistoryStore:
            def append(self, *_args):
                raise SystemExit("history adapter failure")

        service = NativeDispatchService(history_store=FatalHistoryStore())
        profile = valid_profile()
        self.assertEqual(service.submit(
            "history-fatal-admission", profile, {"kind": "command"}),
            (True, "queued"))
        reached = []
        self.assertEqual(service.run_one(reached.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(len(reached), 1)
        self.assertEqual(service.submit(
            "history-fatal-admission", profile, {"kind": "command"}),
            (False, "duplicate"))

    def test_valid_event_reaches_handler_with_normalized_profile(self):
        service = NativeDispatchService()
        ok, reason = service.submit("delivery-1", valid_profile(),
                                    {"kind": "command", "user_id": "viewer"})
        self.assertEqual((ok, reason), (True, "queued"))
        received = []
        self.assertEqual(service.run_one(received.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(received[0].profile["id"], "command:hello")

    def test_reward_status_sync_rejects_malformed_runtime_generation_before_storage(self):
        class StatusStore:
            def __init__(self):
                self.calls = 0

            def apply_update(self, **_kwargs):
                self.calls += 1
                return "applied"

        service = NativeDispatchService()
        store = StatusStore()
        base = {
            "channel": "12345",
            "provider_redemption_id": "redemption-1",
            "status": "fulfilled",
        }
        for generation in (True, -1, 2_147_483_648, "7"):
            with self.subTest(generation=generation):
                self.assertEqual(service.sync_twitch_reward_status(
                    "status-delivery", {"id": "42000"},
                    {**base, "runtime_generation": generation}, store),
                    (False, "invalid_runtime_generation"))
        self.assertEqual(store.calls, 0)
        self.assertEqual(service.sync_twitch_reward_status(
            "status-delivery-valid", {"id": "42000"},
            {**base, "runtime_generation": 7}, store),
            (True, "status_synchronized"))
        self.assertEqual(store.calls, 1)

    def test_fatal_reward_status_store_failure_isolated_from_eventsub_runtime(self):
        class StatusStore:
            def __init__(self):
                self.fail = True
                self.calls = 0

            def apply_update(self, **_kwargs):
                self.calls += 1
                if self.fail:
                    raise SystemExit("simulated fatal persistence adapter failure")
                return "applied"

        service = NativeDispatchService()
        store = StatusStore()
        context = {
            "channel": "12345",
            "provider_redemption_id": "redemption-1",
            "status": "fulfilled",
        }
        self.assertEqual(service.sync_twitch_reward_status(
            "status-delivery-fatal", {"id": "42000"}, context, store),
            (False, "redemption_status_storage_unavailable"))
        store.fail = False
        self.assertEqual(service.sync_twitch_reward_status(
            "status-delivery-retry", {"id": "42000"}, context, store),
            (True, "status_synchronized"))
        self.assertEqual(store.calls, 2)

    def test_invalid_profile_and_kind_mismatch_never_enqueue(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit("delivery-1", {"bad": True}, {})[1],
                         "invalid_profile")
        self.assertEqual(service.submit("delivery-2", valid_profile(),
                                        {"kind": "redeem"})[1],
                         "event_profile_kind_mismatch")
        self.assertEqual(service.queue.size, 0)

    def test_disabled_observe_only_and_permission_denied_never_reach_handler(self):
        disabled_service = NativeDispatchService()
        self.assertEqual(disabled_service.submit(
            "disabled-direct", valid_profile(enabled=False),
            {"kind": "command", "user_id": "v"}), (False, "profile_disabled"))
        self.assertEqual(disabled_service.queue.size, 0)
        for profile, resolver, expected in [
            (valid_profile(mode="observe_only"), None, "observe_only"),
            (valid_profile(permission="moderator"), lambda *_: False, "permission_denied"),
        ]:
            service = NativeDispatchService()
            self.assertTrue(service.submit("delivery-1", profile,
                                           {"kind": "command", "user_id": "v"})[0])
            reached = []
            self.assertEqual(service.run_one(reached.append,
                                             permission_resolver=resolver),
                             (False, expected))
            self.assertEqual(reached, [])

    def test_non_everyone_permission_without_resolver_fails_closed(self):
        service = NativeDispatchService()
        service.submit("delivery-1", valid_profile(permission="vip"),
                       {"kind": "command", "user_id": "v"})
        self.assertEqual(service.run_one(lambda _: None),
                         (False, "permission_unverified"))

    def test_context_is_bounded_and_json_safe(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit("delivery-1", valid_profile(),
                                        {"kind": "command", "bad": object()})[1],
                         "invalid_context")
        self.assertEqual(service.submit("delivery-2", valid_profile(),
                                        {"kind": "command", "text": "x" * 17000})[1],
                         "context_too_large")

    def test_duplicate_delivery_is_suppressed(self):
        service = NativeDispatchService()
        context = {"kind": "command"}
        self.assertEqual(service.submit("same-id", valid_profile(), context),
                         (True, "queued"))
        self.assertEqual(service.submit("same-id", valid_profile(), context),
                         (False, "duplicate"))

    def test_dedupe_capacity_rejects_new_delivery_without_degrading_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            store = DurableDispatchDedupeStore(path, max_entries=1)
            service = NativeDispatchService(dedupe_store=store)
            profile = valid_profile()
            self.assertEqual(service.submit(
                "first-retained-delivery", profile, {"kind": "command"}),
                (True, "queued"))
            # Finish the queue item while retaining its durable replay claim.
            service.run_one(lambda _: DeliveryResult(
                provider="twitch", platform="twitch", status="sent"))
            self.assertEqual(service.submit(
                "second-delivery-at-capacity", profile, {"kind": "command"}),
                (False, "durable_dedupe_capacity_exhausted"))
            diagnostics = service.diagnostics_snapshot()
            self.assertEqual(diagnostics["dedupe_status"], "healthy")
            self.assertEqual(diagnostics["dedupe_retained"], 1)
            self.assertEqual(service.queue.size, 0)
            self.assertFalse(store.claim("first-retained-delivery"))

    def test_unknown_provider_delivery_remains_suppressed_after_service_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dedupe.json"
            store = DurableDispatchDedupeStore(path)
            service = NativeDispatchService(dedupe_store=store)
            profile = valid_profile()
            self.assertEqual(service.submit(
                "unknown-provider-outcome", profile, {"kind": "command"}),
                (True, "queued"))
            unknown = DeliveryResult(
                provider="twitch", platform="twitch", status="unknown",
                detail="connection lost after request submission",
            )
            self.assertEqual(service.run_one(lambda _: unknown),
                             (False, "handler_failed"))
            snapshot = service.diagnostics_snapshot()
            self.assertEqual(snapshot["dedupe_status"], "healthy")
            self.assertEqual(snapshot["dedupe_retained"], 1)

            restarted = NativeDispatchService(
                dedupe_store=DurableDispatchDedupeStore(path))
            self.assertEqual(restarted.submit(
                "unknown-provider-outcome", profile, {"kind": "command"}),
                (False, "duplicate"))
            self.assertEqual(restarted.queue.size, 0)

    def test_handler_failure_suppresses_retry_for_ambiguous_delivery(self):
        service = NativeDispatchService()
        configured = valid_profile(cooldown_seconds=30)
        service.submit("retry-me", configured, {"kind": "command"})
        self.assertEqual(service.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("temporary"))),
            (False, "handler_failed"))
        self.assertEqual(service.submit("retry-me", configured,
                                        {"kind": "command"}),
                         (False, "duplicate"))
        # The cooldown reservation is released even though the delivery ID is retained.
        self.assertEqual(service.submit("new-delivery", configured,
                                        {"kind": "command"}), (True, "queued"))

    def test_rng_unavailable_releases_durable_claim_for_same_delivery_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            service = NativeDispatchService(dedupe_store=store)
            profile = valid_profile(random_values=[
                {"name": "roll", "minimum": 1, "maximum": 10},
            ])
            self.assertEqual(service.submit("durable-rng-retry", profile,
                                             {"kind": "command"}), (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (False, "rng_unavailable"))

            service.roll_store = EventRollStore(Path(directory) / "rolls.json")
            self.assertEqual(service.submit("durable-rng-retry", profile,
                                             {"kind": "command"}), (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (True, "dispatched_to_handler"))

    def test_durable_claim_release_failure_suppresses_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            underlying = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")

            class ReleaseFailureStore:
                def claim(self, event_id):
                    return underlying.claim(event_id)

                def release(self, event_id):
                    raise OSError("storage unavailable")

            service = NativeDispatchService(dedupe_store=ReleaseFailureStore())
            profile = valid_profile(random_values=[
                {"name": "roll", "minimum": 1, "maximum": 10},
            ])
            self.assertEqual(service.submit("release-failure", profile,
                                             {"kind": "command"}), (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (False, "durable_dedupe_release_failed"))
            self.assertEqual(service.submit("release-failure", profile,
                                             {"kind": "command"}),
                             (False, "duplicate"))

    def test_operator_safe_retry_can_use_retained_event_context_without_resubmitting_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeDispatchService(
                roll_store=EventRollStore(Path(directory) / "rolls.json"))
            profile = valid_profile(random_values=[{
                "name": "roll", "minimum": 1, "maximum": 10,
            }])
            context = {"kind": "command", "user": "viewer"}
            self.assertEqual(service.submit("operator-retry-retained", profile, context),
                             (True, "queued"))
            with patch.object(service.roll_store, "values_for_event",
                              side_effect=OSError("roll store unavailable")):
                self.assertEqual(service.run_one(lambda _: None),
                                 (False, "rng_failed"))
            self.assertEqual(service.retry_safe_delivery("operator-retry-retained"),
                             (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (True, "dispatched_to_handler"))

    def test_safe_retry_candidate_rejects_event_ids_over_utf8_byte_limit(self):
        service = NativeDispatchService()
        with self.assertRaisesRegex(ValueError, "provider event id"):
            service.safe_retry_candidate("é" * 129)

    def test_safe_retry_candidate_finds_grant_beyond_list_limit(self):
        service = NativeDispatchService()
        now = time.monotonic()
        with service._diagnostic_lock:
            for index in range(125):
                event_id = f"provider-event-{index:03d}"
                service._safe_retry_grants[event_id] = (
                    "command", "twitch:123456:command:pp", now + 300,
                    {"display_name": "!pp"}, {"kind": "command"},
                    "rng_failed",
                )
        self.assertEqual(len(service.safe_retry_candidates(limit=100)), 100)
        candidate = service.safe_retry_candidate("provider-event-124")
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate["provider_event_id"], "provider-event-124")
        self.assertEqual(candidate["reason"], "rng_failed")

    def test_safe_retry_candidates_only_expose_unexpired_pre_delivery_grants(self):
        service = NativeDispatchService()
        profile = valid_profile(random_values=[{
            "name": "roll", "minimum": 1, "maximum": 10,
        }])
        self.assertEqual(service.safe_retry_candidates(), [])
        service.submit("candidate-event-1", profile, {"kind": "command"})
        service.run_one(lambda _: None)
        candidates = service.safe_retry_candidates()
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["provider_event_id"], "candidate-event-1")
        self.assertEqual(candidates[0]["reason"], "rng_unavailable")
        self.assertNotIn("context", candidates[0])
        self.assertNotIn("profile", candidates[0])
        with self.assertRaises(ValueError):
            service.safe_retry_candidates(limit=101)

    def test_operator_safe_retry_grant_is_one_shot_and_reacquires_durable_dedupe(self):
        with tempfile.TemporaryDirectory() as directory:
            dedupe = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            service = NativeDispatchService(dedupe_store=dedupe)
            profile = valid_profile(random_values=[{
                "name": "roll", "minimum": 1, "maximum": 10,
            }])
            context = {"kind": "command"}
            self.assertEqual(service.submit("operator-retry-1", profile, context),
                             (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (False, "rng_unavailable"))

            self.assertEqual(service.retry_safe_delivery(
                "operator-retry-1", profile, context),
                (False, "rng_unavailable"))
            service.roll_store = EventRollStore(Path(directory) / "rolls.json")
            self.assertEqual(service.retry_safe_delivery(
                "operator-retry-1", profile, context),
                (True, "queued"))
            self.assertEqual(service.retry_safe_delivery(
                "operator-retry-1", profile, context),
                (False, "safe_retry_not_authorized"))
            self.assertEqual(service.run_one(lambda _: None),
                             (True, "dispatched_to_handler"))

    def test_operator_safe_retry_cannot_replace_original_event_context(self):
        service = NativeDispatchService()
        profile = valid_profile(random_values=[{
            "name": "roll", "minimum": 1, "maximum": 10,
        }])
        original = {"kind": "command", "user": "original-viewer", "input": "hello"}
        service.submit("retry-context-bound", profile, original)
        self.assertEqual(service.run_one(lambda _: None), (False, "rng_unavailable"))
        self.assertEqual(
            service.retry_safe_delivery(
                "retry-context-bound", profile,
                {"kind": "command", "user": "different-viewer", "input": "changed"},
            ),
            (False, "safe_retry_context_mismatch"),
        )
        self.assertEqual(service.retry_safe_delivery("retry-context-bound"),
                         (False, "rng_unavailable"))
        with tempfile.TemporaryDirectory() as directory:
            service.roll_store = EventRollStore(Path(directory) / "rolls.json")
            self.assertEqual(service.retry_safe_delivery("retry-context-bound"),
                             (True, "queued"))
        captured = []
        self.assertEqual(service.run_one(lambda envelope: captured.append(envelope.context)),
                         (True, "dispatched_to_handler"))
        self.assertEqual(captured[0]["user"], "original-viewer")
        self.assertEqual(captured[0]["input"], "hello")

    def test_operator_safe_retry_accepts_casefold_equivalent_profile_identity(self):
        service = NativeDispatchService()
        profile = valid_profile()
        context = {"kind": "command"}
        # Model a grant produced by a confirmed pre-handler failure. The
        # profile identity contract is case-insensitive, matching DispatchGate
        # and the keyed queue scheduler.
        service._safe_retry_grants["operator-retry-casefold"] = (
            profile["kind"], profile["id"], time.monotonic() + 60,
            profile, context, "rng_failed",
        )
        repaired_profile = dict(profile)
        repaired_profile["id"] = profile["id"].swapcase()
        captured = []
        service.submit = lambda event_id, retry_profile, retry_context: (
            captured.append((event_id, retry_profile, retry_context)) or (True, "queued")
        )
        self.assertEqual(service.retry_safe_delivery(
            "operator-retry-casefold", repaired_profile),
            (True, "queued"))
        self.assertEqual(captured[0][1]["id"], repaired_profile["id"])
        self.assertNotIn("operator-retry-casefold", service._safe_retry_grants)

    def test_safe_retry_grant_survives_shutdown_admission_rejection(self):
        service = NativeDispatchService()
        profile = valid_profile()
        context = {"kind": "command"}
        event_id = "safe-retry-during-shutdown"
        service._safe_retry_grants[event_id] = (
            profile["kind"], profile["id"], time.monotonic() + 60,
            profile, context, "rng_failed",
        )
        with service._worker_lock:
            service._worker_draining = True
        self.assertEqual(service.retry_safe_delivery(event_id),
                         (False, "workers_stopping"))
        self.assertIn(event_id, service._safe_retry_grants)
        self.assertNotIn(event_id, service._safe_retry_inflight)

        with service._worker_lock:
            service._worker_draining = False
        self.assertEqual(service.retry_safe_delivery(event_id),
                         (True, "queued"))
        self.assertNotIn(event_id, service._safe_retry_grants)

    def test_safe_retry_grant_survives_temporary_queue_capacity_failure(self):
        service = NativeDispatchService(queue_size=1)
        profile = valid_profile()
        context = {"kind": "command"}
        self.assertEqual(service.submit("queue-blocker", profile, context),
                         (True, "queued"))
        event_id = "safe-retry-after-capacity"
        service._safe_retry_grants[event_id] = (
            profile["kind"], profile["id"], time.monotonic() + 60,
            profile, context, "rng_failed",
        )

        self.assertEqual(service.retry_safe_delivery(event_id),
                         (False, "queue_full"))
        self.assertIn(event_id, service._safe_retry_grants)
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))
        self.assertEqual(service.retry_safe_delivery(event_id),
                         (True, "queued"))
        self.assertNotIn(event_id, service._safe_retry_grants)

    def test_operator_safe_retry_rejects_profile_mismatch_and_ambiguous_failures(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit("operator-retry-2", profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("uncertain"))),
            (False, "handler_failed"))
        self.assertEqual(service.retry_safe_delivery(
            "operator-retry-2", profile, {"kind": "command"}),
            (False, "safe_retry_not_authorized"))

    def test_dedupe_health_updates_are_serialized_across_concurrent_operations(self):
        class BlockingDedupeStore:
            def __init__(self):
                self.claim_started = threading.Event()
                self.allow_claim_failure = threading.Event()
                self.release_started = threading.Event()

            def claim(self, event_id):
                if event_id == "failing-claim":
                    self.claim_started.set()
                    self.allow_claim_failure.wait(2)
                    raise OSError("claim failed")
                self.release_started.set()
                return True

            def release(self, event_id):
                return True

            def snapshot(self):
                return {"revision": 1, "retained": 0, "retention_limit": 10}

        store = BlockingDedupeStore()
        service = NativeDispatchService(dedupe_store=store)
        profile = valid_profile()
        results = []
        first = threading.Thread(target=lambda: results.append(
            service.submit("failing-claim", profile, {"kind": "command"})))
        second = threading.Thread(target=lambda: results.append(
            service.submit("successful-claim", profile, {"kind": "command"})))
        first.start()
        self.assertTrue(store.claim_started.wait(1))
        second.start()
        # The second store operation cannot overwrite health while the first
        # operation is unresolved; release the failing operation first.
        store.allow_claim_failure.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertIn((False, "durable_dedupe_unavailable"), results)
        self.assertIn((True, "queued"), results)
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "degraded")
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "healthy")

    def test_malformed_dedupe_snapshot_is_degraded_and_does_not_clear_health_latch(self):
        class MalformedSnapshotStore:
            def claim(self, _event_id):
                return True

            def snapshot(self):
                return {"revision": 1, "retained": 3, "retention_limit": 2}

        service = NativeDispatchService(dedupe_store=MalformedSnapshotStore())
        service._dedupe_error = True
        snapshot = service.diagnostics_snapshot()
        self.assertEqual(snapshot["dedupe_status"], "degraded")
        self.assertNotIn("dedupe_retained", snapshot)
        self.assertTrue(service._dedupe_error)

    def test_queue_rejection_retries_transient_durable_claim_release(self):
        class FlakyDedupeStore:
            def __init__(self):
                self.claims = set()
                self.release_calls = 0

            def claim(self, event_id):
                if event_id in self.claims:
                    return False
                self.claims.add(event_id)
                return True

            def release(self, event_id):
                self.release_calls += 1
                if self.release_calls == 1:
                    raise OSError("transient storage failure")
                self.claims.discard(event_id)
                return True

            def snapshot(self):
                return {"revision": 1, "retained": len(self.claims), "retention_limit": 10}

        store = FlakyDedupeStore()
        service = NativeDispatchService(queue_size=1, dedupe_store=store)
        profile = valid_profile()
        self.assertEqual(service.submit("queue-occupant", profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.submit("queue-rejected", profile,
                                        {"kind": "command"}), (False, "queue_full"))
        self.assertEqual(store.release_calls, 2)
        self.assertNotIn("queue-rejected", store.claims)
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))
        self.assertEqual(service.submit("queue-rejected", profile,
                                        {"kind": "command"}), (True, "queued"))

    def test_safe_retry_survives_queue_duplicate_cache_eviction(self):
        service = NativeDispatchService(queue_size=2, dedupe_entries=1)
        retry_profile = valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        other_profile = valid_profile()
        other_profile["id"] = "different-command"
        self.assertEqual(service.submit("retry-cache-eviction", retry_profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.submit("keep-cache-full", other_profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: self.fail("RNG unavailable pre-handler")),
                         (False, "rng_unavailable"))
        self.assertNotIn("retry-cache-eviction", service.queue._seen)
        self.assertEqual(service.safe_retry_candidates()[0]["provider_event_id"],
                         "retry-cache-eviction")

    def test_transient_durable_release_failure_is_retried_before_blocking_safe_retry(self):
        class FlakyDedupeStore:
            def __init__(self):
                self.release_calls = 0

            def claim(self, _event_id):
                return True

            def release(self, _event_id):
                self.release_calls += 1
                if self.release_calls == 1:
                    raise OSError("transient directory sync failure")
                return True

            def snapshot(self):
                return {"revision": 1, "retained": 0, "retention_limit": 10}

        store = FlakyDedupeStore()
        service = NativeDispatchService(dedupe_store=store)
        profile = valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        self.assertEqual(service.submit("retry-after-release-fault", profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: self.fail("RNG unavailable pre-handler")),
                         (False, "rng_unavailable"))
        self.assertEqual(store.release_calls, 2)
        self.assertEqual(service.safe_retry_candidates()[0]["provider_event_id"],
                         "retry-after-release-fault")
        # Retry succeeded, so replay is safe; diagnostics still reports the
        # transient storage fault once before a successful health check clears it.
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "degraded")
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "healthy")

    def test_rng_unavailable_allows_same_delivery_retry(self):
        service = NativeDispatchService()
        with_rng = valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        service.submit("retry-rng", with_rng, {"kind": "command"})
        self.assertEqual(service.run_one(lambda _: None), (False, "rng_unavailable"))
        # Retry with a corrected runtime configuration and the same provider ID.
        with tempfile.TemporaryDirectory() as directory:
            service.roll_store = EventRollStore(Path(directory) / "rolls.json")
            self.assertEqual(service.submit("retry-rng", with_rng,
                                            {"kind": "command"}),
                             (True, "queued"))
            self.assertEqual(service.run_one(lambda _: None),
                             (True, "dispatched_to_handler"))

    def test_fatal_rng_store_failure_isolated_and_safe_to_retry(self):
        service = NativeDispatchService()
        profile = valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        service.roll_store = type("FatalRollStore", (), {
            "values_for_event": lambda *_args: (_ for _ in ()).throw(
                SystemExit("sensitive roll-store failure"))
        })()
        self.assertEqual(service.submit(
            "fatal-rng-delivery", profile, {"kind": "command"}),
            (True, "queued"))
        self.assertEqual(service.run_one(lambda _: self.fail(
            "handler must not run when persistent RNG fails")),
            (False, "rng_failed"))
        self.assertEqual(service.safe_retry_candidates()[0]["provider_event_id"],
                         "fatal-rng-delivery")

        with tempfile.TemporaryDirectory() as directory:
            service.roll_store = EventRollStore(Path(directory) / "rolls.json")
            self.assertEqual(service.retry_safe_delivery("fatal-rng-delivery"),
                             (True, "queued"))
            reached = []
            self.assertEqual(service.run_one(lambda envelope: reached.append(
                envelope.context["random_values"])),
                (True, "dispatched_to_handler"))
            self.assertEqual(len(reached), 1)

    def test_fatal_handler_failure_isolated_and_duplicate_delivery_suppressed(self):
        service = NativeDispatchService()
        profile = valid_profile()
        service.submit("fatal-delivery", profile, {"kind": "command"})
        reached = []
        self.assertEqual(service.run_one(
            lambda _: (_ for _ in ()).throw(SystemExit("sensitive payload token-456"))),
            (False, "handler_failed"))
        # Fatal exception details stay hidden and an ambiguous delivery is not
        # automatically replayed after the handler boundary was entered.
        self.assertEqual(service.submit("fatal-delivery", profile,
                                        {"kind": "command"}), (False, "duplicate"))
        self.assertEqual(service.submit("later-delivery", profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(reached.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(len(reached), 1)

    def test_reservation_loss_after_handler_suppresses_ambiguous_retry(self):
        service = NativeDispatchService()
        profile = valid_profile()
        service.submit("reservation-lost", profile, {"kind": "command"})
        side_effects = []
        with patch.object(service.gate, "commit", return_value=False):
            self.assertEqual(service.run_one(lambda _: side_effects.append("sent")),
                             (False, "reservation_lost"))
        self.assertEqual(side_effects, ["sent"])
        self.assertEqual(service.submit("reservation-lost", profile,
                                        {"kind": "command"}), (False, "duplicate"))

    def test_handler_failure_isolated(self):
        service = NativeDispatchService()
        service.submit("delivery-1", valid_profile(), {"kind": "command"})
        self.assertEqual(service.run_one(lambda _: (_ for _ in ()).throw(RuntimeError())),
                         (False, "handler_failed"))
        service.submit("delivery-2", valid_profile(), {"kind": "command"})
        reached = []
        self.assertEqual(service.run_one(reached.append)[0], True)
        self.assertEqual(len(reached), 1)

    def test_service_attaches_authoritative_rng_and_reuses_it_on_retry(self):
        profile = valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        with tempfile.TemporaryDirectory() as directory:
            store = EventRollStore(Path(directory) / "rolls.json")
            service = NativeDispatchService(roll_store=store)
            received = []
            with patch("command_redeem_profiles.secrets.randbelow", return_value=4) as random:
                self.assertEqual(service.submit("delivery-1", profile, {
                    "kind": "command", "random_values": {"roll": 999}
                }), (True, "queued"))
                self.assertEqual(service.run_one(received.append),
                                 (True, "dispatched_to_handler"))
                # A fresh service models a process restart; the persistent roll
                # cache must preserve the value for the same provider delivery.
                restarted = NativeDispatchService(roll_store=store)
                restarted.submit("delivery-1", profile, {"kind": "command"})
                second = []
                self.assertEqual(restarted.run_one(second.append),
                                 (True, "dispatched_to_handler"))
            self.assertEqual(received[0].context["random_values"], {"roll": 5})
            self.assertEqual(second[0].context["random_values"], {"roll": 5})
            random.assert_called_once()

    def test_rng_unavailable_releases_cooldown_reservation(self):
        service = NativeDispatchService()
        configured = valid_profile(cooldown_seconds=30, random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ])
        service.submit("delivery-1", configured, {"kind": "command"})
        self.assertEqual(service.run_one(lambda _: None), (False, "rng_unavailable"))
        service.submit("delivery-2", valid_profile(cooldown_seconds=30),
                       {"kind": "command"})
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))

    def test_explicit_output_block_is_reported_and_not_counted_as_delivery(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit("blocked-output", profile, {"kind": "command"}),
                         (True, "queued"))
        self.assertEqual(service.run_one(lambda _: False), (False, "output_blocked"))
        snapshot = service.diagnostics_snapshot()
        self.assertEqual(snapshot["profiles"][0]["last_outcome"], "output_blocked")


    def test_service_applies_dispatch_gate_before_invoking_handler(self):
        service = NativeDispatchService()
        configured = valid_profile(cooldown_seconds=30, rate_limit_per_minute=5)
        self.assertEqual(service.submit(
            "gate-delivery-1", configured,
            {"kind": "command", "user_id": "viewer-1"}), (True, "queued"))
        invoked = []
        self.assertEqual(service.run_one(lambda envelope: invoked.append(envelope) or True),
                         (True, "dispatched_to_handler"))
        self.assertEqual(len(invoked), 1)

        self.assertEqual(service.submit(
            "gate-delivery-2", configured,
            {"kind": "command", "user_id": "viewer-2"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda envelope: invoked.append(envelope) or True),
                         (False, "cooldown"))
        self.assertEqual(len(invoked), 1)
        self.assertEqual(service.diagnostics_snapshot()["profiles"][0]["last_outcome"],
                         "cooldown")

    def test_handler_failure_releases_cooldown_reservation(self):
        service = NativeDispatchService()
        configured = valid_profile(cooldown_seconds=30)
        service.submit("delivery-1", configured, {"kind": "command"})
        self.assertEqual(service.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("failed"))),
            (False, "handler_failed"))
        service.submit("delivery-2", configured, {"kind": "command"})
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))

    def test_configured_rng_fails_closed_without_persistent_roll_store(self):
        service = NativeDispatchService()
        service.submit("delivery-1", valid_profile(random_values=[
            {"name": "roll", "minimum": 1, "maximum": 10},
        ]), {"kind": "command"})
        reached = []
        self.assertEqual(service.run_one(reached.append), (False, "rng_unavailable"))
        self.assertEqual(reached, [])

    def test_unconfigured_rng_overwrites_caller_supplied_values(self):
        service = NativeDispatchService()
        service.submit("delivery-1", valid_profile(), {
            "kind": "command", "random_values": {"forged": 123}
        })
        received = []
        self.assertEqual(service.run_one(received.append),
                         (True, "dispatched_to_handler"))
        self.assertEqual(received[0].context["random_values"], {})


    def test_dispatch_history_records_admission_and_final_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            history = CommandRedeemHistoryStore(Path(directory) / "history.json")
            service = NativeDispatchService(history_store=history)
            profile = valid_profile()
            self.assertEqual(service.submit("delivery-1", profile, {"kind": "command"}), (True, "queued"))
            received = []
            self.assertEqual(service.run_one(received.append), (True, "dispatched_to_handler"))
            records = history.snapshot(profile_id=profile["id"])["records"]
            self.assertEqual([item["outcome"] for item in reversed(records)],
                             ["admitted", "dispatched_to_handler"])

    def test_output_blocked_is_counted_separately_from_suppression(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit(
            "blocked-diagnostic", profile, {"kind": "command"}),
            (True, "queued"))
        self.assertEqual(service.run_one(lambda _: False),
                         (False, "output_blocked"))
        blocked_item = service.diagnostics_snapshot()["profiles"][0]
        self.assertEqual(
            blocked_item["last_outcome_guidance"],
            "The response was not confirmed delivered. Check the configured output destination, provider connection and transport status before retrying.",
        )
        # A declined delivery must roll back the reservation; a subsequent
        # event can proceed immediately rather than consuming the cooldown.
        self.assertEqual(service.submit(
            "blocked-diagnostic-retry", profile, {"kind": "command"}),
            (True, "queued"))
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))
        item = service.diagnostics_snapshot()["profiles"][0]
        self.assertEqual(item["output_blocked"], 1)
        self.assertEqual(item["dispatched"], 1)
        self.assertEqual(item["suppressed"], 0)
        self.assertEqual(item["failed"], 0)
        self.assertEqual(item["last_outcome"], "dispatched_to_handler")
        self.assertNotIn("blocked-diagnostic", repr(item))

    def test_handler_failure_guidance_warns_about_ambiguous_external_effects(self):
        service = NativeDispatchService()
        profile = valid_profile()
        service.submit("private-event", profile, {"kind": "command"})
        self.assertEqual(service.run_one(
            lambda _: (_ for _ in ()).throw(RuntimeError("private exception text"))),
            (False, "handler_failed"))
        item = service.diagnostics_snapshot()["profiles"][0]
        self.assertIn("may have produced an external side effect",
                      item["last_outcome_guidance"])
        self.assertNotIn("private-event", repr(item))
        self.assertNotIn("private exception text", repr(item))

    def test_safe_retry_is_not_granted_when_queue_fingerprint_release_fails(self):
        service = NativeDispatchService()
        profile = valid_profile(random_values=[{"name": "roll", "minimum": 1, "maximum": 10}])
        self.assertEqual(service.submit(
            "queue-release-failure", profile, {"kind": "command"}), (True, "queued"))
        with patch.object(service.queue, "release_event_id", return_value=False):
            self.assertEqual(service.run_one(lambda _: self.fail("handler must not run")),
                             (False, "queue_dedupe_release_failed"))
        self.assertEqual(service.safe_retry_candidates(), [])
        self.assertEqual(service.diagnostics_snapshot()["profiles"][0]["retry_safety"],
                         "manual_review")
        self.assertEqual(service.submit(
            "queue-release-failure", profile, {"kind": "command"}),
            (False, "duplicate"))

    def test_submit_fails_closed_when_durable_release_returns_false(self):
        class ReleaseFailureStore:
            def claim(self, _event_id):
                return True

            def release(self, _event_id):
                return False

            def snapshot(self):
                return {"revision": 1, "retained": 1, "retention_limit": 10}

        service = NativeDispatchService(dedupe_store=ReleaseFailureStore())
        with patch.object(service.queue, "submit", return_value=(False, "queue_full")):
            self.assertEqual(service.submit(
                "queue-full-release-failure", valid_profile(), {"kind": "command"}),
                (False, "durable_dedupe_release_failed"))
        self.assertEqual(service.queue.size, 0)
        self.assertEqual(service.diagnostics_snapshot()["dedupe_status"], "degraded")

    def test_dedupe_release_failure_marks_dedupe_not_history_degraded(self):
        class ReleaseFailureStore:
            def claim(self, _event_id):
                return True

            def release(self, _event_id):
                return False

            def snapshot(self):
                return {"revision": 1, "retained": 1, "retention_limit": 10}

        with tempfile.TemporaryDirectory() as directory:
            history = CommandRedeemHistoryStore(Path(directory) / "history.json")
            service = NativeDispatchService(
                dedupe_store=ReleaseFailureStore(), history_store=history)
            profile = valid_profile(random_values=[
                {"name": "roll", "minimum": 1, "maximum": 10},
            ])
            self.assertEqual(service.submit(
                "release-failure", profile, {"kind": "command"}),
                (True, "queued"))
            self.assertEqual(service.run_one(lambda _: self.fail("handler must not run")),
                             (False, "durable_dedupe_release_failed"))
            diagnostics = service.diagnostics_snapshot()
            self.assertEqual(diagnostics["history_status"], "enabled")
            self.assertEqual(diagnostics["dedupe_status"], "degraded")
            self.assertEqual(service.queue.size, 0)

    def test_fatal_dedupe_claim_failure_fails_closed(self):
        class FatalStore:
            def claim(self, _):
                raise SystemExit("sensitive storage detail")
        service = NativeDispatchService(dedupe_store=FatalStore())
        self.assertEqual(service.submit(
            "fatal-claim", valid_profile(), {"kind": "command"}),
            (False, "durable_dedupe_unavailable"))
        self.assertEqual(service.queue.size, 0)
        diagnostics = service.diagnostics_snapshot()
        self.assertEqual(diagnostics["history_status"], "disabled")
        self.assertEqual(diagnostics["dedupe_status"], "degraded")


    def test_queue_pressure_and_drop_metrics_are_exposed_in_diagnostics(self):
        service = NativeDispatchService(queue_size=1)
        profile = valid_profile()
        self.assertEqual(service.submit(
            "metrics-queued", profile, {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.submit(
            "metrics-dropped", profile, {"kind": "command"}), (False, "queue_full"))
        snapshot = service.diagnostics_snapshot()
        self.assertEqual(snapshot["queue_depth"], 1)
        self.assertEqual(snapshot["queue_capacity"], 1)
        self.assertEqual(snapshot["queue_dropped"], 1)
        self.assertNotIn("metrics-queued", repr(snapshot))
        self.assertNotIn("metrics-dropped", repr(snapshot))


    def test_dispatch_queue_readiness_warnings_report_drops_and_saturation(self):
        from command_redeem_service import dispatch_queue_warnings

        self.assertEqual(dispatch_queue_warnings({
            "queue_depth": 4, "queue_capacity": 10, "queue_dropped": 0,
        }), [])
        self.assertEqual(dispatch_queue_warnings({
            "queue_depth": 8, "queue_capacity": 10, "queue_dropped": 0,
        }), ["dispatch_queue_near_capacity"])
        self.assertEqual(dispatch_queue_warnings({
            "queue_depth": 1, "queue_capacity": 10, "queue_dropped": 3,
        }), ["dispatch_queue_events_dropped"])
        self.assertEqual(dispatch_queue_warnings({
            "queue_depth": 10, "queue_capacity": 10, "queue_dropped": 2,
        }), ["dispatch_queue_events_dropped", "dispatch_queue_near_capacity"])

    def test_dispatch_queue_readiness_rejects_malformed_metrics(self):
        from command_redeem_service import dispatch_queue_warnings

        for snapshot in (
            None, {}, {"queue_depth": True, "queue_capacity": 10, "queue_dropped": 0},
            {"queue_depth": 11, "queue_capacity": 10, "queue_dropped": 0},
            {"queue_depth": 0, "queue_capacity": 0, "queue_dropped": 0},
        ):
            with self.subTest(snapshot=snapshot):
                self.assertEqual(dispatch_queue_warnings(snapshot),
                                 ["dispatch_queue_metrics_unavailable"])


    def test_dispatch_worker_readiness_warnings_report_degraded_health(self):
        from command_redeem_service import dispatch_worker_warnings

        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "healthy", "worker_error_count": 0,
        }), [])
        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "degraded", "worker_error_count": 0,
        }), ["dispatch_worker_health_degraded"])
        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "healthy", "worker_error_count": 2,
        }), ["dispatch_worker_errors_observed"])
        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "degraded", "worker_error_count": 2,
        }), ["dispatch_worker_health_degraded", "dispatch_worker_errors_observed"])

    def test_dispatch_worker_readiness_warns_for_stopped_backlog(self):
        from command_redeem_service import dispatch_worker_warnings

        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "healthy", "worker_error_count": 0,
            "worker_status": "stopped", "queue_depth": 3,
        }), ["dispatch_workers_stopped_with_pending_events"])
        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "healthy", "worker_error_count": 0,
            "worker_status": "stopping", "queue_depth": 3,
        }), [])
        self.assertEqual(dispatch_worker_warnings({
            "worker_health": "healthy", "worker_error_count": 0,
            "worker_status": "stopped", "queue_depth": 0,
        }), [])

    def test_dispatch_worker_readiness_rejects_unhashable_enum_metrics(self):
        from command_redeem_service import dispatch_worker_warnings

        for snapshot in (
            {"worker_health": [], "worker_error_count": 0},
            {"worker_health": {}, "worker_error_count": 0},
            {"worker_health": "healthy", "worker_error_count": 0,
             "worker_status": [], "queue_depth": 1},
            {"worker_health": "healthy", "worker_error_count": 0,
             "worker_status": {}, "queue_depth": 1},
        ):
            with self.subTest(snapshot=snapshot):
                self.assertEqual(dispatch_worker_warnings(snapshot),
                                 ["dispatch_worker_metrics_unavailable"])

    def test_dispatch_worker_readiness_rejects_malformed_metrics(self):
        from command_redeem_service import dispatch_worker_warnings

        for snapshot in (
            None, {}, {"worker_health": "unknown", "worker_error_count": 0},
            {"worker_health": "healthy", "worker_error_count": True},
            {"worker_health": "healthy", "worker_error_count": -1},
        ):
            with self.subTest(snapshot=snapshot):
                self.assertEqual(dispatch_worker_warnings(snapshot),
                                 ["dispatch_worker_metrics_unavailable"])

    def test_dispatch_persistence_readiness_warnings_fail_closed(self):
        from command_redeem_service import dispatch_persistence_warnings

        self.assertEqual(dispatch_persistence_warnings({
            "history_status": "enabled", "dedupe_status": "healthy",
        }), [])
        self.assertEqual(dispatch_persistence_warnings({
            "history_status": "degraded", "dedupe_status": "degraded",
        }), ["dispatch_history_degraded", "dispatch_dedupe_degraded"])
        self.assertEqual(dispatch_persistence_warnings({
            "history_status": "enabled", "dedupe_status": "disabled",
        }), ["dispatch_dedupe_unavailable"])
        self.assertEqual(dispatch_persistence_warnings(None),
                         ["dispatch_diagnostics_unavailable"])

    def test_dispatch_persistence_warns_when_dedupe_retention_is_exhausted(self):
        from command_redeem_service import dispatch_persistence_warnings

        self.assertEqual(dispatch_persistence_warnings({
            "history_status": "enabled", "dedupe_status": "healthy",
            "dedupe_retained": 50, "dedupe_retention_limit": 50,
        }), ["dispatch_dedupe_retention_exhausted"])
        self.assertEqual(dispatch_persistence_warnings({
            "history_status": "enabled", "dedupe_status": "healthy",
            "dedupe_retained": 49, "dedupe_retention_limit": 50,
        }), [])
        for retained, limit in ((True, 50), (51, 50), (0, 0), (1, "50")):
            with self.subTest(retained=retained, limit=limit):
                self.assertEqual(dispatch_persistence_warnings({
                    "history_status": "enabled", "dedupe_status": "healthy",
                    "dedupe_retained": retained, "dedupe_retention_limit": limit,
                }), ["dispatch_dedupe_metrics_unavailable"])

    def test_durable_dedupe_diagnostics_expose_bounded_health_without_event_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json", max_entries=3)
            service = NativeDispatchService(dedupe_store=store)
            self.assertEqual(service.submit(
                "private-delivery-id", valid_profile(), {"kind": "command"}),
                (True, "queued"))
            diagnostics = service.diagnostics_snapshot()
            self.assertEqual(diagnostics["dedupe_status"], "healthy")
            self.assertEqual(diagnostics["dedupe_revision"], 1)
            self.assertEqual(diagnostics["dedupe_retained"], 1)
            self.assertEqual(diagnostics["dedupe_retention_limit"], 3)
            self.assertNotIn("private-delivery-id", repr(diagnostics))

    def test_dedupe_snapshot_failure_is_reported_without_leaking_exception_text(self):
        class BrokenSnapshotStore:
            def claim(self, event_id):
                return True
            def snapshot(self):
                raise OSError("private filesystem path")

        service = NativeDispatchService(dedupe_store=BrokenSnapshotStore())
        diagnostics = service.diagnostics_snapshot()
        self.assertEqual(diagnostics["dedupe_status"], "degraded")
        self.assertNotIn("private filesystem path", repr(diagnostics))
        self.assertEqual(diagnostics["history_status"], "disabled")

    def test_fatal_rng_failure_is_retryable_before_handler_boundary(self):
        class FatalRollStore:
            def values_for_event(self, *_):
                raise SystemExit("sensitive RNG detail")
        service = NativeDispatchService(roll_store=FatalRollStore())
        profile = valid_profile(random_values=[{"name": "roll", "minimum": 1, "maximum": 10}])
        self.assertEqual(service.submit(
            "fatal-rng", profile, {"kind": "command"}), (True, "queued"))
        invoked = []
        self.assertEqual(service.run_one(invoked.append),
                         (False, "rng_failed"))
        self.assertEqual(invoked, [])
        self.assertEqual(service.queue.size, 0)

    def test_history_diagnostics_recover_after_successful_write(self):
        class RecoveringHistory:
            def __init__(self):
                self.fail = True
                self.records = []
            def append(self, *args):
                if self.fail:
                    self.fail = False
                    raise OSError("temporary storage failure")
                self.records.append(args)

        history = RecoveringHistory()
        service = NativeDispatchService(history_store=history)
        profile = valid_profile()
        self.assertEqual(service.submit("history-recovery-1", profile,
                                        {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.diagnostics_snapshot()["history_status"], "degraded")
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))
        self.assertEqual(service.diagnostics_snapshot()["history_status"], "enabled")
        self.assertEqual(len(history.records), 1)

    def test_process_control_exception_from_history_write_is_not_swallowed(self):
        class FatalHistory:
            def append(self, *_):
                raise SystemExit("process shutdown")
        service = NativeDispatchService(history_store=FatalHistory())
        with self.assertRaises(SystemExit):
            service.submit("fatal-history", valid_profile(), {"kind": "command"})
        # The queue admission happened before optional history persistence;
        # propagating shutdown must not undo or duplicate that accepted event.
        self.assertEqual(service.queue.size, 1)
        self.assertEqual(service.diagnostics_snapshot()["history_status"], "degraded")


    def test_diagnostic_record_ignores_malformed_profile_identity(self):
        service = NativeDispatchService()

        class DictSubclass(dict):
            pass

        service._record_diagnostic({"kind": [], "id": "safe"}, "admitted")
        service._record_diagnostic({"kind": "command", "id": "bad\ud800"}, "admitted")
        service._record_diagnostic({"kind": "command", "id": "x" * 201}, "admitted")
        service._record_diagnostic(DictSubclass({"kind": "command", "id": "safe"}), "admitted")
        service._record_diagnostic({"kind": "command", "id": "safe"}, "admitted")

        snapshot = service.diagnostics_snapshot()
        self.assertEqual(snapshot["tracked_profiles"], 1)
        self.assertEqual(snapshot["profiles"][0]["profile_id"], "safe")
        self.assertEqual(snapshot["profiles"][0]["admitted"], 1)

    def test_diagnostics_snapshot_reads_worker_lifecycle_once_without_property_reentry(self):
        service = NativeDispatchService()
        with patch.object(NativeDispatchService, "worker_count",
                          new_callable=PropertyMock,
                          side_effect=AssertionError("snapshot must use locked lifecycle snapshot")):
            snapshot = service.diagnostics_snapshot()
        self.assertEqual(snapshot["worker_count"], 0)
        self.assertEqual(snapshot["worker_status"], "stopped")

    def test_worker_last_success_timestamp_requires_confirmed_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit(
            "worker-output-blocked", profile, {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: False),
                         (False, "output_blocked"))
        self.assertIsNone(service.diagnostics_snapshot()["worker_last_success_at"])

        self.assertEqual(service.submit(
            "worker-confirmed-success", profile, {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: None),
                         (True, "dispatched_to_handler"))
        self.assertIsNotNone(service.diagnostics_snapshot()["worker_last_success_at"])

    def test_worker_health_recovers_after_classified_dispatch(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit(
            "worker-health-error", profile, {"kind": "command"}), (True, "queued"))
        with patch.object(service.gate, "reserve",
                           side_effect=RuntimeError("private detail")):
            self.assertEqual(service.run_one(lambda _: None),
                             (False, "dispatch_internal_error"))
        failed = service.diagnostics_snapshot()
        self.assertEqual(failed["worker_health"], "degraded")
        self.assertEqual(failed["worker_error_count"], 1)

        # Consuming another item that is blocked by its handler is not proof
        # that the worker's unexpected processor failure has recovered.
        self.assertEqual(service.submit(
            "worker-health-still-degraded", profile, {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: False), (False, "output_blocked"))
        self.assertEqual(service.diagnostics_snapshot()["worker_health"], "degraded")

        self.assertEqual(service.submit(
            "worker-health-recovered", profile, {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: True),
                         (True, "dispatched_to_handler"))
        recovered = service.diagnostics_snapshot()
        self.assertEqual(recovered["worker_health"], "healthy")
        self.assertEqual(recovered["worker_error_count"], 1)
        self.assertEqual(recovered["worker_last_error_type"],
                         "DispatchProcessorError")
        self.assertIsNotNone(recovered["worker_last_success_at"])

    def test_worker_health_recovery_does_not_depend_on_wall_clock_order(self):
        service = NativeDispatchService()
        profile = valid_profile()
        self.assertEqual(service.submit(
            "clock-order-error", profile, {"kind": "command"}), (True, "queued"))
        with patch("command_redeem_service.time.time", side_effect=[500.0, 500.0]):
            with patch.object(service.gate, "reserve",
                               side_effect=RuntimeError("private")):
                self.assertEqual(service.run_one(lambda _: None),
                                 (False, "dispatch_internal_error"))
        self.assertEqual(service.diagnostics_snapshot()["worker_health"], "degraded")

        self.assertEqual(service.submit(
            "clock-order-success", profile, {"kind": "command"}), (True, "queued"))
        with patch("command_redeem_service.time.time", side_effect=[10.0, 10.0]):
            self.assertEqual(service.run_one(lambda _: True),
                             (True, "dispatched_to_handler"))
        self.assertEqual(service.diagnostics_snapshot()["worker_health"], "healthy")
        self.assertEqual(service.diagnostics_snapshot()["worker_error_count"], 1)


    def test_safe_retry_grant_capacity_never_evicts_inflight_grants(self):
        service = NativeDispatchService()
        now = time.monotonic()
        profile = valid_profile(random_values=[{"name": "roll", "minimum": 1, "maximum": 10}])
        context = {"kind": "command"}
        for index in range(512):
            event_id = f"inflight-{index:03d}"
            service._safe_retry_grants[event_id] = (
                profile["kind"], profile["id"], now + 600,
                profile, context, "rng_failed",
            )
            service._safe_retry_inflight.add(event_id)

        self.assertEqual(service.submit(
            "new-capacity-event", profile, context), (True, "queued"))
        self.assertEqual(service.run_one(lambda _: self.fail("RNG failure occurs before handler")),
                         (False, "rng_unavailable"))

        self.assertEqual(len(service._safe_retry_grants), 512)
        self.assertTrue(all(
            event_id in service._safe_retry_grants
            for event_id in [f"inflight-{index:03d}" for index in range(512)]
        ))
        self.assertNotIn("new-capacity-event", service._safe_retry_grants)
        self.assertEqual(service.diagnostics_snapshot()["safe_retry_evicted_total"], 1)

    def test_expired_safe_retry_grant_is_retained_until_inflight_submission_finishes(self):
        service = NativeDispatchService()
        profile = valid_profile()
        context = {"kind": "command", "channel": "12345"}
        grant_now = time.monotonic()
        service._safe_retry_grants["slow-retry"] = (
            profile["kind"], profile["id"], grant_now + 1.0,
            profile, context, "rng_failed",
        )
        entered = threading.Event()
        release = threading.Event()
        results = []

        def blocked_submit(event_id, retry_profile, retry_context):
            entered.set()
            self.assertTrue(release.wait(2))
            return False, "queue_full"

        service.submit = blocked_submit
        worker = threading.Thread(target=lambda: results.append(
            service.retry_safe_delivery("slow-retry")))
        worker.start()
        self.assertTrue(entered.wait(2))
        expired_now = grant_now + 2.0
        with patch("command_redeem_service.time.monotonic", return_value=expired_now):
            candidates = service.safe_retry_candidates()
            self.assertEqual(len(candidates), 1)
            self.assertTrue(candidates[0]["in_progress"])
            self.assertEqual(service.retry_safe_delivery("slow-retry"),
                             (False, "safe_retry_in_progress"))
            service.diagnostics_snapshot()
            self.assertIn("slow-retry", service._safe_retry_grants)
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results, [(False, "queue_full")])
        self.assertNotIn("slow-retry", service._safe_retry_inflight)
        with patch("command_redeem_service.time.monotonic", return_value=expired_now):
            candidates = service.safe_retry_candidates()
            self.assertNotIn("expired-but-inflight", [
                item["provider_event_id"] for item in candidates
            ])
            self.assertEqual(service.diagnostics_snapshot()["safe_retry_expired_total"], 1)

    def test_dispatch_retry_cleanup_does_not_evict_an_expired_inflight_grant(self):
        service = NativeDispatchService()
        profile = valid_profile(random_values=[{"name": "roll", "minimum": 1, "maximum": 10}])
        now = time.monotonic()
        service._safe_retry_grants["expired-but-inflight"] = (
            profile["kind"], profile["id"], now + 1,
            profile, {"kind": "command"}, "rng_failed",
        )
        service._safe_retry_inflight.add("expired-but-inflight")
        self.assertEqual(service.submit(
            "new-rng-failure", profile, {"kind": "command"}), (True, "queued"))

        with patch("command_redeem_service.time.monotonic", return_value=now + 2):
            self.assertEqual(service.run_one(lambda _: self.fail("RNG failure precedes handler")),
                             (False, "rng_unavailable"))
            self.assertIn("expired-but-inflight", service._safe_retry_grants)
            self.assertEqual(service.diagnostics_snapshot()["safe_retry_expired_total"], 0)

        service._safe_retry_inflight.remove("expired-but-inflight")
        with patch("command_redeem_service.time.monotonic", return_value=now + 2):
            self.assertEqual(service.safe_retry_candidates(), [])
            self.assertEqual(service.diagnostics_snapshot()["safe_retry_expired_total"], 1)

    def test_safe_retry_delivery_rejects_concurrent_replay_of_same_grant(self):
        service = NativeDispatchService()
        profile = valid_profile()
        context = {"kind": "command", "channel": "12345"}
        service._safe_retry_grants["concurrent-retry"] = (
            profile["kind"], profile["id"], time.monotonic() + 60,
            profile, context, "rng_failed",
        )
        entered = threading.Event()
        release = threading.Event()
        submit_results = []

        def blocked_submit(event_id, retry_profile, retry_context):
            entered.set()
            self.assertTrue(release.wait(2))
            return True, "queued"

        service.submit = blocked_submit
        worker = threading.Thread(target=lambda: submit_results.append(
            service.retry_safe_delivery("concurrent-retry")))
        worker.start()
        self.assertTrue(entered.wait(2))
        self.assertEqual(service.retry_safe_delivery("concurrent-retry"),
                         (False, "safe_retry_in_progress"))
        candidates = service.safe_retry_candidates()
        self.assertEqual(len(candidates), 1)
        self.assertTrue(candidates[0]["in_progress"])
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(submit_results, [(True, "queued")])
        self.assertNotIn("concurrent-retry", service._safe_retry_inflight)
        self.assertNotIn("concurrent-retry", service._safe_retry_grants)

    def test_profile_diagnostics_distinguish_pre_delivery_retry_from_uncertain_side_effects(self):
        service = NativeDispatchService()
        profile = valid_profile()
        service._record_diagnostic(profile, "rng_failed")
        first = service.diagnostics_snapshot()["profiles"][0]
        self.assertEqual(first["retry_safety"], "safe_after_repair")

        service._record_diagnostic(profile, "handler_failed")
        second = service.diagnostics_snapshot()["profiles"][0]
        self.assertEqual(second["retry_safety"], "manual_review")
        self.assertIn("avoid duplicates", second["last_outcome_guidance"])

        service._record_diagnostic(profile, "suppressed")
        third = service.diagnostics_snapshot()["profiles"][0]
        self.assertEqual(third["retry_safety"], "not_applicable")

    def test_unexpected_dispatch_processor_failure_is_reported_and_suppressed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DurableDispatchDedupeStore(Path(directory) / "dedupe.json")
            service = NativeDispatchService(dedupe_store=store)
            profile = valid_profile()
            self.assertEqual(service.submit(
                "internal-failure", profile, {"kind": "command"}), (True, "queued"))
            with patch.object(service.gate, "reserve",
                               side_effect=RuntimeError("private provider detail")):
                self.assertEqual(service.run_one(lambda _: None),
                                 (False, "dispatch_internal_error"))
            snapshot = service.diagnostics_snapshot()
            self.assertEqual(snapshot["worker_error_count"], 1)
            self.assertEqual(snapshot["worker_last_error_type"],
                             "DispatchProcessorError")
            self.assertEqual(snapshot["profiles"][0]["last_outcome"],
                             "dispatch_internal_error")
            # The processor failed outside the known pre-handler retry paths;
            # keep the durable claim rather than risk replaying an uncertain event.
            self.assertEqual(service.submit(
                "internal-failure", profile, {"kind": "command"}),
                (False, "duplicate"))
            self.assertNotIn("private provider detail", repr(snapshot))


    def test_normalized_twitch_event_rejects_non_string_event_type(self):
        service = NativeDispatchService()
        event = SimpleNamespace(
            provider="twitch", platform="twitch", event_type=["channel.chat.message"],
            channel_id="12345", account_id="12345", delivery_id="delivery", data={},
        )
        self.assertEqual(service.submit_normalized_twitch_event(event, []),
                         (False, "invalid_normalized_event"))
        self.assertEqual(service.queue.size, 0)

    def test_persistence_warnings_fail_closed_on_unhashable_history_status(self):
        from command_redeem_service import dispatch_persistence_warnings

        self.assertEqual(dispatch_persistence_warnings({
            "history_status": ["enabled"], "dedupe_status": "healthy",
        }), ["dispatch_history_unavailable"])
        self.assertEqual(dispatch_persistence_warnings({
            "history_status": {"status": "enabled"}, "dedupe_status": "healthy",
        }), ["dispatch_history_unavailable"])


    def test_twitch_reward_rejects_redemption_id_that_overflows_scoped_dedupe_key(self):
        service = NativeDispatchService()
        profile = valid_profile(kind="redeem", id="twitch:12345:redeem:42000",
                                display_name="Hydrate", template="Hydrate!")
        context = {
            "channel": "12345", "provider_redemption_id": "r" * 256,
            "user_id": "23456", "input": "",
        }
        reward = {"id": "42000", "title": "Hydrate", "cost": 100}
        self.assertEqual(service.submit_twitch_reward_event(
            "delivery-reward-overflow", reward, context, [profile]),
            (False, "redemption_identity_missing"))
        self.assertEqual(service.queue.size, 0)


    def test_handler_delivery_result_requires_confirmed_sent_status(self):
        cases = [
            (DeliveryResult("twitch", "twitch", "sent"), (True, "dispatched_to_handler")),
            (DeliveryResult("twitch", "twitch", "rejected"), (False, "output_blocked")),
            (DeliveryResult("twitch", "twitch", "retryable_failure",
                            retry_after_seconds=12), (False, "output_blocked")),
            (DeliveryResult("twitch", "twitch", "permanent_failure"), (False, "output_blocked")),
            (DeliveryResult("twitch", "twitch", "unknown"), (False, "handler_failed")),
        ]
        for index, (delivery, expected) in enumerate(cases):
            with self.subTest(status=delivery.status):
                service = NativeDispatchService()
                event_id = f"typed-delivery-{index}"
                self.assertEqual(service.submit(
                    event_id, valid_profile(), {"kind": "command"}), (True, "queued"))
                self.assertEqual(service.run_one(lambda _envelope: delivery), expected)
                diagnostics = service.diagnostics_snapshot()["profiles"][0]
                self.assertEqual(
                    diagnostics["last_provider_retry_after_seconds"],
                    12.0 if delivery.status == "retryable_failure" else None,
                )
                if delivery.status != "sent":
                    self.assertEqual(service.submit(
                        event_id, valid_profile(), {"kind": "command"}),
                        (False, "duplicate"))

    def test_retry_after_diagnostics_reject_invalid_values_and_bound_large_values(self):
        cases = [
            ("12", None), (True, None), (-1, None), (float("nan"), None),
            (float("inf"), None), (10**10000, None), (7200, 3600.0),
        ]
        for index, (retry_after, expected) in enumerate(cases):
            with self.subTest(retry_after=type(retry_after).__name__):
                service = NativeDispatchService()
                profile = valid_profile()
                service._record_diagnostic(
                    profile, "output_blocked", retry_after_seconds=retry_after,
                )
                actual = service.diagnostics_snapshot()["profiles"][0][
                    "last_provider_retry_after_seconds"
                ]
                self.assertEqual(actual, expected)

    def test_legacy_dispatch_handler_keeps_none_success_contract(self):
        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "legacy-none-result", valid_profile(),
            {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _envelope: None),
                         (True, "dispatched_to_handler"))

        service = NativeDispatchService()
        self.assertEqual(service.submit(
            "legacy-false-result", valid_profile(),
            {"kind": "command"}), (True, "queued"))
        self.assertEqual(service.run_one(lambda _envelope: False),
                         (False, "output_blocked"))

if __name__ == "__main__":
    unittest.main()