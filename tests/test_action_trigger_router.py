from __future__ import annotations

import json
import unittest
from dataclasses import replace

from action_trigger_router import (EVENT_TRIGGER_TYPES, TWITCH_NATIVE_TRIGGER_TYPES,
                                    NativeActionTriggerRouter)
import twitch_eventsub
from provider_contracts import NormalizedEvent


def matches_trigger(trigger, event, *, channel_id=None):
    """Compatibility helper for focused trigger-matcher contract tests."""
    if channel_id is not None:
        event = replace(event, channel_id=channel_id)
    return NativeActionTriggerRouter()._matches(trigger, event)


def action(action_id, trigger_type, *, enabled=True, config=None, trigger_enabled=True):
    return {
        "id": action_id, "enabled": enabled,
        "options": {"enabled": enabled},
        "triggers": [{"id": "trigger-1", "type": trigger_type,
                      "enabled": trigger_enabled, "config": config or {}}],
    }


def redemption_event(*, omit_fields=(), **kwargs):
    """Build a complete normalized Twitch redemption envelope for router tests."""
    data = {
        "redemption_id": "redemption-1",
        "broadcaster_user_id": "100",
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "user_id": "200",
        "user_login": "viewer",
        "user_name": "Viewer",
        "user_input": "",
        "status": "UNFULFILLED",
        "redeemed_at": "2026-12-27T12:00:00Z",
        "reward": {"id": "12345", "title": "Reward", "prompt": "Prompt", "cost": 100},
    }
    supplied = dict(kwargs.pop("data", {}))
    if isinstance(supplied.get("reward"), dict):
        data["reward"] = {**data["reward"], **supplied["reward"]}
        supplied.pop("reward")
    data.update(supplied)
    for field in omit_fields:
        data.pop(field, None)
    return NormalizedEvent(**kwargs, data=data)




def subscription_event(**kwargs):
    """Build a normalized Twitch subscription envelope with broadcaster scope."""
    omit_fields = tuple(kwargs.pop("omit_fields", ()))
    data = {
        "broadcaster_user_id": "100",
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "user_id": "200",
        "user_login": "viewer",
        "user_name": "Viewer",
        "event_type": "channel.subscription.message",
        "is_gift": False,
        "tier": "1000",
        "cumulative_months": 1,
        "duration_months": 1,
        "message": {"text": "Thanks for subscribing!"},
    }
    data.update(dict(kwargs.pop("data", {})))
    for field in omit_fields:
        data.pop(field, None)
    return NormalizedEvent(**kwargs, data=data)



def automod_event(*, event_type="automod.message.hold", delivery_id="automod-event",
                  data=None, channel_id="100", account_id="100", actor_id="200",
                  provider="twitch", platform="twitch"):
    """Build a complete normalized Twitch AutoMod hold or decision envelope."""
    payload = {
        "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "moderator_user_id": "300", "moderator_user_login": "moderator",
        "moderator_user_name": "Moderator",
        "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
        "message_id": "00000000-0000-4000-8000-000000000001",
        "message": {"text": "hello"},
    }
    if event_type == "automod.message.hold":
        payload.update({"category": "SPAM", "level": 1,
                        "held_at": "2026-12-27T12:00:00Z"})
    else:
        payload.update({
            "status": "approved",
            "held_at": "2026-12-27T12:00:00Z",
        })
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider=provider, platform=platform, event_type=event_type,
        channel_id=channel_id, account_id=account_id, actor_id=actor_id,
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery_id,
        data=payload,
    )



def hype_train_event(*, delivery_id, event_type="channel.hype_train.progress",
                     data=None, channel_id="123"):
    """Build a complete broadcaster-scoped normalized Hype Train event."""
    payload = {
        "broadcaster_user_id": channel_id,
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "id": "train-1", "level": 3, "total": 900,
        "progress": 500, "goal": 1000,
        "started_at": "2026-12-27T00:00:00Z",
    }
    if event_type == "channel.hype_train.end":
        payload["ended_at"] = "2026-12-27T00:10:00Z"
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=channel_id, account_id=channel_id, actor_id=None,
        occurred_at="2026-12-27T00:05:00Z", delivery_id=delivery_id,
        data=payload,
    )



def poll_event(*, delivery_id, data=None, channel_id="123",
              event_type="channel.poll.begin"):
    """Build a complete broadcaster-scoped Twitch poll event."""
    is_end = event_type == "channel.poll.end"
    payload = {
        "broadcaster_user_id": channel_id,
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "id": "poll-1", "title": "Choose a game",
        "status": "COMPLETED" if is_end else "ACTIVE",
        "started_at": "2026-12-27T00:00:00Z",
        "ends_at": "2026-12-27T00:10:00Z", "total_votes": 0,
        "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
        "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
        "choices": [
            {"id": "choice-1", "title": "Game A", "votes": 0,
             "channel_points_votes": 0, "bits_votes": 0},
            {"id": "choice-2", "title": "Game B", "votes": 0,
             "channel_points_votes": 0, "bits_votes": 0},
        ],
    }
    if is_end:
        payload.update({"ended_at": "2026-12-27T00:11:00Z",
                        "winning_vote_id": None})
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=channel_id, account_id=channel_id, actor_id=None,
        occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
        data=payload,
    )


def prediction_event(*, delivery_id, data=None, channel_id="123",
                      event_type="channel.prediction.begin"):
    """Build a complete broadcaster-scoped Twitch prediction lifecycle event."""
    is_locked = event_type in {"channel.prediction.lock", "channel.prediction.end"}
    is_end = event_type == "channel.prediction.end"
    payload = {
        "broadcaster_user_id": channel_id,
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "id": "prediction-1", "title": "Who wins?",
        "started_at": "2026-12-27T00:00:00Z",
        "locks_at": "2026-12-27T00:10:00Z",
        "outcomes": [
            {"id": "outcome-1", "title": "Option A", "color": "BLUE",
             "channel_points": 0, "users": 0},
            {"id": "outcome-2", "title": "Option B", "color": "PINK",
             "channel_points": 0, "users": 0},
        ],
    }
    if is_locked:
        payload["locked_at"] = "2026-12-27T00:11:00Z"
    if is_end:
        payload.update({"ended_at": "2026-12-27T00:12:00Z",
                        "winning_outcome_id": "outcome-2", "top_predictors": []})
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=channel_id, account_id=channel_id, actor_id=None,
        occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
        data=payload,
    )



def goal_event(*, delivery_id, data=None, channel_id="123",
               event_type="channel.goal.progress"):
    """Build a complete broadcaster-scoped Twitch goal event."""
    payload = {
        "broadcaster_user_id": channel_id,
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "id": "goal-1", "type": "follower", "description": "New followers",
        "current_amount": 75, "target_amount": 100,
        "started_at": "2026-12-27T00:00:00Z",
    }
    if event_type == "channel.goal.end":
        payload["ended_at"] = "2026-12-27T00:10:00Z"
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type=event_type,
        channel_id=channel_id, account_id=channel_id, actor_id=None,
        occurred_at="2026-12-27T00:05:00Z", delivery_id=delivery_id,
        data=payload,
    )



def channel_update_event(*, delivery_id, data=None, channel_id="123"):
    """Build a complete broadcaster-scoped Twitch channel update event."""
    payload = {
        "broadcaster_user_id": channel_id,
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "category_id": "509658", "category_name": "Just Chatting",
        "language": "en", "title": "A new stream",
        "content_classification_labels": [],
    }
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.update",
        channel_id=channel_id, account_id=channel_id, actor_id=None,
        occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
        data=payload,
    )




class NativeActionTriggerRouterTests(unittest.TestCase):
    def test_every_native_eventsub_type_has_a_native_action_trigger_route(self):
        event_types = set()
        for name, value in vars(twitch_eventsub).items():
            if name.endswith("_EVENT_TYPES") and isinstance(value, (set, frozenset, tuple, list)):
                event_types.update(item for item in value if isinstance(item, str))
            elif name.endswith("_TYPE") and isinstance(value, str):
                event_types.add(value)
        self.assertTrue(event_types)
        # EventSub wire names are intentionally normalized into the
        # application's stable event vocabulary before Native Action routing.
        normalized_aliases = {
            twitch_eventsub.REWARD_REDEMPTION_TYPE: "channel.reward_redemption",
            twitch_eventsub.REWARD_REDEMPTION_UPDATE_TYPE: "channel.reward_redemption_update",
        }
        missing = sorted(
            (event_type, normalized_aliases.get(event_type, event_type))
            for event_type in event_types
            if normalized_aliases.get(event_type, event_type) not in EVENT_TRIGGER_TYPES
        )
        self.assertEqual(
            missing, [],
            f"EventSub types without normalized Native Action routes: {missing}",
        )

    def test_eventsub_routes_are_twitch_native_except_shared_chat_triggers(self):
        event_types = set()
        for name, value in vars(twitch_eventsub).items():
            if name.endswith("_EVENT_TYPES") and isinstance(value, (set, frozenset, tuple, list)):
                event_types.update(item for item in value if isinstance(item, str))
            elif name.endswith("_TYPE") and isinstance(value, str):
                event_types.add(value)
        normalized_aliases = {
            twitch_eventsub.REWARD_REDEMPTION_TYPE: "channel.reward_redemption",
            twitch_eventsub.REWARD_REDEMPTION_UPDATE_TYPE: "channel.reward_redemption_update",
        }
        shared_provider_triggers = {"chat.message", "chat.command"}
        missing = sorted({
            trigger_type
            for event_type in event_types
            for trigger_type in EVENT_TRIGGER_TYPES.get(
                normalized_aliases.get(event_type, event_type), set()
            )
            if trigger_type not in TWITCH_NATIVE_TRIGGER_TYPES
            and trigger_type not in shared_provider_triggers
        })
        self.assertEqual(
            missing, [],
            f"EventSub routes missing Twitch-native provider guards: {missing}",
        )

    def event(self, *, event_type="channel.chat.message", delivery_id="delivery-1",
              text="hello there", channel_id="100", actor_id="actor-1",
              account_id=None):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id=channel_id, account_id=account_id, actor_id=actor_id,
            occurred_at="2026-12-23T12:00:00Z", delivery_id=delivery_id,
            data={"text": text},
        )

    def test_sub_counter_rollover_matches_only_local_channel_scoped_transitions(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="local", platform="twitch", event_type="sub_counter.rollover",
            channel_id="100", actor_id=None, occurred_at="2026-12-28T12:00:00Z",
            delivery_id="rollover-1", data={"channel_id": "100", "count": 2,
                "rollover": 2, "rollover_count": 3, "rollover_threshold": 5, "crossings": 2},
        )
        trigger = {"type": "sub_counter.rollover", "enabled": True,
                   "config": {"channel_id": "100", "minimum_crossings": 2,
                              "maximum_crossings": 3, "minimum_rollover_count": 3}}
        self.assertTrue(router._matches(trigger, event))
        self.assertFalse(router._matches({**trigger, "config": {"channel_id": "200"}}, event))
        self.assertFalse(router._matches({**trigger, "config": {"minimum_crossings": 3}}, event))
        foreign = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="sub_counter.rollover",
            channel_id="100", actor_id=None, occurred_at="2026-12-28T12:00:00Z",
            delivery_id="rollover-foreign", data=event.data,
        )
        self.assertFalse(router._matches(trigger, foreign))

    def test_twitch_native_triggers_reject_events_from_other_providers(self):
        router = NativeActionTriggerRouter()
        twitch_only = (
            ("channel.raid", "channel.raid"),
            ("channel.cheer", "channel.cheer"),
            ("channel.poll", "channel.poll.begin"),
            ("channel.chat.notification", "channel.chat.notification"),
            ("channel.subscription.pay_it_forward", "channel.chat.notification"),
            ("channel.chat_settings", "channel.chat_settings.update"),
            ("channel.shared_chat", "channel.shared_chat.begin"),
            ("stream.online", "stream.online"),
            ("stream.offline", "stream.offline"),
            ("channel.reward_redemption", "channel.reward_redemption"),
        )
        for trigger_type, event_type in twitch_only:
            with self.subTest(trigger_type=trigger_type):
                event = NormalizedEvent(
                    provider="other", platform="other", event_type=event_type,
                    channel_id="100", actor_id="actor-1",
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id=f"foreign-{trigger_type}",
                    data={"text": "hello", "viewers": 10, "bits": 100,
                          "message": "cheer", "reward": {"id": "r1", "title": "Reward", "cost": 10}},
                )
                trigger = {"type": trigger_type, "enabled": True, "config": {}}
                self.assertFalse(router._matches(trigger, event))

    def test_every_twitch_native_trigger_rejects_foreign_provider_events(self):
        router = NativeActionTriggerRouter()
        for trigger_type in sorted(TWITCH_NATIVE_TRIGGER_TYPES):
            event_type = next(
                event_type for event_type, trigger_types in EVENT_TRIGGER_TYPES.items()
                if trigger_type in trigger_types
            )
            data = {"text": "hello", "total": 2, "is_gift": True}
            event = NormalizedEvent(
                provider="other", platform="other", event_type=event_type,
                channel_id="100", actor_id="actor-1",
                occurred_at="2026-12-29T12:00:00Z",
                delivery_id=f"foreign-{trigger_type}", data=data,
            )
            trigger = {"type": trigger_type, "enabled": True, "config": {}}
            with self.subTest(trigger_type=trigger_type, event_type=event_type):
                self.assertFalse(router._matches(trigger, event))


    def test_chat_message_trigger_matches_exact_viewer_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="12345",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="viewer-filter",
            data={"text": "hello", "user_id": "12345", "user_login": "viewer",
                  "user_name": "Viewer"},
        )
        self.assertTrue(router._matches({"type": "chat.message", "enabled": True,
            "config": {"user_id": "12345", "user_login": "viewer", "user_name": "Viewer"}}, event))
        for config in ({"user_id": "54321"}, {"user_login": "other"},
                       {"user_name": "Other"}, {"user_id": ["12345"]}):
            with self.subTest(config=config):
                self.assertFalse(router._matches({"type": "chat.message",
                    "enabled": True, "config": config}, event))

    def test_only_provider_normalized_subscription_events_match_subscription_triggers(self):
        router = NativeActionTriggerRouter()
        variants = (
            "channel.subscribe",
            "channel.subscription.message",
            "channel.subscription.gift",
            "channel.subscription.end",
        )
        for index, event_type in enumerate(variants):
            with self.subTest(event_type=event_type):
                is_gift = event_type == "channel.subscription.gift"
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id=f"sub-{index}",
                    data={
                        "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                        "broadcaster_user_name": "Channel", "tier": "1000", "is_gift": is_gift,
                        **(
                            {"user_id": "200", "user_login": "gifter",
                             "user_name": "Gifter", "is_anonymous": False,
                             "total": 1, "cumulative_total": 1}
                            if is_gift else
                            {"user_id": "200", "user_login": "viewer", "user_name": "Viewer"}
                        ),
                        **({"cumulative_months": 12, "duration_months": 1,
                            "streak_months": 12, "message": {"text": "Thanks!"}}
                           if event_type == "channel.subscription.message" else {}),
                    },
                )
                definition = action("subscription", "channel.subscription")
                self.assertTrue(
                    router._matches(definition["triggers"][0], event),
                    f"normalized subscription subtype failed matcher: {event_type}",
                )
                matches = router.route(event, [definition])
                self.assertEqual(
                    [match[0] for match in matches], ["subscription"],
                    f"normalized subscription subtype failed routing: {event_type}",
                )
        # These names are not Twitch EventSub subscription types and are never
        # emitted by the native adapter. They must not be advertised as valid
        # normalized events or match compatibility notification triggers.
        for event_type in (
            "channel.subscription.community_gift",
            "channel.subscription.gift_upgrade",
            "channel.subscription.prime_upgrade",
        ):
            with self.subTest(unsupported_event_type=event_type):
                event = self.event(event_type=event_type, delivery_id=f"unsupported-{event_type}")
                self.assertEqual(router.route(event, [
                    action("subscription", "channel.subscription"),
                    action("notification-compat", "channel.chat.notification"),
                ]), [])

    def test_resubscription_month_filters_require_and_match_message_counters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="resub-months",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "cumulative_months": 12, "duration_months": 3,
                "streak_months": 6, "message": {"text": "Thanks!"}},
        )
        trigger = action("resub-months", "channel.subscription", config={
            "minimum_cumulative_months": 12, "maximum_cumulative_months": 18,
            "minimum_duration_months": 3, "minimum_streak_months": 6})
        self.assertEqual([item[0] for item in router.route(event, [trigger])],
                         ["resub-months"])
        for config in ({"minimum_cumulative_months": 13},
                       {"maximum_cumulative_months": 11},
                       {"minimum_cumulative_months": 19, "maximum_cumulative_months": 18},
                       {"minimum_duration_months": 4},
                       {"minimum_streak_months": 7}):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("filtered", "channel.subscription", config=config)]), [])
        non_resub = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="100", actor_id="200", occurred_at="2026-12-28T12:00:00Z",
            delivery_id="new-sub-months", data={"broadcaster_user_id": "100",
                "user_id": "200", "cumulative_months": 12, "duration_months": 3,
                "streak_months": 6},
        )
        self.assertEqual(router.route(non_resub, [trigger]), [])

    def test_subscription_event_type_filter_accepts_gift_and_upgrade_aliases(self):
        router = NativeActionTriggerRouter()
        variants = (
            "channel.subscribe",
            "channel.subscription.gift",
            "channel.subscription.message",
            "channel.subscription.end",
            "channel.subscription.community_gift",
            "channel.subscription.gift_upgrade",
            "channel.subscription.prime_upgrade",
        )
        for index, event_type in enumerate(variants):
            with self.subTest(event_type=event_type):
                data = {
                    "broadcaster_user_id": "100",
                    "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel",
                    "user_id": "200",
                    "user_login": "viewer",
                    "user_name": "Viewer",
                    "tier": "1000",
                }
                if event_type in {"channel.subscription.gift",
                                  "channel.subscription.community_gift"}:
                    data.update({"is_anonymous": False, "total": 1})
                elif event_type in {"channel.subscribe", "channel.subscription.end"}:
                    data["is_gift"] = False
                elif event_type == "channel.subscription.message":
                    data.update({"cumulative_months": 12, "duration_months": 1,
                                 "message": {"text": "Thanks!"}})
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"subscription-filter-{index}", data=data,
                )
                trigger = {
                    "type": "channel.subscription", "enabled": True,
                    "config": {"event_types": [event_type]},
                }
                self.assertTrue(router._matches(trigger, event))
                other_types = [candidate for candidate in variants if candidate != event_type]
                mismatch = {
                    "type": "channel.subscription", "enabled": True,
                    "config": {"event_types": [other_types[0]]},
                }
                self.assertFalse(router._matches(mismatch, event))
        invalid = {
            "type": "channel.subscription", "enabled": True,
            "config": {"event_types": ["channel.subscription.unknown"]},
        }
        self.assertFalse(router._matches(
            invalid, self.event(event_type="channel.subscription.unknown")
        ))

    def test_subscription_eventsub_uses_distinct_subscriber_and_gifter_filters(self):
        router = NativeActionTriggerRouter()
        gift = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="700",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="eventsub-gift-role",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "700",
                "user_login": "gifter_login", "user_name": "Gifter Name",
                "tier": "1000", "is_anonymous": False, "total": 1,
            },
        )
        self.assertTrue(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"gifter_user_id": "700",
                       "gifter_user_login": "gifter_login",
                       "gifter_user_name": "Gifter Name"},
        }, gift))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"subscriber_user_id": "700"},
        }, gift))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"recipient_user_id": "700"},
        }, gift))

        resub = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.message", channel_id="100",
            account_id="100", actor_id="420",
            occurred_at="2026-12-28T12:01:00Z", delivery_id="eventsub-resub-role",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "420",
                "user_login": "subscriber_login", "user_name": "Subscriber Name",
                "tier": "2000", "cumulative_months": 12, "duration_months": 1,
                "message": {"text": "Thanks!"},
            },
        )
        self.assertTrue(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"subscriber_user_id": "420",
                       "subscriber_user_login": "subscriber_login",
                       "subscriber_user_name": "Subscriber Name",
                       "recipient_user_id": "420"},
        }, resub))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"gifter_user_id": "420"},
        }, resub))

        # When the normalized adapter provides the explicit gifter tuple,
        # it must win over the generic user_* fields.
        explicit_gifter = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="700",
            occurred_at="2026-12-28T12:02:00Z", delivery_id="eventsub-explicit-gifter",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "700",
                  "user_login": "legacy_login", "user_name": "Legacy Gifter",
                  "gifter_user_id": "700", "gifter_user_login": "gifter_login",
                  "gifter_user_name": "Gifter Name", "tier": "1000",
                  "is_anonymous": False, "total": 1},
        )
        self.assertTrue(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"gifter_user_id": "700"},
        }, explicit_gifter))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"gifter_user_id": "701"},
        }, explicit_gifter))

    def test_dedicated_gift_subscription_and_gift_bomb_route_distinct_events(self):
        router = NativeActionTriggerRouter()
        gifted_recipient = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="1234567890", account_id="1234567890", actor_id="123456789",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="dedicated-gift-recipient",
            data={"broadcaster_user_id": "1234567890", "user_id": "123456789",
                  "user_login": "recipient", "user_name": "Recipient",
                  "tier": "1000", "is_gift": True},
        )
        gift_subscription = {
            "type": "channel.subscription.gift_subscription", "enabled": True,
            "config": {"recipient_user_id": "123456789", "tier": "1000"},
        }
        self.assertTrue(router._matches(gift_subscription, gifted_recipient))
        for event_types in (["channel.subscription.gift"], "channel.subscribe", []):
            with self.subTest(gift_subscription_event_types=event_types):
                self.assertFalse(router._matches({
                    **gift_subscription,
                    "config": {"event_types": event_types},
                }, gifted_recipient))
        self.assertFalse(router._matches({
            **gift_subscription, "config": {"recipient_user_id": "999999999"},
        }, gifted_recipient))
        self_paid = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="1234567890", account_id="1234567890", actor_id="123456789",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="dedicated-self-paid",
            data={"broadcaster_user_id": "1234567890", "user_id": "123456789",
                  "user_login": "recipient", "user_name": "Recipient",
                  "tier": "1000", "is_gift": False},
        )
        self.assertFalse(router._matches(gift_subscription, self_paid))

        gift_bomb_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.gift",
            channel_id="1234567890", account_id="1234567890", actor_id="7",
            occurred_at="2026-12-28T12:01:00Z", delivery_id="dedicated-gift-bomb",
            data={"broadcaster_user_id": "1234567890", "user_id": "7",
                  "user_login": "gifter", "user_name": "Gift Sender",
                  "tier": "2000", "is_gift": True, "total": 5},
        )
        gift_bomb = {
            "type": "channel.subscription.gift_bomb", "enabled": True,
            "config": {"gifter_user_id": "7", "minimum_gifts": 5,
                       "maximum_gifts": 8, "tier": "2000"},
        }
        self.assertTrue(router._matches(gift_bomb, gift_bomb_event))
        for identity_filter in (
            {"gifter_user_login": "GIFTER"},
            {"gifter_user_name": "gift sender"},
        ):
            self.assertTrue(router._matches({
                **gift_bomb,
                "config": {**gift_bomb["config"], **identity_filter},
            }, gift_bomb_event))
        for identity_filter in (
            {"gifter_user_id": "8"},
            {"gifter_user_login": "other"},
            {"gifter_user_name": "Other Sender"},
        ):
            self.assertFalse(router._matches({
                **gift_bomb,
                "config": {**gift_bomb["config"], **identity_filter},
            }, gift_bomb_event))
        for event_types in (["channel.subscribe"], "channel.subscription.gift", []):
            with self.subTest(gift_bomb_event_types=event_types):
                self.assertFalse(router._matches({
                    **gift_bomb, "config": {"event_types": event_types},
                }, gift_bomb_event))
        self.assertFalse(router._matches({
            **gift_bomb, "config": {"minimum_gifts": 6},
        }, gift_bomb_event))
        single_gift = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.gift",
            channel_id="1234567890", account_id="1234567890", actor_id="7",
            occurred_at="2026-12-28T12:02:00Z", delivery_id="dedicated-single-gift",
            data={"broadcaster_user_id": "1234567890", "user_id": "7",
                  "user_login": "gifter", "user_name": "Gift Sender",
                  "tier": "2000", "is_gift": True, "total": 1},
        )
        self.assertFalse(router._matches(gift_bomb, single_gift))
        self.assertFalse(router._matches(gift_bomb, gifted_recipient))

    def test_dedicated_gift_triggers_reject_non_mapping_configuration(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="100", account_id="100", actor_id="1",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="malformed-gift-config",
            data={"broadcaster_user_id": "100", "user_id": "1",
                  "user_login": "recipient", "user_name": "Recipient",
                  "tier": "1000", "is_gift": True},
        )
        for trigger_type in (
            "channel.subscription.gift_subscription",
            "channel.subscription.gift_bomb",
        ):
            for malformed in (None, [], "invalid", 42):
                with self.subTest(trigger_type=trigger_type, config=malformed):
                    self.assertFalse(router._matches({
                        "type": trigger_type, "enabled": True, "config": malformed,
                    }, event))

    def test_subscription_gift_filters_include_all_gift_lifecycle_variants(self):
        router = NativeActionTriggerRouter()
        gift_variants = (
            "channel.subscription.gift",
            "channel.subscription.community_gift",
            "channel.subscription.gift_upgrade",
            "channel.subscription.prime_upgrade",
        )
        for index, event_type in enumerate(gift_variants):
            with self.subTest(event_type=event_type):
                data = {
                    "broadcaster_user_id": "100",
                    "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel",
                    "user_id": "700",
                    "user_login": "gifter",
                    "user_name": "Gifter",
                    "tier": "1000",
                    "is_gift": True,
                }
                if event_type in {"channel.subscription.gift",
                                  "channel.subscription.community_gift"}:
                    data.update({"is_anonymous": False, "total": 1})
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="700",
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"gift-variant-{index}", data=data,
                )
                trigger = {
                    "type": "channel.subscription", "enabled": True,
                    "config": {"is_gift": True, "tier": "1000"},
                }
                self.assertTrue(router._matches(trigger, event))
                trigger["config"]["is_gift"] = False
                self.assertFalse(router._matches(trigger, event))

    def test_subscription_trigger_rejects_unverified_recipient_identity_for_gift_eventsub(self):
        router = NativeActionTriggerRouter()
        # Twitch's channel.subscription.gift EventSub payload identifies
        # the gifter and gift count, not individual recipients. An arbitrary
        # notice_data extension must not be trusted as recipient identity.
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="100", account_id="100", actor_id="700",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="gift-recipient-filter",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "700",
                "user_login": "gifter", "user_name": "Gifter",
                "tier": "2000", "is_anonymous": False, "total": 1,
                "notice_data": {
                    "recipient": {
                        "userId": "800",
                        "userLogin": "recipient_login",
                        "userName": "Recipient Name",
                    },
                },
            },
        )
        base = {"type": "channel.subscription", "enabled": True, "config": {
            "recipient_user_id": "800",
            "recipient_user_login": "recipient_login",
            "recipient_user_name": "Recipient Name",
            "tier": "2000", "is_gift": True,
        }}
        self.assertFalse(router._matches(base, event))
        for key, wrong in (
            ("recipient_user_id", "recipient-43"),
            ("recipient_user_login", "someone_else"),
            ("recipient_user_name", "Someone Else"),
        ):
            with self.subTest(key=key):
                mismatch = {"type": base["type"], "enabled": True,
                            "config": dict(base["config"])}
                mismatch["config"][key] = wrong
                self.assertFalse(router._matches(mismatch, event))

    def test_subscription_recipient_filter_rejects_malformed_configuration(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="100", actor_id="gifter-1",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="gift-recipient-invalid",
            data={"tier": "1000", "is_gift": True, "user_id": "gifter-1",
                  "notice_data": {"recipient": {"userId": "recipient-1"}}},
        )
        for key, value in (
            ("recipient_user_id", True),
            ("recipient_user_login", "bad login"),
            ("recipient_user_name", ""),
        ):
            with self.subTest(key=key):
                self.assertFalse(router._matches({
                    "type": "channel.subscription", "enabled": True,
                    "config": {key: value},
                }, event))

    def test_generic_chat_message_trigger_remains_provider_neutral(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="other", platform="other", event_type="channel.chat.message",
            channel_id="100", actor_id="actor-1",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="foreign-chat",
            data={"text": "hello"},
        )
        self.assertTrue(router._matches(
            {"type": "chat.message", "enabled": True, "config": {}}, event
        ))

    def test_routed_action_context_excludes_sensitive_metadata_recursively(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="actor-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="secret-context-1",
            data={
                "text": "hello",
                "user": {
                    "user_name": "Viewer",
                    "access_token": "top-secret",
                    "profile": {"refreshToken": "refresh-secret", "colour": "blue"},
                },
                "provider_debug": "internal trace",
                "raw_payload": {"authorization": "Bearer hidden", "message_id": "m1"},
                "client_secret": "client-secret",
                "api_key": "api-key-secret",
                "auth_context": {"bearer": "bearer-secret"},
                "auth": "legacy-auth-secret",
                "signature": "signature-secret",
                "safe_metadata": {
                    "badge": "subscriber",
                    "author_id": "creator-7",
                    "author_name": "Quote Author",
                },
            },
        )
        matches = router.route(event, [action("safe-action", "chat.message")])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments
        payload = arguments.snapshot()["event"]
        self.assertEqual(payload["text"], "hello")
        self.assertEqual(payload["user"]["user_name"], "Viewer")
        self.assertEqual(payload["user"]["profile"]["colour"], "blue")
        self.assertNotIn("raw_payload", payload)
        self.assertEqual(payload["safe_metadata"]["badge"], "subscriber")
        self.assertEqual(payload["safe_metadata"]["author_id"], "creator-7")
        self.assertEqual(payload["safe_metadata"]["author_name"], "Quote Author")
        rendered = repr(payload)
        for secret in ("top-secret", "refresh-secret", "internal trace",
                       "Bearer hidden", "client-secret", "api-key-secret",
                       "bearer-secret", "signature-secret", "legacy-auth-secret"):
            self.assertNotIn(secret, rendered)
        self.assertNotIn("access_token", rendered)
        self.assertNotIn("provider_debug", rendered)
        self.assertNotIn("client_secret", rendered)
        self.assertNotIn("api_key", rendered)
        self.assertNotIn("auth_context", rendered)
        self.assertNotIn('"auth"', rendered)
        self.assertNotIn("signature", rendered)

    def test_chat_message_cheer_bit_range_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="cheer-bits-1",
            data={"text": "cheers!", "bits": 250},
        )
        self.assertEqual(len(router.route(event, [
            action("minimum", "chat.message", config={"minimum_bits": 200}),
            action("maximum", "chat.message", config={"maximum_bits": 300}),
            action("range", "chat.message", config={"minimum_bits": 200, "maximum_bits": 300}),
            action("too-high", "chat.message", config={"minimum_bits": 251}),
        ])), 3)
        for invalid in (True, -1, 2_147_483_648, "250"):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={"minimum_bits": invalid}),
            ]), [])
        self.assertEqual(router.route(event, [
            action("reversed", "chat.message", config={"minimum_bits": 300, "maximum_bits": 200}),
        ]), [])
        missing_bits = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="cheer-bits-missing",
            data={"text": "ordinary chat"},
        )
        self.assertEqual(router.route(missing_bits, [
            action("requires-bits", "chat.message", config={"minimum_bits": 1}),
        ]), [])

    def test_chat_command_filters_exact_viewer_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="123456",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="command-viewer-identity",
            data={"text": "!song play", "user_id": "123456",
                  "user_login": "viewer", "user_name": "Viewer"},
        )
        self.assertEqual(len(router.route(event, [
            action("match", "chat.command", config={"command": "!song", "user_id": "123456",
                "user_login": "viewer", "user_name": "Viewer"}),
        ])), 1)
        for config in ({"user_id": "654321"}, {"user_login": "other"},
                       {"user_name": "Other"}, {"user_id": "invalid"}):
            self.assertEqual(router.route(event, [
                action("miss", "chat.command", config={"command": "!song", **config}),
            ]), [])

    def test_chat_command_context_exposes_parsed_command_and_arguments(self):
        router = NativeActionTriggerRouter()
        event = self.event(text="!song play Daft Punk", delivery_id="command-context")
        matches = router.route(event, [
            action("command-context", "chat.command", config={"command": "!song"}),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["command"], "!song")
        self.assertEqual(arguments["commandPrefix"], "!")
        self.assertEqual(arguments["commandName"], "song")
        self.assertEqual(arguments["arguments"], "play Daft Punk")
        self.assertEqual(arguments["argumentTokens"], ["play", "Daft", "Punk"])
        self.assertEqual(arguments["argumentCount"], 3)
        self.assertEqual(arguments["firstArgument"], "play")
        self.assertEqual(arguments["lastArgument"], "Punk")

        bang_message_without_command_trigger = self.event(
            text="!song play Daft Punk", delivery_id="ordinary-bang-chat",
        )
        ordinary_matches = router.route(bang_message_without_command_trigger, [
            action("ordinary-chat", "chat.message"),
        ])
        self.assertEqual(len(ordinary_matches), 1)
        ordinary_arguments = ordinary_matches[0][1].arguments.snapshot()
        self.assertNotIn("command", ordinary_arguments)
        self.assertNotIn("commandName", ordinary_arguments)
        self.assertNotIn("arguments", ordinary_arguments)
        self.assertNotIn("argumentCount", ordinary_arguments)

    def test_chat_command_without_arguments_exposes_empty_token_helpers(self):
        matches = NativeActionTriggerRouter().route(
            self.event(text="!song", delivery_id="command-empty-arguments"),
            [action("command-empty", "chat.command", config={"command": "!song"})],
        )
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["argumentTokens"], [])
        self.assertEqual(arguments["argumentCount"], 0)
        self.assertEqual(arguments["firstArgument"], "")
        self.assertEqual(arguments["lastArgument"], "")

    def test_chat_command_parses_quoted_arguments_as_single_tokens(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-quoted-arguments",
            data={"text": '!song play "Daft Punk" "Discovery Album"'},
        )
        matches = router.route(event, [
            action("quoted", "chat.command", config={
                "command": "!song", "minimum_arguments": 3,
                "maximum_arguments": 3, "argument_index": 1,
                "argument_equals": "Daft Punk",
            }),
        ])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["argumentTokens"], ["play", "Daft Punk", "Discovery Album"])
        self.assertEqual(args["argumentCount"], 3)
        self.assertEqual(args["firstArgument"], "play")
        self.assertEqual(args["lastArgument"], "Discovery Album")

    def test_chat_command_projects_named_and_positional_arguments(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-named-arguments",
            data={"text": '!song play artist="Daft Punk" album="Discovery Album" limit=3'},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("named", "chat.command", config={"command": "!song"}),
        ])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["namedArguments"], {
            "artist": "Daft Punk", "album": "Discovery Album", "limit": "3",
        })
        self.assertEqual(args["namedArgumentCount"], 3)
        self.assertEqual(args["namedArgumentKeys"], ["artist", "album", "limit"])
        self.assertEqual(args["positionalArguments"], ["play"])
        self.assertEqual(args["positionalArgumentCount"], 1)
        self.assertEqual(args["argumentCount"], 4)

    def test_chat_command_named_and_positional_defaults_survive_runtime_filter_validation(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-defaults-runtime-validation",
            data={"text": "!song play artist=Justice"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("defaults-runtime", "chat.command", config={
                "command": "!song",
                "named_argument_defaults": {"album": "Discovery"},
                "positional_argument_defaults": ["search", "Unknown"],
            }),
        ])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["resolvedNamedArguments"], {
            "artist": "Justice", "album": "Discovery",
        })
        self.assertEqual(args["resolvedPositionalArguments"], ["play", "Unknown"])

    def test_chat_command_projects_matched_alias_and_trigger_ids(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-alias-metadata",
            data={"text": "!track Daft Punk"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("track-action", "chat.command", config={
                "commands": ["!song", "!track", "!music"],
            }),
        ])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["commandMatchedAlias"], "!track")
        self.assertEqual(args["commandAliasIndex"], 1)
        self.assertEqual(args["commandMatchedAliases"], ["!track"])
        self.assertEqual(args["commandTriggerIds"], ["trigger-1"])

    def test_chat_command_alias_index_respects_case_sensitive_alias_order(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-alias-case-sensitive-index",
            data={"text": "!TRACK Daft Punk"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("track-case", "chat.command", config={
                "commands": ["!song", "!TRACK", "!music"],
                "case_sensitive": True,
            }),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["commandMatchedAlias"], "!TRACK")
        self.assertEqual(args["commandAliasIndex"], 1)

    def test_chat_command_applies_positional_defaults_by_index(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-positional-defaults",
            data={"text": "!song play Daft"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("pos-defaults", "chat.command", config={
                "command": "!song",
                "positional_argument_defaults": ["search", "Unknown Artist", "high"],
            }),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["positionalArguments"], ["play", "Daft"])
        self.assertEqual(args["resolvedPositionalArguments"], ["play", "Daft", "high"])
        self.assertEqual(args["positionalArgumentDefaultIndexes"], [2])
        self.assertEqual(args["positionalArgumentProvidedCount"], 2)

    def test_chat_command_positional_defaults_fill_missing_leading_arguments(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-positional-defaults-empty",
            data={"text": "!song"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("pos-defaults-empty", "chat.command", config={
                "command": "!song", "positional_argument_defaults": ["search", "Unknown"],
            }),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["resolvedPositionalArguments"], ["search", "Unknown"])
        self.assertEqual(args["positionalArgumentDefaultIndexes"], [0, 1])

    def test_chat_command_applies_named_defaults_without_overwriting_supplied_values(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-named-defaults",
            data={"text": "!song artist=Justice"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("defaults", "chat.command", config={
                "command": "!song",
                "named_argument_defaults": {
                    "artist": "Unknown", "album": "Discovery", "quality": "high",
                },
            }),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["namedArguments"], {"artist": "Justice"})
        self.assertEqual(args["resolvedNamedArguments"], {
            "artist": "Justice", "album": "Discovery", "quality": "high",
        })
        self.assertEqual(args["namedArgumentDefaultKeys"], ["album", "quality"])
        self.assertEqual(args["namedArgumentProvidedKeys"], ["artist"])

    def test_chat_command_normalizes_and_preserves_repeated_named_arguments(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-repeated-named-arguments",
            data={"text": "!song Artist=Daft artist=Punk album=Discovery"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("repeat", "chat.command", config={"command": "!song"}),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["namedArguments"], {"artist": "Punk", "album": "Discovery"})
        self.assertEqual(args["namedArgumentValues"], {
            "artist": ["Daft", "Punk"], "album": ["Discovery"],
        })
        self.assertEqual(args["namedArgumentOriginalKeys"], {
            "artist": "Artist", "album": "album",
        })
        self.assertEqual(args["namedArgumentDuplicateKeys"], ["artist"])
        self.assertEqual(args["namedArgumentCount"], 2)

    def test_chat_command_keeps_non_key_value_tokens_positional(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-mixed-arguments",
            data={"text": "!song artist= Daft Punk key:value =bad"},
        )
        args = NativeActionTriggerRouter().route(event, [
            action("mixed", "chat.command", config={"command": "!song"}),
        ])[0][1].arguments.snapshot()
        self.assertEqual(args["namedArguments"], {"artist": ""})
        self.assertEqual(args["positionalArguments"], ["Daft", "Punk", "key:value", "=bad"])

    def test_chat_command_named_argument_filters_match_keys_and_values(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-named-filter",
            data={"text": '!song artist="Daft Punk" album=Discovery limit=3'},
        )
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [
            action("match", "chat.command", config={
                "command": "!song",
                "named_argument_equals": {"ARTIST": "daft punk", "album": "Discovery"},
                "named_argument_exists": ["limit"],
            }),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("wrong-value", "chat.command", config={
                "command": "!song", "named_argument_equals": {"artist": "Justice"},
            }),
            action("missing-key", "chat.command", config={
                "command": "!song", "named_argument_exists": ["duration"],
            }),
        ]), [])

    def test_chat_command_named_argument_filters_reject_malformed_configuration(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-named-filter-invalid",
            data={"text": "!song artist=Daft"},
        )
        invalid_configs = (
            {"named_argument_equals": None},
            {"named_argument_equals": []},
            {"named_argument_equals": {"artist": None}},
            {"named_argument_equals": {"bad key": "value"}},
            {"named_argument_equals": {"Artist": "one", "artist": "two"}},
            {"named_argument_equals": {"x" * 65: "value"}},
            {"named_argument_equals": {"artist": "x" * 257}},
            {"named_argument_exists": None},
            {"named_argument_exists": "artist"},
            {"named_argument_exists": []},
            {"named_argument_exists": ["bad key"]},
            {"named_argument_exists": ["Artist", "artist"]},
            {"named_argument_exists": ["x" * 65]},
        )
        for index, config in enumerate(invalid_configs):
            with self.subTest(config=config):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action("invalid-named-filter", "chat.command",
                           config={"command": "!song", **config}),
                ]), [])
                self.assertEqual(len(router._seen), 0)

    def test_chat_command_rejects_unterminated_quoted_arguments(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="command-malformed-quotes",
            data={"text": '!song play "Daft Punk'},
        )
        self.assertEqual(router.route(event, [
            action("malformed", "chat.command", config={"command": "!song"}),
        ]), [])

    def test_chat_command_argument_count_and_position_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="command-arg-position-1",
            data={"text": "!song play Daft Punk"},
        )
        self.assertEqual(len(router.route(event, [
            action("min", "chat.command", config={"command": "!song", "minimum_arguments": 3}),
            action("max", "chat.command", config={"command": "!song", "maximum_arguments": 3}),
            action("position", "chat.command", config={
                "command": "!song", "argument_index": 1, "argument_equals": "DAFT"}),
            action("combined", "chat.command", config={
                "command": "!song", "minimum_arguments": 2, "maximum_arguments": 3,
                "argument_index": 0, "argument_equals": "play"}),
        ])), 4)
        self.assertEqual(router.route(event, [
            action("too-few", "chat.command", config={"command": "!song", "minimum_arguments": 4}),
            action("too-many", "chat.command", config={"command": "!song", "maximum_arguments": 2}),
            action("wrong-position", "chat.command", config={
                "command": "!song", "argument_index": 0, "argument_equals": "Daft"}),
        ]), [])
        for config in (
            {"minimum_arguments": True}, {"maximum_arguments": 101},
            {"argument_index": -1, "argument_equals": "play"},
            {"argument_index": 0}, {"argument_equals": "play"},
            {"argument_index": 0, "argument_equals": ""},
            {"minimum_arguments": 4, "maximum_arguments": 2},
        ):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.command", config={"command": "!song", **config}),
            ]), [])

    def test_chat_command_argument_contains_filter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="command-arguments-1",
            data={"text": "!song play Daft Punk"},
        )
        self.assertEqual(len(router.route(event, [
            action("argument-match", "chat.command", config={
                "command": "!song", "arguments_contains": "DAFT"}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("argument-miss", "chat.command", config={
                "command": "!song", "arguments_contains": "Taylor"}),
        ]), [])
        empty_arguments_event = replace(
            event, delivery_id="command-empty-arguments", data={"text": "!song"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(empty_arguments_event, [
            action("empty-arguments", "chat.command", config={
                "command": "!song", "arguments_contains": "play"}),
        ]), [])
        for invalid in ("", None, 1, "x" * 501):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.command", config={
                    "command": "!song", "arguments_contains": invalid}),
            ]), [])

    def test_chat_message_exact_and_exclusion_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-exact-exclusion-1",
            data={"text": "Hello brave world!"},
        )
        self.assertEqual(len(router.route(event, [
            action("exact", "chat.message", config={"message_equals": "HELLO BRAVE WORLD!"}),
            action("safe", "chat.message", config={"message_not_contains": "spoiler"}),
            action("combined", "chat.message", config={
                "message_starts_with": "hello", "message_not_contains": "spoiler"}),
        ])), 3)
        self.assertEqual(router.route(event, [
            action("not-exact", "chat.message", config={"message_equals": "hello"}),
            action("excluded", "chat.message", config={"message_not_contains": "BRAVE"}),
        ]), [])
        for key, value in (("message_equals", ""), ("message_not_contains", "x" * 501),
                           ("message_equals", None)):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={key: value}),
            ]), [])
        for key in ("message_contains", "message_starts_with", "message_ends_with",
                    "message_equals", "message_not_contains"):
            for value in (None, 42, ""):
                with self.subTest(key=key, value=value):
                    self.assertEqual(router.route(event, [
                        action("invalid-type", "chat.message", config={key: value}),
                    ]), [])

    def test_chat_message_prefix_and_suffix_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-prefix-suffix-1",
            data={"text": "Hello brave world!"},
        )
        self.assertEqual(len(router.route(event, [
            action("prefix", "chat.message", config={"message_starts_with": "HELLO"}),
            action("suffix", "chat.message", config={"message_ends_with": "WORLD!"}),
            action("combined", "chat.message", config={
                "message_starts_with": "hello", "message_ends_with": "world!"}),
        ])), 3)
        self.assertEqual(router.route(event, [
            action("wrong-prefix", "chat.message", config={"message_starts_with": "brave"}),
            action("wrong-suffix", "chat.message", config={"message_ends_with": "hello"}),
        ]), [])
        for key, value in (("message_starts_with", ""), ("message_ends_with", "x" * 501),
                           ("message_starts_with", 1)):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={key: value}),
            ]), [])

    def test_chat_message_length_and_word_count_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-length-words-1",
            data={"text": "hello   brave world"},
        )
        self.assertEqual(len(router.route(event, [
            action("length-range", "chat.message", config={"minimum_length": 19, "maximum_length": 19}),
            action("word-range", "chat.message", config={"minimum_words": 3, "maximum_words": 3}),
            action("combined", "chat.message", config={"minimum_length": 10, "maximum_length": 30, "minimum_words": 2, "maximum_words": 4}),
        ])), 3)
        self.assertEqual(router.route(event, [
            action("too-short", "chat.message", config={"minimum_length": 20}),
            action("too-long", "chat.message", config={"maximum_length": 18}),
            action("too-few-words", "chat.message", config={"minimum_words": 4}),
            action("too-many-words", "chat.message", config={"maximum_words": 2}),
        ]), [])
        for key, invalid in (("minimum_length", True), ("maximum_length", -1),
                             ("minimum_length", 4097), ("minimum_words", "3"),
                             ("maximum_words", 2049)):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={key: invalid}),
            ]), [])
        for config in ({"minimum_length": 20, "maximum_length": 10},
                       {"minimum_words": 4, "maximum_words": 2}):
            self.assertEqual(router.route(event, [action("reversed", "chat.message", config=config)]), [])
        missing = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-length-missing",
            data={},
        )
        self.assertEqual(router.route(missing, [
            action("requires-text", "chat.message", config={"minimum_length": 1}),
        ]), [])

    def test_chat_role_exclusions_filter_messages_and_commands(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-role-exclusion-1",
            data={"text": "!hello", "roles": ["subscriber"], "user_id": "200", "broadcaster_user_id": "100"},
        )
        self.assertEqual(len(router.route(event, [
            action("non-mod", "chat.message", config={"excluded_roles": ["moderator"]}),
            action("non-vip", "chat.command", config={"command": "!hello", "excluded_roles": ["vip"]}),
        ])), 2)
        self.assertEqual(router.route(event, [
            action("exclude-subscriber", "chat.message", config={"excluded_roles": ["subscriber"]}),
            action("exclude-subscriber-command", "chat.command", config={"command": "!hello", "excluded_roles": ["subscriber"]}),
        ]), [])
        self.assertEqual(len(router.route(event, [
            action("both-filters", "chat.message", config={"required_roles": ["subscriber"], "excluded_roles": ["moderator"]}),
        ])), 1)
        for invalid in ([], ["unknown"], ["vip", "vip"], ["moderator", 1]):
            self.assertEqual(router.route(event, [action("invalid", "chat.message", config={"excluded_roles": invalid})]), [])
        missing = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-role-exclusion-missing",
            data={"text": "hello"},
        )
        self.assertEqual(router.route(missing, [
            action("unknown-roles", "chat.message", config={"excluded_roles": ["moderator"]}),
        ]), [])

    def test_twitch_founder_badge_satisfies_subscriber_role_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="founder-role-filter",
            data={"text": "hello", "roles": ["founder"], "user_id": "200", "broadcaster_user_id": "100"},
        )
        router = NativeActionTriggerRouter()
        matches = router.route(event, [
            action("subscriber", "chat.message", config={"required_roles": ["subscriber"]}),
            action("founder", "chat.message", config={"required_roles": ["founder"]}),
            action("not-viewer", "chat.message", config={"excluded_roles": ["viewer"]}),
        ])
        self.assertEqual({match[0] for match in matches}, {"subscriber", "founder", "not-viewer"})

    def test_valid_unbadged_chatter_matches_viewer_role_filter(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="viewer-role-filter",
            data={
                "text": "hello", "roles": [], "user_id": "200",
                "broadcaster_user_id": "100",
            },
        )
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [
            action("viewer", "chat.message", config={"required_roles": ["viewer"]}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("not-viewer", "chat.message", config={"excluded_roles": ["viewer"]}),
        ]), [])

    def test_missing_twitch_identity_is_not_inferred_as_viewer(self):
        for data, channel_id in (
            ({"text": "hello", "roles": []}, "100"),
            ({"text": "hello", "roles": [], "user_id": "200",
              "broadcaster_user_id": "999"}, "100"),
            ({"text": "hello", "roles": [], "user_id": "invalid",
              "broadcaster_user_id": "100"}, "100"),
        ):
            with self.subTest(data=data):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id=channel_id, actor_id="200",
                    occurred_at="2026-12-26T12:00:00Z",
                    delivery_id=f"unknown-viewer-{len(str(data))}",
                    data=data,
                )
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action("requires-viewer", "chat.message",
                           config={"required_roles": ["viewer"]}),
                ]), [])
                self.assertEqual(router.route(event, [
                    action("excludes-viewer", "chat.message",
                           config={"excluded_roles": ["viewer"]}),
                ]), [])

    def test_chat_command_required_roles_use_authoritative_twitch_roles(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="command-roles-1",
            data={
                "text": "!hello", "roles": ["vip"],
                "user_id": "200", "broadcaster_user_id": "100",
            },
        )
        self.assertEqual(len(router.route(event, [
            action("vip-command", "chat.command",
                   config={"command": "!hello", "required_roles": ["vip"]}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("mod-command", "chat.command",
                   config={"command": "!hello", "required_roles": ["moderator"]}),
        ]), [])

    def test_ordinary_twitch_viewer_gets_viewer_role_not_subscriber(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="ordinary-viewer-role",
            data={
                "message": "hello", "user_id": "200",
                "broadcaster_user_id": "100", "roles": [],
            },
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("ordinary-viewer", "chat.message"),
        ])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].arguments.snapshot()["role"], 0)

    def test_malformed_or_missing_chat_badges_do_not_grant_viewer_role(self):
        for roles in (None, "moderator", ["unknown"], ["vip", "vip"],
                      ["moderator", 1], [{"role": "moderator"}], ["moderator"] * 17):
            with self.subTest(roles=roles):
                data = {
                    "message": "hello", "user_id": "200",
                    "broadcaster_user_id": "100",
                }
                if roles is not None:
                    data["roles"] = roles
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id=f"malformed-chat-badges-{str(roles)}", data=data,
                )
                matches = NativeActionTriggerRouter().route(event, [
                    action("malformed-badges", "chat.message"),
                ])
                self.assertEqual(len(matches), 1)
                self.assertNotIn("role", matches[0][1].arguments.snapshot())

    def test_role_filter_rejects_malformed_or_oversized_badge_lists(self):
        router = NativeActionTriggerRouter()
        for roles in ("moderator", ["moderator", "moderator"],
                      ["moderator"] * 17, ["moderator", 1], [{"role": "moderator"}]):
            with self.subTest(roles=roles):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="100", actor_id="200",
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id=f"badges-filter-{str(roles)}",
                    data={
                        "text": "hello", "roles": roles, "user_id": "200",
                        "broadcaster_user_id": "100",
                    },
                )
                self.assertEqual(router.route(event, [
                    action("requires-viewer", "chat.message",
                           config={"required_roles": ["viewer"]}),
                ]), [])

    def test_twitch_founder_receives_subscriber_numeric_role_level(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="founder-numeric-role",
            data={
                "message": "hello", "user_id": "200",
                "broadcaster_user_id": "100", "roles": ["founder"],
            },
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("founder-role", "chat.message"),
        ])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].arguments.snapshot()["role"], 1)

    def test_twitch_chat_payload_user_must_match_normalized_actor_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="999",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="chat-actor-mismatch",
            data={
                "text": "hello", "roles": ["moderator"], "user_id": "200",
                "broadcaster_user_id": "100",
            },
        )
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(event, [
            action("requires-moderator", "chat.message",
                   config={"required_roles": ["moderator"]}),
        ]), [])
        matches = router.route(event, [action("ordinary-chat", "chat.message")])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertNotIn("role", arguments)
        self.assertNotIn("userId", arguments)
        self.assertNotIn("user", arguments)

    def test_elevated_twitch_roles_are_rejected_without_valid_channel_identity(self):
        for data in (
            {"text": "hello", "roles": ["moderator"], "user_id": "200"},
            {"text": "hello", "roles": ["moderator"], "user_id": "200",
             "broadcaster_user_id": "999"},
            {"text": "hello", "roles": ["moderator"], "user_id": "invalid",
             "broadcaster_user_id": "100"},
        ):
            with self.subTest(data=data):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="100", actor_id="200",
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id=f"untrusted-role-{len(str(data))}", data=data,
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("requires-moderator", "chat.message",
                           config={"required_roles": ["moderator"]}),
                ]), [])

    def test_chat_message_broadcaster_filter_matches_authenticated_channel_only(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="chat-broadcaster-filter",
            data={"text": "hello", "user_id": "200", "broadcaster_user_id": "100"},
        )
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("correct-channel", "chat.message",
                   config={"broadcaster_user_id": "100"}),
        ])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("wrong-channel", "chat.message",
                   config={"broadcaster_user_id": "999"}),
        ]), [])

    def test_broadcaster_badge_is_not_granted_to_another_chatter(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="false-broadcaster-badge",
            data={
                "text": "hello", "roles": ["broadcaster"],
                "user_id": "200", "broadcaster_user_id": "100",
            },
        )
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("requires-broadcaster", "chat.message",
                   config={"required_roles": ["broadcaster"]}),
        ]), [])
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("ordinary-viewer", "chat.message",
                   config={"required_roles": ["viewer"]}),
        ])), 1)

    def test_chat_message_required_roles_match_authoritative_twitch_roles(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-roles-1",
            data={"text": "hello", "roles": ["moderator", "subscriber"], "user_id": "200", "broadcaster_user_id": "100"},
        )
        self.assertEqual(len(router.route(event, [
            action("moderator", "chat.message", config={"required_roles": ["moderator"]}),
            action("both", "chat.message", config={"required_roles": ["moderator", "subscriber"]}),
            action("vip", "chat.message", config={"required_roles": ["vip"]}),
        ])), 2)
        for invalid in ([], ["unknown"], ["vip", "vip"], ["moderator", 1],
                        ["broadcaster", "moderator", "vip", "subscriber", "founder", "extra"]):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={"required_roles": invalid}),
            ]), [])
        missing = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-roles-missing",
            data={"text": "hello"},
        )
        self.assertEqual(router.route(missing, [
            action("requires-moderator", "chat.message",
                   config={"required_roles": ["moderator"]}),
        ]), [])
        malformed = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="chat-roles-malformed",
            data={"text": "hello", "roles": "moderator"},
        )
        self.assertEqual(router.route(malformed, [
            action("requires-moderator", "chat.message",
                   config={"required_roles": ["moderator"]}),
        ]), [])

    def test_chat_message_first_message_filter_requires_authoritative_boolean(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="first-message-1",
            data={"text": "hello", "first_message": True},
        )
        self.assertEqual(len(router.route(event, [
            action("first", "chat.message", config={"first_message": True}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("not-first", "chat.message", config={"first_message": False}),
        ]), [])
        missing = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="first-message-missing",
            data={"text": "hello"},
        )
        self.assertEqual(router.route(missing, [
            action("unknown", "chat.message", config={"first_message": True}),
        ]), [])
        for invalid in ("true", 1, None):
            self.assertEqual(router.route(event, [
                action("invalid", "chat.message", config={"first_message": invalid}),
            ]), [])

    def test_twitch_follow_rejects_non_ascii_decimal_identity_ids(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="１２３４５", actor_id="６７８９",
            occurred_at="2026-12-26T12:00:00Z", delivery_id="unicode-follow-identity",
            data={
                "broadcaster_user_id": "１２３４５",
                "broadcaster_user_name": "Broadcaster",
                "broadcaster_user_login": "broadcaster",
                "user_id": "６７８９",
                "user_name": "Viewer",
                "user_login": "viewer",
            },
        )
        # Twitch user IDs are ASCII decimal identifiers. Invalid provider
        # identity makes the follow event ineligible for native action routing.
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("follow", "channel.follow"),
        ]), [])

    def test_obs_event_property_filters_preserve_json_scalar_types(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="obs", platform="obs", event_type="obs.event",
            channel_id=None, actor_id=None, occurred_at="2026-12-26T12:00:00Z",
            delivery_id="obs-typed-property",
            data={"event_name": "InputVolumeChanged",
                  "obs_event": {"muted": True, "volume": 1, "label": "Mic"}},
        )
        for expected, should_match in (
            (True, True), (1, False), (False, False),
            (1.0, False), ("true", False), (None, False),
        ):
            matches = router.route(event, [
                action("obs-filter", "obs.event", config={
                    "event_name": "InputVolumeChanged",
                    "event_property": "muted",
                    "event_value": expected,
                }),
            ])
            self.assertEqual(bool(matches), should_match, repr(expected))

        self.assertEqual(len(router.route(event, [
            action("label", "obs.event", config={
                "event_name": "InputVolumeChanged",
                "event_property": "label",
                "event_value": "Mic",
            }),
        ])), 1)
        numeric_event = NormalizedEvent(
            provider="obs", platform="obs", event_type="obs.event",
            channel_id=None, actor_id=None, occurred_at=None,
            delivery_id="obs-numeric-property",
            data={"event_name": "InputVolumeChanged", "obs_event": {"volume": 1}},
        )
        self.assertEqual(len(router.route(numeric_event, [
            action("numeric", "obs.event", config={
                "event_name": "InputVolumeChanged",
                "event_property": "volume",
                "event_value": 1,
            }),
        ])), 1)
        for invalid in ([1], {"nested": True}, float("inf"), 2 ** 60):
            self.assertEqual(router.route(event, [
                action("invalid", "obs.event", config={
                    "event_name": "InputVolumeChanged",
                    "event_property": "muted",
                    "event_value": invalid,
                }),
            ]), [])

        for invalid_path in ("ｍuted", "muted.value\n", "a..b", "x" * 65):
            self.assertEqual(router.route(event, [
                action("invalid-path", "obs.event", config={
                    "event_name": "InputVolumeChanged",
                    "event_property": invalid_path,
                    "event_value": True,
                }),
            ]), [])

        # NormalizedEvent rejects invalid Unicode in provider data before
        # routing. Exercise malformed configured identifiers against a valid
        # event so this test reaches the router's own fail-closed validation.
        for invalid_name in ("InputVolumeChanged\n", "x" * 257, "bad" + chr(0xD800)):
            self.assertEqual(router.route(event, [
                action("invalid-name", "obs.event", config={
                    "event_name": invalid_name,
                }),
            ]), [])

    def test_routed_context_includes_account_id_for_membership_group_conditions(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:00:00Z", delivery_id="delivery-membership-context",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "followed_at": "2026-12-23T12:00:00Z"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("membership", "channel.follow"),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["account_id"], "100")
        self.assertEqual(arguments["actor_id"], "200")

    def test_twitch_channel_scope_supplies_account_identity_for_membership_conditions(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id=None, actor_id="200",
            occurred_at="2026-12-23T12:00:00Z", delivery_id="delivery-account-fallback",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "followed_at": "2026-12-23T12:00:00Z"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("membership", "channel.follow"),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["account_id"], "100")

    def test_routes_enabled_matching_actions_once_and_includes_event_arguments(self):
        router = NativeActionTriggerRouter()
        matches = router.route(self.event(), [
            action("match", "chat.message"),
            action("wrong", "channel.follow"),
            action("disabled", "chat.message", enabled=False),
            action("trigger-off", "chat.message", trigger_enabled=False),
        ])
        self.assertEqual([item[0] for item in matches], ["match"])
        context = matches[0][1]
        self.assertEqual(context.lookup("event_type").value, "channel.chat.message")
        self.assertEqual(context.lookup("platform").value, "twitch")
        routed_event = context.lookup("event").value
        self.assertEqual(routed_event["text"], "hello there")
        self.assertEqual(routed_event["actor_id"], "actor-1")
        self.assertEqual(routed_event["broadcaster_id"], "100")
        self.assertIn("meta", routed_event)
        self.assertEqual(routed_event["meta"]["event_type"], "channel.chat.message")
        self.assertEqual(routed_event["meta"]["channel_id"], "100")
        self.assertEqual(context.lookup("account_id").value, "100")

    def test_event_context_actor_id_is_canonical_and_preserves_null(self):
        router = NativeActionTriggerRouter()
        for actor_id, payload_actor in (("canonical-actor", "spoofed-actor"), (None, "stale-actor")):
            with self.subTest(actor_id=actor_id):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="100", account_id="100", actor_id=actor_id,
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id=f"actor-context-{actor_id}",
                    data={"text": "hello", "actor_id": payload_actor},
                )
                matches = router.route(event, [action("chat", "chat.message")])
                self.assertEqual(len(matches), 1)
                arguments = matches[0][1].arguments.snapshot()
                self.assertEqual(arguments["actor_id"], actor_id)
                self.assertEqual(arguments["event"]["actor_id"], actor_id)
                if actor_id is None:
                    self.assertIsNone(arguments["actor_identity"])
                    self.assertIsNone(arguments["event"]["actor_identity"])
                    self.assertIsNone(arguments["event_meta"]["actor_identity"])
                else:
                    identity = arguments["actor_identity"]
                    self.assertEqual(identity["actor_id"], actor_id)
                    self.assertEqual(identity["account_id"], "100")
                    self.assertEqual(arguments["event"]["actor_identity"], identity)
                    self.assertEqual(arguments["event_meta"]["actor_identity"], identity)

    def test_explicit_account_identity_is_available_to_action_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="account-1", actor_id="actor-1",
            occurred_at=None, delivery_id="delivery-account",
            data={
                "text": "hello", "broadcaster_user_id": "100",
                "broadcaster_user_login": "channel_login",
                "broadcaster_user_name": "Channel Name",
            },
        )
        matches = NativeActionTriggerRouter().route(event, [action("account", "chat.message")])
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["account_id"], "account-1")
        self.assertEqual(arguments["broadcaster_id"], "100")
        self.assertEqual(arguments["broadcaster_login"], "channel_login")
        self.assertEqual(arguments["broadcaster_name"], "Channel Name")
        identity = arguments["actor_identity"]
        self.assertEqual(identity["provider"], "twitch")
        self.assertEqual(identity["account_id"], "account-1")
        self.assertEqual(identity["actor_id"], "actor-1")
        self.assertEqual(arguments["event"]["actor_identity"], identity)
        self.assertEqual(arguments["event_meta"]["actor_identity"], identity)
        self.assertEqual(arguments["event"]["broadcaster_id"], "100")
        self.assertEqual(arguments["event"]["broadcaster_login"], "channel_login")
        self.assertEqual(arguments["event"]["broadcaster_name"], "Channel Name")
        self.assertEqual(arguments["event_meta"]["broadcaster_login"], "channel_login")
        self.assertEqual(arguments["event_meta"]["broadcaster_name"], "Channel Name")

    def test_broadcaster_names_are_not_trusted_when_payload_id_disagrees(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="account-1", actor_id="actor-1",
            occurred_at=None, delivery_id="delivery-spoofed-broadcaster",
            data={
                "text": "hello", "broadcaster_user_id": "999",
                "broadcaster_user_login": "impostor",
                "broadcaster_user_name": "Impostor",
            },
        )
        matches = NativeActionTriggerRouter().route(event, [action("account", "chat.message")])
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["broadcaster_id"], "100")
        self.assertIsNone(arguments["broadcaster_login"])
        self.assertIsNone(arguments["broadcaster_name"])
        self.assertIsNone(arguments["event"]["broadcaster_login"])
        self.assertIsNone(arguments["event"]["broadcaster_name"])
        self.assertIsNone(arguments["event_meta"]["broadcaster_login"])
        self.assertIsNone(arguments["event_meta"]["broadcaster_name"])

    def test_unmatched_delivery_does_not_consume_deduplication_identity(self):
        router = NativeActionTriggerRouter()
        event = self.event(delivery_id="retry-after-definition-change", account_id="100")
        self.assertEqual(router.route(event, [action("disabled", "chat.message", enabled=False)]), [])
        self.assertEqual(len(router._seen), 0)
        self.assertEqual(
            [item[0] for item in router.route(event, [action("enabled", "chat.message")])],
            ["enabled"],
        )

    def test_malformed_snapshot_does_not_consume_deduplication_identity(self):
        router = NativeActionTriggerRouter()
        event = self.event(delivery_id="retry-after-malformed-snapshot", account_id="100")
        malformed = [{"id": "bad", "enabled": True, "options": "invalid",
                      "triggers": [{"type": "chat.message", "enabled": True, "config": {}}]}]
        self.assertEqual(router.route(event, malformed), [])
        self.assertEqual(len(router._seen), 0)
        self.assertEqual(len(router.route(event, [action("valid", "chat.message")])), 1)

    def test_provider_delivery_identity_deduplicates_but_missing_identity_does_not(self):
        router = NativeActionTriggerRouter()
        definition = [action("match", "chat.message")]
        event = self.event(account_id="100")
        self.assertEqual(len(router.route(event, definition)), 1)
        self.assertEqual(router.route(event, definition), [])
        no_id = self.event(delivery_id=None)
        self.assertEqual(len(router.route(no_id, definition)), 1)
        self.assertEqual(len(router.route(no_id, definition)), 1)

    def test_exact_channel_actor_platform_and_message_filters(self):
        router = NativeActionTriggerRouter()
        definition = [action("filtered", "chat.message", config={
            "platform": "twitch", "channel_id": "100",
            "actor_id": "actor-1", "message_contains": "HELLO",
        })]
        self.assertEqual(len(router.route(self.event(), definition)), 1)
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(self.event(text="different"), definition), [])

    def test_reward_redemption_filters_match_exact_reward_status_cost_and_input(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-23T12:20:00Z", delivery_id="reward-delivery",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster", "user_id": "234567890",
                  "user_login": "viewer_login", "user_name": "Viewer",
                  "redemption_id": "redemption-123", "status": "unfulfilled",
                  "redeemed_at": "2026-12-23T12:20:00Z", "user_input": "Hello world",
                  "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250}},
        )
        definition = [action("match", "channel.reward_redemption", config={
            "reward_id": "12345", "redemption_id": "redemption-123",
            "reward_title": "VIP", "status": "unfulfilled", "user_name": "viewer",
            "minimum_cost": 100, "maximum_cost": 300, "user_input_contains": "HELLO",
            "user_input_starts_with": "HELLO", "user_input_ends_with": "WORLD",
        })]
        self.assertEqual([item[0] for item in router.route(event, definition)], ["match"])
        fulfilled_event = replace(event, data={**event.data, "status": "fulfilled"})
        fulfilled_definition = [action("fulfilled", "channel.reward_redemption", config={
            "status": "fulfilled",
        })]
        self.assertEqual(
            [item[0] for item in router.route(fulfilled_event, fulfilled_definition)],
            ["fulfilled"],
        )
        for status in ("canceled", "unknown"):
            non_new_redemption = replace(event, data={**event.data, "status": status})
            self.assertEqual(
                router.route(non_new_redemption, [
                    action("non-new", "channel.reward_redemption"),
                ]),
                [],
            )
        for config in (
            {"reward_id": "other"},
            {"redemption_id": "another-redemption"},
            {"redemption_id": None},
            {"reward_title": "Other"},
            {"status": "fulfilled"},
            {"user_name": "Other"},
            {"user_name": None},
            {"minimum_cost": 251},
            {"maximum_cost": 249},
            {"user_input_contains": "missing"},
            {"user_input_equals": "hello"},
            {"user_input_starts_with": "missing"},
            {"user_input_ends_with": "missing"},
            {"unsupported": True},
        ):
            router = NativeActionTriggerRouter()
            self.assertEqual(router.route(event, [action("no-match", "channel.reward_redemption", config=config)]), [])

    def test_reward_redemption_rejects_ids_and_input_outside_eventsub_bounds(self):
        router = NativeActionTriggerRouter()
        base = {
            "broadcaster_user_id": "123456789", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "user_id": "234567890",
            "user_login": "viewer_login", "user_name": "Viewer",
            "redemption_id": "redemption-123", "status": "unfulfilled",
            "redeemed_at": "2026-12-23T12:20:00Z", "user_input": "x" * 500,
            "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250},
        }
        valid = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-23T12:20:00Z", delivery_id="reward-bounds-valid",
            data=base,
        )
        self.assertEqual(len(router.route(valid, [action("valid", "channel.reward_redemption")])), 1)
        invalid_cases = (
            {"user_input": "x" * 501},
            {"redemption_id": "r" * 65},
            {"reward": {"id": "x123", "title": "VIP", "prompt": "", "cost": 250}},
            {"reward": {"id": "1" * 65, "title": "VIP", "prompt": "", "cost": 250}},
        )
        for index, override in enumerate(invalid_cases):
            data = {**base, **override}
            if "reward" in override:
                data["reward"] = override["reward"]
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.reward_redemption",
                channel_id="123456789", account_id="123456789", actor_id="234567890",
                occurred_at="2026-12-23T12:20:00Z", delivery_id=f"reward-bounds-{index}",
                data=data,
            )
            with self.subTest(override=override):
                self.assertEqual(router.route(event, [action("invalid", "channel.reward_redemption")]), [])

    def test_reward_redemption_exact_id_filter_requires_matching_event_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:20:00Z", delivery_id="reward-exact-id",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster", "user_id": "234567890",
                  "user_login": "viewer_login", "user_name": "Viewer",
                  "redemption_id": "redemption-123", "status": "unfulfilled",
                  "redeemed_at": "2026-12-23T12:20:00Z", "user_input": "",
                  "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250}},
        )
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("match", "channel.reward_redemption",
                   config={"redemption_id": "redemption-123"})
        ])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("mismatch", "channel.reward_redemption",
                   config={"redemption_id": "redemption-456"})
        ]), [])
        missing_identity = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", actor_id="actor-1",
            occurred_at="2026-12-27T12:20:00Z", delivery_id="reward-no-id",
            data={"status": "unfulfilled",
                  "reward": {"id": "12345", "title": "VIP", "cost": 250}},
        )
        self.assertEqual(NativeActionTriggerRouter().route(missing_identity, [
            action("missing", "channel.reward_redemption",
                   config={"redemption_id": "redemption-123"})
        ]), [])

    def test_reward_redemption_filters_match_exact_redeemer_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="123456789",
            occurred_at="2026-12-23T12:20:00Z", delivery_id="reward-user-filter",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster", "user_id": "123456789",
                  "user_login": "viewer_login", "user_name": "Viewer Display",
                  "redemption_id": "redemption-123", "status": "unfulfilled",
                  "redeemed_at": "2026-12-23T12:20:00Z", "user_input": "",
                  "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250}},
        )
        for field, value in (("user_id", "123456789"),
                             ("user_login", "viewer_login"),
                             ("user_name", "Viewer Display")):
            with self.subTest(field=field):
                matching_event = replace(event, delivery_id=f"reward-user-match-{field}")
                mismatch_event = replace(event, delivery_id=f"reward-user-mismatch-{field}")
                malformed_event = replace(event, delivery_id=f"reward-user-malformed-{field}")
                self.assertEqual(len(router.route(matching_event, [
                    action("match", "channel.reward_redemption", config={field: value})
                ])), 1)
                self.assertEqual(router.route(mismatch_event, [
                    action("mismatch", "channel.reward_redemption", config={field: "someone-else"})
                ]), [])
                self.assertEqual(router.route(malformed_event, [
                    action("malformed", "channel.reward_redemption", config={field: None})
                ]), [])
        for config in ({"user_id": "viewer-1"}, {"user_login": "bad login"},
                       {"user_id": "987654321"}, {"user_login": "different_login"}):
            self.assertEqual(router.route(event, [
                action("identity-mismatch", "channel.reward_redemption", config=config)
            ]), [])

    def test_reward_redemption_routes_source_backed_page_variables(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="123456", account_id="123456", actor_id="234567",
            occurred_at="2026-12-23T12:20:00Z", delivery_id="reward-variable-delivery",
            data={
                "broadcaster_user_id": "123456",
                "broadcaster_user_login": "channel_login",
                "broadcaster_user_name": "Channel Display",
                "user_id": "234567", "user_login": "viewer_login",
                "user_name": "Viewer Display", "redemption_id": "redeem-1",
                "status": "unfulfilled", "redeemed_at": "2026-12-23T12:20:00Z", "user_input": "hello",
                "reward": {"id": "12345", "title": "VIP", "prompt": "Choose",
                           "cost": 250},
            },
        )
        matches = router.route(event, [action("reward", "channel.reward_redemption")])
        self.assertEqual(len(matches), 1)
        context = matches[0][1]
        self.assertEqual(context.lookup("provider").value, "twitch")
        self.assertEqual(context.lookup("platform").value, "twitch")
        self.assertEqual(context.lookup("account_id").value, "123456")
        self.assertEqual(context.lookup("channel_id").value, "123456")
        expected = {
            "rewardId": "12345", "rewardName": "VIP", "rewardTitle": "VIP",
            "reward_title": "VIP", "rewardPrompt": "Choose", "reward_prompt": "Choose",
            "rewardCost": 250, "reward_cost": 250, "redemptionId": "redeem-1",
            "reward_id": "12345", "twitchRewardId": "12345",
            "redemption_id": "redeem-1", "twitchRedemptionId": "redeem-1",
            "redemptionStatus": "unfulfilled", "redemption_status": "unfulfilled",
            "twitchRedemptionStatus": "unfulfilled",
            "redemptionCost": 250, "redemption_cost": 250,
            "twitchRedemptionCost": 250, "userInput": "hello",
            "user_input": "hello", "twitchRedemptionUserInput": "hello",
            "rewardStatus": "unfulfilled", "rawInput": "hello",
            "broadcastUser": "Channel Display", "broadcastUserName": "channel_login",
            "broadcastUserId": "123456", "broadcaster_user_name": "Channel Display",
            "broadcaster_user_login": "channel_login", "broadcaster_user_id": "123456",
            "user": "Viewer Display", "userName": "viewer_login", "userId": "234567",
            "user_name": "Viewer Display", "user_login": "viewer_login",
            "user_id": "234567", "userType": "twitch",
        }
        for key, value in expected.items():
            self.assertEqual(context.lookup(key).value, value)
        # EventSub does not carry Streamer.bot's historical redemption counters
        # or the reward configuration needed for these additional page fields.
        for key in ("counter", "userCounter", "skipsQueue", "requiresUserInput",
                    "maxPerStream", "maxPerUserPerStream", "globalCooldown",
                    "backgroundColor", "rawInputEscaped", "rawInputUrlEncoded"):
            self.assertIsNone(context.lookup(key).value)

    def test_chat_command_matches_exact_first_token_case_insensitively_by_default(self):
        definition = [action("command", "chat.command", config={"command": "!hello"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(
            self.event(text="!HELLO Ada"), definition)), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            self.event(text="!helloworld Ada"), definition), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            self.event(text="hello"), definition), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            self.event(text="!hello", event_type="channel.chat.message"),
            [action("sensitive", "chat.command", config={
                "command": "!Hello", "case_sensitive": True,
            })]), [])

    def test_chat_command_rejects_malformed_case_and_command_filters(self):
        event = self.event(text="!hello world")
        invalid_configs = (
            {"command": "!hello", "case_sensitive": "false"},
            {"command": "!hello", "case_sensitive": 0},
            {"command": ""},
            {"command": " !hello"},
            {"command": "!hello "},
            {"command": "!hello world"},
        )
        for index, config in enumerate(invalid_configs):
            with self.subTest(config=config):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action(f"invalid-{index}", "chat.command", config=config)
                ]), [])
                self.assertEqual(len(router._seen), 0)

    def test_chat_command_uses_native_twitch_command_prefix_and_name_grammar(self):
        router = NativeActionTriggerRouter()
        for invalid_command in ("hello", "!hello world", "!hello!", "!" , "!" + "a" * 121,
                               "éhello", " !hello", "!he llo"):
            with self.subTest(command=invalid_command):
                self.assertEqual(router.route(self.event(text="!hello"), [
                    action("invalid-definition", "chat.command", config={"command": invalid_command})
                ]), [])
        definition = [action("command", "chat.command", config={"command": "!hello"})]
        for invalid_message in ("hello", "!hello!", "!hello.world", "!!hello", "!hello/"):
            with self.subTest(message=invalid_message):
                self.assertEqual(router.route(
                    self.event(text=invalid_message, delivery_id="invalid-" + invalid_message),
                    definition,
                ), [])
        self.assertEqual(len(router.route(
            self.event(text="!HELLO Ada", delivery_id="valid-native-command"), definition
        )), 1)


    def test_chat_command_supports_multiple_aliases_and_preserves_legacy_command(self):
        router = NativeActionTriggerRouter()
        event = self.event(text="!summon Ada", delivery_id="command-alias-match")
        self.assertEqual(len(router.route(event, [
            action("aliases", "chat.command", config={"commands": ["!hello", "!summon"]}),
        ])), 1)
        self.assertEqual(len(router.route(
            self.event(text="!HELLO Ada", delivery_id="command-alias-casefold"),
            [action("aliases", "chat.command", config={"commands": ["!hello", "!summon"]})],
        )), 1)
        self.assertEqual(router.route(
            self.event(text="!HELLO Ada", delivery_id="command-alias-sensitive"),
            [action("aliases", "chat.command", config={
                "commands": ["!hello", "!summon"], "case_sensitive": True,
            })],
        ), [])
        self.assertEqual(len(router.route(
            self.event(text="!Hello Ada", delivery_id="legacy-command-still-works"),
            [action("legacy", "chat.command", config={"command": "!Hello"})],
        )), 1)
        self.assertEqual(len(router.route(
            self.event(text="!summon Ada", delivery_id="alias-with-argument-filter"),
            [action("alias-filtered", "chat.command", config={
                "commands": ["!hello", "!summon"], "minimum_arguments": 1,
                "argument_index": 0, "argument_equals": "Ada",
            })],
        )), 1)

    def test_chat_command_aliases_reject_ambiguous_or_malformed_definitions(self):
        invalid_configs = (
            {"commands": []},
            {"commands": ["!hello", "!hello"]},
            {"commands": ["!hello", "!HELLO"]},
            {"commands": ["!hello", "world"]},
            {"commands": ["!hello", "!bad!"]},
            {"commands": ["!hello"] * 26},
            {"command": "!hello", "commands": ["!hi"]},
            {"commands": "!hello"},
        )
        for index, config in enumerate(invalid_configs):
            with self.subTest(config=config):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(
                    self.event(text="!hello Ada", delivery_id=f"invalid-alias-{index}"),
                    [action("invalid-alias", "chat.command", config=config)],
                ), [])
                self.assertEqual(len(router._seen), 0)


    def test_chat_command_supports_configurable_punctuation_prefixes(self):
        router = NativeActionTriggerRouter()
        definition = [action("custom-prefix", "chat.command", config={"command": "?song"})]
        matched = router.route(
            self.event(text="?song play Daft Punk", delivery_id="custom-prefix-match"),
            definition,
        )
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0][1].lookup("command").value, "?song")
        self.assertEqual(matched[0][1].lookup("commandName").value, "song")
        self.assertEqual(matched[0][1].lookup("arguments").value, "play Daft Punk")
        self.assertEqual(matched[0][1].lookup("argumentCount").value, 3)
        self.assertEqual(router.route(
            self.event(text="!song play Daft Punk", delivery_id="custom-prefix-mismatch"),
            definition,
        ), [])
        self.assertEqual(router.route(
            self.event(text="??song play Daft Punk", delivery_id="custom-prefix-too-long"),
            definition,
        ), [])
        chat_only = router.route(
            self.event(text="?song play Daft Punk", delivery_id="custom-prefix-chat-only"),
            [action("chat-only", "chat.message", config={"message_starts_with": "?"})],
        )
        self.assertEqual(len(chat_only), 1)
        self.assertIsNone(chat_only[0][1].lookup("commandName").value)

    def test_chat_command_supports_exact_prefix_and_suffix_argument_filters(self):
        router = NativeActionTriggerRouter()
        definition = [
            action("exact", "chat.command", config={"command": "!song", "arguments_equals": "play daft punk"}),
            action("prefix", "chat.command", config={"command": "!song", "arguments_starts_with": "PLAY"}),
            action("suffix", "chat.command", config={"command": "!song", "arguments_ends_with": "PUNK"}),
            action("combined", "chat.command", config={"commands": ["!song", "!music"],
                "arguments_starts_with": "play", "arguments_ends_with": "punk", "minimum_arguments": 2}),
        ]
        event = self.event(text="!song play Daft Punk", delivery_id="argument-text-filters")
        self.assertEqual([item[0] for item in router.route(event, definition)],
                         ["exact", "prefix", "suffix", "combined"])
        self.assertEqual(router.route(self.event(text="!song pause Daft Punk",
            delivery_id="argument-exact-miss"), [definition[0]]), [])
        self.assertEqual(router.route(self.event(text="!song play Daft",
            delivery_id="argument-suffix-miss"), [definition[2]]), [])

    def test_chat_command_argument_text_filters_reject_invalid_values(self):
        for index, value in enumerate((None, "", 42, "x" * 501)):
            for field in ("arguments_contains", "arguments_equals",
                          "arguments_starts_with", "arguments_ends_with"):
                with self.subTest(field=field, value=repr(value)):
                    router = NativeActionTriggerRouter()
                    self.assertEqual(router.route(self.event(text="!song play",
                        delivery_id=f"bad-arg-filter-{index}-{field}"), [
                            action("invalid", "chat.command", config={"command": "!song", field: value})
                        ]), [])
                    self.assertEqual(len(router._seen), 0)

    def test_chat_command_case_sensitive_and_message_filters_coexist(self):
        event = self.event(text="!Hello world")
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [
            action("match", "chat.command", config={
                "command": "!Hello", "case_sensitive": True,
                "platform": "twitch", "actor_id": "actor-1",
            })
        ])), 1)
        self.assertEqual(router.route(self.event(text="!hello world"), [
            action("case-miss", "chat.command", config={
                "command": "!Hello", "case_sensitive": True,
            })
        ]), [])
        self.assertEqual(len(router.route(self.event(text="Hello there"), [
            action("contains", "chat.message", config={"message_contains": "hello"})
        ])), 1)

    def test_unhashable_trigger_types_fail_closed_without_claiming_delivery(self):
        router = NativeActionTriggerRouter()
        event = self.event(delivery_id="malformed-trigger-type")
        malformed = [
            {"id": "list-type", "enabled": True, "options": {"enabled": True},
             "triggers": [{"type": [], "enabled": True, "config": {}}]},
            {"id": "mapping-type", "enabled": True, "options": {"enabled": True},
             "triggers": [{"type": {}, "enabled": True, "config": {}}]},
        ]
        self.assertEqual(router.route(event, malformed), [])
        self.assertEqual(len(router._seen), 0)
        self.assertEqual(
            [item[0] for item in router.route(event, [action("valid", "chat.message")])],
            ["valid"],
        )

    def test_present_string_filters_reject_null_empty_and_non_string_values(self):
        router = NativeActionTriggerRouter()
        event = self.event()
        invalid = (
            ("chat.message", {"platform": None}),
            ("chat.message", {"channel_id": ""}),
            ("chat.message", {"actor_id": 7}),
            ("chat.message", {"message_contains": ""}),
            ("channel.subscription", {"tier": None}),
            ("channel.raid", {"source_channel_id": []}),
            ("channel.reward_redemption", {"reward_id": None}),
            ("channel.reward_redemption", {"reward_title": ""}),
            ("channel.reward_redemption", {"user_name": None}),
            ("channel.reward_redemption", {"status": 7}),
            ("channel.reward_redemption", {"user_input_contains": ""}),
        )
        for index, (trigger_type, config) in enumerate(invalid):
            with self.subTest(trigger_type=trigger_type, config=config):
                candidate = self.event(delivery_id=f"invalid-string-filter-{index}")
                if trigger_type == "channel.reward_redemption":
                    candidate = NormalizedEvent(
                        provider="twitch", platform="twitch", event_type=trigger_type,
                        channel_id="100", actor_id="actor-1",
                        occurred_at="2026-12-23T12:20:00Z",
                        delivery_id=f"invalid-string-filter-{index}",
                        data={"status": "unfulfilled", "user_input": "hello",
                              "reward": {"id": "12345", "title": "VIP", "cost": 250}},
                    )
                elif trigger_type == "channel.subscription":
                    candidate = NormalizedEvent(
                        provider="twitch", platform="twitch", event_type=trigger_type,
                        channel_id="100", actor_id="actor-1",
                        occurred_at="2026-12-23T12:20:00Z",
                        delivery_id=f"invalid-string-filter-{index}",
                        data={"tier": "1000"},
                    )
                elif trigger_type == "channel.raid":
                    candidate = NormalizedEvent(
                        provider="twitch", platform="twitch", event_type=trigger_type,
                        channel_id="100", actor_id="actor-1",
                        occurred_at="2026-12-23T12:20:00Z",
                        delivery_id=f"invalid-string-filter-{index}",
                        data={"from_broadcaster_user_id": "actor-1", "viewers": 2},
                    )
                self.assertEqual(router.route(candidate, [
                    action(f"invalid-{index}", trigger_type, config=config)
                ]), [])
                self.assertEqual(len(router._seen), 0)

    def test_unknown_trigger_types_and_unknown_filter_keys_fail_closed(self):
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(self.event(event_type="unknown.event"),
                                      [action("a", "chat.message")]), [])
        self.assertEqual(router.route(self.event(), [
            action("a", "chat.message", config={"regex": ".*"})
        ]), [])

    def test_malformed_action_snapshots_fail_closed(self):
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(self.event(), [
            {"id": "missing-options", "enabled": True,
             "triggers": [{"type": "chat.message", "enabled": True, "config": {}}]},
            {"id": "wrong-options", "enabled": True, "options": "bad",
             "triggers": [{"type": "chat.message", "enabled": True, "config": {}}]},
            {"enabled": True, "options": {"enabled": True},
             "triggers": [{"type": "chat.message", "enabled": True, "config": {}}]},
        ]), [])

    def test_concurrent_duplicate_delivery_is_routed_only_once(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        router = NativeActionTriggerRouter()
        definition = [action("match", "chat.message")]
        event = self.event(delivery_id="concurrent-delivery", account_id="100")
        barrier = threading.Barrier(12)

        def route_once(_):
            barrier.wait(timeout=2)
            return router.route(event, definition)

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(route_once, range(12)))
        self.assertEqual(sum(len(result) for result in results), 1)
        self.assertEqual(len(router._seen), 1)

    def test_delivery_claims_are_independent_per_action(self):
        router = NativeActionTriggerRouter()
        event = self.event(delivery_id="per-action", account_id="100")
        definitions = [action("first", "chat.message"), action("second", "chat.message")]
        self.assertEqual([item[0] for item in router.route(event, definitions)], ["first", "second"])
        self.assertEqual(router.route(event, definitions), [])
        router.release_claim(event, "second")
        self.assertEqual([item[0] for item in router.route(event, definitions)], ["second"])

    def test_duplicate_action_ids_consume_one_delivery_claim_slot(self):
        router = NativeActionTriggerRouter(max_seen_deliveries=1)
        event = self.event(delivery_id="duplicate-action-definition", account_id="100")
        definitions = [action("same", "chat.message"), action("same", "chat.message")]
        matches = router.route(event, definitions)
        self.assertEqual([item[0] for item in matches], ["same"])
        self.assertEqual(len(router._seen), 1)
        self.assertEqual(router.route(event, definitions), [])

    def test_delivery_retention_is_bounded(self):
        router = NativeActionTriggerRouter(max_seen_deliveries=2)
        definition = [action("a", "chat.message")]
        for index in range(3):
            event = self.event(delivery_id=f"delivery-{index}", account_id="100")
            matches = router.route(event, definition)
            self.assertEqual(len(matches), 1)
            # Queue admission succeeded: committed claims are eligible for
            # bounded retention eviction; in-flight claims are deliberately not.
            router.commit_claim(event, "a")
        self.assertEqual(len(router._seen), 2)


    def test_cheer_trigger_matches_bit_range_and_message_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.cheer",
            channel_id="123", account_id="123", actor_id="456", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-delivery", data={
                "broadcaster_user_id": "123", "user_id": "456",
                "user_login": "cheerer", "user_name": "Cheerer",
                "is_anonymous": False, "bits": 250, "message": "great stream",
            })
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("cheer", "channel.cheer", config={
            "minimum_bits": 100, "maximum_bits": 500, "message_contains": "GREAT"})])), 1)
        for config in ({"minimum_bits": 251}, {"minimum_bits": True},
                       {"minimum_bits": 500, "maximum_bits": 100}):
            fresh = NativeActionTriggerRouter()
            self.assertEqual(fresh.route(event, [action("no-match", "channel.cheer", config=config)]), [])

    def test_cheer_trigger_filters_exact_cheerer_identity(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.cheer",
            channel_id="123", account_id="123", actor_id="456", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-identity", data={
                "broadcaster_user_id": "123", "bits": 250, "message": "great stream",
                "user_id": "456", "user_login": "cheerer", "user_name": "Cheerer",
                "is_anonymous": False,
            })
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("identity", "channel.cheer", config={
            "user_id": "456", "user_login": "cheerer"})])), 1)
        for config in ({"user_id": "other"}, {"user_login": "other"},
                       {"user_id": None}, {"user_login": []}, {"user_login": ""}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("no-match", "channel.cheer", config=config)]), [])
        missing_identity = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.cheer", channel_id="123", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="cheer-no-identity",
            data={"bits": 250, "message": "great stream"})
        self.assertEqual(router.route(missing_identity, [
            action("identified", "channel.cheer", config={"user_id": "456"})]), [])


    def test_channel_update_requires_broadcaster_envelope_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.update", channel_id="123", account_id="123",
            actor_id=None, occurred_at="2026-12-29T00:00:00Z",
            delivery_id="channel-update-envelope",
            data={"broadcaster_user_id": "123", "title": "New title"})
        trigger = {"type": "channel.update", "config": {}}
        self.assertTrue(router._matches(trigger, event))
        self.assertFalse(router._matches(trigger, replace(event, account_id="999")))
        self.assertFalse(router._matches(trigger, replace(event, actor_id="456")))

    def test_channel_update_title_match_modes(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="123", account_id="123", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="channel-title-modes",
            data={"broadcaster_user_id": "123", "title": "The Great Stream Tonight"})
        configs = (
            {"title_contains": "GREAT STREAM"},
            {"title_equals": "the great stream tonight"},
            {"title_starts_with": "THE GREAT"},
            {"title_ends_with": "STREAM TONIGHT"},
        )
        self.assertEqual(len(router.route(event, [
            action(f"title-{index}", "channel.update", config=config)
            for index, config in enumerate(configs)
        ])), len(configs))
        for config in ({"title_equals": "The Great Stream"},
                       {"title_starts_with": "Other"},
                       {"title_ends_with": "Tomorrow"},
                       {"title_contains": []},
                       {"title_equals": ""}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("no-match", "channel.update", config=config)]), [])

    def test_numeric_range_filters_fail_closed_on_invalid_bounds(self):
        raid_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:40:00Z", delivery_id="invalid-raid-range",
            data={"source_channel_id": "200", "target_channel_id": "100", "viewers": 42},
        )
        for config in (
            {"minimum_viewers": "10"},
            {"maximum_viewers": True},
            {"minimum_viewers": -1},
            {"minimum_viewers": 51, "maximum_viewers": 50},
        ):
            router = NativeActionTriggerRouter()
            self.assertEqual(router.route(raid_event, [
                action("invalid-raid", "channel.raid", config=config)
            ]), [])
            self.assertEqual(len(router._seen), 0)

        reward_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:41:00Z", delivery_id="invalid-reward-range",
            data={"redemption_id": "redemption-1",
                  "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer", "user_input": "",
                  "status": "unfulfilled", "redeemed_at": "2026-12-23T12:41:00Z",
                  "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250}},
        )
        for config in (
            {"minimum_cost": "100"},
            {"maximum_cost": False},
            {"minimum_cost": -1},
            {"minimum_cost": 251, "maximum_cost": 250},
        ):
            router = NativeActionTriggerRouter()
            self.assertEqual(router.route(reward_event, [
                action("invalid-reward", "channel.reward_redemption", config=config)
            ]), [])
            self.assertEqual(len(router._seen), 0)

        # A malformed definition must not consume the delivery claim.
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(raid_event, [
            action("invalid", "channel.raid", config={"minimum_viewers": "10"})
        ]), [])
        self.assertEqual(len(router.route(raid_event, [
            action("valid", "channel.raid", config={"minimum_viewers": 10})
        ])), 1)


    def test_subscription_gift_filter_requires_boolean_and_preserves_delivery_claim(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-24T05:00:00Z",
            delivery_id="malformed-gift-filter",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "gifter", "user_name": "Gifter",
                  "tier": "1000", "is_gift": True, "is_anonymous": False, "total": 1},
        )
        for invalid_value in ("true", 1, None, [], {}):
            with self.subTest(value=invalid_value):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action("invalid", "channel.subscription",
                           config={"is_gift": invalid_value})
                ]), [])
                self.assertEqual(len(router._seen), 0)
                self.assertEqual([item[0] for item in router.route(event, [
                    action("valid", "channel.subscription",
                           config={"is_gift": True})
                ])], ["valid"])

    def test_subscription_trigger_rejects_explicit_null_tier_filter(self):
        trigger = {"type": "channel.subscription", "config": {"tier": None}}
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription.message", channel_id="123",
            account_id="123", actor_id="456",
            occurred_at="2026-12-23T12:30:00Z", delivery_id="null-tier-filter",
            data={"broadcaster_user_id": "123", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "456",
                  "user_login": "viewer", "user_name": "Viewer",
                  "tier": "1000", "event_type": "channel.subscription.message"})
        self.assertFalse(NativeActionTriggerRouter._matches(trigger, event))

    def test_subscription_trigger_matches_tier_and_gift_status(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:30:00Z", delivery_id="gift-1",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "gifter", "user_name": "Gifter",
                  "tier": "2000", "is_gift": True, "is_anonymous": False, "total": 1,
                  "event_type": "channel.subscription.gift"})
        matching = [action("gift-tier-two", "channel.subscription",
            config={"tier": "2000", "is_gift": True})]
        self.assertEqual([item[0] for item in router.route(event, matching)], ["gift-tier-two"])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("not-gift", "channel.subscription", config={"is_gift": False})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("wrong-tier", "channel.subscription", config={"tier": "3000"})]), [])
        non_gift_resub = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100", account_id="100",
            actor_id="201", occurred_at="2026-12-23T12:31:00Z",
            delivery_id="resub-1", data={"broadcaster_user_id": "100",
                "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
                "user_id": "201", "user_login": "viewer", "user_name": "Viewer",
                "tier": "2000", "event_type": "channel.subscription.message"})
        self.assertEqual(NativeActionTriggerRouter().route(non_gift_resub, matching), [])
        explicit_non_gift = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100", account_id="100",
            actor_id="202", occurred_at="2026-12-23T12:32:00Z",
            delivery_id="explicit-non-gift", data={"broadcaster_user_id": "100",
                "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
                "user_id": "202", "user_login": "viewer", "user_name": "Viewer",
                "tier": "2000", "event_type": "channel.subscription.gift", "is_gift": False})
        self.assertEqual(NativeActionTriggerRouter().route(explicit_non_gift, matching), [])



    def test_dedicated_pay_it_forward_trigger_matches_only_supported_notice_subtypes(self):
        router = NativeActionTriggerRouter()
        for notice_type in ("pay_it_forward", "shared_chat_pay_it_forward"):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.chat.notification", channel_id="100", actor_id="200",
                occurred_at="2026-12-28T12:00:00Z", delivery_id=f"forward-{notice_type}",
                data={"broadcaster_user_id": "100", "notice_type": notice_type})
            trigger = action("pay-forward", "channel.subscription.pay_it_forward")
            self.assertEqual([item[0] for item in router.route(event, [trigger])],
                             ["pay-forward"])
        unrelated = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="forward-other",
            data={"broadcaster_user_id": "100", "notice_type": "sub"})
        self.assertEqual(router.route(unrelated, [action("pay-forward",
            "channel.subscription.pay_it_forward")]), [])
        for malformed_notice in ([], {}):
            malformed = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.chat.notification", channel_id="100", actor_id="200",
                occurred_at="2026-12-28T12:00:00Z",
                delivery_id="forward-malformed",
                data={"broadcaster_user_id": "100", "notice_type": malformed_notice},
            )
            self.assertEqual(router.route(malformed, [action(
                "pay-forward", "channel.subscription.pay_it_forward")]), [])

    def test_malformed_announcement_color_is_ignored_in_action_context(self):
        router = NativeActionTriggerRouter()
        for malformed_color in ([], {}):
            with self.subTest(color=malformed_color):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.chat.notification", channel_id="100",
                    actor_id="200", occurred_at="2026-12-28T12:00:00Z",
                    delivery_id="announcement-color-malformed",
                    data={
                        "broadcaster_user_id": "100", "notice_type": "announcement",
                        "notice_data": {"announcement": {"color": malformed_color}},
                    },
                )
                matches = router.route(event, [action(
                    "announcement", "channel.chat.notification")])
                self.assertEqual(len(matches), 1)
                self.assertNotIn("announcementColor",
                                 matches[0][1].arguments.snapshot())

    def test_chat_notification_notice_type_filter_covers_twitch_subscription_lifecycle(self):
        router = NativeActionTriggerRouter()
        for notice_type in ("gift_paid_upgrade", "prime_paid_upgrade", "pay_it_forward",
                            "shared_chat_pay_it_forward", "community_sub_gift"):
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.notification",
                channel_id="100", actor_id="200", occurred_at="2026-12-23T12:30:00Z",
                delivery_id=f"notice-{notice_type}", data={
                    "broadcaster_user_id": "100", "notice_type": notice_type,
                    "chatter_user_id": "200", "chatter_user_login": "viewer",
                    "chatter_user_name": "Viewer", "notice": {}})
            trigger = action("notice-filter", "channel.chat.notification",
                             config={"notice_types": [notice_type]})
            self.assertEqual([item[0] for item in router.route(event, [trigger])],
                             ["notice-filter"], notice_type)
            other = action("other-notice", "channel.chat.notification",
                           config={"notice_types": ["pay_it_forward"]})
            if notice_type != "pay_it_forward":
                self.assertEqual(router.route(event, [other]), [], notice_type)

    def test_extended_notice_types_pass_runtime_filter_validation(self):
        router = NativeActionTriggerRouter()
        for notice_type in (
            "unraid", "announcement", "bits_badge_tier", "charity_donation",
            "watch_streak", "modiversary", "gifted_drops_summary", "raid",
            "shared_chat_announcement", "shared_chat_modiversary",
            "shared_chat_gifted_drops_summary",
        ):
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.notification",
                channel_id="100", actor_id="200", occurred_at="2026-12-28T12:00:00Z",
                delivery_id="extended-" + notice_type,
                data={"broadcaster_user_id": "100", "notice_type": notice_type, "notice_data": {}},
            )
            configured = action("extended", "channel.chat.notification",
                                config={"notice_types": [notice_type]})
            self.assertEqual([item[0] for item in router.route(event, [configured])],
                             ["extended"], notice_type)

    def test_chat_notification_action_variables_read_normalized_notice_data(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="7",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="notice-action-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "7",
                "chatter_user_login": "gifter", "chatter_user_name": "Gift Sender",
                "chatter_is_anonymous": False, "notice_type": "sub_gift",
                "system_message": "Gifted a subscription",
                "notice_data": {
                    "sub_gift": {
                        "duration_months": 1, "gifter_is_anonymous": False,
                        "sub_tier": "2000", "recipient_user_id": "42",
                        "recipient_user_login": "recipient",
                        "recipient_user_name": "Recipient",
                        "gifter_user_id": "7", "gifter_user_login": "gifter",
                        "gifter_user_name": "Gift Sender",
                    },
                },
            },
        )
        matches = router.route(event, [action("notice-vars", "channel.chat.notification",
            config={"notice_types": ["sub_gift"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["subscriptionTier"], "2000")
        self.assertEqual(args["tier"], "tier 2")
        self.assertTrue(args["isGift"])
        self.assertEqual(args["recipientId"], "42")
        self.assertEqual(args["recipientLogin"], "recipient")
        self.assertEqual(args["recipientName"], "Recipient")
        self.assertEqual(args["gifterId"], "7")
        self.assertEqual(args["gifterName"], "gifter")
        self.assertEqual(args["gifter"], "Gift Sender")

    def test_chat_notification_filters_distinguish_subscriber_and_gifter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.notification",
            channel_id="100", actor_id="7",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="notice-gift-roles",
            data={"broadcaster_user_id": "100", "notice_type": "sub_gift",
                  "notice_data": {
                      "sub_gift": {"sub_tier": "1000", "is_gift": True,
                                   "recipient_user_id": "1",
                                   "recipient_user_login": "recipient",
                                   "recipient_user_name": "Recipient",
                                   "gifter_user_id": "7",
                                   "gifter_user_login": "gifter",
                                   "gifter_user_name": "Gift Sender"},
                  }},
        )
        self.assertTrue(router._matches({
            "type": "channel.chat.notification", "enabled": True,
            "config": {"notice_types": ["sub_gift"], "tier": "1000",
                       "is_gift": True, "gifter_user_id": "7",
                       "subscriber_user_login": "recipient"},
        }, event))
        self.assertFalse(router._matches({
            "type": "channel.chat.notification", "enabled": True,
            "config": {"gifter_user_id": "1"},
        }, event))
        self.assertFalse(router._matches({
            "type": "channel.chat.notification", "enabled": True,
            "config": {"subscriber_user_id": "7"},
        }, event))

    def test_new_subscription_gift_flag_and_gift_batch_filters(self):
        router = NativeActionTriggerRouter()
        recipient_gift = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:30:00Z",
            delivery_id="recipient-gift", data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "user_id": "200", "user_login": "recipient", "user_name": "Recipient",
                "tier": "1000", "is_gift": True})
        self.assertEqual([item[0] for item in router.route(recipient_gift, [
            action("gifted-recipient", "channel.subscription", config={"is_gift": True})])],
            ["gifted-recipient"])
        self.assertEqual(router.route(recipient_gift, [
            action("not-gifted", "channel.subscription", config={"is_gift": False})]), [])

        gift_batch = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.gift",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-23T12:31:00Z",
            delivery_id="gift-batch", data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "tier": "1000", "is_anonymous": False, "total": 5,
                "user_id": "300", "user_login": "gifter", "user_name": "Gifter"})
        batch_trigger = action("gift-bomb", "channel.subscription", config={"minimum_gifts": 5})
        self.assertEqual([item[0] for item in router.route(gift_batch, [batch_trigger])], ["gift-bomb"])
        self.assertEqual(router.route(gift_batch, [
            action("too-small", "channel.subscription", config={"minimum_gifts": 6})]), [])
        self.assertEqual(router.route(recipient_gift, [batch_trigger]), [])

    def test_explicit_subscription_subtype_cannot_be_overridden_by_payload_metadata(self):
        gift_event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-23T12:33:00Z",
            delivery_id="authoritative-gift-type",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "gifter", "user_name": "Gifter",
                  "tier": "2000", "event_type": "channel.subscription.message",
                  "is_gift": True, "is_anonymous": False, "total": 1},
        )
        gift_action = action("gift-only", "channel.subscription",
                             config={"is_gift": True})
        self.assertEqual(
            [item[0] for item in NativeActionTriggerRouter().route(gift_event, [gift_action])],
            ["gift-only"],
        )

        contradictory_event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-23T12:34:00Z",
            delivery_id="contradictory-gift-metadata",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "gifter", "user_name": "Gifter",
                  "tier": "2000", "is_gift": False},
        )
        self.assertEqual(
            NativeActionTriggerRouter().route(contradictory_event, [gift_action]), []
        )

    def test_malformed_generic_subscription_subtype_metadata_fails_closed(self):
        for malformed_type in ([], {}, 7):
            with self.subTest(event_type=malformed_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription", channel_id="100",
                    actor_id="gifter-1", occurred_at="2026-12-23T12:35:00Z",
                    delivery_id=f"malformed-subtype-{type(malformed_type).__name__}",
                    data={"tier": "2000", "event_type": malformed_type},
                )
                router = NativeActionTriggerRouter()
                self.assertEqual(
                    router.route(event, [action("gift-only", "channel.subscription",
                                                config={"is_gift": True})]), []
                )
                self.assertEqual(len(router._seen), 0)


    def test_unknown_generic_subscription_subtype_fails_closed_without_claiming_delivery(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-24T05:00:00Z",
            delivery_id="unknown-generic-subtype",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "234567890",
                  "user_login": "viewer", "user_name": "Viewer",
                  "tier": "1000", "event_type": "channel.subscription.gifted",
                  "is_gift": False},
        )
        non_gift_action = action(
            "non-gift", "channel.subscription", config={"is_gift": False}
        )
        self.assertEqual(router.route(event, [non_gift_action]), [])
        self.assertEqual(len(router._seen), 0)

        # With no subtype metadata, the explicit boolean remains a valid
        # classification for a legacy generic envelope.
        valid_legacy_event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-24T05:00:00Z",
            delivery_id="unknown-generic-subtype",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "234567890",
                  "user_login": "viewer", "user_name": "Viewer",
                  "tier": "1000", "is_gift": False},
        )
        self.assertEqual(
            [item[0] for item in router.route(valid_legacy_event, [non_gift_action])],
            ["non-gift"],
        )

    def test_raid_trigger_matches_source_and_viewer_range(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:40:00Z", delivery_id="raid-filter-1",
            data={"source_channel_id": "200", "source_channel_login": "raider",
                  "source_channel_name": "Raider", "target_channel_id": "100",
                  "target_channel_login": "channel", "target_channel_name": "Channel",
                  "viewers": 42})
        matching = action("raid-match", "channel.raid", config={
            "source_channel_id": "200", "minimum_viewers": 10, "maximum_viewers": 50})
        self.assertEqual([item[0] for item in NativeActionTriggerRouter().route(event, [matching])], ["raid-match"])
        for config in ({"source_channel_id": "201"}, {"minimum_viewers": 43},
                       {"maximum_viewers": 41}, {"unknown": True}):
            self.assertEqual(NativeActionTriggerRouter().route(event, [
                action("raid-no-match", "channel.raid", config=config)]), [])

    def test_follow_trigger_matches_identity_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-23T12:41:00Z", delivery_id="follow-filter-1",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "followed_at": "2026-12-23T12:41:00Z"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("follow-match", "channel.follow", config={"actor_id": "200"})])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("follow-no-match", "channel.follow", config={"actor_id": "201"})]), [])





class StreamLifecycleTriggerRouterTests(unittest.TestCase):
    def test_stream_lifecycle_rejects_reward_only_filters(self):
        for event_type, trigger_type in (("stream.online", "stream.online"),
                                         ("stream.offline", "stream.offline")):
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=event_type,
                channel_id="100", actor_id=None,
                occurred_at="2026-12-23T12:50:00Z", delivery_id=event_type + "-reward-filter",
                data={"broadcaster_user_id": "100"},
            )
            for reward_filter in (
                {"reward_id": "12345"},
                {"minimum_cost": 100},
                {"user_input_contains": "hello"},
            ):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action("invalid-filter", trigger_type, config=reward_filter)
                ]), [])
                self.assertEqual(len(router._seen), 0)

    def test_stream_lifecycle_identity_filters_route_exactly(self):
        router = NativeActionTriggerRouter()
        for event_type, trigger_type in (("stream.online", "stream.online"),
                                         ("stream.offline", "stream.offline")):
            event_data = {"broadcaster_user_id": "100"}
            if event_type == "stream.online":
                event_data.update({
                    "stream_id": "stream-123", "stream_type": "live",
                    "started_at": "2026-12-23T12:50:00Z",
                })
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type=event_type, channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-23T12:50:00Z", delivery_id=event_type + "-1",
                data=event_data)
            matching = action("stream-match", trigger_type, config={
                "platform": "twitch", "channel_id": "100"})
            self.assertEqual(len(router.route(event, [matching])), 1)
            mismatch = action("stream-mismatch", trigger_type, config={"channel_id": "other"})
            self.assertEqual(router.route(event, [mismatch]), [])


class MatchedTriggerContextTests(unittest.TestCase):
    def test_context_carries_only_the_trigger_types_that_matched(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id=None, actor_id="actor-1",
            occurred_at=None, delivery_id="delivery", data={"text": "!ban"})
        matches = router.route(event, [action("ban", "chat.command", config={"command": "!ban"})])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].lookup("matched_trigger_types").value, ["chat.command"])
        self.assertEqual(matches[0][1].lookup("event_type").value, "channel.chat.message")


class NativeActionTriggerPreviewTests(unittest.TestCase):
    def test_synthetic_match_preview_uses_trigger_filters_without_delivery_deduplication(self):
        event = NormalizedEvent(
            provider="test", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="actor-1", occurred_at=None,
            delivery_id=None, data={"text": "!hello"},
        )
        trigger = {"id": "t1", "type": "chat.command", "enabled": True,
                   "config": {"command": "!hello", "platform": "twitch",
                              "channel_id": "100"}}
        self.assertTrue(NativeActionTriggerRouter._matches(trigger, event))
        self.assertFalse(NativeActionTriggerRouter._matches(
            {**trigger, "config": {"command": "!other"}}, event))


class DeliveryClaimRetentionTests(unittest.TestCase):
    def test_duplicate_observation_refreshes_claim_retention(self):
        router = NativeActionTriggerRouter(max_seen_deliveries=2)
        definition = [action("a", "chat.message")]
        def event(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.message",
                channel_id="100", account_id="100", actor_id="actor-1", occurred_at=None,
                delivery_id=delivery_id, data={"text": "hello"},
            )

        first = event("active-delivery")
        second = event("second-delivery")
        third = event("third-delivery")

        self.assertEqual(len(router.route(first, definition)), 1)
        router.commit_claim(first, "a")
        self.assertEqual(len(router.route(second, definition)), 1)
        router.commit_claim(second, "a")
        self.assertEqual(router.route(first, definition), [])
        self.assertEqual(len(router.route(third, definition)), 1)
        router.commit_claim(third, "a")

        # The duplicate observation refreshed the first committed claim, so
        # the second (least recently observed) delivery was evicted instead.
        self.assertEqual(list(router._seen), [
            __import__("json").dumps([
                first.deduplication_key, "a"
            ], ensure_ascii=False, separators=(",", ":")),
            __import__("json").dumps([
                third.deduplication_key, "a"
            ], ensure_ascii=False, separators=(",", ":")),
        ])
        self.assertEqual(router.route(first, definition), [])

    def test_ban_and_unban_triggers_filter_moderation_identity_and_ban_details(self):
        router = NativeActionTriggerRouter()
        ban = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="ban-filter-1",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "moderator_user_id": "300",
                  "moderator_user_login": "mod", "reason": "Repeated spam",
                  "is_permanent": False},
        )
        self.assertEqual(len(router.route(ban, [
            action("match", "channel.ban", config={"user_id": "200",
                "moderator_user_login": "mod", "reason_contains": "SPAM",
                "is_permanent": False}),
        ])), 1)
        for config in (
            {"user_id": "201"}, {"moderator_user_id": "301"},
            {"reason_contains": "harassment"}, {"is_permanent": True},
            {"reason_contains": ""},
        ):
            self.assertEqual(router.route(ban, [
                action("miss", "channel.ban", config=config),
            ]), [])

        for key, value in (
            ("reason_not_contains", "harassment"),
            ("reason_equals", "repeated spam"),
            ("reason_starts_with", "REPEATED"),
            ("reason_ends_with", "SPAM"),
        ):
            self.assertEqual(len(router.route(ban, [
                action(f"reason-filter-{key}", "channel.ban", config={key: value}),
            ])), 1)
        for key, value in (
            ("reason_not_contains", "SPAM"),
            ("reason_equals", "spam"),
            ("reason_starts_with", "spam"),
            ("reason_ends_with", "repeated"),
        ):
            self.assertEqual(router.route(ban, [
                action(f"reason-mismatch-{key}", "channel.ban", config={key: value}),
            ]), [])
        for invalid in ("", "x" * 501, None):
            self.assertEqual(router.route(ban, [
                action("invalid-reason", "channel.ban",
                       config={"reason_equals": invalid}),
            ]), [])

        unban = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.unban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:01:00Z", delivery_id="unban-filter-1",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "moderator_user_id": "300",
                  "moderator_user_login": "mod"},
        )
        self.assertEqual(len(router.route(unban, [
            action("unban-match", "channel.unban", config={
                "user_id": "200", "moderator_user_id": "300"}),
        ])), 1)
        self.assertEqual(router.route(unban, [
            action("invalid-ban-only-filter", "channel.unban",
                   config={"is_permanent": False}),
            action("wrong-event", "channel.ban", config={}),
        ]), [])



class TwitchBanActionVariableProjectionTests(unittest.TestCase):
    def test_ban_projects_ban_timeout_and_moderator_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="ban-action-vars",
            data={"broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                  "broadcaster_user_login": "channel", "user_id": "200",
                  "user_name": "Viewer", "user_login": "viewer",
                  "moderator_user_id": "300", "moderator_user_name": "Mod",
                  "moderator_user_login": "mod", "reason": "Repeated spam",
                  "is_permanent": False, "banned_at": "2026-12-28T11:59:00Z",
                  "ends_at": "2026-12-28T12:10:00Z"},
        )
        result = NativeActionTriggerRouter().route(event, [action("ban", "channel.ban")])
        self.assertEqual(len(result), 1)
        args = result[0][1].arguments.snapshot()
        self.assertTrue(args["userBanned"])
        self.assertTrue(args["isTimeout"])
        self.assertFalse(args["isPermanent"])
        self.assertEqual(args["moderatorId"], "300")
        self.assertEqual(args["moderatorLogin"], "mod")
        self.assertEqual(args["reason"], "Repeated spam")
        self.assertEqual(args["endsAt"], "2026-12-28T12:10:00Z")

    def test_permanent_ban_and_unban_have_distinct_flags(self):
        router = NativeActionTriggerRouter()
        permanent = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="permanent-ban-action-vars",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "moderator_user_id": "300", "is_permanent": True,
                  "reason": "Severe abuse", "ends_at": None},
        )
        result = router.route(permanent, [action("ban", "channel.ban")])
        args = result[0][1].arguments.snapshot()
        self.assertTrue(args["userBanned"])
        self.assertTrue(args["isPermanent"])
        self.assertFalse(args["isTimeout"])

        unban = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.unban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:01:00Z", delivery_id="unban-action-vars",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "moderator_user_id": "300"},
        )
        result = router.route(unban, [action("unban", "channel.unban")])
        args = result[0][1].arguments.snapshot()
        self.assertTrue(args["userUnbanned"])
        self.assertNotIn("isTimeout", args)
        self.assertNotIn("isPermanent", args)


class TwitchSuspiciousUserIdentityNormalizationTests(unittest.TestCase):
    def test_suspicious_user_identity_matches_case_insensitively_and_rejects_malformed_values(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.update", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-user-identity",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "moderator_user_id": "300",
                  "moderator_user_login": "mod", "moderator_user_name": "Moderator",
                  "user_id": "200", "user_login": "SuspiciousViewer",
                  "user_name": "Suspicious Viewer", "low_trust_status": "restricted"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match",
            "channel.suspicious_user", config={"user_id": "200",
            "user_login": "suspiciousviewer"})])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [action("null-types", "channel.suspicious_user", config={"event_types": None})]), [])
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "another"}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject",
                    "channel.suspicious_user", config=config)]), [])


class TwitchSuspiciousUserLifecycleActionContextTests(unittest.TestCase):
    def test_low_trust_status_updates_expose_exclusive_state_flags(self):
        for status in ("active_monitoring", "restricted", "no_treatment"):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.suspicious_user.update",
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at=None, delivery_id="suspicious-state-" + status,
                    data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                          "broadcaster_user_name": "Channel", "moderator_user_id": "300",
                          "moderator_user_login": "mod", "moderator_user_name": "Moderator",
                          "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                          "low_trust_status": status},
                )
                args = NativeActionTriggerRouter().route(
                    event, [action("suspicious", "channel.suspicious_user")]
                )[0][1].arguments.snapshot()
                self.assertEqual(args["lowTrustStatus"], status)
                self.assertTrue(args["suspiciousUserStatusUpdated"])
                self.assertEqual(args["isLowTrust"], status in {"active_monitoring", "restricted"})
                self.assertEqual(args["isRestricted"], status == "restricted")
                self.assertEqual(args["hasNoLowTrust"], status == "no_treatment")

    def test_shared_ban_and_suspicious_type_collections_expose_counts(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at=None, delivery_id="suspicious-collections",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "low_trust_status": "restricted",
                  "shared_ban_channel_ids": ["300", "300", "400"],
                  "types": ["ban_evader", "manually_added", "ban_evader"],
                  "ban_evasion_evaluation": "likely",
                  "message": {"message_id": "message-1", "text": "spam", "fragments": []}},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("suspicious", "channel.suspicious_user")]
        )[0][1].arguments.snapshot()
        self.assertEqual(args["sharedBanChannelIds"], ["300", "400"])
        self.assertEqual(args["sharedBanChannelCount"], 2)
        self.assertTrue(args["hasSharedBanChannels"])
        self.assertEqual(args["suspiciousUserTypes"], ["ban_evader", "manually_added"])
        self.assertEqual(args["suspiciousUserTypeCount"], 2)
        self.assertTrue(args["hasSuspiciousUserTypes"])

    def test_empty_valid_collections_have_zero_counts_and_false_flags(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at=None, delivery_id="suspicious-empty-collections",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "low_trust_status": "restricted", "shared_ban_channel_ids": [],
                  "types": ["manually_added"], "ban_evasion_evaluation": "unknown",
                  "message": {"message_id": "message-2", "text": "hello", "fragments": []}},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("suspicious", "channel.suspicious_user")]
        )[0][1].arguments.snapshot()
        self.assertEqual(args["sharedBanChannelCount"], 0)
        self.assertFalse(args["hasSharedBanChannels"])
        self.assertEqual(args["suspiciousUserTypeCount"], 1)
        self.assertTrue(args["hasSuspiciousUserTypes"])

    def test_message_event_is_distinguished_from_status_update(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at=None, delivery_id="suspicious-message-flag",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "message": {"text": "potentially suspicious"}},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("suspicious", "channel.suspicious_user")]
        )[0][1].arguments.snapshot()
        self.assertTrue(args["suspiciousUserMessage"])
        self.assertEqual(args["message"], "potentially suspicious")
        self.assertNotIn("suspiciousUserStatusUpdated", args)
        self.assertNotIn("isLowTrust", args)


class TwitchChatModerationTargetIdentityTests(unittest.TestCase):
    def test_message_delete_filters_target_identity_and_message_id(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message_delete", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-message-delete-target",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "target_user_id": "200",
                  "target_user_login": "TargetViewer", "target_user_name": "Target Viewer",
                  "message_id": "11111111-1111-4111-8111-111111111111"})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match",
            "channel.chat.message_delete", config={"target_user_id": "200",
            "target_user_login": "targetviewer", "message_id": "11111111-1111-4111-8111-111111111111"})])), 1)
        for config in ({"target_user_id": "２00"}, {"target_user_id": "201"},
                       {"target_user_login": "invalid login"},
                       {"target_user_login": "other"},
                       {"message_id": "22222222-2222-4222-8222-222222222222"}, {"message_id": ""}):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.chat.message_delete", config=config)]), [])

    def test_clear_user_messages_filters_target_identity_and_event_kind(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.clear_user_messages", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-clear-user-target",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "target_user_id": "200",
                  "target_user_login": "TargetViewer", "target_user_name": "Target Viewer"})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match",
            "channel.chat.clear", config={"event_types": ["clear_user_messages"],
            "target_user_id": "200", "target_user_login": "targetviewer"})])), 1)
        self.assertEqual(router.route(event, [action("reject",
            "channel.chat.clear", config={"target_user_id": "201"})]), [])
        full_clear = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.clear", channel_id="100", account_id="100",
            actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-clear-full", data={})
        self.assertEqual(router.route(full_clear, [action("reject",
            "channel.chat.clear", config={"target_user_id": "200"})]), [])


class TwitchChatMessageIdentityNormalizationTests(unittest.TestCase):
    def test_chat_identity_filters_reject_payload_actor_mismatch(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100", account_id="100",
            actor_id="999", occurred_at="2026-12-29T12:00:00Z",
            delivery_id="chat-filter-actor-mismatch",
            data={"user_id": "200", "user_login": "SomeViewer",
                  "user_name": "Some Viewer", "message": "hello"})
        router = NativeActionTriggerRouter()
        for config in (
            {"user_id": "200"},
            {"user_login": "someviewer"},
            {"user_name": "Some Viewer"},
            {"user_id": "200", "user_login": "someviewer"},
        ):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [
                    action("mismatched-actor", "chat.message", config=config),
                ]), [])

    def test_chat_identity_filters_reject_missing_normalized_actor(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100", account_id="100",
            actor_id=None, occurred_at="2026-12-29T12:00:00Z",
            delivery_id="chat-filter-missing-actor",
            data={"user_id": "200", "user_login": "SomeViewer", "message": "hello"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("missing-actor", "chat.message", config={"user_login": "someviewer"}),
        ]), [])

    def test_chat_message_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="chat.message", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-message-identity",
            data={"user_id": "200", "user_login": "SomeViewer",
                  "user_name": "Some Viewer", "text": "hello"})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match", "chat.message",
            config={"user_id": "200", "user_login": "someviewer",
                    "user_name": "Some Viewer"})])), 1)
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "someoneelse"}):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("reject",
                    "chat.message", config=config)]), [])


class TwitchBanIdentityHelperConsistencyTests(unittest.TestCase):
    def test_ban_and_unban_use_shared_identity_filter_rules(self):
        router = NativeActionTriggerRouter()
        for event_type in ("channel.ban", "channel.unban"):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id="ban-helper-" + event_type.rsplit(".", 1)[-1],
                data={"broadcaster_user_id": "100", "user_id": "200", "user_login": "TargetViewer",
                      "moderator_user_id": "300", "moderator_user_login": "SomeMod", "moderator_user_name": "SomeMod",
                      **({"reason": "policy violation", "is_permanent": True}
                         if event_type == "channel.ban" else {})})
            config = {"user_id": "200", "user_login": "targetviewer",
                      "moderator_user_id": "300", "moderator_user_login": "somemod"}
            self.assertEqual(len(router.route(event, [action("match",
                event_type, config=config)])), 1)
            for invalid in ({"user_id": "２00"}, {"moderator_user_id": "300x"},
                            {"user_login": "invalid login"},
                            {"moderator_user_login": "other"}):
                with self.subTest(event_type=event_type, invalid=invalid):
                    self.assertEqual(router.route(event, [action("reject",
                        event_type, config={**config, **invalid})]), [])


class SubscriptionEventTypeConfigurationValidationTests(unittest.TestCase):
    def test_subscription_event_type_filter_rejects_malformed_lists(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription.end", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="subscription-event-type-validation",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                  "is_gift": False, "ended_at": "2026-12-27T12:00:00Z"})
        for invalid in ("channel.subscription.end", [], ["unknown"],
                        ["channel.subscription.end", "channel.subscription.end"],
                        ["channel.subscription.end", None]):
            with self.subTest(event_types=invalid):
                self.assertEqual(router.route(event, [action("invalid",
                    "channel.subscription", config={"event_types": invalid})]), [])

    def test_subscription_event_type_filter_accepts_valid_subtype_list(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription.end", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="subscription-event-type-valid",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                  "is_gift": False, "ended_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(len(router.route(event, [action("valid",
            "channel.subscription", config={"event_types": [
                "channel.subscription.end", "channel.subscription.gift"
            ]})])), 1)


class TwitchModerationTextFilterValidationTests(unittest.TestCase):
    def test_unban_request_text_filters_reject_malformed_values_without_crashing(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.create", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-text-filter", data={"text": "Please review my case"})
        for key in ("message_contains", "resolution_contains"):
            for invalid in (None, 42, "", "x" * 501):
                with self.subTest(key=key, invalid=repr(invalid)):
                    self.assertEqual(router.route(event, [action("invalid",
                        "channel.unban_request", config={key: invalid})]), [])

    def test_suspicious_user_text_and_classification_filters_reject_malformed_values(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-text-filter", data={
                "message": {"text": "suspicious message"}, "types": ["spam"]})
        for key in ("message_contains", "classification"):
            for invalid in (None, 42, "", "x" * 501):
                with self.subTest(key=key, invalid=repr(invalid)):
                    self.assertEqual(router.route(event, [action("invalid",
                        "channel.suspicious_user", config={key: invalid})]), [])


class TwitchEventSubProviderBoundaryTests(unittest.TestCase):
    def test_twitch_only_channel_triggers_reject_other_providers(self):
        router = NativeActionTriggerRouter()
        twitch_event_types = (
            "channel.raid", "channel.hype_train", "channel.charity",
            "channel.poll", "channel.prediction", "channel.goal",
            "channel.shared_chat", "channel.shoutout",
        )
        for event_type in twitch_event_types:
            event = NormalizedEvent(provider="other", platform="other",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id="provider-boundary-" + event_type.rsplit(".", 1)[-1],
                data={})
            with self.subTest(event_type=event_type):
                self.assertEqual(router.route(event, [action("reject", event_type)]), [])


class TwitchSubscriptionAndRewardProviderBoundaryTests(unittest.TestCase):
    def test_subscription_trigger_rejects_non_twitch_provider_without_identity_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="other", platform="other",
            event_type="channel.subscription.end", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="subscription-provider-boundary",
            data={"tier": "1000", "is_gift": False})
        self.assertEqual(router.route(event, [action("reject",
            "channel.subscription")]), [])

    def test_reward_redemption_trigger_rejects_non_twitch_provider(self):
        router = NativeActionTriggerRouter()
        for event_type in ("channel.reward_redemption", "channel.reward_redemption_update"):
            event = NormalizedEvent(provider="other", platform="other",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id="reward-provider-boundary-" + event_type.rsplit(".", 1)[-1],
                data={"reward": {"id": "12345", "title": "Test", "cost": 100}})
            with self.subTest(event_type=event_type):
                self.assertEqual(router.route(event, [action("reject", event_type)]), [])


class TwitchAdBreakAndCheerProviderBoundaryTests(unittest.TestCase):
    def test_ad_break_accepts_lowercase_rfc3339_z_timestamps(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.ad_break.begin", channel_id="100",
            account_id="100", actor_id="100", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="ad-break-lowercase-z", data={
                "broadcaster_user_id": "100",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "requester_user_id": "100",
                "requester_user_login": "streamer",
                "requester_user_name": "Streamer",
                "duration_seconds": 60, "is_automatic": True,
                "started_at": "2026-12-27t12:00:00z",
                "cooldown_ends_at": "2026-12-27t12:01:00z",
                "target_cooldown_ends_at": "2026-12-27t12:02:00z",
            })
        self.assertEqual(len(router.route(event, [action("match",
            "channel.ad_break.begin")])), 1)

    def test_ad_break_trigger_rejects_non_twitch_provider(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="other", platform="other",
            event_type="channel.ad_break.begin", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="ad-break-provider-boundary", data={
                "duration_seconds": 60, "is_automatic": True})
        self.assertEqual(router.route(event, [action("reject",
            "channel.ad_break.begin")]), [])

    def test_cheer_trigger_rejects_non_twitch_provider_without_identity_filter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="other", platform="other",
            event_type="channel.cheer", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-provider-boundary",
            data={"bits": 100, "message": "cheer"})
        self.assertEqual(router.route(event, [action("reject",
            "channel.cheer")]), [])


class TwitchChannelMetadataProviderBoundaryTests(unittest.TestCase):
    def test_channel_update_stream_state_and_marker_reject_other_providers(self):
        router = NativeActionTriggerRouter()
        event_types = (
            "channel.update", "stream.online", "stream.offline",
            "channel.stream_marker",
        )
        for event_type in event_types:
            event = NormalizedEvent(provider="other", platform="other",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id="metadata-provider-boundary-" + event_type.replace(".", "-"),
                data={})
            with self.subTest(event_type=event_type):
                self.assertEqual(router.route(event, [action("reject", event_type)]), [])


class TwitchStreamMarkerDescriptionFilterValidationTests(unittest.TestCase):
    def test_description_filter_rejects_empty_and_oversized_values(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.stream_marker", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="stream-marker-description-filter",
            data={"broadcaster_user_id": "100", "id": "marker-1",
                  "description": "A valid marker description", "position_seconds": 30,
                  "created_at": "2026-12-27T12:00:00Z"})
        for invalid in ("", "x" * 501, None, 42):
            with self.subTest(value=repr(invalid)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.stream_marker", config={"description_contains": invalid})]), [])

    def test_description_filter_matches_case_insensitively(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.stream_marker", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="stream-marker-description-case",
            data={"broadcaster_user_id": "100", "id": "marker-2",
                  "description": "Starting the FINAL segment", "position_seconds": 30,
                  "created_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.stream_marker", config={"description_contains": "final SEGMENT"})])), 1)


class TwitchCharityCurrencyFilterValidationTests(unittest.TestCase):
    def test_currency_filter_requires_three_uppercase_ascii_letters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.donate", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-currency-validation",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "id": "donation-1",
                  "campaign_id": "campaign-1", "charity_name": "Example Charity",
                  "user_id": "200", "user_login": "donor", "user_name": "Donor",
                  "amount": {"value": 500, "decimal_places": 2, "currency": "USD"},
                  "created_at": "2026-12-27T12:00:00Z"})
        for invalid in ("", "usd", "US", "USDD", "U$D", "ＵＳＤ", None, 42):
            with self.subTest(currency=repr(invalid)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.charity", config={"currency": invalid})]), [])

    def test_valid_currency_filter_matches_donation(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.donate", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-currency-valid",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "id": "donation-1",
                  "campaign_id": "campaign-1", "charity_name": "Example Charity",
                  "user_id": "200", "user_login": "donor", "user_name": "Donor",
                  "amount": {"value": 500, "decimal_places": 2, "currency": "USD"},
                  "created_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.charity", config={"currency": "USD"})])), 1)


class TwitchGoalPayloadCompletenessTests(unittest.TestCase):
    def _event(self, event_type="channel.goal.progress", **overrides):
        data = {
            "broadcaster_user_id": "100", "id": "goal-1", "type": "follower",
            "description": "Followers", "current_amount": 50, "target_amount": 100,
            "started_at": "2026-12-27T12:00:00Z",
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="goal-completeness",
            data=data,
        )

    def test_goal_requires_complete_normalized_fields(self):
        trigger = {"type": "channel.goal", "config": {}}
        required = ("id", "type", "description", "current_amount", "target_amount", "started_at")
        for field in required:
            data = self._event().data
            data.pop(field)
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.goal.progress",
                channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-27T12:00:00Z", delivery_id="goal-missing-" + field,
                data=data,
            )
            with self.subTest(field=field):
                self.assertFalse(NativeActionTriggerRouter()._matches(trigger, event))
        self.assertTrue(NativeActionTriggerRouter()._matches(trigger, self._event()))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(started_at="not-a-timestamp")))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(started_at=None)))
        self.assertTrue(NativeActionTriggerRouter()._matches(trigger, self._event(description="")))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(current_amount=1_000_000_001)))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(target_amount=1_000_000_001)))
        self.assertTrue(NativeActionTriggerRouter()._matches(trigger, self._event(type="x" * 128)))


    def test_goal_end_requires_ordered_end_timestamp(self):
        trigger = {"type": "channel.goal", "config": {}}
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event("channel.goal.end")))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(
            "channel.goal.end", ended_at="2026-12-27T11:59:59Z")))
        self.assertTrue(NativeActionTriggerRouter()._matches(trigger, self._event(
            "channel.goal.end", ended_at="2026-12-27T12:00:01Z")))
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, self._event(
            "channel.goal.progress", ended_at="2026-12-27T12:00:01Z")))


class TwitchGoalTypeFilterValidationTests(unittest.TestCase):
    def test_goal_type_filter_rejects_empty_oversized_and_control_values(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.goal.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="goal-type-validation",
            data={"broadcaster_user_id": "100", "id": "goal-1", "type": "follower",
                  "description": "Followers", "current_amount": 50, "target_amount": 100,
                  "started_at": "2026-12-27T12:00:00Z"})
        for invalid in ("", "x" * 129, "follower\\n", "follower\\x7f", None, 42):
            with self.subTest(goal_type=repr(invalid)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.goal", config={"goal_type": invalid})]), [])

    def test_goal_type_filter_matches_valid_value(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.goal.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="goal-type-valid",
            data={"broadcaster_user_id": "100", "id": "goal-1", "type": "follower",
                  "description": "Followers", "current_amount": 50, "target_amount": 100,
                  "started_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.goal", config={"goal_type": "follower"})])), 1)


class TwitchPollPredictionCounterValidationTests(unittest.TestCase):
    def test_poll_rejects_negative_total_and_choice_vote_counts(self):
        router = NativeActionTriggerRouter()
        base = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.poll.progress", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="poll-negative-counter",
            data={"status": "ACTIVE", "total_votes": -1,
                  "choices": [{"id": "choice-1", "title": "Yes", "votes": 3}]})
        self.assertEqual(router.route(base, [action("reject-total",
            "channel.poll", config={"minimum_votes": 0})]), [])
        negative_choice = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.poll.progress", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="poll-negative-choice",
            data={"status": "ACTIVE", "total_votes": 3,
                  "choices": [{"id": "choice-1", "title": "Yes", "votes": -1}]})
        self.assertEqual(router.route(negative_choice, [action("reject-choice",
            "channel.poll", config={"minimum_choice_votes": 0})]), [])

    def test_prediction_rejects_negative_outcome_counters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.prediction.progress", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="prediction-negative-counter",
            data={"outcomes": [
                {"id": "outcome-1", "title": "Yes", "channel_points": 100, "users": 2},
                {"id": "outcome-2", "title": "No", "channel_points": -1, "users": 1},
            ]})
        self.assertEqual(router.route(event, [action("reject",
            "channel.prediction", config={"minimum_points": 0})]), [])
        self.assertEqual(router.route(event, [action("reject-outcome",
            "channel.prediction", config={"minimum_outcome_users": 0})]), [])


class TwitchHypeTrainContributionValidationTests(unittest.TestCase):
    def test_contribution_filter_rejects_unhashable_and_invalid_types(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-invalid-contribution-type",
            data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                  "total": 100, "progress": 50, "goal": 100,
                  "started_at": "2026-12-27T12:00:00Z",
                  "top_contributions": [{"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": 10}]})
        for invalid in ([], {}, None, 42, ""):
            with self.subTest(contribution_type=repr(invalid)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.hype_train", config={"contribution_type": invalid})]), [])

    def test_contribution_filter_rejects_negative_totals_even_at_zero_threshold(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-negative-contribution",
            data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                  "total": 100, "progress": 50, "goal": 100,
                  "started_at": "2026-12-27T12:00:00Z",
                  "top_contributions": [{"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": -1}]})
        self.assertEqual(router.route(event, [action("reject",
            "channel.hype_train", config={"minimum_contribution_total": 0})]), [])

    def test_valid_contribution_filter_matches(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-valid-contribution",
            data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                  "total": 100, "progress": 50, "goal": 100,
                  "started_at": "2026-12-27T12:00:00Z",
                  "top_contributions": [{"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": 10}]})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.hype_train", config={"contribution_type": "bits",
                "minimum_contribution_total": 10})])), 1)


class TwitchHypeTrainEventCounterValidationTests(unittest.TestCase):
    def test_present_level_and_total_must_be_nonnegative_integers(self):
        router = NativeActionTriggerRouter()
        invalid_values = (-1, True, 1.5, "2")
        for field in ("level", "total"):
            for value in invalid_values:
                event = NormalizedEvent(provider="twitch", platform="twitch",
                    event_type="channel.hype_train.progress", channel_id="100",
                    account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
                    delivery_id=f"hype-train-{field}-{repr(value)}",
                    data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                          "total": 100, "progress": 50, "goal": 100,
                          "started_at": "2026-12-27T12:00:00Z",
                          field: value, "top_contributions": []})
                with self.subTest(field=field, value=repr(value)):
                    self.assertEqual(router.route(event, [action("reject",
                        "channel.hype_train")]), [])

    def test_complete_begin_event_matches_without_optional_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.begin", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-complete-begin",
            data={"broadcaster_user_id": "100", "id": "train-1", "level": 1,
                  "total": 100, "goal": 200, "started_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.hype_train")])), 1)


class TwitchHypeTrainContributionPayloadValidationTests(unittest.TestCase):
    def test_contribution_filters_reject_malformed_event_contribution_records(self):
        router = NativeActionTriggerRouter()
        invalid_records = (
            {"user_id": "not-numeric", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": 10},
            {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": [], "total": 10},
            {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": -1},
            {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": True},
            {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits"},
        )
        for index, contribution in enumerate(invalid_records):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.hype_train.progress", channel_id="100",
                account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"hype-train-malformed-record-{index}",
                data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                      "total": 100, "progress": 50, "goal": 100,
                      "started_at": "2026-12-27T12:00:00Z",
                      "top_contributions": [contribution]})
            with self.subTest(contribution=contribution):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.hype_train", config={"contribution_user_id": "200"})]), [])

    def test_valid_contribution_record_matches_identity_filter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-valid-record",
            data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                  "total": 100, "progress": 50, "goal": 100,
                  "started_at": "2026-12-27T12:00:00Z",
                  "top_contributions": [
                {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": 10}]})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.hype_train", config={"contribution_user_id": "200"})])), 1)


class TwitchHypeTrainMalformedTypeSafetyTests(unittest.TestCase):
    def test_unhashable_event_contribution_type_fails_closed_without_exception(self):
        router = NativeActionTriggerRouter()
        for malformed_type in ([], {}, None, 42):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.hype_train.progress", channel_id="100",
                account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
                delivery_id="hype-train-unhashable-type-" + str(type(malformed_type).__name__),
                data={"broadcaster_user_id": "100", "id": "train-1", "level": 2,
                      "total": 100, "progress": 50, "goal": 100,
                      "started_at": "2026-12-27T12:00:00Z",
                      "top_contributions": [
                    {"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": malformed_type, "total": 10}]})
            with self.subTest(contribution_type=repr(malformed_type)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.hype_train", config={"contribution_user_id": "200"})]), [])


class TwitchPollOptionalCounterValidationTests(unittest.TestCase):
    def test_present_total_votes_is_validated_without_threshold_filter(self):
        router = NativeActionTriggerRouter()
        invalid_values = (-1, True, 1.5, "3", [], {})
        for index, value in enumerate(invalid_values):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.poll.progress", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"poll-invalid-total-{index}",
                data={"total_votes": value})
            with self.subTest(total_votes=repr(value)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.poll")]), [])

    def test_partial_total_vote_payloads_are_rejected(self):
        router = NativeActionTriggerRouter()
        for index, data in enumerate(({"total_votes": 0}, {})):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.poll.begin", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"poll-partial-total-{index}", data=data)
            with self.subTest(data=data):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.poll")]), [])


class TwitchPredictionTopPredictorIdentityValidationTests(unittest.TestCase):
    def test_end_event_rejects_malformed_predictor_login(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.prediction.end", channel_id="100", account_id="100",
            actor_id=None, occurred_at="2026-12-27T12:06:00Z",
            delivery_id="prediction-malformed-top-predictor-login",
            data={"broadcaster_user_id": "100", "id": "prediction-1", "title": "Winner?",
                "started_at": "2026-12-27T12:00:00Z", "locks_at": "2026-12-27T12:05:00Z",
                "locked_at": "2026-12-27T12:05:00Z", "ended_at": "2026-12-27T12:06:00Z",
                "outcomes": [{"id": "yes", "title": "Yes", "color": "BLUE",
                    "channel_points": 10, "users": 1},
                    {"id": "no", "title": "No", "color": "PINK",
                    "channel_points": 10, "users": 1}],
                "winning_outcome_id": "yes", "top_predictors": [
                    {"user_id": "200", "user_login": "bad login", "user_name": "Bad Login",
                     "channel_points_used": 5, "channel_points_won": 10}]})
        self.assertFalse(NativeActionTriggerRouter()._matches(trigger, event))

class TwitchPredictionOptionalPayloadValidationTests(unittest.TestCase):
    @staticmethod
    def _event(delivery_id, outcomes):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.prediction.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery_id,
            data={"broadcaster_user_id": "100", "id": "prediction-1",
                "title": "Winner?", "started_at": "2026-12-27T12:00:00Z",
                "locks_at": "2026-12-27T12:05:00Z", "outcomes": outcomes})

    @staticmethod
    def _prediction_outcome(*, channel_points=10, users=1):
        return {"id": "outcome-1", "title": "Yes", "color": "BLUE",
                "channel_points": channel_points, "users": users}

    def test_present_prediction_outcome_counters_are_validated_without_thresholds(self):
        router = NativeActionTriggerRouter()
        invalid_values = (-1, True, 1.5, "4", [], {})
        for index, value in enumerate(invalid_values):
            outcomes = [self._prediction_outcome(channel_points=value),
                        {"id": "outcome-2", "title": "No", "color": "PINK",
                         "channel_points": 10, "users": 1}]
            event = self._event(f"prediction-invalid-counter-{index}", outcomes)
            with self.subTest(counter=repr(value)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.prediction")]), [])

    def test_present_prediction_outcomes_must_be_a_list_of_objects(self):
        router = NativeActionTriggerRouter()
        for index, outcomes in enumerate(({}, "invalid", [None], ["outcome"])):
            event = self._event(f"prediction-invalid-outcomes-{index}", outcomes)
            with self.subTest(outcomes=repr(outcomes)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.prediction")]), [])

    def test_zero_prediction_outcome_counters_are_supported_without_thresholds(self):
        router = NativeActionTriggerRouter()
        for index, outcomes in enumerate((
            [self._prediction_outcome(channel_points=0, users=0),
             {"id": "outcome-2", "title": "No", "color": "PINK",
              "channel_points": 0, "users": 0}],
            [self._prediction_outcome(),
             {"id": "outcome-2", "title": "No", "color": "PINK",
              "channel_points": 10, "users": 1}],
        )):
            event = self._event(f"prediction-valid-counter-{index}", outcomes)
            with self.subTest(outcomes=outcomes):
                self.assertEqual(len(router.route(event, [action("match",
                    "channel.prediction")])), 1)


class TwitchPollOptionalChoicePayloadValidationTests(unittest.TestCase):
    def test_present_choice_vote_counters_are_validated_without_filters(self):
        router = NativeActionTriggerRouter()
        invalid_values = (-1, True, 1.5, "2", [], {})
        for index, value in enumerate(invalid_values):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.poll.progress", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"poll-invalid-choice-votes-{index}",
                data={"choices": [{"id": "choice-1", "votes": value}]})
            with self.subTest(votes=repr(value)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.poll")]), [])

    def test_present_choices_must_be_a_list_of_objects(self):
        router = NativeActionTriggerRouter()
        for index, choices in enumerate(({}, "invalid", [None], ["choice"])):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.poll.progress", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"poll-invalid-choices-{index}", data={"choices": choices})
            with self.subTest(choices=repr(choices)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.poll")]), [])

    def test_partial_choice_vote_payloads_are_rejected(self):
        router = NativeActionTriggerRouter()
        for index, data in enumerate((
            {"choices": [{"id": "choice-1", "votes": 0}]},
            {"choices": [{"id": "choice-1"}]},
            {},
        )):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.poll.begin", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"poll-partial-choice-votes-{index}", data=data)
            with self.subTest(data=data):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.poll")]), [])


class TwitchSubscriptionEventTierValidationTests(unittest.TestCase):
    @staticmethod
    def _event(delivery_id, data):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery_id,
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer", "is_gift": False,
                  "cumulative_months": 1, "duration_months": 1,
                  "message": {"text": "Thanks for the support!"},
                  **data})

    def test_present_event_tier_requires_supported_string_value(self):
        router = NativeActionTriggerRouter()
        invalid_tiers = ("", "100", "4000", 1000, True, None, [], {})
        for index, tier in enumerate(invalid_tiers):
            event = self._event(f"subscription-invalid-tier-{index}",
                {"event_type": "channel.subscription.message", "tier": tier})
            with self.subTest(tier=repr(tier)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.subscription")]), [])

    def test_supported_event_tiers_and_omitted_legacy_tier_remain_valid(self):
        router = NativeActionTriggerRouter()
        for index, data in enumerate((
            {"event_type": "channel.subscription.message", "tier": "1000"},
            {"event_type": "channel.subscription.message", "tier": "2000"},
            {"event_type": "channel.subscription.message", "tier": "3000"},
            {"event_type": "channel.subscription.message"},
        )):
            event = self._event(f"subscription-valid-tier-{index}", data)
            with self.subTest(data=data):
                self.assertEqual(len(router.route(event, [action("match",
                    "channel.subscription")])), 1, msg=repr(data))


class TwitchRewardRedemptionPayloadValidationTests(unittest.TestCase):
    @staticmethod
    def _event(reward, delivery_id):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery_id,
            data={"redemption_id": "redemption-1", "broadcaster_user_id": "100",
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "user_input": "", "status": "UNFULFILLED",
                "redeemed_at": "2026-12-27T12:00:00Z", "reward": reward})

    def test_reward_payload_requires_id_title_and_nonnegative_integer_cost(self):
        router = NativeActionTriggerRouter()
        invalid_rewards = (
            {"id": "", "title": "Reward", "prompt": "", "cost": 1},
            {"id": "bad id", "title": "Reward", "prompt": "", "cost": 1},
            {"id": "12345", "title": "", "prompt": "", "cost": 1},
            {"id": "12345", "title": "Reward", "prompt": "", "cost": -1},
            {"id": "12345", "title": "Reward", "prompt": "", "cost": True},
            {"id": "12345", "title": "Reward", "prompt": "", "cost": 1.5},
            {"id": "12345", "title": "Reward", "prompt": "", "cost": "100"},
            {"title": "Reward", "prompt": "", "cost": 1},
            {"id": "12345", "prompt": "", "cost": 1},
            {"id": "12345", "title": "Reward", "prompt": ""},
        )
        for index, reward in enumerate(invalid_rewards):
            event = self._event(reward, f"reward-invalid-payload-{index}")
            with self.subTest(reward=reward):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.reward_redemption")]), [])

    def test_valid_reward_payload_matches_without_cost_threshold(self):
        router = NativeActionTriggerRouter()
        event = self._event(
            {"id": "12345", "title": "Reward", "prompt": "", "cost": 100},
            "reward-valid-payload",
        )
        self.assertEqual(len(router.route(event, [action("match",
            "channel.reward_redemption")])), 1)
        uuid_event = replace(event, data={
            **event.data,
            "reward": {"id": "92af127c-7326-4483-a52b-b0da0be61c01",
                       "title": "Reward", "prompt": "", "cost": 100},
        })
        self.assertEqual(len(router.route(uuid_event, [action(
            "uuid-match", "channel.reward_redemption",
        )])), 1)


class TwitchRewardRedemptionUpdateIdentityTests(unittest.TestCase):
    def test_status_update_requires_a_valid_redemption_id(self):
        router = NativeActionTriggerRouter()
        base = {
            "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 100},
            "status": "fulfilled",
        }
        for index, redemption_id in enumerate((None, "", " " , "r" * 65, 123)):
            event = redemption_event(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption_update", channel_id="100",
                account_id="100", actor_id="200",
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"reward-update-invalid-id-{index}",
                data={**base, "redemption_id": redemption_id},
            )
            with self.subTest(redemption_id=redemption_id):
                self.assertEqual(router.route(event, [action(
                    "reject", "channel.reward_redemption_update")]), [])
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="reward-update-valid-id",
            data={**base, "redemption_id": "redemption-123"},
        )
        self.assertEqual(len(router.route(event, [action(
            "match", "channel.reward_redemption_update",
            config={"redemption_id": "redemption-123", "status": "fulfilled"})])), 1)


class TwitchRewardRedemptionStatusAndInputValidationTests(unittest.TestCase):
    def test_status_is_required_and_must_be_a_supported_string(self):
        router = NativeActionTriggerRouter()
        invalid_statuses = (None, "", "pending", "unknown", 1, True, [], {})
        for index, status in enumerate(invalid_statuses):
            event = redemption_event(provider="twitch", platform="twitch",
                event_type="channel.reward_redemption", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"reward-invalid-status-{index}",
                data={"reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 1},
                      "status": status})
            with self.subTest(status=repr(status)):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.reward_redemption")]), [])
        missing = redemption_event(provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="reward-missing-status",
            data={"reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 1}},
            omit_fields=("status",))
        self.assertEqual(router.route(missing, [action("reject",
            "channel.reward_redemption")]), [])

    def test_user_input_must_be_string_and_within_provider_limit(self):
        router = NativeActionTriggerRouter()
        invalid_inputs = (None, 1, True, [], {}, "x" * 501)
        for index, user_input in enumerate(invalid_inputs):
            event = redemption_event(provider="twitch", platform="twitch",
                event_type="channel.reward_redemption", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"reward-invalid-input-{index}",
                data={"reward": {"id": "12345", "title": "Reward", "cost": 1},
                      "status": "unfulfilled", "user_input": user_input})
            with self.subTest(user_input=repr(user_input)[:40]):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.reward_redemption")]), [])

    def test_status_matching_is_case_insensitive_and_empty_input_is_valid(self):
        router = NativeActionTriggerRouter()
        event = redemption_event(provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="reward-valid-status-input",
            data={"reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 100},
                  "status": "UNFULFILLED", "user_input": ""})
        self.assertEqual(len(router.route(event, [action("match",
            "channel.reward_redemption", config={"status": "unfulfilled"})])), 1)


class TwitchRewardRedemptionLifecycleActionVariableTests(unittest.TestCase):
    def test_status_flags_are_exclusive_and_case_insensitive(self):
        for index, (status, expected) in enumerate((
            ("unfulfilled", "redemptionUnfulfilled"),
            ("FULFILLED", "redemptionFulfilled"),
            ("Canceled", "redemptionCanceled"),
        )):
            with self.subTest(status=status):
                event = redemption_event(
                    provider="twitch", platform="twitch",
                    event_type=("channel.reward_redemption_update" if status.casefold() == "canceled" else "channel.reward_redemption"), channel_id="100",
                    account_id="100", actor_id="200", occurred_at=None,
                    delivery_id=f"reward-status-flags-{index}",
                    data={"broadcaster_user_id": "100", "user_id": "200",
                          "reward": {"id": "12345", "title": "Reward", "cost": 1},
                          "status": status},
                )
                trigger_type = ("channel.reward_redemption_update"
                                if status.casefold() == "canceled"
                                else "channel.reward_redemption")
                args = NativeActionTriggerRouter().route(
                    event, [action("reward", trigger_type)]
                )[0][1].arguments.snapshot()
                for key in ("redemptionUnfulfilled", "redemptionFulfilled",
                            "redemptionCanceled"):
                    self.assertEqual(args[key], key == expected)
                if status.casefold() == "canceled":
                    self.assertTrue(args["redemptionStatusUpdated"])
                else:
                    self.assertNotIn("redemptionStatusUpdated", args)

    def test_redemption_status_exposes_boolean_and_terminal_aliases(self):
        for status, terminal in (
            ("unfulfilled", False), ("fulfilled", True), ("canceled", True),
        ):
            with self.subTest(status=status):
                event = redemption_event(
                    provider="twitch", platform="twitch",
                    event_type=("channel.reward_redemption" if status == "unfulfilled"
                                else "channel.reward_redemption_update"),
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at=None, delivery_id=f"redemption-status-alias-{status}",
                    data={"broadcaster_user_id": "100", "user_id": "200",
                          "redemption_id": "redemption-1", "status": status,
                          "reward": {"id": "12345", "title": "Reward",
                                     "prompt": "", "cost": 250}},
                )
                trigger_type = ("channel.reward_redemption" if status == "unfulfilled"
                                else "channel.reward_redemption_update")
                routed = NativeActionTriggerRouter().route(
                    event, [action("redemption-status", trigger_type)]
                )
                self.assertEqual(len(routed), 1, msg=f"status={status!r}, event={event.data!r}")
                args = routed[0][1].arguments.snapshot()
                self.assertEqual(args["redemptionStatusNormalized"], status)
                self.assertEqual(args["redemptionStatusIsTerminal"], terminal)
                self.assertEqual(args["redemptionIsUnfulfilled"], status == "unfulfilled")
                self.assertEqual(args["redemptionIsFulfilled"], status == "fulfilled")
                self.assertEqual(args["redemptionIsCanceled"], status == "canceled")

    def test_redemption_input_metadata_distinguishes_empty_and_nonempty_input(self):
        for user_input, has_input, expected_length in (
            ("Dance please", True, 12),
            ("", False, 0),
            ("   ", False, 3),
        ):
            event = redemption_event(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption", channel_id="100",
                account_id="100", actor_id="200", occurred_at=None,
                delivery_id=f"redemption-input-{expected_length}-{has_input}",
                data={"broadcaster_user_id": "100", "user_id": "200",
                      "redemption_id": "redemption-1", "status": "unfulfilled",
                      "user_input": user_input,
                      "reward": {"id": "12345", "title": "Reward",
                                 "prompt": "Request", "cost": 250}},
            )
            args = NativeActionTriggerRouter().route(
                event, [action("redemption-input", "channel.reward_redemption")]
            )[0][1].arguments.snapshot()
            self.assertEqual(args["redemptionHasUserInput"], has_input)
            self.assertEqual(args["redemptionInputIsEmpty"], not has_input)
            self.assertEqual(args["redemptionUserInputLength"], expected_length)

    def test_redemption_input_metadata_omitted_for_invalid_input_type(self):
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="redemption-input-invalid",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "redemption_id": "redemption-1", "status": "unfulfilled",
                  "user_input": ["invalid"],
                  "reward": {"id": "12345", "title": "Reward",
                             "prompt": "Request", "cost": 250}},
        )
        self.assertEqual(NativeActionTriggerRouter().route(
            event, [action("redemption-input-invalid", "channel.reward_redemption")]
        ), [])

    def test_redemption_cost_is_exposed_through_all_compatibility_aliases(self):
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="reward-cost-aliases",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "redemption_id": "redemption-1", "status": "unfulfilled",
                  "reward": {"id": "12345", "title": "Reward",
                             "prompt": "Choose", "cost": 250}},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("reward-cost", "channel.reward_redemption")]
        )[0][1].arguments.snapshot()
        for key in ("rewardCost", "reward_cost", "redemptionCost",
                    "redemption_cost", "twitchRedemptionCost"):
            self.assertEqual(args[key], 250)

    def test_redemption_cost_aliases_reject_boolean_and_out_of_range_values(self):
        for invalid_cost in (True, -1, 2_147_483_648, "250"):
            event = redemption_event(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption", channel_id="100",
                account_id="100", actor_id="200", occurred_at=None,
                delivery_id=f"reward-cost-invalid-{invalid_cost}",
                data={"broadcaster_user_id": "100", "user_id": "200",
                      "redemption_id": "redemption-1", "status": "unfulfilled",
                      "reward": {"id": "12345", "title": "Reward",
                                 "prompt": "Choose", "cost": invalid_cost}},
            )
            self.assertEqual(NativeActionTriggerRouter().route(
                event, [action("reward-cost-invalid", "channel.reward_redemption")]
            ), [])

    def test_redemption_add_exposes_explicit_event_type_and_timestamp(self):
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="reward-added-metadata",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "redemption_id": "redemption-1",
                  "redeemed_at": "2026-12-28T12:00:00Z",
                  "status_updated_at": "2026-12-28T12:05:00Z",
                  "reward": {"id": "12345", "title": "Reward", "prompt": "Redeem this reward", "cost": 100},
                  "status": "unfulfilled"},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("reward", "channel.reward_redemption")]
        )[0][1].arguments.snapshot()
        self.assertTrue(args["redemptionAdded"])
        self.assertEqual(args["redemptionEventType"], "add")
        self.assertEqual(args["redemptionRedeemedAt"], "2026-12-28T12:00:00Z")
        self.assertEqual(args["redeemedAt"], "2026-12-28T12:00:00Z")
        self.assertEqual(args["redeemed_at"], "2026-12-28T12:00:00Z")
        self.assertNotIn("redemptionStatusUpdated", args)

    def test_redemption_update_exposes_event_type_and_timestamp(self):
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-28T12:05:00Z",
            delivery_id="reward-updated-metadata",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "redemption_id": "redemption-1",
                  "redeemed_at": "2026-12-28T12:00:00Z",
                  "reward": {"id": "12345", "title": "Reward", "prompt": "Redeem this reward", "cost": 100},
                  "status": "fulfilled"},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("reward", "channel.reward_redemption_update")]
        )[0][1].arguments.snapshot()
        self.assertTrue(args["redemptionStatusUpdated"])
        self.assertEqual(args["redemptionEventType"], "update")
        self.assertEqual(args["redemptionRedeemedAt"], "2026-12-28T12:00:00Z")
        self.assertEqual(args["redemptionStatusUpdatedAt"], "2026-12-28T12:05:00Z")
        self.assertEqual(args["statusUpdatedAt"], "2026-12-28T12:05:00Z")
        self.assertEqual(args["status_updated_at"], "2026-12-28T12:05:00Z")

    def test_redemption_update_marks_status_lifecycle(self):
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="reward-status-updated",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "redemption_id": "redemption-1",
                  "reward": {"id": "12345", "title": "Reward", "cost": 1},
                  "status": "fulfilled"},
        )
        args = NativeActionTriggerRouter().route(
            event, [action("reward", "channel.reward_redemption_update")]
        )[0][1].arguments.snapshot()
        self.assertTrue(args["redemptionStatusUpdated"])
        self.assertTrue(args["redemptionFulfilled"])
        self.assertFalse(args["redemptionUnfulfilled"])
        self.assertFalse(args["redemptionCanceled"])

class TwitchRewardRedemptionStringBoundaryTests(unittest.TestCase):
    def test_reward_id_and_title_respect_provider_length_limits(self):
        router = NativeActionTriggerRouter()
        invalid_rewards = (
            {"id": "1" * 65, "title": "Reward", "prompt": "", "cost": 1},
            {"id": "12345", "title": "T" * 46, "prompt": "", "cost": 1},
        )
        for index, reward in enumerate(invalid_rewards):
            event = redemption_event(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"reward-overlong-string-{index}", data={"reward": reward},
            )
            with self.subTest(reward_lengths=(len(reward["id"]), len(reward["title"]))):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.reward_redemption")]), [])

    def test_maximum_reward_id_and_title_lengths_are_accepted(self):
        router = NativeActionTriggerRouter()
        event = redemption_event(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="reward-maximum-string-lengths",
            data={"reward": {"id": "1" * 64, "title": "T" * 45,
                             "prompt": "", "cost": 1}},
        )
        self.assertEqual(len(router.route(event, [action("match",
            "channel.reward_redemption")])), 1)




class TwitchSubscriptionActorPayloadValidationTests(unittest.TestCase):
    @staticmethod
    def _event(delivery_id, actor_fields):
        return subscription_event(provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery_id,
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer",
                  "event_type": "channel.subscription.message", "is_gift": False,
                  "cumulative_months": 1, "duration_months": 1,
                  "message": {"text": "Thanks for the support!"}, **actor_fields})

    def test_present_actor_identity_fields_are_validated_without_filters(self):
        router = NativeActionTriggerRouter()
        malformed = (
            {"user_id": "not-numeric"},
            {"user_id": "１２３"},
            {"user_id": True},
            {"user_login": ""},
            {"user_login": "invalid login"},
            {"user_login": "x" * 26},
            {"user_login": "éclair"},
            {"user_login": None},
        )
        for index, fields in enumerate(malformed):
            event = self._event(f"subscription-invalid-actor-{index}", fields)
            with self.subTest(fields=fields):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.subscription")]), [])

    def test_valid_mixed_case_login_and_omitted_identity_remain_supported(self):
        router = NativeActionTriggerRouter()
        for index, fields in enumerate(({"user_id": "200", "user_login": "Some_User",
                                         "user_name": "Some User"}, {})):
            event = self._event(f"subscription-valid-actor-{index}", fields)
            with self.subTest(fields=fields):
                self.assertEqual(len(router.route(event, [action("match",
                    "channel.subscription")])), 1)


class TwitchCheerUnfilteredPayloadValidationTests(unittest.TestCase):
    def test_negative_bits_rejected_even_without_threshold_filter(self):
        router = NativeActionTriggerRouter()
        for index, bits in enumerate((-1, -100)):
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.cheer", channel_id="100",
                account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"cheer-negative-bits-{index}",
                data={"bits": bits, "message": "cheer"})
            with self.subTest(bits=bits):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.cheer")]), [])

    def test_zero_bits_is_rejected_without_threshold_filter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.cheer", channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="cheer-zero-bits",
            data={"broadcaster_user_id":"100","broadcaster_user_login":"broadcaster",
                "broadcaster_user_name":"Broadcaster","user_id":"200","user_login":"cheerer",
                "user_name":"Cheerer","is_anonymous":False,"bits":0,"message":""})
        self.assertEqual(router.route(event, [action("reject","channel.cheer")]), [])


class TwitchSubscriptionOptionalCounterPayloadValidationTests(unittest.TestCase):
    @staticmethod
    def _event(delivery_id, data):
        return subscription_event(provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery_id, data=data)

    def test_present_subscription_counters_are_nonnegative_integers(self):
        router = NativeActionTriggerRouter()
        fields = ("cumulative_months", "streak_months", "duration_months",
                  "total", "cumulative_total")
        invalid_values = (-1, True, 1.5, "2", [], {})
        for field in fields:
            for index, value in enumerate(invalid_values):
                event = self._event(f"subscription-counter-{field}-{index}",
                                    {field: value})
                with self.subTest(field=field, value=repr(value)):
                    self.assertEqual(router.route(event, [action("reject",
                        "channel.subscription")]), [])

    def test_zero_optional_counters_and_omitted_streak_remain_valid(self):
        router = NativeActionTriggerRouter()
        for index, data in enumerate((
            {"cumulative_months": 1, "duration_months": 1,
             "total": 0, "cumulative_total": 0},
            {"cumulative_months": 1, "duration_months": 1},
        )):
            event = self._event(f"subscription-counter-valid-{index}", data)
            with self.subTest(data=data):
                self.assertEqual(len(router.route(event, [action("match",
                    "channel.subscription")])), 1)

    def test_zero_required_or_present_streak_months_are_rejected(self):
        router = NativeActionTriggerRouter()
        for data in (
            {"cumulative_months": 0, "duration_months": 1},
            {"cumulative_months": 1, "duration_months": 0},
            {"cumulative_months": 2, "duration_months": 1, "streak_months": 0},
        ):
            event = self._event("subscription-counter-zero-required", data)
            with self.subTest(data=data):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.subscription")]), [])




class TwitchNoticeIdentityIsolationTests(unittest.TestCase):
    def test_non_raid_notice_user_does_not_populate_raid_variables(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.notification",
            channel_id="100", actor_id="viewer-9",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="notice-watch-streak",
            data={"broadcaster_user_id": "100", "notice_type": "watch_streak",
                  "notice_data": {"watch_streak": {
                      "user_id": "viewer-9", "user_login": "viewer",
                      "user_name": "Viewer", "streak": 5, "total": 12,
                  }}},
        )
        matches = router.route(event, [action("notice-vars", "channel.chat.notification",
            config={"notice_types": ["watch_streak"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["watchStreak"], 5)
        self.assertEqual(args["watchStreakTotal"], 12)
        self.assertNotIn("raidUserId", args)
        self.assertNotIn("raidUserLogin", args)
        self.assertNotIn("raidUserName", args)

    def test_raid_notice_exposes_raid_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.notification",
            channel_id="100", actor_id="300",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="notice-raid",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "notice_type": "raid",
                  "notice_data": {"raid": {
                      "user_id": "300", "user_login": "raider",
                      "user_name": "Raider",
                  }}},
        )
        matches = router.route(event, [action("notice-vars", "channel.chat.notification",
            config={"notice_types": ["raid"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["raidUserId"], "300")
        self.assertEqual(args["raidUserLogin"], "raider")
        self.assertEqual(args["raidUserName"], "Raider")


if __name__ == "__main__":
    unittest.main()


class AccountScopedTriggerFilterRoutingTests(unittest.TestCase):
    def test_account_id_filter_matches_only_the_verified_event_account(self):
        router = NativeActionTriggerRouter()
        matching = NormalizedEvent(provider="internal", platform="internal",
            event_type="custom.event", channel_id="channel-shared",
            account_id="account-a", actor_id="actor-1",
            occurred_at=None, delivery_id="account-a-event",
            data={"event_name": "scope.event"})
        other = NormalizedEvent(provider="internal", platform="internal",
            event_type="custom.event", channel_id="channel-shared",
            account_id="account-b", actor_id="actor-1",
            occurred_at=None, delivery_id="account-b-event",
            data={"event_name": "scope.event"})
        definition = [action("account-only", "custom.event",
            config={"event_name": "scope.event", "account_id": "account-a"})]
        self.assertTrue(router._matches(definition[0]["triggers"][0], matching),
                        msg=f"event={matching!r}, trigger={definition[0]['triggers'][0]!r}")
        self.assertEqual([item[0] for item in router.route(matching, definition)], ["account-only"])
        self.assertEqual(router.route(other, definition), [])

    def test_account_id_filter_does_not_fall_back_to_channel_id(self):
        event = NormalizedEvent(provider="internal", platform="internal",
            event_type="custom.event", channel_id="account-a", account_id=None,
            actor_id="actor-1", occurred_at=None, delivery_id="missing-account",
            data={"event_name": "scope.event"})
        definition = [action("account-only", "custom.event",
            config={"event_name": "scope.event", "account_id": "account-a"})]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])

    def test_platform_channel_and_actor_filters_are_enforced(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="internal", platform="internal",
            event_type="custom.event", channel_id="channel-1",
            account_id="account-1", actor_id="actor-1", occurred_at=None,
            delivery_id="common-scope-event", data={"event_name": "scope.event"})
        for key, value in (("platform", "internal"), ("channel_id", "channel-1"),
                           ("actor_id", "actor-1")):
            with self.subTest(key=key):
                scoped_event = replace(event, delivery_id=f"common-scope-{key}")
                definition = [action("scoped", "custom.event",
                    config={"event_name": "scope.event", key: value})]
                self.assertTrue(router._matches(definition[0]["triggers"][0], scoped_event),
                                msg=f"scope key={key}, event={scoped_event!r}")
                self.assertEqual([item[0] for item in router.route(scoped_event, definition)], ["scoped"])
                mismatch_event = replace(event, delivery_id=f"common-scope-mismatch-{key}")
                definition = [action("scoped", "custom.event",
                    config={"event_name": "scope.event", key: "mismatch"})]
                self.assertEqual(router.route(mismatch_event, definition), [])




class AdBreakTriggerRoutingTests(unittest.TestCase):
    def test_routes_native_twitch_ad_break_started_event(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="ad-break-delivery",
            data={"broadcaster_user_id":"100","broadcaster_user_login":"streamer",
                  "broadcaster_user_name":"Streamer","duration_seconds":30,
                  "started_at":"2026-12-24T12:00:00Z","is_automatic":True,
                  "requester_user_id":"200","requester_user_login":"requester",
                  "requester_user_name":"Requester"},
        )
        definition = [action("ad-break-action","channel.ad_break.begin",config={
            "platform":"twitch","channel_id":"100","actor_id":"200"})]
        matches = NativeActionTriggerRouter().route(event, definition)
        self.assertEqual([item[0] for item in matches], ["ad-break-action"])
        self.assertEqual(matches[0][1].lookup("event_type").value, "channel.ad_break.begin")

    def test_ad_break_trigger_does_not_match_other_channels_or_event_families(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="300", account_id="300", actor_id="400",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="other-ad-break",
            data={"broadcaster_user_id":"300","broadcaster_user_login":"otherstreamer",
                  "broadcaster_user_name":"Other Streamer","duration_seconds":30,
                  "started_at":"2026-12-24T12:00:00Z","is_automatic":False,
                  "requester_user_id":"400","requester_user_login":"requester",
                  "requester_user_name":"Requester"},
        )
        definition = [action("ad-break-action","channel.ad_break.begin",config={"channel_id":"100"})]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        follow = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="follow-not-ad-break",
            data={"broadcaster_user_id":"100","broadcaster_user_login":"streamer",
                  "broadcaster_user_name":"Streamer","user_id":"200",
                  "user_login":"viewer","user_name":"Viewer",
                  "followed_at":"2026-12-24T12:00:00Z"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(follow, definition), [])


class TriggerFilterLengthValidationTests(unittest.TestCase):
    def test_rejects_oversized_common_chat_and_reward_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="viewer-1",
            occurred_at=None, delivery_id="oversized-trigger-filter",
            data={"reward":{"id":"12345","title":"Reward","cost":10}, "user_input":"hello"},
        )
        cases = [
            {"channel_id": "c" * 257},
            {"actor_id": "a" * 257},
            {"reward_title": "r" * 257},
            {"user_input_contains": "u" * 501},
        ]
        for config in cases:
            with self.subTest(config_key=next(iter(config))):
                self.assertEqual(NativeActionTriggerRouter().route(
                    event, [action("filtered", "channel.reward_redemption", config=config)]
                ), [])

    def test_rejects_oversized_chat_message_filter(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="viewer-1", occurred_at=None,
            delivery_id="oversized-chat-filter", data={"text":"hello"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(
            event, [action("chat", "chat.message", config={"message_contains":"x" * 501})]
        ), [])


class RaidSourceChannelFilterValidationTests(unittest.TestCase):
    def test_rejects_empty_oversized_and_control_character_source_channel_ids(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="target-channel", account_id="target-channel", actor_id="source-channel",
            occurred_at=None, delivery_id="raid-source-filter-validation",
            data={"from_broadcaster_user_id": "source-channel", "viewers": 10},
        )
        for source_id in ("", "x" * 257, "source\\nchannel"):
            with self.subTest(source_id=source_id):
                self.assertEqual(NativeActionTriggerRouter().route(
                    event, [action("raid", "channel.raid", config={"source_channel_id": source_id})]
                ), [])


class RewardRedemptionUpdateTriggerRoutingTests(unittest.TestCase):
    def test_routes_status_update_with_shared_reward_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption_update",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:20:00Z", delivery_id="reward-update-delivery",
            data={
                "redemption_id": "redemption-1",
                "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer", "status": "fulfilled",
                "user_input": "hello", "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250},
            },
        )
        definition = [action("updated", "channel.reward_redemption_update", config={
            "channel_id":"100","actor_id":"200","reward_id":"12345",
            "status":"fulfilled","minimum_cost":200,
        })]
        matches = NativeActionTriggerRouter().route(event, definition)
        self.assertEqual([item[0] for item in matches], ["updated"])
        self.assertEqual(matches[0][1].lookup("event_type").value, "channel.reward_redemption_update")

    def test_new_redemption_trigger_does_not_match_status_update_and_vice_versa(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption_update",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:20:00Z", delivery_id="update-only",
            data={
                "redemption_id": "redemption-1",
                "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer", "status": "canceled",
                "user_input": "", "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "12345", "title": "R", "prompt": "", "cost": 1},
            },
        )
        self.assertEqual(NativeActionTriggerRouter().route(event, [action("new","channel.reward_redemption")]), [])
        matches = NativeActionTriggerRouter().route(event, [action("update","channel.reward_redemption_update")])
        self.assertEqual([item[0] for item in matches], ["update"])

    def test_status_update_only_routes_fulfilled_or_canceled_transitions(self):
        router = NativeActionTriggerRouter()
        base = {
            "redemption_id": "redemption-1",
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer", "user_input": "",
            "status": "fulfilled", "redeemed_at": "2026-12-24T12:15:00Z",
            "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 10},
        }
        def event_for(status):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption_update", channel_id="100",
                account_id="100", actor_id="200",
                occurred_at="2026-12-24T12:16:00Z",
                delivery_id=f"redemption-update-{status}",
                data={**base, "status": status},
            )
        trigger = action("update", "channel.reward_redemption_update")
        for status in ("fulfilled", "canceled"):
            with self.subTest(status=status):
                self.assertEqual(len(router.route(event_for(status), [trigger])), 1)
        for status in ("unfulfilled", "unknown"):
            with self.subTest(status=status):
                self.assertEqual(router.route(event_for(status), [trigger]), [])

    def test_status_update_rejects_malformed_present_string_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption_update",
            channel_id="100", account_id="100", actor_id="actor-1",
            occurred_at=None, delivery_id="malformed-update-filter",
            data={"status":"fulfilled","reward":{"id":"12345","title":"R","cost":1}},
        )
        for field in ("reward_id", "reward_title", "status", "user_input_contains"):
            with self.subTest(field=field):
                definition = [action("update", "channel.reward_redemption_update", config={field: None})]
                self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


class SubscriptionEventTypeFilterRoutingTests(unittest.TestCase):
    def test_subscription_trigger_can_match_only_subscription_end_events(self):
        event = subscription_event(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.end", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:30:00Z", delivery_id="sub-end-delivery",
            data={"user_id": "200", "user_login": "viewer",
                  "user_name": "Viewer", "tier": "1000", "is_gift": False},
        )
        definition = [action("sub-end", "channel.subscription", config={
            "event_types": ["channel.subscription.end"],
        })]
        matches = NativeActionTriggerRouter().route(event, definition)
        self.assertEqual([item[0] for item in matches], ["sub-end"])

    def test_subscription_subtype_filter_supports_gift_and_resub_message(self):
        router = NativeActionTriggerRouter()
        gift = subscription_event(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="300",
            occurred_at=None, delivery_id="gift-sub-delivery",
            omit_fields=("is_gift",),
            data={"user_id": "300", "user_login": "gifter",
                  "user_name": "Gifter", "tier": "1000",
                  "is_anonymous": False, "total": 5},
        )
        resub = subscription_event(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at=None, delivery_id="resub-message-delivery",
            data={"user_id": "200", "user_login": "viewer",
                  "user_name": "Viewer", "tier": "2000",
                  "cumulative_months": 3, "duration_months": 1,
                  "message": {"text": "Thanks for subscribing!"}},
        )
        gift_definition = [action("gift-only", "channel.subscription", config={
            "event_types": ["channel.subscription.gift"],
        })]
        resub_definition = [action("resub-only", "channel.subscription", config={
            "event_types": ["channel.subscription.message"],
        })]
        self.assertTrue(router._matches(gift_definition[0]["triggers"][0], gift), msg=repr(gift.data))
        self.assertEqual([item[0] for item in router.route(gift, gift_definition)], ["gift-only"])
        self.assertEqual(router.route(gift, resub_definition), [])
        self.assertEqual([item[0] for item in router.route(resub, resub_definition)], ["resub-only"])
        self.assertEqual(router.route(resub, gift_definition), [])

    def test_subscription_subtype_filter_excludes_other_subscription_events(self):
        event = subscription_event(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-24T12:30:00Z", delivery_id="sub-new-delivery",
            data={"user_id":"200","user_login":"viewer","user_name":"Viewer",
                  "tier":"1000","is_gift":False},
        )
        definition = [action("sub-end", "channel.subscription", config={
            "event_types":["channel.subscription.end"],
        })]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


    
    def test_routed_context_carries_canonical_viewer_identity_only_with_explicit_account(self):
        follow_data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer",
            "followed_at": "2026-12-24T12:00:00Z",
        }
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="account-1", actor_id="200",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="viewer-identity-explicit",
            data=follow_data,
        )
        context = NativeActionTriggerRouter().route(
            event, [action("identity", "channel.follow")]
        )[0][1]
        self.assertEqual(context.lookup("actor_identity").value, {
            "provider": "twitch", "platform": "twitch", "account_id": "account-1",
            "actor_id": "200",
            "key": '["twitch","twitch","account-1","200"]',
        })

        legacy = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="viewer-identity-legacy",
            data=follow_data,
        )
        legacy_context = NativeActionTriggerRouter().route(
            legacy, [action("legacy", "channel.follow")]
        )[0][1]
        self.assertIsNone(legacy_context.lookup("actor_identity").value)
        self.assertEqual(legacy_context.lookup("account_id").value, "100")

    def test_non_twitch_channel_scope_is_not_inferred_as_account_identity(self):
        event = NormalizedEvent(
            provider="youtube", platform="youtube", event_type="channel.chat.message",
            channel_id="channel-yt-1", actor_id="viewer-yt-1",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="youtube-no-account",
            data={"text": "hello"},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("chat", "chat.message")]
        )
        self.assertEqual(len(matches), 1)
        self.assertIsNone(matches[0][1].arguments.snapshot()["account_id"])




class TwitchAutoModIdentityFilterTests(unittest.TestCase):
    def test_automod_hold_broadcaster_and_user_identity_filters(self):
        event = automod_event(
            delivery_id="automod-identities",
            data={"category": "SUGGESTIVE", "level": 2},
        )
        self.assertTrue(NativeActionTriggerRouter._matches(
            action("identity-match", "twitch.automod.message.hold",
                   config={"broadcaster_user_id": "100"})["triggers"][0], event),
            msg=f"AutoMod hold envelope rejected: {event.data!r}")
        for index, config in enumerate((
            {"broadcaster_user_id": "100"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer"},
            {"user_id": "200"},
            {"user_login": "VIEWER"},
            {"user_name": "viewer"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"automod-identities-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("identity-match", "twitch.automod.message.hold", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "101"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
            {"user_id": "201"},
            {"user_login": "other"},
            {"user_name": "Other Viewer"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"automod-identities-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("identity-miss", "twitch.automod.message.hold", config=config)
                ]), [])


class TwitchAutoModLevelParityRegressionTests(unittest.TestCase):
    def _event(self, level):
        return automod_event(
            delivery_id=f"automod-level-{level}",
            data={"category": "SPAM", "level": level},
        )

    def test_hold_level_accepts_eventsub_upper_bound(self):
        trigger = action("automod-level-max", "twitch.automod.message.hold", config={"level": 100})
        self.assertEqual(len(NativeActionTriggerRouter().route(self._event(100), [trigger])), 1)

    def test_hold_level_rejects_values_outside_eventsub_bounds(self):
        for level in (-1, 101, True):
            with self.subTest(level=level):
                trigger = action("automod-level-invalid", "twitch.automod.message.hold")
                self.assertEqual(NativeActionTriggerRouter().route(self._event(level), [trigger]), [])


class TwitchAutoModTriggerTests(unittest.TestCase):
    def test_automod_hold_and_decision_triggers_match_native_event_contract(self):
        hold = automod_event(
            event_type="automod.message.hold", delivery_id="automod-hold-1",
            data={"category": "SUSPICIOUS", "level": 2,
                  "message": {"text": "blocked phrase"}},
        )
        decision = automod_event(
            event_type="automod.message.update", delivery_id="automod-update-1",
            data={"status": "denied", "held_at": "2026-12-27T12:00:00Z",
                  "message": {"text": "blocked phrase"}},
        )
        hold_trigger = action("automod-hold", "twitch.automod.message.hold",
            config={"category": "SUSPICIOUS", "level": 2, "message_contains": "blocked"})
        decision_trigger = action("automod-decision", "twitch.automod.message.update",
            config={"status": "denied"})
        self.assertEqual(len(NativeActionTriggerRouter().route(hold, [hold_trigger])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(hold, delivery_id="automod-hold-wrong-type"), [decision_trigger]), [])
        self.assertEqual(len(NativeActionTriggerRouter().route(decision, [decision_trigger])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(decision, delivery_id="automod-update-wrong-status"),
            [action("wrong-decision", "twitch.automod.message.update",
                    config={"status": "approved"})]), [])

    def test_automod_message_text_supports_exact_prefix_and_suffix_filters(self):
        event = automod_event(
            delivery_id="automod-text-filters",
            data={"category": "SPAM", "level": 1,
                  "message": {"text": "Please stop spamming now"}},
        )
        for index, config in enumerate((
            {"message_equals": "please stop spamming now"},
            {"message_starts_with": "PLEASE"},
            {"message_ends_with": "NOW"},
            {"message_contains": "spamming", "message_starts_with": "please",
             "message_ends_with": "now"},
            {"message_not_contains": "blocked"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"automod-text-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(
                    case_event, [action(f"automod-text-{index}",
                        "twitch.automod.message.hold", config=config)]
                )), 1)
        for index, config in enumerate((
            {"message_equals": "please stop"},
            {"message_starts_with": "stop"},
            {"message_ends_with": "please"},
            {"message_not_contains": "spamming"},
            {"message_equals": ""},
            {"message_starts_with": "x" * 501},
            {"message_not_contains": ""},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"automod-text-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(
                    case_event, [action("automod-text-invalid",
                        "twitch.automod.message.hold", config=config)]
                ), [])

    def test_automod_triggers_reject_invalid_filters_and_non_twitch_provider(self):
        for index, config in enumerate((
            {"level": True}, {"level": 5}, {"message_contains": ""},
            {"message_equals": ""}, {"message_starts_with": ""},
            {"message_ends_with": ""}, {"unexpected": True},
        )):
            event = automod_event(delivery_id=f"automod-invalid-{index}")
            self.assertEqual(NativeActionTriggerRouter().route(
                event, [action("bad-automod", "twitch.automod.message.hold", config=config)]
            ), [])
        foreign = automod_event(
            provider="kick", platform="kick", delivery_id="automod-foreign",
        )
        self.assertEqual(NativeActionTriggerRouter().route(
            foreign, [action("foreign-automod", "twitch.automod.message.hold")]
        ), [])
        wrong_channel = automod_event(
            delivery_id="automod-wrong-channel",
            data={"broadcaster_user_id": "999"},
        )
        wrong_viewer = automod_event(
            delivery_id="automod-wrong-viewer",
            data={"user_id": "201"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(
            wrong_channel, [action("wrong-channel", "twitch.automod.message.hold")]
        ), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            wrong_viewer, [action("wrong-viewer", "twitch.automod.message.hold")]
        ), [])
        malformed_decision = automod_event(
            event_type="automod.message.update", delivery_id="automod-invalid-status",
            data={"status": "pending"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(
            malformed_decision, [action("invalid-status", "twitch.automod.message.update")]
        ), [])


class TwitchHypeTrainTriggerTests(unittest.TestCase):
    def test_hype_train_broadcaster_identity_filters(self):
        event = hype_train_event(delivery_id="hype-broadcaster-identity", channel_id="100",
            data={"broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display"})
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.hype_train", "config": {}},
            replace(event, account_id="999")))
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.hype_train", "config": {}},
            replace(event, actor_id="200")))
        for index, config in enumerate((
            {"broadcaster_user_id": "100"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"hype-broadcaster-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("identity-match", "channel.hype_train", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "101"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"hype-broadcaster-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("identity-miss", "channel.hype_train", config=config)
                ]), [])

    def test_hype_train_event_and_threshold_filters(self):
        event = hype_train_event(
            delivery_id="hype-router-1", channel_id="100",
            data={"broadcaster_user_id": "100"},
        )
        matching = action("hype", "channel.hype_train", config={
            "event_types": ["progress"], "minimum_level": 2, "minimum_total": 800,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-no-event-type"),
            [action("hype-no", "channel.hype_train", config={"event_types": ["end"]})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-invalid-minimum"),
            [action("hype-invalid", "channel.hype_train", config={"minimum_level": True})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-null-types"),
            [action("hype-null-types", "channel.hype_train", config={"event_types": None})]), [])

    def test_hype_train_contribution_filters_match_same_contribution(self):
        event = hype_train_event(
            delivery_id="hype-contribution-filters",
            data={"top_contributions": [
                {"user_id": "1234", "user_login": "bits_viewer", "user_name": "Bits Viewer", "type": "bits", "total": 250},
                {"user_id": "2345", "user_login": "sub_viewer", "user_name": "Sub Viewer", "type": "subscription", "total": 600},
            ]},
        )
        matching = action("sub-contribution", "channel.hype_train", config={
            "contribution_user_id": "2345", "contribution_type": "subscription",
            "minimum_contribution_total": 500,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        mismatched = [
            action("split-contribution", "channel.hype_train", config={
                "contribution_user_id": "1234", "contribution_type": "subscription"}),
            action("wrong-user", "channel.hype_train", config={"contribution_user_id": "3456"}),
            action("below-minimum", "channel.hype_train", config={"minimum_contribution_total": 700}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-contribution-mismatch"), mismatched), [])

    def test_hype_train_contribution_display_name_filter(self):
        event = hype_train_event(
            delivery_id="hype-contribution-name",
            data={"top_contributions": [
                {"user_id": "1234", "user_login": "bits_viewer", "user_name": "Bits Viewer",
                 "type": "bits", "total": 250},
                {"user_id": "2345", "user_login": "sub_viewer", "user_name": "Sub Viewer",
                 "type": "subscription", "total": 600},
            ]},
        )
        matching = action("name-match", "channel.hype_train",
            config={"contribution_user_name": "sub viewer"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-contribution-name-miss"),
            [action("name-miss", "channel.hype_train",
                    config={"contribution_user_name": "Other Viewer"})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="hype-contribution-name-invalid"),
            [action("invalid-name", "channel.hype_train",
                    config={"contribution_user_name": ""})]), [])

    def test_hype_train_contribution_filters_reject_malformed_or_missing_data(self):
        event = hype_train_event(
            delivery_id="hype-contribution-invalid",
            data={"top_contributions": [{"user_id": "1234", "user_login": "bits_viewer", "user_name": "Bits Viewer", "type": "bits", "total": 250}]},
        )
        for index, config in enumerate((
            {"contribution_user_id": ""}, {"contribution_type": "gift"},
            {"minimum_contribution_total": True}, {"minimum_contribution_total": -1},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"hype-contribution-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(
                    case_event, [action("invalid-contribution", "channel.hype_train", config=config)]
                ), [])
        missing = hype_train_event(
            delivery_id="hype-contribution-missing",
            event_type="channel.hype_train.end",
        )
        self.assertEqual(NativeActionTriggerRouter().route(missing, [
            action("needs-contributions", "channel.hype_train",
                   config={"contribution_type": "bits"})
        ]), [])


class TwitchPollPredictionBroadcasterIdentityTests(unittest.TestCase):
    def test_poll_broadcaster_identity_filters(self):
        event = poll_event(delivery_id="poll-broadcaster", channel_id="123",
            data={"broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display"})
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.poll", "config": {}},
            replace(event, account_id="999")))
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.poll", "config": {}},
            replace(event, actor_id="456")))
        for index, config in enumerate((
            {"broadcaster_user_id": "123"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"poll-broadcaster-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("poll-match", "channel.poll", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "124"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"poll-broadcaster-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("poll-miss", "channel.poll", config=config)
                ]), [])

    def test_prediction_broadcaster_identity_filters(self):
        event = prediction_event(delivery_id="prediction-broadcaster", channel_id="123",
            data={"broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display"})
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.prediction", "config": {}},
            replace(event, account_id="999")))
        self.assertFalse(NativeActionTriggerRouter()._matches(
            {"type": "channel.prediction", "config": {}},
            replace(event, actor_id="456")))
        for index, config in enumerate((
            {"broadcaster_user_id": "123"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"prediction-broadcaster-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("prediction-match", "channel.prediction", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "124"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"prediction-broadcaster-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("prediction-miss", "channel.prediction", config=config)
                ]), [])


class TwitchPollTriggerTests(unittest.TestCase):
    def test_poll_lifecycle_vote_and_status_filters(self):
        event = poll_event(
            delivery_id="poll-route", event_type="channel.poll.end",
            data={"status": "COMPLETED", "total_votes": 12,
                  "choices": [
                      {"id": "choice-1", "title": "Game A", "votes": 7,
                       "channel_points_votes": 0, "bits_votes": 0},
                      {"id": "choice-2", "title": "Game B", "votes": 5,
                       "channel_points_votes": 0, "bits_votes": 0},
                  ], "winning_vote_id": "choice-1"},
        )
        matching = action("poll", "channel.poll", config={
            "event_types": ["end"], "status": "COMPLETED", "minimum_votes": 10,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="poll-no-votes"),
            [action("poll-no", "channel.poll", config={"minimum_votes": 13})]), [])

    def test_poll_choice_filters_match_same_choice_and_threshold(self):
        event = poll_event(
            delivery_id="poll-choice-filters",
            data={"total_votes": 18, "choices": [
                {"id": "red", "title": "Red Team", "votes": 4,
                 "channel_points_votes": 0, "bits_votes": 0},
                {"id": "blue", "title": "Blue Team", "votes": 14,
                 "channel_points_votes": 0, "bits_votes": 0},
            ]},
        )
        matching = action("blue-choice", "channel.poll", config={
            "choice_id": "blue", "choice_title_contains": "BLUE",
            "minimum_choice_votes": 10,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        mismatched = [
            action("split-choice", "channel.poll", config={
                "choice_id": "red", "choice_title_contains": "Blue"}),
            action("low-choice", "channel.poll", config={
                "choice_id": "blue", "minimum_choice_votes": 15}),
            action("wrong-id", "channel.poll", config={"choice_id": "green"}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="poll-choice-mismatches"), mismatched), [])

    def test_poll_choice_filters_reject_malformed_values_or_missing_choices(self):
        event = poll_event(delivery_id="poll-choice-invalid")
        for index, config in enumerate((
            {"choice_id": ""}, {"choice_id": []},
            {"choice_title_contains": "bad\\ntext"},
            {"minimum_choice_votes": True}, {"minimum_choice_votes": -1},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"poll-choice-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(
                    case_event, [action("invalid-choice", "channel.poll", config=config)]
                ), [])
        missing = poll_event(
            delivery_id="poll-choice-no-list", data={"choices": None},
        )
        self.assertEqual(NativeActionTriggerRouter().route(missing, [
            action("choice-needs-list", "channel.poll", config={"choice_id": "blue"})
        ]), [])


class TwitchPredictionTriggerTests(unittest.TestCase):
    def test_prediction_lifecycle_and_outcome_thresholds(self):
        event = prediction_event(
            delivery_id="prediction-route", event_type="channel.prediction.end",
            data={
                "winning_outcome_id": "blue",
                "outcomes": [
                    {"id": "red", "title": "Red Team", "color": "BLUE",
                     "users": 2, "channel_points": 40},
                    {"id": "blue", "title": "Blue Team", "color": "PINK",
                     "users": 5, "channel_points": 120},
                ],
            },
        )
        matching = action("prediction", "channel.prediction", config={
            "event_types": ["end"], "winning_outcome_id": "blue", "minimum_points": 100,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="prediction-null-types"),
            [action("null-types", "channel.prediction", config={"event_types": None})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="prediction-low-users"),
            [action("prediction-low", "channel.prediction", config={"minimum_users": 6})]), [])

    def test_prediction_winning_outcome_filter_rejects_malformed_values(self):
        event = prediction_event(
            delivery_id="prediction-winning-id", event_type="channel.prediction.end",
            data={
                "winning_outcome_id": "blue",
                "outcomes": [
                    {"id": "red", "title": "Red", "color": "BLUE",
                     "users": 0, "channel_points": 0},
                    {"id": "blue", "title": "Blue", "color": "PINK",
                     "users": 0, "channel_points": 0},
                ],
            },
        )
        for index, malformed in enumerate((None, "", 42, [], "x" * 257, "bad\\nvalue")):
            with self.subTest(winning_outcome_id=malformed):
                case_event = replace(event, delivery_id=f"prediction-winning-invalid-{index}")
                trigger = action("bad-winning-id", "channel.prediction",
                    config={"winning_outcome_id": malformed})
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [trigger]), [])
        matching = action("matching-winning-id", "channel.prediction",
            config={"winning_outcome_id": "blue"})
        self.assertEqual(len(NativeActionTriggerRouter().route(
            replace(event, delivery_id="prediction-winning-match"), [matching])), 1)

    def test_prediction_winning_outcome_filter_only_matches_end(self):
        event = prediction_event(
            delivery_id="prediction-not-end", event_type="channel.prediction.progress",
        )
        trigger = action("winning-on-progress", "channel.prediction",
            config={"winning_outcome_id": "blue"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [trigger]), [])

    def test_prediction_outcome_filters_match_same_outcome(self):
        event = prediction_event(
            delivery_id="prediction-outcome-filters",
            data={"outcomes": [
                {"id": "red", "title": "Red Team", "color": "BLUE",
                 "users": 3, "channel_points": 40},
                {"id": "blue", "title": "Blue Team", "color": "PINK",
                 "users": 8, "channel_points": 160},
            ]},
        )
        matching = action("blue-outcome", "channel.prediction", config={
            "outcome_id": "blue", "outcome_title_contains": "BLUE",
            "minimum_outcome_points": 150, "minimum_outcome_users": 7,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        mismatched = [
            action("split-outcome", "channel.prediction", config={
                "outcome_id": "red", "outcome_title_contains": "Blue"}),
            action("low-points", "channel.prediction", config={
                "outcome_id": "blue", "minimum_outcome_points": 200}),
            action("low-users", "channel.prediction", config={
                "outcome_id": "blue", "minimum_outcome_users": 9}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="prediction-outcome-mismatch"), mismatched), [])

    def test_prediction_outcome_filters_reject_malformed_values(self):
        event = prediction_event(
            delivery_id="prediction-outcome-invalid",
            data={"outcomes": [
                {"id": "red", "title": "Red", "color": "BLUE",
                 "users": 0, "channel_points": 0},
                {"id": "blue", "title": "Blue", "color": "PINK",
                 "users": 8, "channel_points": 160},
            ]},
        )
        for index, config in enumerate((
            {"outcome_id": None}, {"outcome_title_contains": ""},
            {"outcome_title_contains": "bad\\ntext"},
            {"minimum_outcome_points": True}, {"minimum_outcome_users": -1},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"prediction-outcome-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(
                    case_event, [action("invalid-outcome", "channel.prediction", config=config)]
                ), [])


class TwitchGoalBroadcasterIdentityFilterTests(unittest.TestCase):
    def test_goal_broadcaster_identity_filters_and_payload_fixture(self):
        event = goal_event(
            delivery_id="goal-broadcaster-identity",
            data={"broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display"},
        )
        for index, config in enumerate((
            {"broadcaster_user_id": "123"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"goal-identity-match-{index}")
                trigger = action("identity-match", "channel.goal", config=config)["triggers"][0]
                self.assertTrue(matches_trigger(trigger, case_event), msg=f"direct matcher rejected {config!r}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("identity-match", "channel.goal", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "124"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"goal-identity-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("identity-miss", "channel.goal", config=config)
                ]), [])


class TwitchGoalTriggerTests(unittest.TestCase):
    def test_goal_progress_percentage_and_type_filters(self):
        event = goal_event(delivery_id="goal-route")
        matching = action("goal", "channel.goal", config={
            "event_types": ["progress"], "goal_type": "follower",
            "minimum_progress_percent": 70,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="goal-null-types"),
            [action("null-types", "channel.goal", config={"event_types": None})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="goal-low-progress"),
            [action("goal-low", "channel.goal",
                    config={"minimum_progress_percent": 80})]), [])


class TwitchChannelUpdateTriggerTests(unittest.TestCase):
    def test_channel_update_metadata_filters(self):
        event = channel_update_event(
            delivery_id="channel-update",
            data={"category_id": "509658", "category_name": "Just Chatting",
                  "language": "en", "title": "A new stream",
                  "content_classification_labels": ["MatureGame"]},
        )
        trigger = action("channel-update", "channel.update", config={
            "category_id": "509658", "language": "en", "title_contains": "NEW",
            "content_label": "MatureGame",
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [trigger])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="channel-update-wrong-category"),
            [action("wrong-category", "channel.update", config={"category_id": "123"})]), [])

    def test_channel_update_broadcaster_identity_filters(self):
        event = channel_update_event(
            delivery_id="channel-update-identity",
            data={"broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display"},
        )
        for index, config in enumerate((
            {"broadcaster_user_id": "123"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"channel-update-identity-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(case_event, [
                    action("identity-match", "channel.update", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "124"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other Display"},
        )):
            with self.subTest(config=config):
                case_event = replace(event, delivery_id=f"channel-update-identity-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("identity-miss", "channel.update", config=config)
                ]), [])
        missing = channel_update_event(
            delivery_id="channel-update-name-missing",
            data={"broadcaster_user_name": None},
        )
        self.assertEqual(NativeActionTriggerRouter().route(missing, [
            action("name-required", "channel.update",
                   config={"broadcaster_user_name": "Streamer Display"})
        ]), [])

    def test_content_labels_requires_every_selected_label(self):
        event = channel_update_event(
            delivery_id="channel-update-multiple-labels",
            data={"content_classification_labels": ["MatureGame", "Violent"]},
        )
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("both", "channel.update",
                   config={"content_labels": ["MatureGame", "Violent"]})
        ])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, delivery_id="channel-update-label-missing"),
            [action("missing", "channel.update",
                    config={"content_labels": ["MatureGame", "Drugs"]})]), [])
        for index, malformed in enumerate(([], ["MatureGame", "MatureGame"],
                                             [" "], [None], "MatureGame")):
            with self.subTest(required=malformed):
                case_event = replace(event, delivery_id=f"channel-update-label-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(case_event, [
                    action("invalid", "channel.update", config={"content_labels": malformed})
                ]), [])

    def test_content_label_filter_fails_closed_for_malformed_event_labels(self):
        trigger = action("content-label", "channel.update",
                         config={"content_label": "MatureGame"})
        malformed_values = (None, "MatureGame", 42, {"MatureGame": True},
                            [None], [["MatureGame"]])
        for index, malformed in enumerate(malformed_values):
            with self.subTest(labels=malformed):
                event = channel_update_event(
                    delivery_id=f"bad-labels-{index}",
                    data={"content_classification_labels": malformed},
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [trigger]), [])


class TwitchCharityBroadcasterIdentityFilterTests(unittest.TestCase):
    def test_charity_campaign_broadcaster_identity_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.charity_campaign.start",
                channel_id="123", account_id="123", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z",
                delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer Display",
                    "id": "campaign-1", "campaign_id": "campaign-1",
                    "charity_name": "Good Cause",
                    "target_amount": {"value": 10000, "currency": "USD"},
                },
            )
        for index, config in enumerate((
            {"broadcaster_user_id": "123"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                event = event_for(f"charity-identity-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [
                    action("charity-match", "channel.charity", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "124"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                event = event_for(f"charity-identity-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("charity-miss", "channel.charity", config=config)
                ]), [])


def charity_donation_event(*, delivery_id, data=None):
    """Build a complete Twitch charity donation envelope for router tests."""
    payload = {
        "broadcaster_user_id": "123",
        "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "id": "donation-1", "campaign_id": "campaign-1",
        "charity_name": "Good Cause",
        "user_id": "456", "user_login": "generousviewer",
        "user_name": "Generous Viewer",
        "amount": {"value": 2500, "decimal_places": 2, "currency": "USD"},
    }
    payload.update(dict(data or {}))
    return NormalizedEvent(
        provider="twitch", platform="twitch",
        event_type="channel.charity_campaign.donate",
        channel_id="123", account_id="123", actor_id=payload.get("user_id"),
        occurred_at="2026-12-27T00:30:00Z", delivery_id=delivery_id,
        data=payload,
    )


class TwitchCharityTriggerTests(unittest.TestCase):
    def test_charity_donation_currency_and_amount_filters(self):
        event = charity_donation_event(delivery_id="charity-route")
        matching = action("charity", "channel.charity", config={
            "event_types": ["donate"], "currency": "USD", "minimum_amount": 2000,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        null_types = charity_donation_event(delivery_id="charity-null-types")
        self.assertEqual(NativeActionTriggerRouter().route(null_types, [
            action("null-types", "channel.charity", config={"event_types": None})
        ]), [])
        low_amount = charity_donation_event(delivery_id="charity-low-amount")
        self.assertEqual(NativeActionTriggerRouter().route(low_amount, [
            action("charity-low", "channel.charity", config={"minimum_amount": 3000})
        ]), [])

    def test_charity_donation_matches_donor_identity(self):
        event = charity_donation_event(delivery_id="charity-donor")
        matching = action("donor", "channel.charity", config={
            "event_types": ["donate"], "user_id": "456", "user_login": "generousviewer",
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        rejected = [
            action("wrong-id", "channel.charity", config={"user_id": "457"}),
            action("wrong-login", "channel.charity", config={"user_login": "anotherviewer"}),
            action("empty-login", "channel.charity", config={"user_login": ""}),
            action("malformed-id", "channel.charity", config={"user_id": ["456"]}),
        ]
        rejected_event = charity_donation_event(delivery_id="charity-donor-rejected")
        self.assertEqual(NativeActionTriggerRouter().route(rejected_event, rejected), [])

    def test_charity_donation_matches_donor_display_name(self):
        event = charity_donation_event(delivery_id="charity-donor-name")
        matching = action("donor-name", "channel.charity",
            config={"event_types": ["donate"], "user_name": "generous viewer"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        wrong_name = charity_donation_event(delivery_id="charity-donor-name-wrong")
        self.assertEqual(NativeActionTriggerRouter().route(wrong_name, [
            action("wrong-name", "channel.charity", config={"user_name": "Another Viewer"})
        ]), [])
        missing_name = charity_donation_event(
            delivery_id="charity-donor-name-missing", data={"user_name": None})
        self.assertEqual(NativeActionTriggerRouter().route(missing_name, [matching]), [])

    def test_charity_donor_filters_only_match_donation_events(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.progress",
            channel_id="123", account_id="123", actor_id=None,
            occurred_at="2026-12-27T00:30:00Z",
            delivery_id="charity-progress-no-donor",
            data={
                "broadcaster_user_id": "123",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "id": "campaign-1", "campaign_id": "campaign-1",
                "charity_name": "Good Cause",
                "current_amount": {"value": 2500, "decimal_places": 2, "currency": "USD"},
            },
        )
        trigger = action("donor-progress", "channel.charity",
            config={"user_id": "456"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [trigger]), [])


class TwitchStreamMarkerTriggerTests(unittest.TestCase):
    def test_stream_marker_description_and_position_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.stream_marker", channel_id="123",
                account_id="123", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z",
                delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "id": "marker-1", "description": "Boss fight",
                    "position_seconds": 420,
                    "created_at": "2026-12-27T00:00:00Z",
                },
            )
        event = event_for("marker-route")
        matching = action("marker", "channel.stream_marker", config={
            "description_contains": "BOSS", "minimum_position_seconds": 300,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        low_position = event_for("marker-low-position")
        self.assertEqual(NativeActionTriggerRouter().route(low_position, [
            action("marker-low", "channel.stream_marker",
                   config={"minimum_position_seconds": 500})
        ]), [])


class StreamLifecycleBroadcasterIdentityFilterTests(unittest.TestCase):
    def test_stream_lifecycle_matches_broadcaster_id_login_and_display_name(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch", event_type="stream.online",
                channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                      "broadcaster_user_name": "Streamer Display", "stream_id": "stream-9",
                      "stream_type": "live", "started_at": "2026-12-27T00:00:00Z"},
            )
        for index, config in enumerate((
            {"broadcaster_user_id": "100"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
        )):
            with self.subTest(config=config):
                event = event_for(f"stream-identity-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [
                    action("identity-match", "stream.online", config=config)
                ])), 1)
        for index, config in enumerate((
            {"broadcaster_user_id": "101"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
        )):
            with self.subTest(config=config):
                event = event_for(f"stream-identity-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("identity-miss", "stream.online", config=config)
                ]), [])

    def test_stream_lifecycle_display_name_filter_requires_event_name(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="stream.offline",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T00:00:00Z",
            delivery_id="stream-identity-missing",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "ended_at": "2026-12-27T00:05:00Z"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("name-required", "stream.offline",
                   config={"broadcaster_user_name": "Streamer Display"})
        ]), [])


class StreamLifecycleMetadataFilterTests(unittest.TestCase):
    def test_online_stream_type_and_stream_id_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch", event_type="stream.online",
                channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={"broadcaster_user_id": "100", "stream_id": "stream-9",
                      "stream_type": "rerun", "started_at": "2026-12-27T00:00:00Z"},
            )
        matching = event_for("online-meta-match")
        self.assertEqual(len(NativeActionTriggerRouter().route(matching, [
            action("online-meta", "stream.online",
                   config={"stream_id": "stream-9", "stream_type": "rerun"})
        ])), 1)
        wrong = event_for("online-meta-wrong")
        self.assertEqual(NativeActionTriggerRouter().route(wrong, [
            action("online-wrong", "stream.online", config={"stream_type": "live"})
        ]), [])

    def test_offline_stream_id_filter_and_online_only_type_rejected(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch", event_type="stream.offline",
                channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={"broadcaster_user_id": "100", "stream_id": "stream-9"},
            )
        self.assertEqual(NativeActionTriggerRouter().route(event_for("offline-id"), [
            action("offline-id", "stream.offline", config={"stream_id": "stream-9"})
        ]), [])
        self.assertEqual(NativeActionTriggerRouter().route(event_for("offline-type"), [
            action("offline-type", "stream.offline", config={"stream_type": "live"})
        ]), [])


class NativeShoutoutTriggerTests(unittest.TestCase):
    def test_shoutout_lifecycle_viewer_and_target_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.shoutout.create",
                channel_id="123", account_id="123", actor_id="789",
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "viewer_count": 50,
                    "to_broadcaster_user_id": "456",
                    "to_broadcaster_user_login": "targetchannel",
                    "to_broadcaster_user_name": "Target Channel",
                    "moderator_user_id": "789",
                    "moderator_user_login": "modlogin",
                    "moderator_user_name": "Mod Display",
                    "started_at": "2026-12-27T00:00:00Z",
                },
            )
        matching_event = event_for("shoutout-lifecycle-match")
        matching = action("match", "channel.shoutout", config={
            "event_types": ["create"], "minimum_viewers": 40,
            "to_broadcaster_user_id": "456",
            "to_broadcaster_user_login": "targetchannel",
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(matching_event, [matching])), 1)
        rejected = [
            action("null-types", "channel.shoutout", config={"event_types": None}),
            action("wrong-viewers", "channel.shoutout", config={"minimum_viewers": 51}),
            action("wrong-kind", "channel.shoutout", config={"event_types": ["receive"]}),
            action("wrong-target", "channel.shoutout", config={"to_broadcaster_user_id": "789"}),
            action("wrong-login", "channel.shoutout", config={"to_broadcaster_user_login": "otherchannel"}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            event_for("shoutout-lifecycle-rejected"), rejected), [])

    def test_shoutout_source_login_filter_and_malformed_identity_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.shoutout.receive",
                channel_id="123", account_id="123", actor_id="789",
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "viewer_count": 12,
                    "from_broadcaster_user_id": "789",
                    "from_broadcaster_user_login": "sourcechannel",
                    "from_broadcaster_user_name": "Source Channel",
                    "started_at": "2026-12-27T00:00:00Z",
                },
            )
        matching = action("source-login", "channel.shoutout",
            config={"from_broadcaster_user_login": "sourcechannel"})
        self.assertEqual(len(NativeActionTriggerRouter().route(
            event_for("shoutout-receive-match"), [matching])), 1)
        rejected = [
            action("wrong-source-login", "channel.shoutout",
                config={"from_broadcaster_user_login": "anotherchannel"}),
            action("empty-login", "channel.shoutout",
                config={"from_broadcaster_user_login": ""}),
            action("control-login", "channel.shoutout",
                config={"from_broadcaster_user_login": "source\\nchannel"}),
            action("oversized-login", "channel.shoutout",
                config={"from_broadcaster_user_login": "x" * 257}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            event_for("shoutout-receive-rejected"), rejected), [])

    def test_shoutout_create_moderator_identity_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.shoutout.create",
                channel_id="123", account_id="123", actor_id="789",
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "viewer_count": 8,
                    "to_broadcaster_user_id": "456",
                    "to_broadcaster_user_login": "targetchannel",
                    "to_broadcaster_user_name": "Target Channel",
                    "moderator_user_id": "789",
                    "moderator_user_login": "modlogin",
                    "moderator_user_name": "Mod Display",
                    "started_at": "2026-12-27T00:00:00Z",
                },
            )
        matching = action("moderator", "channel.shoutout", config={
            "moderator_user_id": "789", "moderator_user_login": "modlogin"})
        self.assertEqual(len(NativeActionTriggerRouter().route(
            event_for("shoutout-moderator-match"), [matching])), 1)
        rejected = [
            action("wrong-moderator", "channel.shoutout", config={"moderator_user_id": "790"}),
            action("wrong-login", "channel.shoutout", config={"moderator_user_login": "othermod"}),
            action("malformed", "channel.shoutout", config={"moderator_user_login": None}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            event_for("shoutout-moderator-rejected"), rejected), [])


class NativeSharedChatTriggerTests(unittest.TestCase):
    def test_shared_chat_lifecycle_host_and_participant_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.shared_chat.update",
                channel_id="123", account_id="123", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "host_broadcaster_user_id": "456",
                    "host_broadcaster_user_login": "hostchannel",
                    "host_broadcaster_user_name": "Host Channel",
                    "participants": [
                        {"broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
                         "broadcaster_user_name": "Streamer"},
                        {"broadcaster_user_id": "456", "broadcaster_user_login": "hostchannel",
                         "broadcaster_user_name": "Host Channel"},
                    ],
                },
            )
        matching = action("match", "channel.shared_chat", config={
            "event_types": ["update"], "host_broadcaster_user_id": "456",
            "minimum_participants": 2,
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(
            event_for("shared-chat-match"), [matching])), 1)
        rejected = [
            action("null-types", "channel.shared_chat", config={"event_types": None}),
            action("kind", "channel.shared_chat", config={"event_types": ["begin"]}),
            action("host", "channel.shared_chat", config={"host_broadcaster_user_id": "789"}),
            action("count", "channel.shared_chat", config={"minimum_participants": 3}),
        ]
        self.assertEqual(NativeActionTriggerRouter().route(
            event_for("shared-chat-rejected"), rejected), [])


class TwitchChatSettingsActionTriggerTests(unittest.TestCase):
    def test_chat_settings_trigger_matches_exact_boolean_and_duration_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat_settings.update", channel_id="100", account_id="100",
            actor_id=None, occurred_at="2026-12-27T02:00:00Z", delivery_id="settings-delivery",
            data={"broadcaster_user_id": "100", "emote_mode": True, "follower_mode": False,
                  "follower_mode_duration_minutes": None, "slow_mode": True,
                  "slow_mode_wait_time_seconds": 10, "subscriber_mode": False, "unique_chat_mode": True,
                  "non_moderator_chat_delay": True, "non_moderator_chat_delay_duration_seconds": 6})
        definition = [action("settings", "channel.chat_settings", config={
            "emote_mode": True, "slow_mode": True, "slow_mode_wait_time_seconds": 10,
            "non_moderator_chat_delay": True, "non_moderator_chat_delay_duration_seconds": 6})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["slow_mode_wait_time_seconds"] = 20
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


class TwitchModeratorRoleActionTriggerTests(unittest.TestCase):
    def test_moderator_role_trigger_filters_lifecycle_and_user(self):
        def event(event_type, delivery):
            return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
                channel_id="100", account_id="100", actor_id=None,
                occurred_at="2026-12-27T03:00:00Z", delivery_id=delivery,
                data={"broadcaster_user_id": "100", "user_id": "789",
                      "user_login": "newmod", "user_name": "NewMod"})
        definition = [action("mod-added", "channel.moderator", config={
            "event_types": ["add"], "user_id": "789", "user_login": "newmod"})]
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event("channel.moderator.add", "mod-add"), definition)), 1)
        self.assertEqual(router.route(event("channel.moderator.remove", "mod-remove"), definition), [])
        definition[0]["triggers"][0]["config"]["user_id"] = "other"
        self.assertEqual(NativeActionTriggerRouter().route(
            event("channel.moderator.add", "mod-other"), definition), [])


class TwitchVIPRoleActionTriggerTests(unittest.TestCase):
    def test_vip_role_trigger_matches_add_and_remove_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.vip.add", channel_id="100", account_id="100",
            actor_id=None, occurred_at="2026-12-27T03:30:00Z", delivery_id="vip-add-1",
            data={"broadcaster_user_id": "100", "user_id": "790",
                  "user_login": "newvip", "user_name": "NewVIP"})
        definition = [action("vip-added", "channel.vip", config={
            "event_types": ["add"], "user_id": "790", "user_login": "newvip"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["event_types"] = ["remove"]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


class TwitchShieldModeActionTriggerTests(unittest.TestCase):
    def test_shield_mode_trigger_filters_lifecycle_and_moderator(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.shield_mode.begin", channel_id="100", account_id="100",
            actor_id="789", occurred_at="2026-12-27T04:00:00Z",
            delivery_id="shield-mode-1",
            data={"broadcaster_user_id": "100", "moderator_user_id": "789",
                  "moderator_user_login": "mod", "active": True})
        definition = [action("shield-on", "channel.shield_mode", config={
            "event_types": ["begin"], "moderator_user_id": "789",
            "moderator_user_login": "mod"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["moderator_user_id"] = "other"
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        definition[0]["triggers"][0]["config"] = {
            "event_types": ["begin"], "moderator_user_id": "789",
            "moderator_user_login": "mod",
        }
        definition[0]["triggers"][0]["config"]["event_types"] = ["end"]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("shield-null-types", "channel.shield_mode", config={"event_types": None})
        ]), [])


class TwitchShieldModeLifecycleActionVariableTests(unittest.TestCase):
    def test_begin_and_end_expose_exclusive_lifecycle_flags(self):
        for event_type, active, started, ended in (
            ("channel.shield_mode.begin", True, True, False),
            ("channel.shield_mode.end", False, False, True),
        ):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at=None, delivery_id="shield-vars-" + event_type.rsplit(".", 1)[-1],
                    data={"broadcaster_user_id": "100", "moderator_user_id": "300"},
                )
                args = NativeActionTriggerRouter().route(
                    event, [action("shield", "channel.shield_mode")]
                )[0][1].arguments.snapshot()
                self.assertEqual(args["shieldModeActive"], active)
                self.assertEqual(args["shieldModeStarted"], started)
                self.assertEqual(args["shieldModeEnded"], ended)
                self.assertEqual(args["shieldModeAction"], event_type.rsplit(".", 1)[-1])

class TwitchSuspiciousUserBroadcasterAndDisplayNameFilterTests(unittest.TestCase):
    def test_broadcaster_and_suspicious_user_display_name_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.suspicious_user.message",
                channel_id="123456789", account_id="123456789", actor_id="234567890",
                occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123456789",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer Display",
                    "user_id": "234567890", "user_login": "viewer",
                    "user_name": "Viewer Display",
                    "low_trust_status": "active_monitoring",
                    "shared_ban_channel_ids": [],
                    "types": ["manually_added"],
                    "ban_evasion_evaluation": "unknown",
                    "message": {"message_id": "message-1", "text": "Hello chat", "fragments": []},
                },
            )
        matching_configs = (
            {"broadcaster_user_id": "123456789"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
            {"user_id": "234567890"},
            {"user_login": "VIEWER"},
            {"user_name": "viewer display"},
        )
        for index, config in enumerate(matching_configs):
            with self.subTest(config=config):
                event = event_for(f"suspicious-identity-match-{index}")
                trigger = action("identity-match", "channel.suspicious_user",
                                 config=config)["triggers"][0]
                self.assertTrue(matches_trigger(trigger, event),
                                msg=f"direct matcher rejected {config!r}")
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [
                    action("identity-match", "channel.suspicious_user", config=config)
                ])), 1)
        rejected_configs = (
            {"broadcaster_user_id": "101"},
            {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"},
            {"user_id": "201"},
            {"user_login": "other"},
            {"user_name": "Other Viewer"},
        )
        for index, config in enumerate(rejected_configs):
            with self.subTest(config=config):
                event = event_for(f"suspicious-identity-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("identity-miss", "channel.suspicious_user", config=config)
                ]), [])


class TwitchSuspiciousUserActionTriggerTests(unittest.TestCase):
    def _message_event(self, delivery_id, *, event_type="channel.suspicious_user.message"):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="123456789", account_id="123456789", actor_id="345678901",
            occurred_at="2026-12-27T06:00:00Z", delivery_id=delivery_id,
            data={
                "broadcaster_user_id": "123456789",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": "345678901", "user_login": "viewer", "user_name": "Viewer",
                "low_trust_status": "restricted", "types": ["manually_added"],
                **({"message": {"text": "Please review this suspicious message"}}
                   if event_type.endswith(".message") else {}),
            },
        )

    def test_suspicious_user_trigger_filters_message_and_status(self):
        event = self._message_event("suspicious-trigger-match")
        definition = [action("suspicious", "channel.suspicious_user", config={
            "event_types": ["message"], "low_trust_status": "restricted",
            "user_id": "345678901", "message_contains": "HELLO", "classification": "manually_added"})]
        # The trigger's message predicate should match the supplied body.
        event = replace(event, data={
            **event.data, "message": {"text": "hello there"},
        })
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        update_event = self._message_event(
            "suspicious-trigger-wrong-kind", event_type="channel.suspicious_user.update")
        definition[0]["triggers"][0]["config"]["event_types"] = ["update"]
        self.assertEqual(NativeActionTriggerRouter().route(update_event, definition), [])

    def test_suspicious_user_message_filters_support_all_match_modes(self):
        for index, (key, value) in enumerate((
            ("message_contains", "REVIEW"),
            ("message_not_contains", "spam"),
            ("message_equals", "PLEASE REVIEW THIS SUSPICIOUS MESSAGE"),
            ("message_starts_with", "please"),
            ("message_ends_with", "MESSAGE"),
        )):
            with self.subTest(key=key):
                event = self._message_event(f"suspicious-message-match-{index}")
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [action(
                    "match", "channel.suspicious_user",
                    config={"event_types": ["message"], key: value})])), 1)
        for index, (key, value) in enumerate((
            ("message_contains", "spam"),
            ("message_not_contains", "REVIEW"),
            ("message_equals", "review this"),
            ("message_starts_with", "review"),
            ("message_ends_with", "suspicious"),
        )):
            with self.subTest(key=key):
                event = self._message_event(f"suspicious-message-miss-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(event, [action(
                    "mismatch", "channel.suspicious_user",
                    config={"event_types": ["message"], key: value})]), [])
        for index, invalid in enumerate((None, 42, "", "x" * 501)):
            with self.subTest(invalid=repr(invalid)):
                event = self._message_event(f"suspicious-message-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(event, [action(
                    "invalid", "channel.suspicious_user",
                    config={"event_types": ["message"], "message_equals": invalid})]), [])
        update_event = self._message_event(
            "suspicious-update-message-filter", event_type="channel.suspicious_user.update")
        self.assertEqual(NativeActionTriggerRouter().route(update_event, [action(
            "message-filter-requires-message", "channel.suspicious_user",
            config={"event_types": ["update"], "message_contains": "anything"})]), [])


class TwitchUnbanRequestActionTriggerTests(unittest.TestCase):
    def _event(self, delivery_id, *, kind="create"):
        resolving = kind == "resolve"
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type=f"channel.unban_request.{kind}",
            channel_id="123456789", account_id="123456789",
            actor_id="456789012" if resolving else "345678901",
            occurred_at="2026-12-27T05:00:00Z", delivery_id=delivery_id,
            data={
                "broadcaster_user_id": "123456789",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "request_id": "request-1", "user_id": "345678901",
                "user_login": "viewer", "user_name": "Viewer",
                "status": "approved" if resolving else "pending",
                "text": "Please unban me today",
                **({
                    "moderator_user_id": "456789012", "moderator_user_login": "mod",
                    "moderator_user_name": "Moderator",
                    "resolved_at": "2026-12-27T05:01:00Z",
                    "resolution_text": "Approved after review",
                } if resolving else {"created_at": "2026-12-27T05:00:00Z"}),
            },
        )

    def test_unban_request_filters_create_and_resolution(self):
        event = self._event("unban-request-create")
        definition = [action("unban", "channel.unban_request", config={
            "event_types": ["create"], "status": "pending", "user_id": "345678901",
            "message_contains": "UNBAN"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            self._event("unban-request-null-types"), [
                action("null-types", "channel.unban_request", config={"event_types": None})
            ]), [])
        definition[0]["triggers"][0]["config"]["event_types"] = ["resolve"]
        self.assertEqual(NativeActionTriggerRouter().route(
            self._event("unban-request-wrong-kind"), definition), [])

    def test_unban_request_text_filters_support_all_match_modes(self):
        create_matches = (
            ("message_contains", "UNBAN"),
            ("message_not_contains", "spam"),
            ("message_equals", "PLEASE UNBAN ME TODAY"),
            ("message_starts_with", "please"),
            ("message_ends_with", "TODAY"),
        )
        for index, (key, value) in enumerate(create_matches):
            with self.subTest(key=key):
                event = self._event(f"unban-create-match-{index}")
                definition = [action(
                    "create-filter", "channel.unban_request",
                    config={"event_types": ["create"], key: value})]
                trigger = definition[0]["triggers"][0]
                self.assertTrue(NativeActionTriggerRouter._matches(trigger, event),
                                msg=f"direct matcher rejected {key}={value!r}")
                self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        create_misses = (
            ("message_contains", "harassment"),
            ("message_not_contains", "UNBAN"),
            ("message_equals", "unban me"),
            ("message_starts_with", "unban"),
            ("message_ends_with", "please"),
        )
        for index, (key, value) in enumerate(create_misses):
            with self.subTest(key=key):
                self.assertEqual(NativeActionTriggerRouter().route(
                    self._event(f"unban-create-miss-{index}"), [action(
                        "create-mismatch", "channel.unban_request",
                        config={"event_types": ["create"], key: value})]), [])

        resolve_matches = (
            ("resolution_contains", "AFTER"),
            ("resolution_not_contains", "denied"),
            ("resolution_equals", "APPROVED AFTER REVIEW"),
            ("resolution_starts_with", "approved"),
            ("resolution_ends_with", "REVIEW"),
        )
        for index, (key, value) in enumerate(resolve_matches):
            with self.subTest(key=key):
                self.assertEqual(len(NativeActionTriggerRouter().route(
                    self._event(f"unban-resolve-match-{index}", kind="resolve"), [action(
                        "resolve-filter", "channel.unban_request",
                        config={"event_types": ["resolve"], key: value})])), 1)
        resolve_misses = (
            ("resolution_contains", "denied"),
            ("resolution_not_contains", "APPROVED"),
            ("resolution_equals", "approved"),
            ("resolution_starts_with", "review"),
            ("resolution_ends_with", "approved"),
        )
        for index, (key, value) in enumerate(resolve_misses):
            with self.subTest(key=key):
                self.assertEqual(NativeActionTriggerRouter().route(
                    self._event(f"unban-resolve-miss-{index}", kind="resolve"), [action(
                        "resolve-mismatch", "channel.unban_request",
                        config={"event_types": ["resolve"], key: value})]), [])


class TwitchWarningIdentityFilterParityTests(unittest.TestCase):
    def test_warning_broadcaster_target_and_acknowledging_moderator_filters(self):
        def event_for(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.warning.acknowledge", channel_id="123456789",
                account_id="123456789", actor_id="234567890",
                occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery_id,
                data={
                    "broadcaster_user_id": "123456789",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer Display",
                    "user_id": "234567890", "user_login": "viewer",
                    "user_name": "Viewer Display",
                    "moderator_user_id": "345678901", "moderator_user_login": "moderator",
                    "moderator_user_name": "Moderator Display",
                    "reason": "Rule violation",
                },
            )
        matching_configs = (
            {"broadcaster_user_id": "123456789"}, {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"}, {"user_id": "234567890"},
            {"user_login": "VIEWER"}, {"user_name": "viewer display"},
            {"moderator_user_id": "345678901"}, {"moderator_user_login": "MODERATOR"},
            {"moderator_user_name": "moderator display"},
        )
        for index, config in enumerate(matching_configs):
            with self.subTest(config=config):
                self.assertEqual(len(NativeActionTriggerRouter().route(
                    event_for(f"warning-identity-match-{index}"), [action(
                        "match", "channel.warning", config=config)])), 1)
        rejected_configs = (
            {"broadcaster_user_id": "101"}, {"broadcaster_user_login": "other"},
            {"broadcaster_user_name": "Other"}, {"user_id": "201"},
            {"user_login": "other"}, {"user_name": "Other Viewer"},
            {"moderator_user_id": "301"}, {"moderator_user_login": "other"},
            {"moderator_user_name": "Other Moderator"},
        )
        for index, config in enumerate(rejected_configs):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(
                    event_for(f"warning-identity-miss-{index}"), [action(
                        "miss", "channel.warning", config=config)]), [])
        mismatched_actor = replace(event_for("warning-actor-mismatch"), actor_id="345678901",
            delivery_id="warning-actor-mismatch")
        self.assertEqual(NativeActionTriggerRouter().route(mismatched_actor, [
            action("bad-actor", "channel.warning")
        ]), [])
        mismatched_account = replace(event_for("warning-account-mismatch"), account_id="456789012")
        self.assertEqual(NativeActionTriggerRouter().route(mismatched_account, [
            action("bad-account", "channel.warning")
        ]), [])
        send_event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.warning.send", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="warning-send-no-mod",
            data={"broadcaster_user_id": "123456789", "user_id": "234567890",
                  "reason": "Rule violation"},
        )
        self.assertEqual(NativeActionTriggerRouter().route(send_event, [
            action("mod-only", "channel.warning",
                   config={"moderator_user_name": "Moderator Display"})
        ]), [])


class TwitchWarningActionTriggerTests(unittest.TestCase):
    def test_unhashable_status_and_lifecycle_filters_fail_closed(self):
        cases = [
            ("channel.unban_request", "channel.unban_request.resolve", {"status": {"invalid": True}}),
            ("channel.suspicious_user", "channel.suspicious_user.update", {"low_trust_status": []}),
            ("channel.update", "channel.update", {"event_types": [{}]}),
            ("channel.shoutout", "channel.shoutout.create", {"event_types": [[]]}),
        ]
        for trigger_type, event_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="123456789", account_id="123456789", actor_id=None,
                    occurred_at="2026-12-27T05:00:00Z", delivery_id=f"bad-filter-{trigger_type}",
                    data={},
                )
                self.assertEqual(
                    NativeActionTriggerRouter().route(event, [action("invalid", trigger_type, config=config)]),
                    [],
                )

    def test_malformed_event_type_options_fail_closed_without_type_error(self):
        cases = [
            ("channel.warning", "channel.warning.send", {"event_types": [{"unexpected": "object"}]}),
            ("channel.hype_train", "channel.hype_train.begin", {"event_types": [[]]}),
            ("channel.unban_request", "channel.unban_request.create", {"event_types": [None]}),
            ("channel.suspicious_user", "channel.suspicious_user.message", {"event_types": [{}]}),
            ("channel.shield_mode", "channel.shield_mode.begin", {"event_types": [["begin"]]}),
        ]
        for trigger_type, event_type, config in cases:
            with self.subTest(trigger_type=trigger_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="123456789", account_id="123456789", actor_id=None,
                    occurred_at="2026-12-27T05:00:00Z", delivery_id=f"malformed-{trigger_type}",
                    data={},
                )
                definition = [action("invalid", trigger_type, config=config)]
                self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])

    def test_warning_send_and_acknowledgement_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.warning.send",
            channel_id="123456789", account_id="123456789", actor_id="345678901", occurred_at="2026-12-27T05:00:00Z",
            delivery_id="warning-1", data={
                "broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": "345678901", "user_login": "viewer", "user_name": "Viewer",
                "reason": "Be kind"})
        definition = [action("warning", "channel.warning", config={
            "event_types": ["send"], "user_id": "345678901", "reason_contains": "KIND"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["event_types"] = ["acknowledge"]
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("null-event-types", "channel.warning", config={"event_types": None})
        ]), [])


class TwitchChatClearActionTriggerTests(unittest.TestCase):
    def test_matches_full_chat_and_user_message_clear_events(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.clear_user_messages", channel_id="123456789", account_id="123456789",
            actor_id="345678901", occurred_at="2026-12-27T05:00:00Z", delivery_id="clear-1",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer",
                  "target_user_id": "345678901", "target_user_login": "viewer",
                  "target_user_name": "Viewer"})
        definition = [action("clear", "channel.chat.clear", config={
            "event_types": ["clear_user_messages"], "target_user_id": "345678901"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["target_user_id"] = "999"
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("null-event-types", "channel.chat.clear", config={"event_types": None})
        ]), [])


class TwitchChatTargetDisplayNameFilterTests(unittest.TestCase):
    def test_message_delete_target_display_name_matches_and_rejects(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message_delete", channel_id="123456789",
            account_id="123456789", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-delete-target-name",
            data={"broadcaster_user_id": "123456789", "target_user_id": "234567890",
                  "target_user_login": "viewer", "target_user_name": "Viewer Display",
                  "message_id": "message-1"})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match",
            "channel.chat.message_delete", config={"target_user_name": "viewer display"})])), 1)
        self.assertEqual(router.route(event, [action("miss",
            "channel.chat.message_delete", config={"target_user_name": "Other"})]), [])

    def test_clear_user_messages_target_display_name_filter(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.clear_user_messages", channel_id="123456789",
            account_id="123456789", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="chat-clear-target-name",
            data={"broadcaster_user_id": "123456789", "target_user_id": "234567890",
                  "target_user_login": "viewer", "target_user_name": "Viewer Display"})
        router = NativeActionTriggerRouter()
        self.assertFalse(router._matches({"type": "channel.chat.clear", "config": {"target_user_name": "Other"}}, event))
        self.assertEqual(len(router.route(event, [action("match", "channel.chat.clear",
            config={"target_user_name": "VIEWER DISPLAY"})])), 1)
        self.assertEqual(router.route(event, [action("miss", "channel.chat.clear",
            config={"target_user_name": "Other"})]), [])


class TwitchChatMessageDeleteActionTriggerTests(unittest.TestCase):
    def test_matches_deleted_message_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message_delete", channel_id="123456789", account_id="123456789",
            actor_id="345678901", occurred_at="2026-12-27T06:00:00Z", delivery_id="delete-1",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer",
                  "target_user_id": "345678901", "target_user_login": "viewer",
                  "target_user_name": "Viewer", "message_id": "deleted-message"})
        definition = [action("deleted", "channel.chat.message_delete", config={
            "target_user_id": "345678901", "message_id": "deleted-message"})]
        self.assertEqual(len(NativeActionTriggerRouter().route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["message_id"] = "other"
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


class TwitchChatNotificationTriggerTests(unittest.TestCase):
    def test_notice_type_anonymity_and_text_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-1",
            data={"notice_type": "sub", "chatter_is_anonymous": False,
                  "system_message": "Viewer subscribed at Tier 1.",
                  "message": {"text": "Thanks for the support!"}})
        router = NativeActionTriggerRouter()
        matching = action("notice", "channel.chat.notification", config={
            "notice_type": "sub", "anonymous": False, "system_message_contains": "subscribed",
            "message_contains": "support"})
        self.assertEqual(len(router.route(event, [matching])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("wrong-type", "channel.chat.notification", config={"notice_type": "raid"})]), [])
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("wrong-text", "channel.chat.notification", config={"message_contains": "unrelated"})]), [])

    def test_subscription_notice_filters_use_structured_subscriber_and_gifter_metadata(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="123456789",
            account_id="123456789", actor_id="7",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="sub-notice-structured",
            data={
                "notice_type": "gift_paid_upgrade",
                "chatter_is_anonymous": False,
                "system_message": "A subscriber upgraded.",
                "notice_data": {
                    "subscriber": {
                        "userId": "42", "userLogin": "sub_login",
                        "userName": "Subscriber Name",
                    },
                    "gifter": {
                        "userId": "7", "userLogin": "gifter_login",
                        "userName": "Gifter Name",
                    },
                    "subscription": {
                        "sub_tier": "2000", "is_gift": False,
                        "is_upgrade": True, "upgrade_type": "paid",
                    },
                },
            },
        )
        router = NativeActionTriggerRouter()
        filters = {
            "notice_type": "gift_paid_upgrade",
            "subscriber_user_id": "42",
            "subscriber_user_login": "sub_login",
            "subscriber_user_name": "Subscriber Name",
            "gifter_user_id": "7",
            "gifter_user_login": "gifter_login",
            "gifter_user_name": "Gifter Name",
            "tier": "2000", "is_gift": False,
            "is_upgrade": True, "upgrade_type": "paid",
        }
        self.assertEqual(len(router.route(
            event, [action("structured-subscription", "channel.chat.notification", config=filters)]
        )), 1)
        for key, wrong in (
            ("subscriber_user_id", "43"),
            ("gifter_user_login", "different_gifter"),
            ("tier", "1000"),
            ("is_upgrade", False),
            ("upgrade_type", "prime"),
        ):
            with self.subTest(key=key):
                mismatch = dict(filters)
                mismatch[key] = wrong
                self.assertEqual(router.route(
                    event, [action("mismatch", "channel.chat.notification", config=mismatch)]
                ), [])

    def test_subscription_notice_filters_fail_closed_for_missing_or_malformed_metadata(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="123456789",
            account_id="123456789", actor_id=None,
            occurred_at="2026-12-28T12:00:00Z", delivery_id="sub-notice-missing",
            data={"notice_type": "sub", "chatter_is_anonymous": True,
                  "notice_data": {"subscription": {"sub_tier": True}}},
        )
        router = NativeActionTriggerRouter()
        configs = (
            {"subscriber_user_id": "subscriber-42"},
            {"gifter_user_login": "gifter_login"},
            {"tier": "1000"},
            {"is_gift": "true"},
            {"is_upgrade": True},
            {"upgrade_type": "free"},
            {"upgrade_type": []},
            {"upgrade_type": {}},
            {"subscriber_user_login": "bad login"},
        )
        for config in configs:
            with self.subTest(config=config):
                self.assertEqual(router.route(
                    event, [action("malformed-subscription", "channel.chat.notification", config=config)]
                ), [])

    def test_notice_trigger_rejects_malformed_filter_configuration(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="123456789", account_id="123456789",
            actor_id=None, occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-2",
            data={"notice_type": "sub", "chatter_is_anonymous": True,
                  "system_message": "Anonymous user subscribed.", "message": {"text": ""}})
        router = NativeActionTriggerRouter()
        for config in ({"notice_type": ["sub"]}, {"anonymous": "true"},
                       {"system_message_contains": ""}, {"unknown": "filter"}):
            self.assertEqual(router.route(event, [action("bad", "channel.chat.notification", config=config)]), [])


class TwitchChatMessageModerationTriggerTests(unittest.TestCase):
    def test_hold_and_update_filters(self):
        router = NativeActionTriggerRouter()
        held = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_hold", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z", delivery_id="held-1",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "234567890",
                  "user_login": "viewer", "user_name": "Viewer",
                  "message_id": "held-message-1",
                  "message": {"text": "message awaiting review"}})
        trigger = action("held", "channel.chat.message_moderation",
            config={"event_types": ["hold"], "user_id": "234567890", "message_contains": "awaiting"})
        self.assertEqual(len(router.route(held, [trigger])), 1)
        self.assertEqual(router.route(held, [
            action("null-event-types", "channel.chat.message_moderation",
                   config={"event_types": None})
        ]), [])
        for invalid_filter in (None, 42, "", "x" * 501):
            with self.subTest(invalid_filter=invalid_filter):
                self.assertEqual(router.route(held, [
                    action("invalid-message-filter", "channel.chat.message_moderation",
                           config={"message_contains": invalid_filter})
                ]), [])
        updated = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_update", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:01:00Z", delivery_id="updated-1",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "234567890",
                  "user_login": "viewer", "user_name": "Viewer",
                  "message_id": "held-message-2", "status": "denied",
                  "message": {"text": "message awaiting review"}})
        self.assertEqual(len(NativeActionTriggerRouter().route(updated, [
            action("denied", "channel.chat.message_moderation",
                config={"event_types": ["update"], "status": "denied"})])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(updated, [
            action("approved", "channel.chat.message_moderation", config={"status": "approved"})]), [])


    def test_moderation_display_name_filter_matches_case_insensitively_and_fails_closed(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_hold", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="moderation-display-name",
            data={"broadcaster_user_id": "123456789", "user_id": "234567890",
                  "user_login": "SomeViewer", "user_name": "Some Viewer",
                  "broadcaster_user_name": "Streamer", "message_id": "held-1",
                  "message": {"text": "held"}})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("display-match",
            "channel.chat.message_moderation", config={"user_name": "some viewer"})])), 1)
        for config in ({"user_name": "Another Viewer"}, {"user_name": ""},
                       {"user_name": None}, {"user_name": "x" * 101}):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("display-miss",
                    "channel.chat.message_moderation", config=config)]), [])
        missing = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_hold", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="moderation-display-name-missing",
            data={"broadcaster_user_id": "123456789", "user_id": "234567890",
                  "user_login": "SomeViewer", "message_id": "held-2",
                  "message": {"text": "held"}})
        self.assertEqual(router.route(missing, [action("display-required",
            "channel.chat.message_moderation", config={"user_name": "Some Viewer"})]), [])

    def test_identity_filters_validate_ids_and_match_logins_case_insensitively(self):
        held = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_hold", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z", delivery_id="held-identity-case",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer",
                  "user_id": "234567890", "user_login": "SomeViewer", "user_name": "Some Viewer",
                  "message_id": "held-identity-case", "message": {"text": "held"}})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(held, [action("mixed-case",
            "channel.chat.message_moderation",
            config={"user_id": "234567890", "user_login": "someviewer"})])), 1)
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "someoneelse"}):
            with self.subTest(config=config):
                self.assertEqual(router.route(held, [action("reject-identity",
                    "channel.chat.message_moderation", config=config)]), [])


class SubscriptionTierConfigurationValidationTests(unittest.TestCase):
    def test_subscription_tier_filter_rejects_malformed_values_without_crashing(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", account_id="123456789",
            event_type="channel.subscription.gift", channel_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T08:00:00Z",
            delivery_id="subscription-tier-config", data={
                "broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer", "tier": "1000", "is_gift": True,
                "total": 1, "cumulative_total": 1, "is_anonymous": False,
                "user_id": "234567890", "user_login": "gifter", "user_name": "Gifter",
                "gifter_user_id": "234567890", "gifter_user_login": "gifter",
                "gifter_user_name": "Gifter",
            },
        )
        for tier in (None, [], {}, 1000, True, "", "4000"):
            with self.subTest(tier=tier):
                self.assertEqual(router.route(event, [
                    action("bad-tier", "channel.subscription", config={"tier": tier}),
                ]), [])

    def test_subscription_tier_filter_accepts_supported_tiers(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", account_id="123456789",
            event_type="channel.subscription.gift", channel_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T08:01:00Z",
            delivery_id="subscription-tier-valid", data={
                "broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer", "tier": "2000", "is_gift": True,
                "total": 1, "cumulative_total": 1, "is_anonymous": False,
                "user_id": "234567890", "user_login": "gifter", "user_name": "Gifter",
                "gifter_user_id": "234567890", "gifter_user_login": "gifter",
                "gifter_user_name": "Gifter",
            },
        )
        self.assertEqual(len(router.route(event, [
            action("tier-two", "channel.subscription", config={"tier": "2000"}),
        ])), 1)

    def test_poll_rejects_duplicate_event_type_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.poll.begin",
            channel_id="123456789", actor_id="actor-1",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="poll-duplicate",
            data={"total_votes": 0},
        )
        self.assertFalse(NativeActionTriggerRouter._matches(
            {"type": "channel.poll", "config": {"event_types": ["begin", "begin"]}}, event
        ))

    def test_charity_rejects_duplicate_event_type_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.charity_campaign.start",
            channel_id="123456789", actor_id="actor-1",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="charity-duplicate",
            data={},
        )
        self.assertFalse(NativeActionTriggerRouter._matches(
            {"type": "channel.charity", "config": {"event_types": ["start", "start"]}}, event
        ))



class TwitchPollPredictionEventTypeValidationTests(unittest.TestCase):
    def test_poll_and_prediction_reject_malformed_event_type_lists(self):
        for trigger_type, event_type, supported in (
            ("channel.poll", "channel.poll.begin", {"begin", "progress", "end"}),
            ("channel.prediction", "channel.prediction.begin", {"begin", "progress", "lock", "end"}),
        ):
            data = {
                "broadcaster_user_id": "123",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
            }
            if trigger_type == "channel.poll":
                data.update({
                    "id": "poll-1", "title": "Poll", "status": "ACTIVE",
                    "started_at": "2026-12-27T00:00:00Z",
                    "ends_at": "2026-12-27T00:05:00Z",
                    "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
                    "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
                    "total_votes": 0,
                    "choices": [
                        {"id": "choice-1", "title": "Yes", "votes": 0,
                         "channel_points_votes": 0, "bits_votes": 0},
                        {"id": "choice-2", "title": "No", "votes": 0,
                         "channel_points_votes": 0, "bits_votes": 0},
                    ],
                })
            else:
                data.update({
                    "id": "prediction-1", "title": "Prediction",
                    "started_at": "2026-12-27T00:00:00Z",
                    "locks_at": "2026-12-27T00:05:00Z",
                    "outcomes": [
                        {"id": "outcome-1", "title": "Yes", "color": "BLUE",
                         "channel_points": 0, "users": 0},
                        {"id": "outcome-2", "title": "No", "color": "PINK",
                         "channel_points": 0, "users": 0},
                    ],
                })
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type=event_type, channel_id="123", account_id="123", actor_id=None,
                occurred_at="2026-12-27T00:00:00Z",
                delivery_id=f"{trigger_type}-event-types", data=data)
            for malformed in (None, "begin", [], ["begin", "begin"],
                              ["unsupported"], [None], [["begin"]], ["x" * 257]):
                with self.subTest(trigger=trigger_type, filters=malformed):
                    trigger = action("malformed-types", trigger_type,
                        config={"event_types": malformed})
                    self.assertFalse(NativeActionTriggerRouter._matches(
                        trigger["triggers"][0], event
                    ))
                    self.assertEqual(NativeActionTriggerRouter().route(event, [trigger]), [])
            valid = action("valid-types", trigger_type,
                config={"event_types": [event_type.rsplit(".", 1)[-1]]})
            self.assertEqual(len(NativeActionTriggerRouter().route(event, [valid])), 1)


class TwitchFollowTriggerFilterTests(unittest.TestCase):
    def setUp(self):
        self.router = NativeActionTriggerRouter()
        self.event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="follow-filter",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer", "user_id": "234567890", "user_login": "viewer", "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"},
        )

    def test_follow_broadcaster_identity_filters(self):
        for config in ({"broadcaster_user_id": "123456789"},
                       {"broadcaster_user_login": "STREAMER"},
                       {"broadcaster_user_name": "streamer"}):
            with self.subTest(config=config):
                # Each route call claims a delivery identity. Use a fresh
                # router so each independent filter assertion sees the event.
                self.assertEqual(len(NativeActionTriggerRouter().route(self.event, [
                    action("broadcaster", "channel.follow", config=config),
                ])), 1)
        for config in ({"broadcaster_user_id": "101"},
                       {"broadcaster_user_login": "other"},
                       {"broadcaster_user_name": "Other"}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [
                    action("broadcaster-mismatch", "channel.follow", config=config),
                ]), [])

    def test_follow_filters_match_follower_id_and_login(self):
        self.assertEqual(len(self.router.route(self.event, [
            action("follower", "channel.follow", config={"user_id": "234567890", "user_login": "viewer"}),
        ])), 1)

    def test_follow_filters_reject_nonmatching_follower(self):
        for config in ({"user_id": "201"}, {"user_login": "other"}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("not-follower", "channel.follow", config=config)]), [])

    def test_follow_filters_reject_malformed_identity_values(self):
        for config in ({"user_id": None}, {"user_login": []}, {"user_id": ""}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("bad-filter", "channel.follow", config=config)]), [])

    def test_follow_display_name_filter_matches_case_insensitively(self):
        self.assertEqual(len(self.router.route(self.event, [
            action("display-name", "channel.follow", config={"user_name": "vIEWER"}),
        ])), 1)

    def test_follow_display_name_filter_rejects_mismatch_and_invalid_values(self):
        for config in ({"user_name": "other"}, {"user_name": ""},
                       {"user_name": "x" * 101}, {"user_name": None}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [
                    action("display-name-reject", "channel.follow", config=config),
                ]), [])


class TwitchSubscriptionIdentityFilterTests(unittest.TestCase):
    def setUp(self):
        self.router = NativeActionTriggerRouter()
        self.event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscribe", channel_id="123456789",
            account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="subscription-identity",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer", "user_id": "234567890", "user_login": "subscriber", "user_name": "Subscriber", "tier": "1000", "is_gift": False},
        )

    def test_subscription_broadcaster_identity_filters(self):
        for config in ({"broadcaster_user_id": "123456789"},
                       {"broadcaster_user_login": "STREAMER"},
                       {"broadcaster_user_name": "streamer"}):
            with self.subTest(config=config):
                # A successful route claims this delivery; each independent
                # filter case must start with an unclaimed router.
                self.assertEqual(len(NativeActionTriggerRouter().route(self.event, [
                    action("broadcaster", "channel.subscription", config=config),
                ])), 1)
        for config in ({"broadcaster_user_id": "123456788"},
                       {"broadcaster_user_login": "other"},
                       {"broadcaster_user_name": "Other"}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [
                    action("broadcaster-mismatch", "channel.subscription", config=config),
                ]), [])

    def test_subscription_identity_filters_match(self):
        self.assertEqual(len(self.router.route(self.event, [
            action("subscriber", "channel.subscription", config={"user_id": "234567890", "user_login": "subscriber"}),
        ])), 1)

    def test_gift_batch_user_identity_matches_the_eventsub_gifter(self):
        gift = replace(
            self.event,
            event_type="channel.subscription.gift",
            delivery_id="subscription-gift-identity",
            data={
                "broadcaster_user_id": self.event.channel_id,
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": self.event.actor_id,
                "user_login": "subscriber",
                "user_name": "Subscriber",
                "tier": "1000",
                "is_anonymous": False,
                "total": 3,
            },
        )
        self.assertEqual(len(NativeActionTriggerRouter().route(gift, [
            action("gifter", "channel.subscription", config={
                "user_id": self.event.actor_id, "user_login": "subscriber",
            }),
        ])), 1)

    def test_subscription_identity_filters_reject_mismatch(self):
        for config in ({"user_id": "234567891"}, {"user_login": "gifter"}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("wrong-user", "channel.subscription", config=config)]), [])

    def test_subscription_identity_filters_fail_closed_for_anonymous_or_malformed_identity(self):
        anonymous = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.gift",
            channel_id="123456789", account_id="123456789", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="anonymous-gift",
            data={"is_gift": True, "tier": "1000"},
        )
        self.assertEqual(self.router.route(anonymous, [action("identified-only", "channel.subscription", config={"user_id": "234567890"})]), [])
        for config in ({"user_id": None}, {"user_login": []}, {"user_login": ""}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("malformed", "channel.subscription", config=config)]), [])

    def test_subscription_display_name_filter_matches_case_insensitively(self):
        named_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="subscription-display-name",
            data={**self.event.data, "broadcaster_user_id": "123456789", "user_name": "Subscriber"},
        )
        self.assertEqual(len(self.router.route(named_event, [
            action("subscriber-name", "channel.subscription", config={"user_name": "sUBSCRIBER"}),
        ])), 1)

    def test_subscription_display_name_filter_rejects_mismatch_or_missing_name(self):
        named_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="subscription-display-name-reject",
            data={**self.event.data, "broadcaster_user_id": "123456789", "user_name": "Subscriber"},
        )
        for config in ({"user_name": "other"}, {"user_name": ""},
                       {"user_name": "x" * 101}, {"user_name": None}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(named_event, [
                    action("subscriber-name-reject", "channel.subscription", config=config),
                ]), [])
        missing_name_data = dict(self.event.data)
        missing_name_data.pop("user_name")
        missing_name_event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="subscription-missing-display-name",
            data=missing_name_data,
        )
        self.assertEqual(self.router.route(missing_name_event, [
            action("missing-name", "channel.subscription", config={"user_name": "Subscriber"}),
        ]), [])


class TwitchRaidEnvelopeIdentityParityTests(unittest.TestCase):
    def make_event(self):
        return NormalizedEvent(provider="twitch",platform="twitch",event_type="channel.raid",
            channel_id="123456",account_id="123456",actor_id="654321",
            occurred_at="2026-12-27T12:00:00Z",delivery_id="raid-envelope",
            data={"source_channel_id":"654321","source_channel_login":"raider",
                "source_channel_name":"Raider","target_channel_id":"123456",
                "target_channel_login":"broadcaster","target_channel_name":"Broadcaster","viewers":25})

    def test_accepts_eventsub_target_and_actor_envelope(self):
        self.assertEqual(len(NativeActionTriggerRouter().route(self.make_event(),
            [action("match","channel.raid")])),1)

    def test_rejects_source_or_unrelated_channel_envelopes(self):
        router=NativeActionTriggerRouter()
        for field,value in (("channel_id","654321"),("account_id","654321"),
                            ("actor_id","123456"),("channel_id","999999")):
            event = replace(self.make_event(), **{field: value})
            with self.subTest(field=field,value=value):
                self.assertEqual(router.route(event,[action("reject","channel.raid")]),[])


class TwitchRaidSourceLoginFilterTests(unittest.TestCase):
    def setUp(self):
        self.router = NativeActionTriggerRouter()
        self.event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="raid-source-login",
            data={
                "from_broadcaster_user_id": "234567890",
                "from_broadcaster_user_login": "raider",
                "from_broadcaster_user_name": "Raider",
                "to_broadcaster_user_id": "123456789",
                "to_broadcaster_user_login": "broadcaster",
                "to_broadcaster_user_name": "Broadcaster",
                "viewers": 25,
            },
        )

    def test_raid_source_login_filter_matches_exact_source(self):
        self.assertEqual(len(self.router.route(self.event, [
            action("raid-source", "channel.raid", config={"source_channel_login": "raider"}),
        ])), 1)

    def test_raid_source_login_filter_rejects_mismatch_and_missing_identity(self):
        missing_data = dict(self.event.data)
        missing_data.pop("from_broadcaster_user_login")
        missing = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id=self.event.channel_id, account_id=self.event.account_id,
            actor_id=self.event.actor_id, occurred_at=self.event.occurred_at,
            delivery_id="raid-no-login", data=missing_data,
        )
        for event, config in ((self.event, {"source_channel_login": "other"}),
                              (missing, {"source_channel_login": "raider"})):
            with self.subTest(config=config, delivery=event.delivery_id):
                self.assertEqual(self.router.route(event, [
                    action("no-match", "channel.raid", config=config),
                ]), [])

    def test_raid_source_login_filter_rejects_malformed_values(self):
        for value in (None, [], "", "bad-login"):
            with self.subTest(value=value):
                self.assertEqual(self.router.route(self.event, [
                    action("invalid", "channel.raid", config={"source_channel_login": value}),
                ]), [])


class TwitchDisplayNameCommunityTriggerTests(unittest.TestCase):
    def test_guest_star_guest_name_filter_is_case_insensitive_and_required(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.guest_star_guest.update", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-name",
            data={"broadcaster_user_id": "123456789", "session_id": "session-1",
                  "guest_user_id": "234567890", "guest_user_name": "Guest Display", "moderator_user_id": None})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match", "channel.guest_star",
            config={"guest_user_name": "guest display"})])), 1)
        self.assertEqual(router.route(event, [action("miss", "channel.guest_star",
            config={"guest_user_name": "Other"})]), [])
        missing = NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event.event_type, channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at=event.occurred_at, delivery_id="guest-name-missing",
            data={"broadcaster_user_id": "123456789", "session_id": "session-1",
                  "guest_user_id": "234567890", "moderator_user_id": None})
        self.assertEqual(router.route(missing, [action("required", "channel.guest_star",
            config={"guest_user_name": "Guest Display"})]), [])

    def test_shared_chat_host_and_participant_display_name_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.shared_chat.begin", channel_id="123456789", account_id="123456789",
            actor_id=None, occurred_at="2026-12-27T12:00:00Z", delivery_id="shared-name",
            data={"broadcaster_user_id": "123456789",
                  "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster",
                  "host_broadcaster_user_id": "234567890",
                  "host_broadcaster_user_login": "host",
                  "host_broadcaster_user_name": "Host Display",
                  "session_id": "shared-session-1",
                  "participants": [
                      {"broadcaster_user_id": "123456789",
                       "broadcaster_user_login": "broadcaster",
                       "broadcaster_user_name": "Broadcaster"},
                      {"broadcaster_user_id": "234567890",
                       "broadcaster_user_login": "host", "broadcaster_user_name": "Host Display"},
                      {"broadcaster_user_id": "345678901", "broadcaster_user_login": "guest",
                       "broadcaster_user_name": "Guest Display"}]})
        for config in ({"host_broadcaster_user_name": "host display"},
                       {"participant_user_name": "guest display"}):
            with self.subTest(config=config):
                # Successful routes claim a delivery; each independent filter
                # assertion must use a fresh router.
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [
                    action("match", "channel.shared_chat", config=config),
                ])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("miss", "channel.shared_chat", config={"participant_user_name": "Unknown"}),
        ]), [])


class TwitchSharedChatParticipantFilterTests(unittest.TestCase):
    def setUp(self):
        self.router = NativeActionTriggerRouter()
        self.event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shared_chat.begin",
            channel_id="123456789", account_id="123456789", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shared-chat-participants",
            data={"broadcaster_user_id": "123456789",
                  "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster",
                  "host_broadcaster_user_id": "234567890",
                  "host_broadcaster_user_login": "hostlogin",
                  "host_broadcaster_user_name": "Host",
                  "session_id": "shared-session-2",
                  "participants": [
                      {"broadcaster_user_id": "123456789",
                       "broadcaster_user_login": "broadcaster",
                       "broadcaster_user_name": "Broadcaster"},
                      {"broadcaster_user_id": "234567890", "broadcaster_user_login": "hostlogin",
                       "broadcaster_user_name": "Host"},
                      {"broadcaster_user_id": "345678901", "broadcaster_user_login": "guestlogin",
                       "broadcaster_user_name": "Guest"}]},
        )

    def test_shared_chat_filters_match_host_and_participant(self):
        self.assertEqual(len(self.router.route(self.event, [
            action("345678901", "channel.shared_chat", config={"host_broadcaster_user_login": "hostlogin", "participant_user_id": "345678901", "participant_user_login": "guestlogin"}),
        ])), 1)

    def test_shared_chat_filters_reject_nonmatching_or_missing_participant(self):
        for config in ({"participant_user_id": "456789012"}, {"participant_user_login": "missing"}, {"host_broadcaster_user_login": "456789012"}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("no-match", "channel.shared_chat", config=config)]), [])

    def test_shared_chat_filters_reject_malformed_identity_filters(self):
        for config in ({"participant_user_id": None}, {"participant_user_login": []}, {"host_broadcaster_user_login": ""}):
            with self.subTest(config=config):
                self.assertEqual(self.router.route(self.event, [action("invalid", "channel.shared_chat", config=config)]), [])


class TwitchRaidTargetBroadcasterFilterTests(unittest.TestCase):
    def test_raid_target_broadcaster_identity_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="raid-target-filter",
            data={"from_broadcaster_user_id": "234567890",
                  "from_broadcaster_user_login": "source",
                  "to_broadcaster_user_id": "123456789",
                  "to_broadcaster_user_login": "destination", "viewers": 25},
        )
        matching = action("target-match", "channel.raid", config={
            "target_channel_id": "123456789", "target_channel_login": "destination"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        for config in ({"target_channel_id": "wrong"},
                       {"target_channel_login": "wrong"},
                       {"target_channel_login": ""},
                       {"target_channel_id": ["target-1"]}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("target-mismatch",
                    "channel.raid", config=config)]), [])


class TwitchAdBreakActionFilterTests(unittest.TestCase):
    def test_ad_break_duration_and_automatic_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="123456789", account_id="123456789", actor_id=None,
            occurred_at="2026-12-27T00:00:00Z", delivery_id="ad-break-filter",
            data={"broadcaster_user_id": "123456789", "duration_seconds": 90,
                  "is_automatic": True, "started_at": "2026-12-27T00:00:00Z"},
        )
        matching = action("ad-break-match", "channel.ad_break.begin", config={
            "minimum_duration_seconds": 60, "maximum_duration_seconds": 120,
            "is_automatic": True})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        for config in (
            {"minimum_duration_seconds": 91},
            {"maximum_duration_seconds": 89},
            {"is_automatic": False},
            {"minimum_duration_seconds": True},
            {"minimum_duration_seconds": 120, "maximum_duration_seconds": 60},
        ):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("ad-break-reject",
                    "channel.ad_break.begin", config=config)]), [])

    def test_ad_break_broadcaster_and_requester_identity_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="1234567890", account_id="1234567890", actor_id="2345678901",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="ad-break-identities",
            data={"broadcaster_user_id": "1234567890", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display",
                  "requester_user_id": "2345678901", "requester_user_login": "moderator",
                  "requester_user_name": "Moderator Display",
                  "duration_seconds": 90, "is_automatic": False, "started_at": "2026-12-27T00:00:00Z"},
        )
        router = NativeActionTriggerRouter()
        for config in (
            {"broadcaster_user_id": "1234567890"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
            {"requester_user_id": "2345678901"},
            {"requester_user_login": "MODERATOR"},
            {"requester_user_name": "moderator display"},
        ):
            with self.subTest(config=config):
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("identity-match",
                    "channel.ad_break.begin", config=config)])), 1, msg=f"config={config!r}")
        for config in (
            {"broadcaster_user_name": "Other"},
            {"requester_user_id": "2345678902"},
            {"requester_user_login": "other"},
            {"requester_user_name": "Other Moderator"},
        ):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("identity-miss",
                    "channel.ad_break.begin", config=config)]), [])
        mismatched_actor = replace(event, actor_id="2345678902",
            delivery_id="ad-break-requester-actor-mismatch")
        self.assertEqual(NativeActionTriggerRouter().route(mismatched_actor, [
            action("requester-actor-mismatch", "channel.ad_break.begin",
                   config={"requester_user_id": "2345678901"}),
        ]), [])
        automatic = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="1234567890", account_id="1234567890", actor_id=None,
            occurred_at=event.occurred_at, delivery_id="ad-break-auto-no-requester",
            data={"broadcaster_user_id": "1234567890", "duration_seconds": 90,
                  "is_automatic": True, "started_at": "2026-12-27T00:00:00Z"})
        self.assertEqual(NativeActionTriggerRouter().route(automatic, [action("requester-required",
            "channel.ad_break.begin", config={"requester_user_name": "Moderator Display"})]), [])

    def test_ad_break_duration_filter_fails_closed_when_duration_missing(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
            channel_id="123456789", account_id="123456789", actor_id=None,
            occurred_at="2026-12-27T00:00:00Z", delivery_id="ad-break-no-duration",
            data={"broadcaster_user_id": "123456789", "is_automatic": False,
                  "started_at": "2026-12-27T00:00:00Z"},
        )
        trigger = action("ad-break-duration", "channel.ad_break.begin",
                         config={"minimum_duration_seconds": 1})
        self.assertEqual(NativeActionTriggerRouter().route(event, [trigger]), [])


class TwitchStreamMarkerIdentityFilterTests(unittest.TestCase):
    def test_marker_broadcaster_and_creator_identity_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.stream.marker.create",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="marker-identities",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display",
                  "user_id": "234567890", "user_login": "moderator",
                  "user_name": "Moderator Display", "id": "marker-identity",
                  "created_at": "2026-12-27T00:00:00Z", "description": "Highlight",
                  "position_seconds": 300})
        for config in (
            {"broadcaster_user_id": "123456789"},
            {"broadcaster_user_login": "STREAMER"},
            {"broadcaster_user_name": "streamer display"},
            {"user_id": "234567890"},
            {"user_login": "MODERATOR"},
            {"user_name": "moderator display"},
        ):
            with self.subTest(config=config):
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("identity-match",
                    "channel.stream_marker", config=config)])), 1)
        for config in (
            {"broadcaster_user_name": "Other"},
            {"user_id": "201"},
            {"user_login": "other"},
            {"user_name": "Other Moderator"},
        ):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("identity-miss",
                    "channel.stream_marker", config=config)]), [])
        missing_creator = NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event.event_type,
            channel_id="123456789", account_id="123456789", actor_id=None,
            occurred_at=event.occurred_at, delivery_id="marker-no-creator",
            data={"broadcaster_user_id": "123456789", "id": "marker-no-creator-id",
                  "created_at": "2026-12-27T00:00:00Z", "description": "Highlight",
                  "position_seconds": 300})
        self.assertEqual(NativeActionTriggerRouter().route(missing_creator, [action("creator-required",
            "channel.stream_marker", config={"user_name": "Moderator Display"})]), [])


class TwitchStreamMarkerPositionRangeTests(unittest.TestCase):
    def test_stream_marker_position_range(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.stream.marker.create",
            channel_id="123456789", account_id="123456789", actor_id="234567890",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="marker-range",
            data={"broadcaster_user_id": "123456789", "user_id": "234567890", "user_login": "moderator", "user_name": "Moderator", "id": "marker-range-id", "created_at": "2026-12-27T00:00:00Z", "description": "Highlight", "position_seconds": 300},
        )
        match = action("marker-range", "channel.stream_marker", config={
            "minimum_position_seconds": 240, "maximum_position_seconds": 360})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [match])), 1)
        for config in (
            {"minimum_position_seconds": 301},
            {"maximum_position_seconds": 299},
            {"minimum_position_seconds": 400, "maximum_position_seconds": 200},
            {"maximum_position_seconds": True},
        ):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("marker-reject",
                    "channel.stream_marker", config=config)]), [])


class TwitchBanLoginCaseInsensitiveTests(unittest.TestCase):
    def test_ban_and_unban_logins_match_case_insensitively(self):
        router = NativeActionTriggerRouter()
        for event_type in ("channel.ban", "channel.unban"):
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=event_type,
                channel_id="100", account_id="100", actor_id="200",
                occurred_at="2026-12-27T12:00:00Z", delivery_id=f"{event_type}-login-case",
                data={"broadcaster_user_id": "100", "user_id": "200", "user_login": "SomeViewer",
                      "moderator_user_id": "300", "moderator_user_login": "ModName", "moderator_user_name": "Moderator",
                      **({"reason": "Rule violation", "is_permanent": True, "banned_at": "2026-12-27T12:00:00Z", "ends_at": None}
                         if event_type == "channel.ban" else {})},
            )
            trigger = action("case-insensitive-login", event_type, config={
                "user_login": "someviewer", "moderator_user_login": "MODNAME"})
            with self.subTest(event_type=event_type):
                self.assertEqual(len(router.route(event, [trigger])), 1)
                mismatched_actor = replace(event, actor_id="300",
                    delivery_id=f"{event_type}-moderator-as-actor")
                self.assertEqual(NativeActionTriggerRouter().route(
                    mismatched_actor, [trigger]), [])

    def test_ban_and_unban_login_filters_reject_invalid_logins_and_identity_mismatches(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="ban-login-invalid",
            data={"broadcaster_user_id": "100", "user_id": "200", "user_login": "viewer",
                  "moderator_user_id": "300", "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
                  "reason": "Rule violation", "is_permanent": True,
                  "banned_at": "2026-12-27T12:00:00Z", "ends_at": None},
        )
        router = NativeActionTriggerRouter()
        for config in (
            {"user_login": "other"},
            {"moderator_user_login": "other"},
            {"user_login": "invalid login"},
            {"moderator_user_login": "x" * 26},
            {"user_id": "２00"},
            {"moderator_user_id": "300x"},
        ):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("reject-login", "channel.ban", config=config)]), [])


class TwitchCheerBroadcasterIdentityFilterTests(unittest.TestCase):
    def test_cheer_broadcaster_id_login_and_display_name_filters(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.cheer", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-broadcaster-identity",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display", "bits": 250,
                  "message": "cheers", "user_id": "200", "user_login": "cheerer",
                  "user_name": "Cheerer", "is_anonymous": False})
        for config in ({"broadcaster_user_id": "100"},
                       {"broadcaster_user_login": "STREAMER"},
                       {"broadcaster_user_name": "streamer display"}):
            with self.subTest(config=config):
                self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("broadcaster-match",
                    "channel.cheer", config=config)])), 1)
        for config in ({"broadcaster_user_id": "101"},
                       {"broadcaster_user_login": "other"},
                       {"broadcaster_user_name": "Other"}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("broadcaster-miss",
                    "channel.cheer", config=config)]), [])

class TwitchCheerIdentityFilterTests(unittest.TestCase):
    def test_cheer_identity_filters_are_case_insensitive_and_validated(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.cheer", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-identity-case",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer Display", "bits": 250,
                  "message": "cheers", "user_id": "200", "user_login": "SomeCheerer",
                  "user_name": "Some Cheerer", "is_anonymous": False})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("mixed-case", "channel.cheer",
            config={"user_id": "200", "user_login": "somecheerer"})])), 1)
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "someoneelse"}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject-identity",
                    "channel.cheer", config=config)]), [])


class TwitchEventSubIdentityNormalizationTests(unittest.TestCase):
    def test_moderator_vip_and_shield_identity_filters_use_twitch_login_rules(self):
        cases = (
            ("channel.moderator.add", "channel.moderator", "user_id", "user_login"),
            ("channel.vip.add", "channel.vip", "user_id", "user_login"),
            ("channel.shield_mode.begin", "channel.shield_mode",
             "moderator_user_id", "moderator_user_login"),
        )
        for event_type, trigger_type, id_key, login_key in cases:
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id=None if trigger_type in {"channel.moderator", "channel.vip"} else "200",
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"identity-{trigger_type}",
                data={"broadcaster_user_id": "100", id_key: "200", login_key: "SomeUser"})
            router = NativeActionTriggerRouter()
            self.assertEqual(len(router.route(event, [action("match", trigger_type,
                config={id_key: "200", login_key: "someuser"})])), 1)
            self.assertEqual(router.route(event, [action("invalid", trigger_type,
                config={id_key: "２00"})]), [])

    def test_warning_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.warning.send", channel_id="123456789", account_id="123456789",
            actor_id="234567890", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="warning-identity-case",
            data={"broadcaster_user_id": "123456789", "user_id": "234567890",
                  "user_login": "SomeUser", "reason": "warning",
                  "moderator_user_id": "456789012",
                  "moderator_user_login": "moderator",
                  "moderator_user_name": "Moderator"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match", "channel.warning",
            config={"user_id": "234567890", "user_login": "someuser"})])), 1)
        invalid_event = replace(event, delivery_id="warning-identity-invalid")
        self.assertEqual(NativeActionTriggerRouter().route(invalid_event, [action("invalid", "channel.warning",
            config={"user_login": "invalid login"})]), [])


    def test_unban_request_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.create", channel_id="123456789",
            account_id="123456789", actor_id="234567890", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-request-identity",
            data={"broadcaster_user_id": "123456789",
                  "user_id": "234567890", "user_login": "SomeViewer",
                  "text": "please unban me"})
        matching = action("match", "channel.unban_request",
            config={"user_id": "234567890", "user_login": "someviewer"})
        self.assertTrue(NativeActionTriggerRouter._matches(
            matching["triggers"][0], event), msg="direct unban-request matcher rejected canonical create envelope")
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [matching])), 1)
        for index, config in enumerate(({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "another"})):
            with self.subTest(config=config):
                fresh_event = replace(event, delivery_id=f"unban-request-identity-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(fresh_event, [action("reject",
                    "channel.unban_request", config=config)]), [])

    def test_suspicious_user_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-user-identity",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "SomeViewer", "user_name": "Viewer",
                "low_trust_status": "active_monitoring", "types": ["manually_added"],
                "shared_ban_channel_ids": None, "ban_evasion_evaluation": "unknown",
                "message": {"message_id": "msg-1", "text": "hello"},
            })
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match", "channel.suspicious_user",
            config={"user_id": "200", "user_login": "someviewer"})])), 1)
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "another"}):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("reject",
                    "channel.suspicious_user", config=config)]), [])


    def test_shared_chat_host_and_participant_logins_match_case_insensitively(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.shared_chat.update", channel_id="123456789",
            account_id="123456789", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="shared-chat-identity",
            data={"broadcaster_user_id": "123456789", "broadcaster_user_login": "HostChannel",
                  "broadcaster_user_name": "Host Channel",
                  "host_broadcaster_user_id": "123456789",
                  "host_broadcaster_user_login": "HostChannel",
                  "host_broadcaster_user_name": "Host Channel",
                  "participants": [{"broadcaster_user_id": "123456789",
                                    "broadcaster_user_login": "HostChannel",
                                    "broadcaster_user_name": "Host Channel"},
                                   {"broadcaster_user_id": "234567890",
                                    "broadcaster_user_login": "GuestChannel",
                                    "broadcaster_user_name": "Guest Channel"}]})
        config = {"host_broadcaster_user_id": "123456789",
                  "host_broadcaster_user_login": "hostchannel",
                  "participant_user_id": "234567890",
                  "participant_user_login": "guestchannel"}
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match", "channel.shared_chat",
            config=config)])), 1)
        for index, invalid in enumerate(({"host_broadcaster_user_id": "１２３"},
                        {"participant_user_id": "200x"},
                        {"participant_user_login": "guest channel"},
                        {"participant_user_login": "x" * 26})):
            with self.subTest(invalid=invalid):
                fresh_event = replace(event, delivery_id=f"shared-chat-invalid-{index}")
                self.assertEqual(NativeActionTriggerRouter().route(fresh_event, [action("reject",
                    "channel.shared_chat", config=invalid)]), [])


    def test_hype_train_contribution_identity_requires_valid_twitch_id(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.hype_train.progress", channel_id="123456789",
            account_id="123456789", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="hype-train-contribution-identity",
            data={"broadcaster_user_id": "123456789", "top_contributions": [{"user_id": "234567890", "user_login": "guest_viewer", "user_name": "Guest Viewer", "type": "bits", "total": 500}]})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match", "channel.hype_train",
            config={"contribution_user_id": "234567890"})])), 1)
        for invalid in ("２00", "200x", "", "1" * 33):
            with self.subTest(invalid=invalid):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject",
                    "channel.hype_train", config={"contribution_user_id": invalid})]), [])

    def test_subscription_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscribe", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="subscription-identity-case",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "SomeSubscriber", "user_name": "Subscriber",
                  "tier": "1000", "is_gift": False})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match", "channel.subscription",
            config={"user_id": "200", "user_login": "somesubscriber"})])), 1)
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "x" * 26},
                       {"user_login": "another"}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject",
                    "channel.subscription", config=config)]), [])


    def test_raid_source_and_target_identities_use_canonical_twitch_matching(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.raid", channel_id="300", account_id="300",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="raid-identity",
            data={"from_broadcaster_user_id": "200",
                  "from_broadcaster_user_login": "SourceChannel",
                  "to_broadcaster_user_id": "300",
                  "to_broadcaster_user_login": "TargetChannel", "viewers": 25})
        config = {"source_channel_id": "200", "source_channel_login": "sourcechannel",
                  "target_channel_id": "300", "target_channel_login": "targetchannel"}
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match", "channel.raid",
            config=config)])), 1)
        for invalid in ({"source_channel_id": "２00"},
                        {"target_channel_id": "300x"},
                        {"source_channel_login": "invalid login"},
                        {"target_channel_login": "x" * 26}):
            with self.subTest(invalid=invalid):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject",
                    "channel.raid", config=invalid)]), [])


    def test_shared_twitch_identity_helper_rejects_non_twitch_provider(self):
        event = NormalizedEvent(provider="discord", platform="discord",
            event_type="channel.subscription", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="non-twitch-identity",
            data={"user_id": "200", "user_login": "SomeSubscriber", "tier": "1000"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("reject", "channel.subscription",
                   config={"user_id": "200", "user_login": "somesubscriber"})
        ]), [])


    def test_reward_redemption_identity_filters_use_twitch_login_rules(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="reward-redemption-identity",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "200",
                  "user_login": "SomeViewer", "user_name": "Some Viewer",
                  "redemption_id": "redemption-identity", "redeemed_at": "2026-12-27T12:00:00Z",
                  "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 100},
                  "status": "unfulfilled", "user_input": ""})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match",
            "channel.reward_redemption", config={"user_id": "200",
            "user_login": "someviewer", "user_name": "Some Viewer"})])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, actor_id="201", delivery_id="reward-wrong-actor"),
            [action("wrong-actor", "channel.reward_redemption")]), [])
        self.assertEqual(NativeActionTriggerRouter().route(
            replace(event, account_id="101", delivery_id="reward-wrong-account"),
            [action("wrong-account", "channel.reward_redemption")]), [])
        for config in ({"user_id": "２00"}, {"user_id": "200x"},
                       {"user_login": "invalid login"}, {"user_login": "someviewer2"}):
            with self.subTest(config=config):
                self.assertEqual(NativeActionTriggerRouter().route(event, [action("reject",
                    "channel.reward_redemption", config=config)]), [])


class TwitchFollowLoginCaseInsensitiveTests(unittest.TestCase):
    def test_follow_login_filter_matches_case_insensitively(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="follow-login-case",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "200",
                  "user_login": "SomeFollower", "user_name": "Follower",
                  "followed_at": "2026-12-27T12:00:00Z"},
        )
        trigger = action("follow-case", "channel.follow", config={
            "user_id": "200", "user_login": "somefollower"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [trigger])), 1)

    def test_follow_identity_filters_reject_mismatch_and_malformed_values(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="follow-login-invalid",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "user_id": "200",
                  "user_login": "follower", "user_name": "Follower",
                  "followed_at": "2026-12-27T12:00:00Z"},
        )
        router = NativeActionTriggerRouter()
        for config in (
            {"user_id": "201"}, {"user_id": "２00"},
            {"user_login": "other"}, {"user_login": "invalid login"},
            {"user_login": "x" * 26},
        ):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [action("follow-reject",
                    "channel.follow", config=config)]), [])


class TwitchUnbanRequestActionVariableTests(unittest.TestCase):
    def test_create_and_resolution_events_expose_explicit_lifecycle_flags(self):
        cases = (
            ("channel.unban_request.create", {"unbanRequestCreated": True}),
            ("channel.unban_request.resolve", {
                "unbanRequestResolved": True, "unbanRequestApproved": True,
                "unbanRequestDenied": False,
            }),
            ("channel.unban_request.resolve", {
                "unbanRequestResolved": True, "unbanRequestApproved": False,
                "unbanRequestDenied": True,
            }),
        )
        for index, (event_type, expected) in enumerate(cases):
            with self.subTest(event_type=event_type, expected=expected):
                data = {
                    "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel", "user_id": "200",
                    "user_login": "viewer", "user_name": "Viewer",
                    "request_id": f"request-{index}", "created_at": "2026-12-28T12:00:00Z",
                }
                actor_id = "200"
                if "resolve" in event_type:
                    data.update({
                        "status": "approved" if expected.get("unbanRequestApproved") else "denied",
                        "moderator_user_id": "300", "moderator_user_login": "moderator",
                        "moderator_user_name": "Moderator", "resolution_text": "Reviewed",
                        "resolved_at": "2026-12-28T12:00:00Z",
                    })
                    actor_id = "300"
                else:
                    data.update({"text": "Please unban me", "status": "pending"})
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id=actor_id,
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"unban-request-vars-{index}", data=data,
                )
                matches = NativeActionTriggerRouter().route(
                    event, [action("unban-request", "channel.unban_request")])
                self.assertEqual(len(matches), 1)
                mismatched_actor = "200" if event_type.endswith("resolve") else "300"
                self.assertEqual(NativeActionTriggerRouter().route(
                    replace(event, actor_id=mismatched_actor,
                            delivery_id=f"unban-request-wrong-actor-{index}"),
                    [action("wrong-actor", "channel.unban_request")]), [])
                args = matches[0][1].arguments.snapshot()
                self.assertEqual(args["unbanRequestId"], f"request-{index}")
                for key, value in expected.items():
                    self.assertEqual(args[key], value)
                if event_type.endswith("create"):
                    self.assertNotIn("unbanRequestApproved", args)
                    self.assertNotIn("unbanRequestDenied", args)


class TwitchSubscriptionActionVariableTests(unittest.TestCase):
    def test_subscribe_event_exposes_recipient_without_inventing_gifter(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="sub-vars-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "user_id": "200",
                "user_name": "Recipient", "user_login": "recipient",
                "tier": "1000", "is_gift": True,
                "is_free_trial": False,
            },
        )
        matches = router.route(event, [action("subscription", "channel.subscription")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["user"], "Recipient")
        self.assertEqual(args["userName"], "recipient")
        self.assertEqual(args["userId"], "200")
        self.assertNotIn("gifter", args)
        self.assertNotIn("gifterName", args)
        self.assertNotIn("gifterId", args)
        self.assertTrue(args["isGift"])
        self.assertEqual(args["subscriptionTier"], 1000)
        self.assertEqual(args["subscriptionEventType"], "channel.subscribe")
        self.assertTrue(args["subscriptionStarted"])
        self.assertNotIn("isPrime", args)
        self.assertIs(args["isFreeTrial"], False)
        self.assertNotIn("isResubscription", args)

    def test_gift_batch_exposes_gift_counts_without_inventing_recipient(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift", channel_id="100",
            account_id="100", actor_id="300",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="gift-vars-1",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "300",
                  "user_name": "Gifter", "user_login": "gifter",
                  "tier": "2000", "is_anonymous": False,
                  "total": 5, "cumulative_total": 12},
        )
        matches = router.route(event, [action("gift", "channel.subscription")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["user"], "Gifter")
        self.assertTrue(args["isGift"])
        self.assertEqual(args["tier"], "tier 2")
        self.assertEqual(args["subscriptionTier"], 2000)
        self.assertEqual(args["totalGifts"], 5)
        self.assertEqual(args["totalSubsGifted"], 12)
        self.assertFalse(args["anonymous"])
        self.assertEqual(args["gifter"], "Gifter")
        self.assertEqual(args["gifterName"], "gifter")
        self.assertEqual(args["gifterId"], "300")


class TwitchCommunityGiftActionVariableTests(unittest.TestCase):
    def test_community_gift_projects_batch_counts_and_anonymity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.community_gift", channel_id="100",
            account_id="100", actor_id=None,
            occurred_at="2026-12-28T12:00:00Z", delivery_id="community-gift-vars-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "user_id": None,
                "user_name": None, "user_login": None,
                "tier": "1000", "is_anonymous": True,
                "total": 7, "cumulative_total": 42,
            },
        )
        definition = action("community-gift", "channel.subscription")
        self.assertTrue(NativeActionTriggerRouter._matches(definition["triggers"][0], event))
        matches = NativeActionTriggerRouter().route(event, [definition])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertNotIn("user", args)
        self.assertNotIn("userName", args)
        self.assertNotIn("userId", args)
        self.assertNotIn("gifter", args)
        self.assertNotIn("gifterName", args)
        self.assertNotIn("gifterId", args)
        self.assertTrue(args["isGift"])
        self.assertTrue(args["isCommunityGift"])
        self.assertTrue(args["anonymous"])
        self.assertEqual(args["totalGifts"], 7)
        self.assertEqual(args["totalSubsGifted"], 42)
        self.assertNotIn("recipient", args)
        self.assertNotIn("recipientId", args)

    def test_named_community_gift_projects_gifter_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.community_gift", channel_id="100",
            account_id="100", actor_id="300",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="community-gift-named-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "300",
                "user_name": "Gifter", "user_login": "gifter",
                "tier": "1000", "is_anonymous": False,
                "total": 3, "cumulative_total": 12,
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("community-gift", "channel.subscription")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["user"], "Gifter")
        self.assertEqual(args["userId"], "300")
        self.assertEqual(args["gifter"], "Gifter")
        self.assertEqual(args["gifterName"], "gifter")
        self.assertEqual(args["gifterId"], "300")
        self.assertFalse(args["anonymous"])

    def test_community_gift_rejects_invalid_batch_counts(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.community_gift", channel_id="100",
            account_id="100", actor_id="300",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="community-gift-invalid-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "300",
                "user_name": "Gifter", "user_login": "gifter",
                "tier": "1000", "is_anonymous": False,
                "total": True, "cumulative_total": -1,
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("community-gift", "channel.subscription")])
        self.assertEqual(matches, [])


class TwitchSubscriptionUpgradeActionVariableTests(unittest.TestCase):
    def test_community_gift_and_upgrade_events_expose_explicit_semantics(self):
        cases = (
            ("channel.subscription.community_gift", {"isGift": True}),
            ("channel.subscription.gift_upgrade", {
                "isGiftUpgrade": True, "isPrimeUpgrade": False,
            }),
            ("channel.subscription.prime_upgrade", {
                "isGiftUpgrade": False, "isPrimeUpgrade": True,
            }),
        )
        for index, (event_type, expected) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"sub-upgrade-vars-{index}",
                    data={"broadcaster_user_id": "100",
                          "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
                          "user_id": "300", "user_name": "Viewer", "user_login": "viewer",
                          "tier": "1000",
                          **({"is_anonymous": False, "total": 1, "cumulative_total": 1}
                             if event_type == "channel.subscription.community_gift" else {})},
                )
                matches = NativeActionTriggerRouter().route(
                    event, [action("subscription", "channel.subscription")])
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                self.assertEqual(args["subscriptionEventType"], event_type)
                for key, value in expected.items():
                    self.assertEqual(args[key], value)
                if event_type in {
                    "channel.subscription.gift_upgrade",
                    "channel.subscription.prime_upgrade",
                }:
                    self.assertTrue(args["isSubscribed"])
                    self.assertTrue(args["subscriptionUpgraded"])
                    self.assertNotIn("subscriptionEnded", args)
                if event_type == "channel.subscription.community_gift":
                    self.assertNotIn("isGiftUpgrade", args)
                    self.assertNotIn("isPrimeUpgrade", args)
                else:
                    self.assertNotIn("isGift", args)


class TwitchSubscriptionUpgradeStateTests(unittest.TestCase):
    def test_upgrade_events_confirm_subscribed_state_without_end_state(self):
        for index, event_type in enumerate((
            "channel.subscription.gift_upgrade",
            "channel.subscription.prime_upgrade",
        )):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"upgrade-state-{index}",
                    data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                          "broadcaster_user_name": "Channel", "user_id": "300",
                          "user_login": "viewer", "user_name": "Viewer", "tier": "1000"},
                )
                matches = NativeActionTriggerRouter().route(
                    event, [action("subscription-upgrade-state", "channel.subscription")])
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                self.assertTrue(args["isSubscribed"])
                self.assertTrue(args["subscriptionUpgraded"])
                self.assertNotIn("subscriptionEnded", args)
                self.assertNotIn("monthsSubscribed", args)


class TwitchSubscriptionUpgradeIdentityTests(unittest.TestCase):
    def _route(self, event_type, data, delivery_id):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-28T12:00:00Z", delivery_id=delivery_id,
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "300",
                  "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                  **data},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("subscription-upgrade-identity", "channel.subscription")])
        self.assertEqual(len(matches), 1)
        return matches[0][1].arguments.snapshot()

    def test_upgrade_events_project_subscriber_identity(self):
        for event_type in ("channel.subscription.gift_upgrade", "channel.subscription.prime_upgrade"):
            with self.subTest(event_type=event_type):
                args = self._route(event_type, {}, "upgrade-identity-"+event_type)
                self.assertEqual(args["user"], "Viewer")
                self.assertEqual(args["userName"], "viewer")
                self.assertEqual(args["userId"], "300")
                self.assertEqual(args["broadcastUserId"], "100")

    def test_gift_upgrade_projects_named_gifter(self):
        args = self._route("channel.subscription.gift_upgrade", {
            "gifter_is_anonymous": False, "gifter_user_id": "400",
            "gifter_user_login": "gifter", "gifter_user_name": "Gift Sender",
        }, "gift-upgrade-gifter-identity")
        self.assertFalse(args["anonymous"])
        self.assertEqual(args["gifterId"], "400")
        self.assertEqual(args["gifterName"], "gifter")
        self.assertEqual(args["gifter"], "Gift Sender")

    def test_anonymous_gift_upgrade_does_not_expose_gifter_identity(self):
        args = self._route("channel.subscription.gift_upgrade", {
            "gifter_is_anonymous": True, "gifter_user_id": "400",
            "gifter_user_login": "gifter", "gifter_user_name": "Gift Sender",
        }, "gift-upgrade-anonymous")
        self.assertTrue(args["anonymous"])
        self.assertNotIn("gifterId", args)
        self.assertNotIn("gifterName", args)
        self.assertNotIn("gifter", args)


class TwitchSubscriptionDetailVariableTests(unittest.TestCase):
    def test_resub_message_exposes_only_validated_emote_ranges(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="resub-emotes-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "subscriber", "user_name": "Subscriber",
                "tier": "1000", "cumulative_months": 6, "streak_months": 3,
                "duration_months": 1,
                "message": {"text": "Hi Kappa!", "emotes": [
                    {"id": "25", "begin": 3, "end": 7},
                    {"id": "bad/id", "begin": 3, "end": 7},
                    {"id": "26", "begin": -1, "end": 1},
                    {"id": "27", "begin": 4, "end": 99},
                ]},
            },
        )
        definition = action("resub", "channel.subscription")
        self.assertTrue(
            NativeActionTriggerRouter._matches(definition["triggers"][0], event),
            "valid native resub message should pass subscription trigger validation",
        )
        matches = NativeActionTriggerRouter().route(event, [definition])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["message"], "Hi Kappa!")
        self.assertEqual(args["messageEmotes"], [
            {"id": "25", "begin": 3, "end": 7, "text": "Kappa"}
        ])
        self.assertEqual(args["monthStreak"], 3)
        self.assertEqual(args["cumulative"], 6)
        self.assertTrue(args["isResubscription"])
        self.assertNotIn("subscriptionStarted", args)

    def test_subscription_end_explicitly_exposes_ended_state(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.end", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="sub-end-vars-1",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "subscriber", "user_name": "Subscriber",
                  "tier": "3000", "is_gift": False},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("sub-end", "channel.subscription")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertFalse(args["isSubscribed"])
        self.assertTrue(args["subscriptionEnded"])
        self.assertNotIn("subscriptionStarted", args)
        self.assertNotIn("isResubscription", args)
        self.assertEqual(args["subscriptionTier"], 3000)
        self.assertEqual(args["subscriptionEventType"], "channel.subscription.end")


class TwitchChatNotificationActionVariableTests(unittest.TestCase):
    def test_pay_it_forward_notice_exposes_specific_native_action_flags(self):
        cases = (
            ("pay_it_forward", {"isPayItForward": True}),
            ("community_pay_it_forward", {
                "isPayItForward": True, "isCommunityPayItForward": True,
            }),
            ("shared_chat_pay_it_forward", {
                "isPayItForward": True, "isSharedChatPayItForward": True,
            }),
        )
        for notice_type, expected in cases:
            with self.subTest(notice_type=notice_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.chat.notification", channel_id="100",
                    account_id="100", actor_id="200",
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id="pay-forward-" + notice_type,
                    data={
                        "broadcaster_user_id": "100",
                        "broadcaster_user_login": "channel",
                        "broadcaster_user_name": "Channel",
                        "chatter_user_id": "200", "chatter_user_login": "gifter",
                        "chatter_user_name": "Gifter", "chatter_is_anonymous": False,
                        "notice_type": notice_type, "system_message": "Pay it forward!",
                        "notice_data": {},
                    },
                )
                matches = NativeActionTriggerRouter().route(
                    event, [action("pay-forward-flags", "channel.chat.notification")])
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                for key, value in expected.items():
                    self.assertIs(args[key], value)
                for key in {"isPayItForward", "isCommunityPayItForward",
                            "isSharedChatPayItForward"} - set(expected):
                    self.assertNotIn(key, args)

    def test_notification_exposes_broadcaster_chatter_and_message_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-action-vars-1",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "chatter_is_anonymous": False, "notice_type": "sub",
                "system_message": "Viewer subscribed at Tier 1.",
                "message": {"text": "Thanks for the support!"},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("notice-vars", "channel.chat.notification")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "100")
        self.assertEqual(args["userId"], "200")
        self.assertEqual(args["user"], "Viewer")
        self.assertEqual(args["userName"], "viewer")
        self.assertEqual(args["noticeType"], "sub")
        self.assertEqual(args["systemMessage"], "Viewer subscribed at Tier 1.")
        self.assertEqual(args["message"], "Thanks for the support!")
        self.assertEqual(args["rawInput"], args["message"])
        self.assertFalse(args["isAnonymous"])

    def test_anonymous_notification_does_not_publish_chatter_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-action-vars-2",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "chatter_is_anonymous": True,
                "notice_type": "sub_gift", "system_message": "An anonymous user gifted a sub.",
                "message": {"text": ""},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("anonymous-notice", "channel.chat.notification")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertTrue(args["isAnonymous"])
        self.assertNotIn("userId", args)
        self.assertNotIn("user", args)
        self.assertNotIn("userName", args)


    def test_notice_publishes_valid_gift_batch_and_recipient_metadata(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-gift-details",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "gifter", "chatter_user_name": "Gifter",
                "chatter_is_anonymous": False, "notice_type": "community_sub_gift",
                "notice": {
                    "sub_tier": "2000", "total": 5, "cumulative_total": 12,
                    "is_anonymous": False, "gifter_user_id": "200",
                    "gifter_user_login": "gifter", "gifter_user_name": "Gifter",
                    "recipient_user_id": "300", "recipient_user_login": "recipient",
                    "recipient_user_name": "Recipient",
                },
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("gift-details", "channel.chat.notification")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["subscriptionTier"], "2000")
        self.assertEqual(args["tier"], "tier 2")
        self.assertEqual(args["totalGifts"], 5)
        self.assertEqual(args["cumulativeTotalGifts"], 12)
        self.assertEqual(args["gifterId"], "200")
        self.assertEqual(args["gifter"], "Gifter")
        self.assertEqual(args["recipientId"], "300")
        self.assertEqual(args["recipientName"], "Recipient")
        self.assertEqual(args["recipientLogin"], "recipient")

    def test_sub_gift_uses_chatter_as_gifter_and_hides_anonymous_chatter(self):
        def event(*, anonymous):
            return NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.chat.notification", channel_id="100",
                account_id="100", actor_id=None if anonymous else "200",
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"sub-gift-chatter-{anonymous}",
                data={
                    "broadcaster_user_id": "100",
                    "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel",
                    "chatter_is_anonymous": anonymous,
                    "chatter_user_id": None if anonymous else "200",
                    "chatter_user_login": None if anonymous else "gifter",
                    "chatter_user_name": None if anonymous else "Gift Sender",
                    "notice_type": "sub_gift",
                    "notice_data": {
                        "sub_gift": {
                            "sub_tier": "1000", "duration_months": 1,
                            "recipient_user_id": "300",
                            "recipient_user_login": "recipient",
                            "recipient_user_name": "Recipient",
                        },
                    },
                },
            )
        named = NativeActionTriggerRouter().route(
            event(anonymous=False), [action("named-gift", "channel.chat.notification")])
        self.assertEqual(len(named), 1)
        named_args = named[0][1].arguments.snapshot()
        self.assertEqual(named_args["gifterId"], "200")
        self.assertEqual(named_args["gifter"], "Gift Sender")
        self.assertEqual(named_args["gifterName"], "gifter")
        self.assertEqual(named_args["recipientId"], "300")
        mismatched = replace(event(anonymous=False), actor_id="201",
            delivery_id="sub-gift-chatter-mismatch")
        mismatched_matches = NativeActionTriggerRouter().route(
            mismatched, [action("mismatched-gift", "channel.chat.notification")])
        self.assertEqual(len(mismatched_matches), 1)
        mismatched_args = mismatched_matches[0][1].arguments.snapshot()
        self.assertNotIn("gifterId", mismatched_args)
        self.assertNotIn("gifter", mismatched_args)
        self.assertNotIn("gifterName", mismatched_args)
        anonymous = NativeActionTriggerRouter().route(
            event(anonymous=True), [action("anonymous-gift", "channel.chat.notification")])
        self.assertEqual(len(anonymous), 1)
        anonymous_args = anonymous[0][1].arguments.snapshot()
        self.assertNotIn("gifterId", anonymous_args)
        self.assertNotIn("gifter", anonymous_args)
        self.assertNotIn("gifterName", anonymous_args)
        self.assertTrue(anonymous_args["gifterIsAnonymous"])
        self.assertEqual(anonymous_args["recipientId"], "300")


    def test_notice_ignores_invalid_nested_metadata_and_anonymous_gifter(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="notice-invalid-details",
            data={
                "broadcaster_user_id": "100", "chatter_is_anonymous": True,
                "notice_type": "sub_gift",
                "notice": {
                    "sub_tier": "4000", "total": True, "cumulative_total": -1,
                    "gifter_user_id": "not-an-id", "gifter_user_name": "Anonymous",
                    "recipient_user_id": "300", "recipient_user_login": "bad login",
                    "charity_amount": {"value": True, "decimal_places": 2, "currency": "usd"},
                },
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("invalid-gift-details", "channel.chat.notification")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        for key in ("subscriptionTier", "totalGifts", "cumulativeTotalGifts",
                    "gifterId", "gifter", "recipientId", "recipientLogin",
                    "charityAmount", "charityCurrency"):
            self.assertNotIn(key, args)


class TwitchCharityNotificationActionVariableTests(unittest.TestCase):
    def test_charity_donation_exposes_campaign_amount_and_donor_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="donor-42",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="charity-notice-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "donor-42",
                "chatter_user_login": "donor", "chatter_user_name": "Donor",
                "chatter_is_anonymous": False, "notice_type": "charity_donation",
                "notice_data": {
                    "charity_donation": {
                        "charity_name": "Community Fund",
                        "charity_description": "Supporting local families",
                        "charity_logo": "https://example.org/charity.png",
                        "amount": {"value": 1250, "decimal_places": 2, "currency": "USD"},
                        "user_id": "420", "user_login": "donor",
                        "user_name": "Donor Name",
                    },
                },
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("charity-vars", "channel.chat.notification",
                           config={"notice_types": ["charity_donation"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["charityName"], "Community Fund")
        self.assertEqual(args["charityDescription"], "Supporting local families")
        self.assertEqual(args["charityLogo"], "https://example.org/charity.png")
        self.assertEqual(args["charityAmount"], 1250)
        self.assertEqual(args["charityAmountDecimalPlaces"], 2)
        self.assertEqual(args["charityCurrency"], "USD")
        self.assertEqual(args["charityDonorId"], "420")
        self.assertEqual(args["charityDonorLogin"], "donor")
        self.assertEqual(args["charityDonorName"], "Donor Name")


class TwitchAnnouncementNotificationActionVariableTests(unittest.TestCase):
    def test_announcement_exposes_announcement_color_and_message(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="announcement-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "chatter_is_anonymous": False, "notice_type": "announcement",
                "notice_data": {
                    "announcement": {"color": "purple"},
                },
                "message": {"text": "Schedule update"},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("announcement-vars", "channel.chat.notification",
                           config={"notice_types": ["announcement"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["announcementColor"], "purple")
        self.assertEqual(args["message"], "Schedule update")


class TwitchShoutoutActionVariableTests(unittest.TestCase):
    def test_shoutout_create_exposes_target_moderator_and_viewer_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="100",
            account_id="100", actor_id="900",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-create-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "source",
                "broadcaster_user_name": "Source",
                "to_broadcaster_user_id": "200", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "moderator_user_id": "900", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator", "viewer_count": 42,
                "started_at": "2026-12-27T11:59:00Z",
            },
        )
        definition = action("shoutout-create", "channel.shoutout")
        self.assertTrue(NativeActionTriggerRouter._matches(definition["triggers"][0], event))
        matches = NativeActionTriggerRouter().route(event, [definition])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "100")
        self.assertEqual(args["shoutoutTargetId"], "200")
        self.assertEqual(args["shoutoutTargetLogin"], "target")
        self.assertEqual(args["userId"], "200")
        self.assertEqual(args["user"], "Target")
        self.assertEqual(args["moderatorId"], "900")
        self.assertEqual(args["moderatorLogin"], "mod")
        self.assertEqual(args["viewers"], 42)

    def test_shoutout_receive_exposes_broadcaster_and_stream_start(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.receive", channel_id="200",
            account_id="200", actor_id="100",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-receive-vars",
            data={
                "broadcaster_user_id": "200", "broadcaster_user_login": "target",
                "broadcaster_user_name": "Target",
                "from_broadcaster_user_id": "100", "from_broadcaster_user_login": "source",
                "from_broadcaster_user_name": "Source", "viewer_count": 42,
                "started_at": "2026-12-27T11:59:00Z",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("shoutout-receive", "channel.shoutout")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "200")
        self.assertEqual(args["broadcastUser"], "Target")
        self.assertEqual(args["shoutoutSourceId"], "100")
        self.assertEqual(args["shoutoutSourceLogin"], "source")
        self.assertEqual(args["userId"], "100")
        self.assertEqual(args["user"], "Source")
        self.assertEqual(args["userName"], "source")
        self.assertEqual(args["viewers"], 42)
        self.assertEqual(args["startedAt"], "2026-12-27T11:59:00Z")
        self.assertNotIn("moderatorId", args)
        self.assertNotIn("shoutoutTargetId", args)

    def test_shoutout_rejects_mismatched_broadcaster_scope(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="999",
            account_id="999", actor_id="900",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-mismatch",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "source",
                "broadcaster_user_name": "Source",
                "to_broadcaster_user_id": "200", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "moderator_user_id": "900", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator", "viewer_count": 42,
                "started_at": "2026-12-27T11:59:00Z",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("shoutout-mismatch", "channel.shoutout")])
        self.assertEqual(matches, [])


class TwitchRaidActionVariableTests(unittest.TestCase):
    def test_raid_context_validates_both_channels_and_bounded_viewer_count(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="200", account_id="200", actor_id="100",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="raid-action-vars",
            data={
                "from_broadcaster_user_id": "100", "from_broadcaster_user_login": "raider",
                "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "200",
                "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target",
                "viewers": 35,
            },
        )
        matches = router.route(event, [action("raid-vars", "channel.raid")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "200")
        self.assertEqual(args["userId"], "100")
        self.assertEqual(args["userName"], "raider")
        self.assertEqual(args["viewers"], 35)

        for invalid_count in (True, -1, 2_147_483_648, "35"):
            malformed = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.raid",
                channel_id="200", account_id="200", actor_id="100",
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"raid-invalid-{invalid_count!s}",
                data={**event.data, "viewers": invalid_count},
            )
            routed = router.route(malformed, [action("raid-invalid", "channel.raid")])
            # Twitch guarantees an integer viewer count; malformed provider
            # payloads fail closed rather than triggering an action with partial context.
            self.assertEqual(routed, [])


class TwitchModerationActionVariableTests(unittest.TestCase):
    def test_ban_exposes_target_moderator_reason_and_permanence(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="ban-action-context",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "user_id": "200",
                "user_name": "Target", "user_login": "target",
                "moderator_user_id": "300", "moderator_user_name": "Mod",
                "moderator_user_login": "mod", "reason": "spam",
                "is_permanent": True, "banned_at": "2026-12-27T11:00:00Z",
            },
        )
        matches = NativeActionTriggerRouter().route(event, [action("ban-context", "channel.ban")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "100")
        self.assertEqual(args["userId"], "200")
        self.assertEqual(args["userName"], "target")
        self.assertEqual(args["moderatorId"], "300")
        self.assertEqual(args["reason"], "spam")
        self.assertTrue(args["isPermanent"])
        self.assertEqual(args["bannedAt"], "2026-12-27T11:00:00Z")

    def test_message_delete_exposes_deleted_message_and_target(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message_delete", channel_id="100",
            account_id="100", actor_id="300",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="delete-action-context",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "target_user_id": "200",
                "target_user_name": "Target", "target_user_login": "target",
                "moderator_user_id": "300", "moderator_user_name": "Mod",
                "moderator_user_login": "mod", "message_id": "msg-1",
                "message": {"text": "deleted content"},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("delete-context", "channel.chat.message_delete")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["targetUserId"], "200")
        self.assertEqual(args["user"], "Target")
        self.assertEqual(args["messageId"], "msg-1")
        self.assertEqual(args["message"], "deleted content")
        self.assertEqual(args["rawInput"], "deleted content")
        self.assertEqual(args["moderatorLogin"], "mod")

    def test_mismatched_broadcaster_rejects_moderation_event(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.unban",
            channel_id="999", account_id="999", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="unban-scope-mismatch",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "source",
                "broadcaster_user_name": "Source", "user_id": "200",
                "user_login": "target", "user_name": "Target",
                "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("unban-context", "channel.unban")])
        self.assertEqual(matches, [])


    def test_chat_message_moderation_supports_complete_text_filter_set(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_hold", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="moderation-text-filter-set",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "message_id": "held-1", "message": {"text": "Please stop spamming now"}},
        )
        configs = (
            {"message_equals": "please stop spamming now"},
            {"message_starts_with": "PLEASE"},
            {"message_ends_with": "NOW"},
            {"message_not_contains": "blocked"},
            {"message_contains": "spamming", "message_not_contains": "blocked",
             "message_starts_with": "please", "message_ends_with": "now"},
        )
        for index, config in enumerate(configs):
            with self.subTest(config=config):
                self.assertEqual(len(router.route(
                    event, [action(f"moderation-text-{index}",
                                   "channel.chat.message_moderation", config=config)]
                )), 1)
        for config in (
            {"message_equals": "different"},
            {"message_starts_with": "stop"},
            {"message_ends_with": "please"},
            {"message_not_contains": "SPAMMING"},
            {"message_not_contains": ""},
        ):
            with self.subTest(config=config):
                self.assertEqual(router.route(
                    event, [action("moderation-text-miss", "channel.chat.message_moderation",
                                   config=config)]
                ), [])


class TwitchAutoModAndTrustSafetyContextTests(unittest.TestCase):
    def test_automod_hold_projects_scoped_user_message_and_category(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.hold",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="automod-context-hold",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "user_id": "200",
                "user_name": "Viewer", "user_login": "viewer",
                "moderator_user_id": "300", "moderator_user_name": "Moderator",
                "moderator_user_login": "mod", "held_at": "2026-12-27T11:59:00Z",
                "message_id": "held-1", "category": "SUSPICIOUS",
                "level": 2, "message": {"text": "potentially unsafe text"},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("automod-context", "twitch.automod.message.hold")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "100")
        self.assertEqual(args["userId"], "200")
        self.assertEqual(args["automodCategory"], "SUSPICIOUS")
        self.assertEqual(args["automodLevel"], 2)
        self.assertEqual(args["messageId"], "held-1")

    def test_suspicious_user_update_and_unban_request_context(self):
        suspicious = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.update", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="suspicious-context-update",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer",
                "moderator_user_id": "400", "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator", "low_trust_status": "restricted",
            },
        )
        args = NativeActionTriggerRouter().route(
            suspicious, [action("suspicious-context", "channel.suspicious_user")])[0][1].arguments.snapshot()
        self.assertEqual(args["lowTrustStatus"], "restricted")
        self.assertTrue(args["isLowTrust"])
        self.assertTrue(args["isRestricted"])
        self.assertEqual(args["moderatorUserId"], "400")
        self.assertNotIn("sharedBanChannelIds", args)
        self.assertNotIn("suspiciousUserTypes", args)

        request = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.unban_request.create", channel_id="100",
            account_id="100", actor_id="200", occurred_at=None,
            delivery_id="unban-request-context",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "id": "request-1", "text": "Please review my appeal",
                  "status": "pending"},
        )
        args = NativeActionTriggerRouter().route(
            request, [action("request-context", "channel.unban_request")])[0][1].arguments.snapshot()
        self.assertEqual(args["unbanRequestId"], "request-1")
        self.assertEqual(args["unbanRequestStatus"], "pending")
        self.assertEqual(args["rawInput"], "Please review my appeal")

    def test_wrong_channel_never_projects_auto_moderation_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.update",
            channel_id="999", account_id="999", actor_id="200", occurred_at=None,
            delivery_id="automod-context-mismatch",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "message_id": "decision-1", "message": {"text": "held message"},
                "status": "denied",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("automod-mismatch", "twitch.automod.message.update")])
        self.assertEqual(matches, [])


class TwitchModeratorVipDisplayNameFilterTests(unittest.TestCase):
    def test_moderator_vip_and_shield_filters_match_display_names(self):
        cases = (
            ("channel.moderator.add", "channel.moderator", "user_name", "user_name"),
            ("channel.vip.remove", "channel.vip", "user_name", "user_name"),
            ("channel.shield_mode.begin", "channel.shield_mode",
             "moderator_user_name", "moderator_user_name"),
        )
        for event_type, trigger_type, config_key, event_key in cases:
            with self.subTest(trigger=trigger_type):
                is_shield = trigger_type == "channel.shield_mode"
                identity_id = "300" if is_shield else "200"
                identity_login_key = "moderator_user_login" if is_shield else "user_login"
                data = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                        "broadcaster_user_name": "Streamer", "user_id": identity_id,
                        identity_login_key: "SomeUser", event_key: "Some Display Name"}
                if is_shield:
                    data["moderator_user_id"] = identity_id
                    data["moderator_user_name"] = "Some Display Name"
                    data["moderator_user_login"] = "SomeUser"
                event = NormalizedEvent(provider="twitch", platform="twitch",
                    event_type=event_type, channel_id="100", account_id="100",
                    actor_id=None if not is_shield else identity_id,
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id="display-" + trigger_type, data=data)
                router = NativeActionTriggerRouter()
                self.assertEqual(len(router.route(event, [action("match", trigger_type,
                    config={config_key: "some display name"})])), 1)
                self.assertEqual(router.route(event, [action("miss", trigger_type,
                    config={config_key: "Other Name"})]), [])
                malformed = dict(data)
                malformed.pop(event_key, None)
                missing = NormalizedEvent(provider="twitch", platform="twitch",
                    event_type=event_type, channel_id="100", account_id="100",
                    actor_id=identity_id, occurred_at="2026-12-27T12:00:00Z",
                    delivery_id="missing-" + trigger_type, data=malformed)
                self.assertEqual(router.route(missing, [action("missing", trigger_type,
                    config={config_key: "Some Display Name"})]), [])


class TwitchModeratorVipMembershipContextTests(unittest.TestCase):
    def test_moderator_and_vip_lifecycle_variables(self):
        router = NativeActionTriggerRouter()
        for event_type, membership, flag in (
            ("channel.moderator.add", "moderator", "isModerator"),
            ("channel.moderator.remove", "moderator", "isModerator"),
            ("channel.vip.add", "vip", "isVip"),
            ("channel.vip.remove", "vip", "isVip"),
        ):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id=None,
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id="membership-" + event_type.replace(".", "-"),
                    data={
                        "broadcaster_user_id": "100",
                        "broadcaster_user_name": "Channel",
                        "broadcaster_user_login": "channel",
                        "user_id": "200", "user_name": "Viewer",
                        "user_login": "viewer",
                    },
                )
                matches = router.route(event, [action("membership", "channel." + membership)])
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                self.assertEqual(args["membershipType"], membership)
                self.assertEqual(args["membershipAction"], event_type.rsplit(".", 1)[-1])
                self.assertEqual(args["userId"], "200")
                self.assertEqual(args["user"], "Viewer")
                self.assertEqual(args["userName"], "viewer")
                self.assertEqual(args[flag], event_type.endswith(".add"))

    def test_membership_event_rejects_channel_mismatch(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.moderator.add",
            channel_id="999", account_id="999", actor_id=None,
            occurred_at=None, delivery_id="membership-channel-mismatch",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_name": "Viewer", "user_login": "viewer"},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("membership", "channel.moderator")])
        # A Twitch membership notification must match the broadcaster channel
        # envelope; mismatched identities are rejected before action routing.
        self.assertEqual(matches, [])


class TwitchShieldModeLifecycleContextTests(unittest.TestCase):
    def test_begin_and_end_expose_state_and_moderator(self):
        router = NativeActionTriggerRouter()
        for event_type, active in (
            ("channel.shield_mode.begin", True),
            ("channel.shield_mode.end", False),
        ):
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=event_type,
                channel_id="100", account_id="100", actor_id="300",
                occurred_at=None, delivery_id="shield-" + event_type.rsplit(".", 1)[-1],
                data={"broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                      "broadcaster_user_login": "channel", "moderator_user_id": "300",
                      "moderator_user_name": "Mod", "moderator_user_login": "mod",
                      "started_at": "2026-12-27T11:00:00Z"},
            )
            args = router.route(event, [action("shield", "channel.shield_mode")])[0][1].arguments.snapshot()
            self.assertEqual(args["shieldModeActive"], active)
            self.assertEqual(args["shieldModeAction"], event_type.rsplit(".", 1)[-1])
            self.assertEqual(args["moderatorId"], "300")
            self.assertEqual(args["moderatorLogin"], "mod")
            self.assertEqual(args["shieldModeStartedAt"], "2026-12-27T11:00:00Z")

    def test_shield_mode_rejects_channel_mismatch(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shield_mode.begin",
            channel_id="999", account_id="999", actor_id="300", occurred_at=None,
            delivery_id="shield-mismatch",
            data={"broadcaster_user_id": "100", "moderator_user_id": "300"},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("shield", "channel.shield_mode")])
        self.assertEqual(matches, [])


class TwitchChatSettingsActionContextTests(unittest.TestCase):
    def test_chat_settings_update_projects_modes_and_moderator(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat_settings.update",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="chat-settings-context",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                "broadcaster_user_login": "channel", "moderator_user_id": "300",
                "moderator_user_name": "Mod", "moderator_user_login": "mod",
                "emote_mode": True, "follower_mode": True, "follower_mode_duration": 10,
                "slow_mode": True, "slow_mode_wait_time": 30, "subscriber_mode": False,
                "unique_chat_mode": True, "non_moderator_chat_delay": True,
                "non_moderator_chat_delay_duration": 6,
            },
        )
        args = NativeActionTriggerRouter().route(
            event, [action("chat-settings", "channel.chat_settings")])[0][1].arguments.snapshot()
        self.assertTrue(args["chatSettingsUpdated"])
        self.assertTrue(args["emoteMode"])
        self.assertEqual(args["followerModeDurationMinutes"], 10)
        self.assertEqual(args["slowModeWaitTimeSeconds"], 30)
        self.assertTrue(args["nonModeratorChatDelay"])
        self.assertEqual(args["nonModeratorChatDelaySeconds"], 6)
        self.assertEqual(args["moderatorLogin"], "mod")

    def test_chat_settings_rejects_mismatched_identity_and_malformed_values(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat_settings.update",
            channel_id="999", account_id="999", actor_id="300", occurred_at=None,
            delivery_id="chat-settings-mismatch",
            data={"broadcaster_user_id": "100", "moderator_user_id": "300",
                  "emote_mode": "true", "slow_mode_wait_time": -1},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("chat-settings", "channel.chat_settings")])
        self.assertEqual(matches, [])


class TwitchChatSettingsDelayFilterTests(unittest.TestCase):
    def test_non_moderator_delay_boolean_and_duration_filters_are_exact(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat_settings.update",
            channel_id="100", account_id="100", actor_id=None, occurred_at=None,
            delivery_id="chat-delay-filter",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "non_moderator_chat_delay": True,
                "non_moderator_chat_delay_duration_seconds": 6,
            },
        )
        router = NativeActionTriggerRouter()
        definition = [action("delay", "channel.chat_settings", config={
            "non_moderator_chat_delay": True,
            "non_moderator_chat_delay_duration_seconds": 6,
        })]
        self.assertEqual(len(router.route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["non_moderator_chat_delay_duration_seconds"] = 8
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])
        definition[0]["triggers"][0]["config"] = {"non_moderator_chat_delay": False}
        self.assertEqual(NativeActionTriggerRouter().route(event, definition), [])


class TwitchAutoModDecisionContextTests(unittest.TestCase):
    def test_automod_events_publish_message_decision_and_hold_timestamp(self):
        router = NativeActionTriggerRouter()
        for event_type, status in (("automod.message.hold", None), ("automod.message.update", "denied")):
            data = {
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "message_id": "msg_123", "message": {"text": "please review this"},
            }
            if status is None:
                data.update({
                    "category": "SUSPICIOUS", "level": 2,
                    "held_at": "2026-12-27T12:30:00Z",
                })
            else:
                data["status"] = status
                data["held_at"] = "2026-12-27T12:30:00Z"
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=event_type,
                channel_id="100", actor_id="200", occurred_at=None,
                delivery_id="automod-context-" + event_type, data=data,
            )
            result = router.route(event, [action("automod", "twitch.automod.message." + ("hold" if status is None else "update"))])
            self.assertEqual(len(result), 1)
            args = result[0][1].arguments.snapshot()
            self.assertEqual(args["messageId"], "msg_123")
            self.assertEqual(args["automodMessageText"], "please review this")
            self.assertEqual(args["message"], "please review this")
            self.assertEqual(args["rawInput"], "please review this")
            if status is None:
                self.assertEqual(args["automodHeldAt"], "2026-12-27T12:30:00Z")
                self.assertTrue(args["automodMessageHeld"])
                self.assertFalse(args["automodMessageUpdated"])
                for key in ("automodApproved", "automodDenied", "automodInvalid"):
                    self.assertNotIn(key, args)
            else:
                self.assertEqual(args["automodHeldAt"], "2026-12-27T12:30:00Z")
                self.assertFalse(args["automodMessageHeld"])
                self.assertTrue(args["automodMessageUpdated"])
                self.assertEqual(args["automodDecision"], "denied")
                self.assertFalse(args["automodApproved"])
                self.assertTrue(args["automodDenied"])
                self.assertFalse(args["automodInvalid"])

    def test_automod_approved_and_denied_decisions_have_exclusive_flags(self):
        for status in ("approved", "denied"):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="automod.message.update", channel_id="100",
                    account_id="100", actor_id="200", occurred_at=None,
                    delivery_id="automod-decision-" + status,
                    data={
                        "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                        "broadcaster_user_name": "Channel",
                        "moderator_user_id": "300", "moderator_user_login": "mod",
                        "moderator_user_name": "Moderator",
                        "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                        "message_id": "message-1", "message": {"text": "held message"},
                        "held_at": "2026-12-27T12:30:00Z", "status": status,
                    },
                )
                args = NativeActionTriggerRouter().route(
                    event, [action("automod", "twitch.automod.message.update")]
                )[0][1].arguments.snapshot()
                self.assertEqual(args["automodDecision"], status)
                self.assertTrue(args["automodMessageUpdated"])
                self.assertFalse(args["automodMessageHeld"])
                self.assertEqual(args["automodApproved"], status == "approved")
                self.assertEqual(args["automodDenied"], status == "denied")
                self.assertFalse(args["automodInvalid"])

        invalid = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.update",
            channel_id="100", account_id="100", actor_id="200", occurred_at=None,
            delivery_id="automod-decision-invalid",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "message_id": "message-1", "message": {"text": "held message"},
                "held_at": "2026-12-27T12:30:00Z", "status": "invalid",
            },
        )
        self.assertEqual(
            NativeActionTriggerRouter().route(
                invalid, [action("automod", "twitch.automod.message.update")]
            ), [],
        )

    def test_automod_context_rejects_malformed_message_and_timestamp(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.update",
            channel_id="100", account_id="100", actor_id="200", occurred_at=None,
            delivery_id="automod-context-invalid",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "message_id": "bad id", "message": {"text": "bad\\x00text"},
                "held_at": "yesterday", "status": "pending",
            },
        )
        self.assertEqual(
            NativeActionTriggerRouter().route(
                event, [action("automod", "twitch.automod.message.update")]
            ), [],
        )


class TwitchModerationLifecycleContextTests(unittest.TestCase):
    def test_chat_delete_clear_and_warning_events_expose_lifecycle_flags(self):
        router = NativeActionTriggerRouter()
        cases = [
            ("channel.chat.message_delete", "channel.chat.message_delete", "messageDeleted"),
            ("channel.chat.clear", "channel.chat.clear", "chatCleared"),
            ("channel.chat.clear_user_messages", "channel.chat.clear", "userMessagesCleared"),
            ("channel.warning.send", "channel.warning", "warningSent"),
            ("channel.warning.acknowledge", "channel.warning", "warningAcknowledged"),
        ]
        for event_type, trigger_type, flag in cases:
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id="moderation-lifecycle-" + event_type,
                    data={
                        "broadcaster_user_id": "100", "broadcaster_user_name": "Channel",
                        "moderator_user_id": "300", "user_id": "200",
                        "message_id": "message-1", "message": {"text": "held message"},
                        "target_user_id": "200", "reason": "Please follow chat rules",
                        "is_acknowledged": True,
                        "acknowledged_at": "2026-12-27T12:00:00Z",
                    },
                )
                result = router.route(event, [action("moderation", trigger_type)])
                self.assertEqual(len(result), 1, event_type)
                args = result[0][1].arguments.snapshot()
                self.assertTrue(args[flag])
                self.assertEqual(args["moderationEventType"], event_type)
                if event_type == "channel.warning.send":
                    self.assertEqual(args["warningReason"], "Please follow chat rules")
                if event_type == "channel.warning.acknowledge":
                    self.assertTrue(args["warningAcknowledged"])

class TwitchModerationCanonicalEventFilterTests(unittest.TestCase):
    def test_dashboard_event_type_values_match_native_moderation_events(self):
        cases = (
            ("channel.chat.message_moderation", "channel.chat.user_message_hold",
             {"event_types": ["channel.chat.user_message_hold"]},
             {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
              "broadcaster_user_name": "Channel", "user_id": "200",
              "user_login": "viewer", "user_name": "Viewer", "message_id": "message-1",
              "message": {"text": "held"}, "held_at": "2026-12-27T12:00:00Z"}),
            ("channel.chat.clear", "channel.chat.clear_user_messages",
             {"event_types": ["channel.chat.clear_user_messages"], "target_user_id": "200"},
             {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
              "broadcaster_user_name": "Channel", "target_user_id": "200"}),
            ("channel.warning", "channel.warning.acknowledge",
             {"event_types": ["channel.warning.acknowledge"], "user_id": "200"},
             {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
              "broadcaster_user_name": "Channel", "user_id": "200",
              "user_login": "viewer", "user_name": "Viewer",
              "is_acknowledged": True, "acknowledged_at": "2026-12-27T12:00:00Z"}),
        )
        for trigger_type, event_type, config, data in cases:
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type=event_type, channel_id="100", account_id="100",
                actor_id="200", occurred_at="2026-12-27T12:00:00Z",
                delivery_id="canonical-" + trigger_type, data=data)
            with self.subTest(trigger_type=trigger_type):
                self.assertEqual(len(NativeActionTriggerRouter().route(
                    event, [action("canonical", trigger_type, config=config)])), 1, event_type)


class TwitchWarningFilterRegressionTests(unittest.TestCase):
    def _event(self, *, message="please stop", reason="Repeated harassment"):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.warning.send",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="warning-filter-regression",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "message": message, "reason": reason},
        )

    def test_warning_message_and_reason_filters_are_independent(self):
        router = NativeActionTriggerRouter()
        trigger = {"type": "channel.warning", "enabled": True, "config": {
            "message_contains": "please", "reason_contains": "harassment",
        }}
        self.assertTrue(router._matches(trigger, self._event()))
        self.assertFalse(router._matches(trigger, self._event(message="different text")))
        self.assertFalse(router._matches(trigger, self._event(reason="unrelated reason")))

    def test_warning_reason_supports_complete_text_filter_set(self):
        router = NativeActionTriggerRouter()
        event = self._event(reason="Repeated harassment in chat")
        for key, value in (
            ("reason_contains", "HARASSMENT"),
            ("reason_not_contains", "spam"),
            ("reason_equals", "Repeated harassment in chat"),
            ("reason_starts_with", "Repeated"),
            ("reason_ends_with", "CHAT"),
        ):
            with self.subTest(key=key):
                self.assertTrue(router._matches({"type": "channel.warning",
                    "enabled": True, "config": {key: value}}, event))
        for key, value in (
            ("reason_contains", "spam"),
            ("reason_not_contains", "HARASSMENT"),
            ("reason_equals", "different"),
            ("reason_starts_with", "different"),
            ("reason_ends_with", "different"),
            ("reason_equals", ""),
            ("reason_contains", "x" * 501),
        ):
            with self.subTest(key=key, value=value):
                self.assertFalse(router._matches({"type": "channel.warning",
                    "enabled": True, "config": {key: value}}, event))
        missing_reason = self._event(reason=None)
        self.assertFalse(router._matches({"type": "channel.warning",
            "enabled": True, "config": {"reason_contains": "harassment"}}, missing_reason))

    def test_warning_message_supports_complete_text_filter_set(self):
        router = NativeActionTriggerRouter()
        event = self._event(message="Please follow the chat rules")
        for key, value in (
            ("message_contains", "FOLLOW"),
            ("message_not_contains", "spam"),
            ("message_equals", "Please follow the chat rules"),
            ("message_starts_with", "PLEASE"),
            ("message_ends_with", "RULES"),
        ):
            with self.subTest(key=key):
                self.assertTrue(router._matches({"type": "channel.warning",
                    "enabled": True, "config": {key: value}}, event))
        for key, value in (
            ("message_contains", "spam"),
            ("message_not_contains", "FOLLOW"),
            ("message_equals", "different"),
            ("message_starts_with", "different"),
            ("message_ends_with", "different"),
            ("message_equals", ""),
            ("message_contains", "x" * 501),
        ):
            with self.subTest(key=key, value=value):
                self.assertFalse(router._matches({"type": "channel.warning",
                    "enabled": True, "config": {key: value}}, event))
        missing_message = self._event(message=None)
        self.assertFalse(router._matches({"type": "channel.warning",
            "enabled": True, "config": {"message_contains": "please"}}, missing_message))

    def test_warning_message_filter_accepts_nested_message_text(self):
        router = NativeActionTriggerRouter()
        event = self._event()
        event = NormalizedEvent(
            provider=event.provider, platform=event.platform, event_type=event.event_type,
            channel_id=event.channel_id, account_id=event.account_id,
            actor_id=event.actor_id, occurred_at=event.occurred_at,
            delivery_id="warning-nested-message",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "message": {"text": "Please stop"},
                  "reason": "Repeated harassment"},
        )
        self.assertTrue(router._matches({"type": "channel.warning", "enabled": True,
            "config": {"message_contains": "please"}}, event))


class TwitchSuspiciousUserMessageCompatibilityTests(unittest.TestCase):
    def _route(self, message):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-message-compat",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer",
                "low_trust_status": "active_monitoring", "types": ["manually_added"],
                "shared_ban_channel_ids": None, "ban_evasion_evaluation": "unknown",
                "message": message,
            })
        return NativeActionTriggerRouter().route(event, [action("match",
            "channel.suspicious_user", config={"message_contains": "suspicious text"})])

    def test_message_filter_accepts_nested_and_flat_normalized_text(self):
        self.assertEqual(len(self._route({"text": "This is suspicious text"})), 1)
        self.assertEqual(len(self._route("This is suspicious text")), 1)
        self.assertEqual(len(self._route(None)), 0)

    def test_message_filter_accepts_legacy_text_fields(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-message-legacy",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                  "broadcaster_user_name": "Channel", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer",
                  "low_trust_status": "active_monitoring", "types": ["manually_added"],
                  "shared_ban_channel_ids": None, "ban_evasion_evaluation": "unknown",
                  "text": "Suspicious text"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match",
            "channel.suspicious_user", config={"message_contains": "suspicious text"})])), 1)


class TwitchUnbanRequestModeratorDisplayNameFilterTests(unittest.TestCase):
    def test_resolved_request_moderator_display_name_matches_case_insensitively(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.resolve", channel_id="100",
            account_id="100", actor_id="300", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-moderator-display-name",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "moderator_user_id": "300",
                  "moderator_user_login": "moderator",
                  "moderator_user_name": "Moderator Display", "status": "approved",
                  "resolution_text": "Approved"})
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [action("match",
            "channel.unban_request",
            config={"moderator_user_name": "moderator display"})])), 1)
        self.assertEqual(NativeActionTriggerRouter().route(event, [action("miss",
            "channel.unban_request",
            config={"moderator_user_name": "Other Moderator"})]), [])

    def test_create_event_cannot_match_resolver_display_name(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.create", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-create-no-moderator",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "text": "Please review"})
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(event, [action("resolver-only",
            "channel.unban_request",
            config={"moderator_user_name": "Moderator Display"})]), [])


class TwitchUnbanRequestModeratorFilterTests(unittest.TestCase):
    def test_resolution_can_filter_moderator_identity(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.resolve", channel_id="100", account_id="100",
            actor_id="400", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-resolve-moderator",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
                "text": "Please review my ban appeal",
                "created_at": "2026-12-27T11:55:00Z", "status": "approved",
                "moderator_user_id": "400", "moderator_user_login": "ModName",
                "moderator_user_name": "Moderator", "resolution_text": "Reviewed",
                "resolved_at": "2026-12-27T12:00:00Z",
            })
        router = NativeActionTriggerRouter()
        definition = [action("unban", "channel.unban_request", config={
            "event_types": ["resolve"], "moderator_user_id": "400",
            "moderator_user_login": "modname"})]
        self.assertEqual(len(router.route(event, definition)), 1)
        definition[0]["triggers"][0]["config"]["moderator_user_id"] = "401"
        self.assertEqual(router.route(event, definition), [])
        definition[0]["triggers"][0]["config"] = {"moderator_user_login": "different"}
        self.assertEqual(router.route(event, definition), [])

    def test_moderator_filters_do_not_match_create_events(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.unban_request.create", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-create-moderator",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [action("unban",
            "channel.unban_request", config={"moderator_user_id": "400"})]), [])


class StreamOfflineFilterRegressionTests(unittest.TestCase):
    def test_offline_stream_id_filter_fails_closed(self):
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="stream.offline",
            channel_id="100", actor_id=None, occurred_at="2026-12-27T00:00:00Z",
            delivery_id="offline-no-id-filter", data={"broadcaster_user_id":"100"})
        router = NativeActionTriggerRouter()
        self.assertEqual(router.route(event,[action("offline-id","stream.offline",
            config={"stream_id":"stream-9"})]), [])


class TwitchRaidViewerBoundsRegressionTests(unittest.TestCase):
    def _event(self, viewers, delivery):
        return NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="target-1", actor_id="source-1", occurred_at="2026-12-27T00:00:00Z",
            delivery_id=delivery, data={"viewers": viewers, "source_channel_id":"source-1",
            "source_channel_login":"source", "target_channel_id":"target-1",
            "target_channel_login":"target"})

    def test_raid_thresholds_above_schema_limit_fail_closed(self):
        event = self._event(10, "raid-threshold-limit")
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("raid", "channel.raid", config={"maximum_viewers": 10_000_001})
        ]), [])

    def test_raid_event_viewer_count_above_limit_fails_closed(self):
        event = self._event(10_000_001, "raid-event-limit")
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("raid", "channel.raid", config={"minimum_viewers": 1})
        ]), [])


class TwitchShoutoutViewerBoundsRegressionTests(unittest.TestCase):
    def test_shoutout_rejects_out_of_range_configured_minimum(self):
        trigger = {"type": "channel.shoutout", "config": {"minimum_viewers": 10_000_001}}
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shoutout.create",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-viewer-bound",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "to_broadcaster_user_id": "200", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "moderator_user_id": "300", "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator", "viewer_count": 20_000_000,
                "started_at": "2026-12-27T12:00:00Z",
            })
        self.assertFalse(matches_trigger(trigger, event))

    def test_shoutout_rejects_out_of_range_event_viewer_count(self):
        trigger = {"type": "channel.shoutout", "config": {"minimum_viewers": 1}}
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shoutout.create",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-viewer-event",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "to_broadcaster_user_id": "200", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "moderator_user_id": "300", "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator", "viewer_count": 20_000_000,
                "started_at": "2026-12-27T12:00:00Z",
            })
        self.assertFalse(matches_trigger(trigger, event))


class TwitchSharedChatParticipantBoundsRegressionTests(unittest.TestCase):
    def test_shared_chat_rejects_out_of_range_configured_minimum(self):
        trigger = {"type": "channel.shared_chat", "config": {"minimum_participants": 10_000_001}}
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shared_chat.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shared-chat-participant-bound",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "host_broadcaster_user_id": "100", "host_broadcaster_user_login": "streamer",
                "host_broadcaster_user_name": "Streamer",
                "participants": [{"broadcaster_user_id": "200",
                    "broadcaster_user_login": "guest", "broadcaster_user_name": "Guest"}],
                "started_at": "2026-12-27T12:00:00Z",
            })
        self.assertFalse(matches_trigger(trigger, event))

    def test_shared_chat_requires_participant_list_when_threshold_configured(self):
        trigger = {"type": "channel.shared_chat", "config": {"minimum_participants": 1}}
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shared_chat.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shared-chat-missing-participants",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "host_broadcaster_user_id": "100", "host_broadcaster_user_login": "streamer",
                "host_broadcaster_user_name": "Streamer",
                "participants": [],
                "started_at": "2026-12-27T12:00:00Z",
            })
        self.assertFalse(matches_trigger(trigger, event))


class TwitchHypeTrainNumericBoundsRegressionTests(unittest.TestCase):
    def test_hype_train_rejects_oversized_event_total(self):
        trigger = {"type": "channel.hype_train", "config": {"minimum_total": 1}}
        event = hype_train_event(delivery_id="hype-total-bound",
            data={"total": 10**15 + 1})
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_rejects_oversized_configured_threshold(self):
        trigger = {"type": "channel.hype_train", "config": {"minimum_level": 10_000_000_001}}
        event = hype_train_event(delivery_id="hype-threshold-bound", data={"level": 1})
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_rejects_oversized_contribution_total(self):
        trigger = {"type": "channel.hype_train", "config": {"minimum_contribution_total": 1}}
        event = hype_train_event(delivery_id="hype-contribution-bound",
            data={"top_contributions": [{"user_id": "123", "user_login": "viewer", "user_name": "Viewer", "type": "bits",
                "total": 10**15 + 1}]})
        self.assertFalse(matches_trigger(trigger, event))


class TwitchPollNumericBoundsRegressionTests(unittest.TestCase):
    def test_poll_rejects_oversized_total_votes(self):
        trigger = {"type": "channel.poll", "config": {"minimum_votes": 1}}
        event = poll_event(delivery_id="poll-total-votes-bound",
            event_type="channel.poll.progress", data={"total_votes": 10_000_000_001})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_rejects_oversized_choice_votes(self):
        trigger = {"type": "channel.poll", "config": {"minimum_choice_votes": 1}}
        event = poll_event(delivery_id="poll-choice-votes-bound",
            event_type="channel.poll.progress",
            data={"choices": [{"id": "choice", "title": "Option",
                "votes": 10_000_000_001, "channel_points_votes": 0, "bits_votes": 0}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_rejects_oversized_choice_collection(self):
        trigger = {"type": "channel.poll", "config": {"minimum_choice_votes": 0}}
        event = poll_event(delivery_id="poll-choice-collection-bound",
            event_type="channel.poll.progress",
            data={"choices": [{"id": str(n), "title": "x", "votes": 0,
                "channel_points_votes": 0, "bits_votes": 0} for n in range(101)]})
        self.assertFalse(matches_trigger(trigger, event))


class TwitchPredictionBoundsRegressionTests(unittest.TestCase):
    def test_prediction_rejects_oversized_outcome_counter(self):
        trigger = {"type": "channel.prediction", "config": {"minimum_points": 1}}
        event = NormalizedEvent(platform="twitch", channel_id=None, actor_id=None, occurred_at=None, delivery_id="test-event-9310", provider="twitch", event_type="channel.prediction.progress",
            data={"outcomes": [{"id": "a", "channel_points": 10_000_000_001, "users": 1}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_rejects_oversized_configured_outcome_threshold(self):
        trigger = {"type": "channel.prediction",
            "config": {"minimum_outcome_users": 10_000_000_001}}
        event = NormalizedEvent(platform="twitch", channel_id=None, actor_id=None, occurred_at=None, delivery_id="test-event-9317", provider="twitch", event_type="channel.prediction.progress",
            data={"outcomes": [{"id": "a", "channel_points": 1, "users": 1}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_rejects_oversized_outcome_collection(self):
        trigger = {"type": "channel.prediction", "config": {"minimum_points": 0}}
        event = NormalizedEvent(platform="twitch", channel_id=None, actor_id=None, occurred_at=None, delivery_id="test-event-9323", provider="twitch", event_type="channel.prediction.progress",
            data={"outcomes": [{"id": str(n), "channel_points": 0, "users": 0}
                for n in range(101)]})
        self.assertFalse(matches_trigger(trigger, event))


class TwitchGoalAmountBoundsRegressionTests(unittest.TestCase):
    def test_goal_rejects_oversized_current_amount(self):
        trigger = {"type": "channel.goal", "config": {"minimum_amount": 1}}
        event = NormalizedEvent(platform="twitch", channel_id=None, actor_id=None, occurred_at=None, delivery_id="test-event-9332", provider="twitch", event_type="channel.goal.progress",
            data={"current_amount": 10_000_000_001})
        self.assertFalse(matches_trigger(trigger, event))

    def test_goal_rejects_oversized_target_amount(self):
        trigger = {"type": "channel.goal",
            "config": {"minimum_progress_percent": 1}}
        event = NormalizedEvent(platform="twitch", channel_id=None, actor_id=None, occurred_at=None, delivery_id="test-event-9339", provider="twitch", event_type="channel.goal.progress",
            data={"current_amount": 1, "target_amount": 10_000_000_001})
        self.assertFalse(matches_trigger(trigger, event))


class TwitchCharityPayloadBoundsRegressionTests(unittest.TestCase):
    def _event(self, amount):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.charity_campaign.donate",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="charity-amount-bound",
            data={"broadcaster_user_id": "100", "campaign_id": "campaign-1",
                  "user_id": "200", "user_login": "donor", "user_name": "Donor",
                  "amount": amount},
        )

    def test_charity_accepts_eventsub_maximum_amount_without_filter(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event({"value": 10**15, "decimal_places": 4, "currency": "USD"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_charity_rejects_amount_above_eventsub_maximum(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event({"value": 10**15 + 1, "currency": "USD"})
        self.assertFalse(matches_trigger(trigger, event))


    def test_charity_rejects_oversized_amount_without_amount_filter(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event({"value": 10**15 + 1, "currency": "USD"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_charity_rejects_malformed_currency_without_currency_filter(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event({"value": 10, "currency": "usd"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_charity_accepts_valid_amount_without_amount_filter(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event({"value": 10, "currency": "USD"})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchSharedChatPayloadLimitRegressionTests(unittest.TestCase):
    def _event(self, participants, delivery):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shared_chat.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery,
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "host_broadcaster_user_id": "100", "host_broadcaster_user_login": "streamer",
                "host_broadcaster_user_name": "Streamer",
                "participants": participants, "started_at": "2026-12-27T12:00:00Z",
            },
        )

    def test_shared_chat_rejects_empty_participant_list(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = self._event([], "shared-chat-empty-participants")
        self.assertFalse(matches_trigger(trigger, event))

    def test_shared_chat_accepts_eventsub_maximum_of_100_participants(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = self._event([
            {"broadcaster_user_id": str(200 + index),
             "broadcaster_user_login": f"guest{index}",
             "broadcaster_user_name": f"Guest {index}"}
            for index in range(100)
        ], "shared-chat-max-participants")
        self.assertTrue(matches_trigger(trigger, event))

    def test_shared_chat_rejects_more_than_eventsub_maximum(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = self._event([
            {"broadcaster_user_id": str(200 + index),
             "broadcaster_user_login": f"guest{index}",
             "broadcaster_user_name": f"Guest {index}"}
            for index in range(101)
        ], "shared-chat-over-maximum-participants")
        self.assertFalse(matches_trigger(trigger, event))


def stream_marker_event(*, description, position, delivery):
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.stream_marker",
        channel_id="100", account_id="100", actor_id="100",
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery,
        data={"broadcaster_user_id": "100", "user_id": "100",
              "user_login": "streamer", "user_name": "Streamer",
              "id": "marker-1", "description": description,
              "position_seconds": position, "created_at": "2026-12-27T12:00:00Z"},
    )


class TwitchStreamMarkerPayloadBoundsRegressionTests(unittest.TestCase):
    def test_stream_marker_rejects_oversized_description_without_filter(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = stream_marker_event(description="x" * 501, position=10, delivery="marker-description-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_rejects_invalid_position_without_filter(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = stream_marker_event(description="Chapter", position=2**31, delivery="marker-position-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_accepts_valid_unfiltered_payload(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = stream_marker_event(description="Chapter", position=86400, delivery="marker-valid")
        self.assertTrue(matches_trigger(trigger, event))


def cheer_event(*, bits, message, delivery):
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.cheer",
        channel_id="100", account_id="100", actor_id="200",
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery,
        data={"broadcaster_user_id": "100", "user_id": "200",
              "user_login": "cheerer", "user_name": "Cheerer",
              "is_anonymous": False, "bits": bits, "message": message},
    )


class TwitchCheerPayloadBoundsRegressionTests(unittest.TestCase):
    def test_cheer_rejects_oversized_bits_without_threshold_filter(self):
        trigger = {"type": "channel.cheer", "config": {}}
        event = cheer_event(bits=10_000_001, message="cheer", delivery="cheer-bits-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_cheer_rejects_oversized_message_without_text_filter(self):
        trigger = {"type": "channel.cheer", "config": {}}
        event = cheer_event(bits=10, message="x" * 5001, delivery="cheer-message-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_cheer_accepts_valid_unfiltered_payload(self):
        trigger = {"type": "channel.cheer", "config": {}}
        event = NormalizedEvent(platform="twitch", occurred_at=None, delivery_id="test-event-9432", provider="twitch", event_type="channel.cheer",
            channel_id="100", account_id="100", actor_id="200",
            data={"broadcaster_user_id": "100",
                "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster", "user_id": "200",
                "user_login": "cheerer", "user_name": "Cheerer",
                "is_anonymous": False, "bits": 10, "message": "cheer"})
        self.assertTrue(matches_trigger(trigger, event))


def ad_break_event(*, duration, automatic, delivery):
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.ad_break.begin",
        channel_id="100", account_id="100", actor_id=None,
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery,
        data={"broadcaster_user_id": "100", "duration_seconds": duration,
              "is_automatic": automatic, "started_at": "2026-12-27T12:00:00Z"},
    )


class TwitchAdBreakPayloadBoundsRegressionTests(unittest.TestCase):
    def test_ad_break_rejects_invalid_duration_without_filter(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        event = ad_break_event(duration=86401, automatic=False, delivery="ad-break-duration-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_ad_break_rejects_non_boolean_automatic_flag_without_filter(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        event = ad_break_event(duration=30, automatic=1, delivery="ad-break-automatic-type")
        self.assertFalse(matches_trigger(trigger, event))

    def test_ad_break_accepts_valid_unfiltered_payload(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        event = ad_break_event(duration=30, automatic=True, delivery="ad-break-valid")
        self.assertTrue(matches_trigger(trigger, event))


class TwitchRewardRedemptionCostBoundsRegressionTests(unittest.TestCase):
    def test_redemption_rejects_oversized_reward_cost(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        event = redemption_event(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-cost-bound",
            data={"reward": {"cost": 10_000_001}})
        self.assertFalse(matches_trigger(trigger, event))

    def test_redemption_rejects_oversized_configured_cost(self):
        trigger = {"type": "channel.reward_redemption", "config": {"minimum_cost": 10_000_001}}
        event = redemption_event(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-config-cost-bound",
            data={"reward": {"cost": 10}})
        self.assertFalse(matches_trigger(trigger, event))


class TwitchRewardRedemptionCostRegressionTests(unittest.TestCase):
    def test_redemption_rejects_oversized_cost_without_cost_filter(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        event = redemption_event(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-cost-over",
            data={"reward": {"id": "12345", "cost": 10_000_001}})
        self.assertFalse(matches_trigger(trigger, event))

    def test_redemption_rejects_oversized_configured_cost_threshold(self):
        trigger = {"type": "channel.reward_redemption",
            "config": {"minimum_cost": 10_000_001}}
        event = redemption_event(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-config-cost-over",
            data={"reward": {"id": "12345", "cost": 10}})
        self.assertFalse(matches_trigger(trigger, event))

    def test_redemption_accepts_cost_at_upper_bound(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        event = redemption_event(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-cost-upper-bound",
            data={"reward": {"id": "12345", "cost": 10_000_000}})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchFollowIdentityPayloadRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "follower", "user_name": "Follower",
            "followed_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id=channel_id, account_id="100", actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z", delivery_id="follow-identity-payload",
            data=payload,
        )

    def test_follow_rejects_missing_broadcaster_identity(self):
        trigger = {"type": "channel.follow", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"broadcaster_user_id": None})))

    def test_follow_rejects_mismatched_event_channel(self):
        trigger = {"type": "channel.follow", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(channel_id="999")))

    def test_follow_rejects_malformed_user_login(self):
        trigger = {"type": "channel.follow", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"user_login": "bad login"})))

    def test_follow_accepts_valid_identity_payload(self):
        trigger = {"type": "channel.follow", "config": {"user_login": "FOLLOWER"}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchSubscriptionIdentityAndCounterRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100", event_type="channel.subscription.message"):
        payload = {
            "broadcaster_user_id": "100",
            "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer",
            "user_id": "200",
            "user_login": "subscriber",
            "user_name": "Subscriber",
            "event_type": event_type,
            "is_gift": False, "tier": "1000",
            "cumulative_months": 2, "duration_months": 1,
            "message": {"text": "Thanks for subscribing!"},
        }
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id=channel_id, account_id="100",
            actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="subscription-identity-counter", data=payload,
        )

    def test_subscription_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(channel_id="999")))

    def test_subscription_rejects_malformed_broadcaster_login(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger,
            self._event({"broadcaster_user_login": "not a login"})))

    def test_subscription_rejects_oversized_month_counter(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger,
            self._event({"cumulative_months": 10_000_000_001})))

    def test_subscription_accepts_anonymous_gift_without_actor_identity(self):
        trigger = {"type": "channel.subscription", "config": {}}
        event = self._event({
            "is_gift": True, "is_anonymous": True, "total": 3,
            "user_id": None, "user_login": None, "user_name": None,
        }, event_type="channel.subscription.gift")
        self.assertTrue(matches_trigger(trigger, event))


class TwitchChannelUpdatePayloadBoundsRegressionTests(unittest.TestCase):
    def test_channel_update_rejects_oversized_title_without_filter(self):
        trigger = {"type": "channel.update", "config": {}}
        event = channel_update_event(delivery_id="channel-title-bound",
            data={"title": "x" * 141}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_channel_update_rejects_malformed_category_id(self):
        trigger = {"type": "channel.update", "config": {}}
        event = channel_update_event(delivery_id="channel-category-id-bound",
            data={"category_id": "not-numeric"}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_channel_update_rejects_duplicate_content_labels(self):
        trigger = {"type": "channel.update", "config": {}}
        event = channel_update_event(delivery_id="channel-content-labels-bound",
            data={"content_classification_labels": ["Gambling", "Gambling"]}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_channel_update_accepts_valid_unfiltered_metadata(self):
        trigger = {"type": "channel.update", "config": {}}
        event = channel_update_event(delivery_id="channel-update-valid",
            data={"title": "A stream", "category_id": "123", "category_name": "Games",
                "language": "en", "content_classification_labels": ["Gambling"]}, channel_id="100")
        self.assertTrue(matches_trigger(trigger, event))


class TwitchStreamLifecyclePayloadRegressionTests(unittest.TestCase):
    def test_stream_online_rejects_malformed_stream_id_without_filter(self):
        trigger = {"type": "stream.online", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9599", provider="twitch", event_type="stream.online",
            channel_id="100", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "bad id", "stream_type": "live"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_online_rejects_unknown_stream_type_without_filter(self):
        trigger = {"type": "stream.online", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9605", provider="twitch", event_type="stream.online",
            channel_id="100", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "abc123", "stream_type": "unknown"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_offline_accepts_eventsub_stream_id(self):
        trigger = {"type": "stream.offline", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9611", provider="twitch", event_type="stream.offline",
            channel_id="100", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "abc123"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_offline_rejects_online_only_fields(self):
        trigger = {"type": "stream.offline", "config": {}}
        for field, value in (("stream_type", "live"), ("started_at", "2026-12-27T12:00:00Z")):
            event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9618", provider="twitch", event_type="stream.offline",
                channel_id="100", account_id="100", data={"broadcaster_user_id": "100", field: value})
            self.assertFalse(matches_trigger(trigger, event))

    def test_stream_online_accepts_valid_payload(self):
        trigger = {"type": "stream.online", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9624", provider="twitch", event_type="stream.online",
            channel_id="100", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "abc123", "stream_type": "live",
                "started_at": "2026-12-27T12:00:00Z"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_online_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "stream.online", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9631", provider="twitch", event_type="stream.online",
            channel_id="999", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "abc123",
                "stream_type": "live"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_trigger_rejects_opposite_lifecycle_event(self):
        trigger = {"type": "stream.offline", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-9638", provider="twitch", event_type="stream.online",
            channel_id="100", account_id="100", data={"broadcaster_user_id": "100", "stream_id": "abc123",
                "stream_type": "live"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_lifecycle_rejects_mismatched_account_identity(self):
        event = NormalizedEvent(occurred_at=None, delivery_id="test-event-9644", provider="twitch", platform="twitch",
            event_type="stream.online", channel_id="100", account_id="999",
            actor_id=None, data={"broadcaster_user_id": "100", "stream_id": "stream-1",
                "stream_type": "live", "started_at": "2026-12-27T12:00:00Z"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("stream-online", "stream.online"),
        ]), [])

    def test_stream_lifecycle_rejects_actor_identity(self):
        event = NormalizedEvent(occurred_at=None, delivery_id="test-event-9653", provider="twitch", platform="twitch",
            event_type="stream.offline", channel_id="100", account_id="100",
            actor_id="200", data={"broadcaster_user_id": "100", "stream_id": "stream-1"})
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("stream-offline", "stream.offline"),
        ]), [])


class TwitchHypeTrainContributionPayloadRegressionTests(unittest.TestCase):
    def test_hype_train_rejects_oversized_contribution_total_without_filter(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = hype_train_event(delivery_id="hype-contribution-oversized",
            data={"top_contributions": [{"type": "bits", "total": 10_000_000_001,
                "user_id": "123", "user_login": "viewer", "user_name": "Viewer"}]}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_rejects_unknown_contribution_type_without_filter(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = hype_train_event(delivery_id="hype-contribution-unknown-type",
            data={"top_contributions": [{"type": "mystery", "total": 10, "user_id": "123", "user_login": "viewer", "user_name": "Viewer"}]},
            channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_rejects_oversized_contribution_collection(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        # Keep the synthetic envelope below the provider's raw-data size cap;
        # the collection-length guard must reject it before item-shape validation.
        event = hype_train_event(delivery_id="hype-contribution-collection-bound",
            data={"top_contributions": [{} for _ in range(1001)]}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_accepts_twitch_anonymous_contributor_identity(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = hype_train_event(delivery_id="hype-contribution-anonymous",
            data={"top_contributions": [{
                "type": "bits", "total": 10, "user_id": "123",
                "user_login": "anonymous_cheer", "user_name": "Anonymous Cheer",
            }]}, channel_id="100")
        self.assertTrue(matches_trigger(trigger, event))

    def test_hype_train_rejects_null_anonymous_contributor_identity(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = hype_train_event(delivery_id="hype-contribution-null-identity",
            data={"top_contributions": [{
                "type": "bits", "total": 10, "user_id": None,
                "user_login": None, "user_name": None,
            }]}, channel_id="100")
        self.assertFalse(matches_trigger(trigger, event))


class TwitchPollChoicePayloadRegressionTests(unittest.TestCase):
    def test_poll_rejects_oversized_choice_title_without_filter(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-choice-title-bound",
            event_type="channel.poll.progress", channel_id="100",
            data={"choices": [{"id": "choice-1", "title": "x" * 101, "votes": 1,
                "channel_points_votes": 0, "bits_votes": 0}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_rejects_control_character_in_choice_id(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-choice-id-control",
            event_type="channel.poll.progress", channel_id="100",
            data={"choices": [{"id": "bad\nid", "title": "Choice", "votes": 1,
                "channel_points_votes": 0, "bits_votes": 0}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_accepts_valid_unfiltered_choice(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-valid-unfiltered-choice",
            event_type="channel.poll.progress", channel_id="100",
            data={"total_votes": 1, "choices": [
                {"id": "choice-1", "title": "Choice", "votes": 1,
                 "channel_points_votes": 0, "bits_votes": 0},
                {"id": "choice-2", "title": "Alternative", "votes": 0,
                 "channel_points_votes": 0, "bits_votes": 0},
            ]})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchGoalPayloadRegressionTests(unittest.TestCase):
    def test_goal_rejects_oversized_current_amount_without_filter(self):
        trigger = {"type": "channel.goal", "config": {}}
        event = goal_event(delivery_id="goal-current-bound", event_type="channel.goal.progress",
            channel_id="100", data={"current_amount": 10_000_000_001, "target_amount": 100})
        self.assertFalse(matches_trigger(trigger, event))

    def test_goal_rejects_zero_target_amount(self):
        trigger = {"type": "channel.goal", "config": {}}
        event = goal_event(delivery_id="goal-zero-target", event_type="channel.goal.progress",
            channel_id="100", data={"current_amount": 10, "target_amount": 0})
        self.assertFalse(matches_trigger(trigger, event))

    def test_goal_accepts_valid_unfiltered_amounts(self):
        trigger = {"type": "channel.goal", "config": {}}
        event = goal_event(delivery_id="goal-valid", event_type="channel.goal.progress",
            channel_id="100", data={"current_amount": 10, "target_amount": 100})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchPredictionOutcomeTextRegressionTests(unittest.TestCase):
    def test_prediction_rejects_oversized_outcome_title(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-outcome-title-bound",
            event_type="channel.prediction.progress", channel_id="100",
            data={"outcomes": [{"id": "outcome-1", "title": "x" * 101,
                "color": "BLUE", "channel_points": 1, "users": 1}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_rejects_control_character_in_outcome_id(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-outcome-id-control",
            event_type="channel.prediction.progress", channel_id="100",
            data={"outcomes": [{"id": "bad\nid", "title": "Yes",
                "color": "BLUE", "channel_points": 1, "users": 1}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_accepts_valid_unfiltered_outcome(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-outcome-valid",
            event_type="channel.prediction.progress", channel_id="100",
            data={"outcomes": [
                {"id": "outcome-1", "title": "Yes",
                 "color": "BLUE", "channel_points": 1, "users": 1},
                {"id": "outcome-2", "title": "No",
                 "color": "PINK", "channel_points": 0, "users": 0},
            ]})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchCharityAmountPayloadRegressionTests(unittest.TestCase):
    def _event(self, event_type, data, delivery):
        actor_id = data.get("user_id") if event_type == "channel.charity_campaign.donate" else None
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=actor_id,
            occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery,
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "campaign_id": "campaign-1",
                  "user_id": "200", "user_login": "donor", "user_name": "Donor",
                  **data},
        )

    def test_charity_donation_requires_valid_amount(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event("channel.charity_campaign.donate", {}, "charity-donation-missing-amount")
        self.assertFalse(matches_trigger(trigger, event))

    def test_charity_rejects_malformed_currency_without_filter(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event("channel.charity_campaign.donate",
            {"amount": {"value": 10, "currency": "usd"}}, "charity-donation-invalid-currency")
        self.assertFalse(matches_trigger(trigger, event))

    def test_charity_rejects_oversized_target_amount(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event("channel.charity_campaign.start",
            {"current_amount": {"value": 10, "currency": "USD"},
             "target_amount": {"value": 10**15 + 1, "currency": "USD"}},
            "charity-target-amount-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_charity_accepts_valid_donation_amount(self):
        trigger = {"type": "channel.charity", "config": {}}
        event = self._event("channel.charity_campaign.donate",
            {"amount": {"value": 100, "currency": "USD"}}, "charity-donation-valid")
        self.assertTrue(matches_trigger(trigger, event))


def raid_event(*, delivery_id, data, channel_id="200"):
    payload = {
        "source_channel_id": "100", "source_channel_login": "source",
        "source_channel_name": "Source", "target_channel_id": "200",
        "target_channel_login": "target", "target_channel_name": "Target",
        "viewers": 5,
    }
    payload.update(data)
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.raid",
        channel_id=channel_id, account_id="200", actor_id="100",
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery_id, data=payload,
    )


class TwitchRaidPayloadValidationRegressionTests(unittest.TestCase):
    def test_raid_rejects_missing_viewer_count_without_filter(self):
        trigger = {"type": "channel.raid", "config": {}}
        event = raid_event(delivery_id="raid-missing-viewers",
            data={"viewers": None}, channel_id="200")
        self.assertFalse(matches_trigger(trigger, event))

    def test_raid_rejects_boolean_viewer_count_without_filter(self):
        trigger = {"type": "channel.raid", "config": {}}
        event = raid_event(delivery_id="raid-boolean-viewers",
            data={"viewers": True}, channel_id="200")
        self.assertFalse(matches_trigger(trigger, event))

    def test_raid_rejects_malformed_source_login(self):
        trigger = {"type": "channel.raid", "config": {}}
        event = raid_event(delivery_id="raid-invalid-source-login",
            data={"viewers": 5, "source_channel_login": "invalid login"}, channel_id="200")
        self.assertFalse(matches_trigger(trigger, event))

    def test_raid_accepts_valid_unfiltered_payload(self):
        trigger = {"type": "channel.raid", "config": {}}
        event = raid_event(delivery_id="raid-valid",
            data={"viewers": 5}, channel_id="200")
        self.assertTrue(matches_trigger(trigger, event))


def shared_chat_identity_event(delivery, data):
    payload = {
        "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
        "broadcaster_user_name": "Streamer",
        "host_broadcaster_user_id": "100", "host_broadcaster_user_login": "streamer",
        "host_broadcaster_user_name": "Streamer",
        "participants": [], "started_at": "2026-12-27T12:00:00Z",
    }
    payload.update(data)
    return NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.shared_chat.update",
        channel_id="100", account_id="100", actor_id=None,
        occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery, data=payload,
    )


class TwitchSharedChatIdentityPayloadRegressionTests(unittest.TestCase):
    def test_shared_chat_rejects_malformed_participant_login(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = shared_chat_identity_event("shared-chat-bad-login",
            {"participants": [{"broadcaster_user_id": "200",
                "broadcaster_user_login": "bad login", "broadcaster_user_name": "Guest"}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_shared_chat_rejects_malformed_participant_id(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = shared_chat_identity_event("shared-chat-bad-id",
            {"participants": [{"broadcaster_user_id": "not numeric",
                "broadcaster_user_login": "guest", "broadcaster_user_name": "Guest"}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_shared_chat_rejects_invalid_host_login(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = shared_chat_identity_event("shared-chat-bad-host",
            {"host_broadcaster_user_login": "bad login", "participants": []})
        self.assertFalse(matches_trigger(trigger, event))

    def test_shared_chat_accepts_legacy_empty_participant_objects(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        event = shared_chat_identity_event("shared-chat-legacy-empty",
            {"participants": [{}, {}]})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchShoutoutPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "viewer_count": 12, "started_at": "2026-12-27T12:00:00Z",
            "to_broadcaster_user_id": "300", "to_broadcaster_user_login": "target",
            "to_broadcaster_user_name": "Target"}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.shoutout.create",
            channel_id=channel_id, account_id="100", actor_id=payload.get("moderator_user_id"),
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-payload-validation",
            data=payload,
        )

    def test_shoutout_rejects_missing_viewer_count_without_filter(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        event = self._event()
        payload = dict(event.data)
        payload.pop("viewer_count")
        event = replace(event, data=payload)
        self.assertFalse(matches_trigger(trigger, event))

    def test_shoutout_rejects_boolean_viewer_count_without_filter(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"viewer_count": True})))

    def test_shoutout_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_shoutout_rejects_malformed_target_login(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"to_broadcaster_user_login": "bad login"})))

    def test_shoutout_accepts_valid_payload(self):
        trigger = {"type": "channel.shoutout", "config": {"minimum_viewers": 10}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchCheerIdentityPayloadRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "cheerer", "user_name": "Cheerer", "bits": 50, "message": "Cheer!",
            "is_anonymous": False}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.cheer",
            channel_id=channel_id, account_id="100", actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z", delivery_id="cheer-identity-payload",
            data=payload,
        )

    def test_cheer_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.cheer", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(channel_id="999")))

    def test_cheer_rejects_malformed_broadcaster_login(self):
        trigger = {"type": "channel.cheer", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"broadcaster_user_login": "bad login"})))

    def test_cheer_rejects_malformed_optional_user_id(self):
        trigger = {"type": "channel.cheer", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"user_id": "not numeric"})))

    def test_cheer_accepts_anonymous_cheer(self):
        trigger = {"type": "channel.cheer", "config": {}}
        event = self._event({"user_id": None, "user_login": None, "user_name": None,
                              "is_anonymous": True})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchPollPredictionConsistencyRegressionTests(unittest.TestCase):
    def test_poll_rejects_unknown_status_without_filter(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-unknown-status",
            event_type="channel.poll.progress", channel_id="100", data={"status": "UNKNOWN"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_rejects_total_votes_inconsistent_with_choices(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-inconsistent-votes",
            event_type="channel.poll.progress", channel_id="100",
            data={"total_votes": 5, "choices": [
                {"id": "a", "title": "A", "votes": 2, "channel_points_votes": 0, "bits_votes": 0},
                {"id": "b", "title": "B", "votes": 2, "channel_points_votes": 0, "bits_votes": 0}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_accepts_consistent_vote_totals(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = poll_event(delivery_id="poll-consistent-votes",
            event_type="channel.poll.progress", channel_id="100",
            data={"total_votes": 5, "choices": [
                {"id": "a", "title": "A", "votes": 2, "channel_points_votes": 0, "bits_votes": 0},
                {"id": "b", "title": "B", "votes": 3, "channel_points_votes": 0, "bits_votes": 0}]})
        self.assertTrue(matches_trigger(trigger, event))

    def test_prediction_rejects_winner_missing_from_outcomes(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-missing-winner",
            event_type="channel.prediction.end", channel_id="100",
            data={"winning_outcome_id": "missing", "outcomes": [
                {"id": "yes", "title": "Yes", "color": "BLUE", "channel_points": 2, "users": 1},
                {"id": "no", "title": "No", "color": "PINK", "channel_points": 0, "users": 0}]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_rejects_winner_id_on_non_end_event(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-winner-on-progress",
            event_type="channel.prediction.progress", channel_id="100",
            data={"winning_outcome_id": "yes"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_accepts_winner_matching_outcome(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = prediction_event(delivery_id="prediction-matching-winner",
            event_type="channel.prediction.end", channel_id="100",
            data={"winning_outcome_id": "yes", "outcomes": [
                {"id": "yes", "title": "Yes", "color": "BLUE", "channel_points": 2, "users": 1},
                {"id": "no", "title": "No", "color": "PINK", "channel_points": 0, "users": 0}]})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchStreamMarkerIdentityPayloadRegressionTests(unittest.TestCase):
    def _event(self, data=None, delivery="stream-marker-identity", event_type="channel.stream.marker.create"):
        payload = {
            "broadcaster_user_id": "123", "user_id": "123",
            "user_login": "streamer", "user_name": "Streamer",
            "id": "marker-1", "description": "Moment",
            "created_at": "2026-12-27T12:00:00Z",
            "position_seconds": 1, "url": "https://www.twitch.tv/videos/123",
        }
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="123", account_id="123", actor_id="123",
            occurred_at="2026-12-27T12:00:00Z", delivery_id=delivery, data=payload,
        )

    def test_stream_marker_rejects_malformed_marker_id(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"id": "bad\nid", "position_seconds": 10}, "marker-bad-id", "channel.stream_marker")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_rejects_malformed_user_id(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"user_id": "not numeric", "position_seconds": 10}, "marker-bad-user", "channel.stream_marker")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_rejects_invalid_timestamp(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"created_at": "yesterday", "position_seconds": 10}, "marker-bad-time", "channel.stream_marker")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_accepts_valid_optional_identity(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"user_id": "123", "user_login": "streamer",
            "user_name": "Streamer", "position_seconds": 10, "description": "Moment"},
            "marker-valid-optional-identity", "channel.stream_marker")
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_marker_accepts_eventsub_maximum_position(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"position_seconds": 2**31 - 1}, "marker-max-position", "channel.stream_marker")
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_marker_rejects_position_above_eventsub_maximum(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"position_seconds": 2**31}, "marker-over-position", "channel.stream_marker")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_rejects_description_above_eventsub_limit(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"description": "x" * 141, "position_seconds": 1}, "marker-description-bound")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_rejects_control_character_in_description(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"description": "moment\nmarker", "position_seconds": 1}, "marker-description-control")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_accepts_valid_https_url(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"url": "https://www.twitch.tv/videos/123"}, "marker-valid-url")
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_marker_rejects_unsafe_urls(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        for url in (
            "http://example.com/marker",
            "https://user:pass@example.com/marker",
            "https://example.com/marker#fragment",
            "https://example.com:444/marker",
            "https://example.com:invalid/marker",
        ):
            with self.subTest(url=url):
                event = self._event({"url": url}, "marker-unsafe-url")
                self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_filter_accepts_eventsub_maximum_position(self):
        trigger = {"type": "channel.stream_marker",
            "config": {"maximum_position_seconds": 2**31 - 1}}
        event = self._event({"position_seconds": 2**31 - 1}, "marker-filter-max")
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_marker_filter_rejects_above_eventsub_maximum(self):
        trigger = {"type": "channel.stream_marker",
            "config": {"minimum_position_seconds": 2**31}}
        event = self._event({"position_seconds": 2**31}, "marker-filter-over")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_accepts_rfc3339_timezone_offset(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = self._event({"created_at": "2026-12-27T13:00:00+01:00",
            "position_seconds": 10}, "marker-rfc3339-offset", "channel.stream_marker")
        self.assertTrue(matches_trigger(trigger, event))


class TwitchFollowRewardIdentityPayloadRegressionTests(unittest.TestCase):
    def test_follow_rejects_malformed_followed_at(self):
        trigger = {"type": "channel.follow", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10054", provider="twitch", event_type="channel.follow",
            channel_id="100", data={"broadcaster_user_id": "100",
                "user_id": "200", "broadcaster_user_login": "streamer",
                "user_login": "follower", "broadcaster_user_name": "Streamer",
                "user_name": "Follower", "followed_at": "yesterday"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_follow_accepts_valid_followed_at(self):
        trigger = {"type": "channel.follow", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10063", provider="twitch", event_type="channel.follow",
            channel_id="100", data={"broadcaster_user_id": "100",
                "user_id": "200", "broadcaster_user_login": "streamer",
                "user_login": "follower", "broadcaster_user_name": "Streamer",
                "user_name": "Follower", "followed_at": "2026-12-27T12:00:00Z"})
        self.assertTrue(matches_trigger(trigger, event))

    def _redemption(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "redeemer", "user_name": "Redeemer",
            "redemption_id": "redemption-1", "redeemed_at": "2026-12-27T12:00:00Z",
            "status": "unfulfilled", "reward": {"id": "12345",
                "title": "Reward", "prompt": "Redeem this reward", "cost": 100}}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id=channel_id, account_id="100", actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z", delivery_id="redemption-identity-payload",
            data={**payload, "user_input": ""},
        )

    def test_redemption_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._redemption(), channel_id="999"))

    def test_redemption_rejects_malformed_user_id(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._redemption({"user_id": "bad"})))

    def test_redemption_rejects_invalid_timestamp(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._redemption({"redeemed_at": "today"})))

    def test_redemption_accepts_valid_scoped_payload(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._redemption()))


class TwitchAdBreakPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"duration_seconds": 60, "is_automatic": True,
            "broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "started_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10106", provider="twitch", event_type="channel.ad_break.begin",
            channel_id=channel_id, account_id="100", data=payload)

    def test_ad_break_requires_duration(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        event = self._event()
        payload = dict(event.data)
        payload.pop("duration_seconds")
        event = replace(event, data=payload)
        self.assertFalse(matches_trigger(trigger, event))

    def test_ad_break_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_ad_break_rejects_malformed_started_at(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"started_at": "later"})))

    def test_ad_break_accepts_valid_payload(self):
        trigger = {"type": "channel.ad_break.begin", "config": {"minimum_duration_seconds": 30}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchBanUnbanPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, event_type="channel.ban", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "target", "user_name": "Target", "moderator_user_id": "300",
            "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
            "reason": "Rule violation", "is_permanent": True,
            "banned_at": "2026-12-27T12:00:00Z", "ends_at": None}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=payload.get("user_id"), occurred_at=None, delivery_id="test-event-10140", provider="twitch", event_type=event_type,
            channel_id=channel_id, data=payload)

    def test_ban_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.ban", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_ban_rejects_missing_target_user_id(self):
        trigger = {"type": "channel.ban", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"user_id": "not-numeric"})))

    def test_ban_rejects_invalid_timestamp(self):
        trigger = {"type": "channel.ban", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"banned_at": "yesterday"})))

    def test_ban_accepts_rfc3339_timezone_offset_timestamps(self):
        trigger = {"type": "channel.ban", "config": {}}
        # A timed ban is not permanent; Twitch supplies ends_at for timeouts.
        self.assertTrue(matches_trigger(trigger, self._event(data={
            "is_permanent": False,
            "banned_at": "2026-12-27T13:00:00+01:00",
            "ends_at": "2026-12-27T14:00:00+01:00"})))

    def test_ban_rejects_non_boolean_permanence(self):
        trigger = {"type": "channel.ban", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"is_permanent": 1})))

    def test_unban_accepts_valid_scoped_payload(self):
        trigger = {"type": "channel.unban", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event("channel.unban")))


class TwitchChatDeleteClearPayloadValidationRegressionTests(unittest.TestCase):
    def test_message_delete_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.chat.message_delete", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10173", provider="twitch", event_type="channel.chat.message_delete",
            channel_id="999", data={"broadcaster_user_id": "100", "target_user_id": "200",
                "message_id": "msg-1"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_message_delete_requires_message_id(self):
        trigger = {"type": "channel.chat.message_delete", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10180", provider="twitch", event_type="channel.chat.message_delete",
            channel_id="100", data={"broadcaster_user_id": "100", "target_user_id": "200"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_message_delete_rejects_invalid_target_id(self):
        trigger = {"type": "channel.chat.message_delete", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10186", provider="twitch", event_type="channel.chat.message_delete",
            channel_id="100", data={"broadcaster_user_id": "100", "target_user_id": "bad",
                "message_id": "msg-1"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_chat_clear_requires_target_for_user_clear(self):
        trigger = {"type": "channel.chat.clear", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10193", provider="twitch", event_type="channel.chat.clear_user_messages",
            channel_id="100", data={"broadcaster_user_id": "100"})
        self.assertFalse(matches_trigger(trigger, event))

    def test_chat_clear_accepts_channel_clear_without_target(self):
        trigger = {"type": "channel.chat.clear", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10199", provider="twitch", event_type="channel.chat.clear",
            channel_id="100", data={"broadcaster_user_id": "100"})
        self.assertTrue(matches_trigger(trigger, event))


class TwitchWarningPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, event_type="channel.warning.send", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "target", "user_name": "Target", "moderator_user_id": "300",
            "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
            "message": "Please follow the rules", "reason": "Rule violation",
            "sent_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id=channel_id, account_id="100",
            actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="warning-payload-validation", data=payload,
        )

    def test_warning_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.warning", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_warning_requires_target_user_id(self):
        trigger = {"type": "channel.warning", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"user_id": None})))

    def test_warning_rejects_malformed_optional_timestamp(self):
        trigger = {"type": "channel.warning", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"sent_at": "soon"})))

    def test_warning_rejects_oversized_message(self):
        trigger = {"type": "channel.warning", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"message": "x" * 5001})))

    def test_warning_accepts_valid_acknowledgement(self):
        trigger = {"type": "channel.warning", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event(
            event_type="channel.warning.acknowledge",
            data={"acknowledged_at": "2026-12-27T12:00:00Z"})))


class TwitchAutoModSuspiciousUserPayloadValidationRegressionTests(unittest.TestCase):
    def _automod(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "target", "user_name": "Target",
            "message_id": "message-1", "message": {"text": "held message"},
            "held_at": "2026-12-27T12:00:00Z", "status": "approved"}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_update",
            channel_id=channel_id, account_id="100",
            actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="automod-payload-validation", data=payload,
        )

    def test_automod_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.chat.message_moderation", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._automod(), channel_id="999"))

    def test_automod_requires_message_identity_and_text(self):
        trigger = {"type": "channel.chat.message_moderation", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._automod({"message_id": None})))

    def test_automod_rejects_invalid_held_timestamp(self):
        trigger = {"type": "channel.chat.message_moderation", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._automod({"held_at": "yesterday"})))

    def test_automod_accepts_valid_update(self):
        trigger = {"type": "channel.chat.message_moderation", "config": {"status": "approved"}}
        self.assertTrue(matches_trigger(trigger, self._automod()))

    def _suspicious(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "target", "user_name": "Target",
            "low_trust_status": "restricted", "types": ["manually_added"],
            "shared_ban_channel_ids": ["300"], "message": {"text": "suspicious text"}}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.suspicious_user.message",
            channel_id=channel_id, account_id="100",
            actor_id=payload.get("user_id"),
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="suspicious-payload-validation", data=payload,
        )

    def test_suspicious_user_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.suspicious_user", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._suspicious(), channel_id="999"))

    def test_suspicious_user_rejects_unknown_low_trust_status(self):
        trigger = {"type": "channel.suspicious_user", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._suspicious({"low_trust_status": "unknown"})))

    def test_suspicious_user_rejects_explicit_null_low_trust_status_filter(self):
        trigger = {"type": "channel.suspicious_user", "config": {"low_trust_status": None}}
        self.assertFalse(matches_trigger(trigger, self._suspicious()))


    def test_suspicious_user_rejects_invalid_shared_ban_ids(self):
        trigger = {"type": "channel.suspicious_user", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._suspicious({"shared_ban_channel_ids": ["bad"]})))

    def test_suspicious_user_accepts_valid_payload(self):
        trigger = {"type": "channel.suspicious_user", "config": {"classification": "manually_added"}}
        self.assertTrue(matches_trigger(trigger, self._suspicious()))


class TwitchUnbanRequestPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, event_type="channel.unban_request.create", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "appealer", "user_name": "Appealer", "text": "Please unban me",
            "status": "pending", "created_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        actor_id = (payload.get("moderator_user_id")
                    if event_type == "channel.unban_request.resolve"
                    else payload.get("user_id"))
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id=channel_id, account_id="100", actor_id=actor_id,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="unban-request-payload-validation", data=payload,
        )

    def test_unban_request_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.unban_request", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_unban_request_requires_appeal_user_id(self):
        trigger = {"type": "channel.unban_request", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"user_id": None})))

    def test_unban_request_rejects_unknown_status(self):
        trigger = {"type": "channel.unban_request", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"status": "unknown"})))

    def test_unban_request_rejects_oversized_appeal_text(self):
        trigger = {"type": "channel.unban_request", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"text": "x" * 5001})))

    def test_unban_request_accepts_valid_resolution(self):
        trigger = {"type": "channel.unban_request", "config": {"event_types": ["resolve"]}}
        event = self._event("channel.unban_request.resolve", {
            "status": "approved", "moderator_user_id": "300",
            "moderator_user_login": "moderator", "resolution_text": "Approved",
            "resolved_at": "2026-12-27T12:01:00Z"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_unban_request_accepts_and_validates_iso_timestamps(self):
        trigger = {"type": "channel.unban_request", "config": {}}
        valid = self._event("channel.unban_request.create", {
            "created_at": "2026-12-27T12:00:00Z"})
        self.assertTrue(matches_trigger(trigger, valid))

        offset = self._event("channel.unban_request.resolve", {
            "moderator_user_id": "300", "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator", "status": "approved",
            "resolution_text": "Approved",
            "created_at": "2026-12-27T13:00:00+01:00",
            "resolved_at": "2026-12-27T13:05:00+01:00"})
        self.assertTrue(matches_trigger(trigger, offset))
        invalid = self._event("channel.unban_request.create", {
            "created_at": "yesterday"})
        self.assertFalse(matches_trigger(trigger, invalid))


class TwitchModeratorVipShieldPayloadRegressionTests(unittest.TestCase):
    def _membership(self, trigger_type="channel.moderator", suffix="add", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "member", "user_name": "Member",
            "created_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type=f"{trigger_type}.{suffix}", channel_id=channel_id,
            account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="membership-payload-validation", data=payload,
        )
        return event

    def _shield(self, suffix="begin", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "moderator_user_id": "300",
            "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
            "started_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type=f"channel.shield_mode.{suffix}", channel_id=channel_id,
            account_id="100", actor_id=payload.get("moderator_user_id"),
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="shield-mode-payload-validation", data=payload,
        )

    def test_moderator_requires_broadcaster_channel_scope(self):
        trigger = {"type": "channel.moderator", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._membership(channel_id="999")))

    def test_moderator_requires_target_user_identity(self):
        trigger = {"type": "channel.moderator", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._membership(data={"user_id": None})))

    def test_vip_rejects_malformed_created_at(self):
        trigger = {"type": "channel.vip", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._membership("channel.vip", data={"created_at": "today"})))

    def test_moderator_accepts_valid_remove_event(self):
        trigger = {"type": "channel.moderator", "config": {"event_types": ["remove"]}}
        self.assertTrue(matches_trigger(trigger, self._membership(suffix="remove")))

    def test_shield_mode_requires_moderator_identity(self):
        trigger = {"type": "channel.shield_mode", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._shield(data={"moderator_user_id": None})))

    def test_shield_mode_requires_actor_to_match_moderator(self):
        trigger = {"type": "channel.shield_mode", "config": {}}
        event = self._shield(data={"moderator_user_id": "300"})
        mismatched_actor = replace(event, actor_id="301")
        self.assertFalse(matches_trigger(trigger, mismatched_actor))
        matching_actor = replace(event, actor_id="300")
        self.assertTrue(matches_trigger(trigger, matching_actor))

    def test_shield_mode_rejects_invalid_timestamp(self):
        trigger = {"type": "channel.shield_mode", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._shield(data={"started_at": "now"})))

    def test_shield_mode_accepts_valid_end_event(self):
        trigger = {"type": "channel.shield_mode", "config": {"event_types": ["end"]}}
        self.assertTrue(matches_trigger(trigger, self._shield("end", {
            "started_at": "2026-12-27T12:00:00Z", "ended_at": "2026-12-27T12:10:00Z"})))

    def test_shield_mode_accepts_rfc3339_timezone_offsets(self):
        trigger = {"type": "channel.shield_mode", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._shield(data={
            "started_at": "2026-12-27T13:00:00+01:00"})))
        self.assertTrue(matches_trigger(trigger, self._shield("end", {
            "started_at": "2026-12-27T13:00:00+01:00",
            "ended_at": "2026-12-27T13:10:00+01:00"})))


class TwitchChatSettingsPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "moderator_user_id": "300",
            "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
            "emote_mode": False, "follower_mode": True, "follower_mode_duration_minutes": 10,
            "slow_mode": False, "slow_mode_wait_time_seconds": 0,
            "subscriber_mode": False, "unique_chat_mode": False,
            "non_moderator_chat_delay": False, "non_moderator_chat_delay_duration_seconds": 0}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10464", provider="twitch", event_type="channel.chat_settings.update",
            channel_id=channel_id, data=payload)

    def test_chat_settings_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.chat_settings", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_chat_settings_rejects_non_boolean_mode_payload(self):
        trigger = {"type": "channel.chat_settings", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"slow_mode": 1})))

    def test_chat_settings_rejects_out_of_range_duration(self):
        trigger = {"type": "channel.chat_settings", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"slow_mode_wait_time_seconds": 86401})))

    def test_chat_settings_rejects_wrong_event_type(self):
        trigger = {"type": "channel.chat_settings", "config": {}}
        event = replace(self._event(), event_type="channel.chat_settings.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_chat_settings_accepts_valid_update(self):
        trigger = {"type": "channel.chat_settings", "config": {"follower_mode": True}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchSharedChatPayloadScopeRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "host_broadcaster_user_id": "100",
            "host_broadcaster_user_login": "streamer", "host_broadcaster_user_name": "Streamer",
            "participants": [{"broadcaster_user_id": "200",
                "broadcaster_user_login": "guest", "broadcaster_user_name": "Guest"}],
            "started_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10500", provider="twitch", event_type="channel.shared_chat.begin",
            channel_id=channel_id, data=payload)

    def test_shared_chat_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_shared_chat_rejects_invalid_host_id(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"host_broadcaster_user_id": "bad"})))

    def test_shared_chat_rejects_invalid_started_at(self):
        trigger = {"type": "channel.shared_chat", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"started_at": "soon"})))

    def test_shared_chat_accepts_valid_begin_payload(self):
        trigger = {"type": "channel.shared_chat", "config": {"minimum_participants": 1}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchShoutoutCharityPayloadScopeRegressionTests(unittest.TestCase):
    def _shoutout(self, kind="create", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "to_broadcaster_user_id": "200",
            "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target",
            "from_broadcaster_user_id": "300", "from_broadcaster_user_login": "source",
            "from_broadcaster_user_name": "Source", "moderator_user_id": "400",
            "moderator_user_login": "moderator", "moderator_user_name": "Moderator",
            "viewer_count": 50, "started_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10531", provider="twitch", event_type=f"channel.shoutout.{kind}",
            channel_id=channel_id, data=payload)

    def test_shoutout_create_requires_target(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._shoutout(data={"to_broadcaster_user_id": None})))

    def test_shoutout_receive_requires_source(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._shoutout("receive", {
            "from_broadcaster_user_id": None})))

    def test_shoutout_rejects_unknown_event_name(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        event = replace(self._shoutout(), event_type="channel.shoutout.other")
        self.assertFalse(matches_trigger(trigger, event))

    def _charity(self, kind="donate", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "campaign_id": "campaign-1",
            "charity_name": "Good Cause", "user_id": "200", "user_login": "donor",
            "user_name": "Donor", "amount": {"value": 500, "currency": "USD"},
            "current_amount": {"value": 1500, "currency": "USD"},
            "target_amount": {"value": 5000, "currency": "USD"}}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10557", provider="twitch", event_type=f"channel.charity_campaign.{kind}",
            channel_id=channel_id, data=payload)

    def test_charity_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.charity", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._charity(), channel_id="999"))

    def test_charity_donation_requires_user_identity(self):
        trigger = {"type": "channel.charity", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._charity(data={"user_id": None})))

    def test_charity_rejects_currency_mismatch_between_amounts(self):
        trigger = {"type": "channel.charity", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._charity(data={
            "current_amount": {"value": 1500, "currency": "EUR"}})))

    def test_charity_accepts_valid_donation(self):
        trigger = {"type": "channel.charity", "config": {"minimum_amount": 100}}
        self.assertTrue(matches_trigger(trigger, self._charity()))


class TwitchHypeTrainPayloadScopeRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "level": 2, "total": 1500,
            "started_at": "2026-12-27T12:00:00Z", "expires_at": "2026-12-27T12:05:00Z",
            "cooldown_end_time": "2026-12-27T12:10:00Z",
            "top_contributions": [{"user_id": "200", "user_login": "viewer", "user_name": "Viewer", "type": "bits", "total": 500}]}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, account_id="100", occurred_at=None, delivery_id="test-event-10586", provider="twitch", event_type="channel.hype_train.progress",
            channel_id=channel_id, data=payload)

    def test_hype_train_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_hype_train_rejects_unknown_lifecycle_event(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = replace(self._event(), event_type="channel.hype_train.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_hype_train_rejects_malformed_expiry_timestamp(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"expires_at": "later"})))

    def test_hype_train_accepts_valid_rfc3339_offset_timestamps(self):
        trigger = {"type": "channel.hype_train", "config": {}}
        event = self._event({
            "started_at": "2026-12-27T13:00:00+01:00",
            "expires_at": "2026-12-27T13:05:00+01:00",
            "cooldown_end_time": "2026-12-27T13:10:00+01:00",
        })
        self.assertTrue(matches_trigger(trigger, event))

    def test_hype_train_accepts_valid_scoped_progress(self):
        trigger = {"type": "channel.hype_train", "config": {"minimum_level": 2}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchPredictionOutcomeContractTests(unittest.TestCase):
    def _event(self, outcomes, event_type="channel.prediction.progress", **overrides):
        data = {
            "broadcaster_user_id": "100", "id": "prediction-1", "title": "Will it happen?",
            "started_at": "2026-12-27T12:00:00Z", "locks_at": "2026-12-27T12:05:00Z",
            "outcomes": outcomes,
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="prediction-outcome-contract",
            data=data,
        )

    def _outcomes(self):
        return [
            {"id": "yes", "title": "Yes", "color": "BLUE", "channel_points": 12, "users": 3},
            {"id": "no", "title": "No", "color": "PINK", "channel_points": 8, "users": 2},
        ]

    def test_prediction_accepts_eventsub_normalized_outcomes(self):
        self.assertTrue(matches_trigger(
            {"type": "channel.prediction", "config": {}}, self._event(self._outcomes())))

    def test_prediction_rejects_malformed_or_noncanonical_outcomes(self):
        trigger = {"type": "channel.prediction", "config": {}}
        complete = self._outcomes()
        invalid = (
            None, [], complete[:1],
            [complete[0], {**complete[1], "id": "yes"}],
            [{key: value for key, value in complete[0].items() if key != "users"}, complete[1]],
            [{**complete[0], "channel_points": True}, complete[1]],
            [{**complete[0], "color": "GREEN"}, complete[1]],
            [{**complete[0], "extra": 1}, complete[1]],
            [{**complete[0], "channel_points": 2, "users": 3}, complete[1]],
        )
        for outcomes in invalid:
            with self.subTest(outcomes=outcomes):
                self.assertFalse(matches_trigger(trigger, self._event(outcomes)))

    def test_prediction_requires_ordered_lifecycle_timestamps(self):
        trigger = {"type": "channel.prediction", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(
            self._outcomes(), locks_at="2026-12-27T11:59:59Z")))
        self.assertFalse(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.lock",
            locked_at="2026-12-27T12:04:59Z")))
        self.assertTrue(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.lock",
            locked_at="2026-12-27T12:05:00Z")))
        self.assertFalse(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.end",
            locked_at="2026-12-27T12:05:00Z", ended_at="2026-12-27T12:04:59Z",
            winning_outcome_id="yes", top_predictors=[])))
        self.assertTrue(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.end",
            locked_at="2026-12-27T12:05:00Z", ended_at="2026-12-27T12:06:00Z",
            winning_outcome_id="yes", top_predictors=[])))
        self.assertTrue(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.end",
            locked_at="2026-12-27T12:05:00Z", ended_at="2026-12-27T12:06:00Z",
            winning_outcome_id=None, top_predictors=[])))
        self.assertFalse(matches_trigger(trigger, self._event(
            self._outcomes(), event_type="channel.prediction.end",
            locked_at="2026-12-27T12:05:00Z", ended_at="2026-12-27T12:06:00Z",
            winning_outcome_id="unknown", top_predictors=[])))



class TwitchPollEventSubPayloadParityTests(unittest.TestCase):
    def _event(self, event_type="channel.poll.begin", **overrides):
        data = {
            "broadcaster_user_id": "100", "id": "poll-1", "title": "Choose",
            "status": "ACTIVE", "started_at": "2026-12-27T12:00:00Z",
            "ends_at": "2026-12-27T12:05:00Z", "total_votes": 3,
            "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
            "channel_points_voting": {"is_enabled": True, "amount_per_vote": 1},
            "choices": [
                {"id": "a", "title": "A", "votes": 2, "channel_points_votes": 2, "bits_votes": 0},
                {"id": "b", "title": "B", "votes": 1, "channel_points_votes": 0, "bits_votes": 0},
            ],
        }
        data.update(overrides)
        if event_type == "channel.poll.end" and "status" not in overrides:
            data["status"] = "COMPLETED"
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at=data.get("ended_at", data["started_at"]),
            delivery_id="poll-eventsub-parity", data=data,
        )

    def test_poll_accepts_canonical_eventsub_payload(self):
        trigger = {"type": "channel.poll", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event()))

    def test_poll_rejects_missing_or_inconsistent_normalized_fields(self):
        trigger = {"type": "channel.poll", "config": {}}
        invalid = (
            {"id": None}, {"title": ""}, {"status": "COMPLETED"},
            {"started_at": "bad"}, {"ends_at": "2026-12-27T11:59:00Z"},
            {"bits_voting": None}, {"total_votes": 2},
            {"choices": []},
            {"choices": [
                {"id": "a", "title": "A", "votes": 2, "channel_points_votes": 2, "bits_votes": 0},
                {"id": "a", "title": "B", "votes": 1, "channel_points_votes": 0, "bits_votes": 0},
            ]},
        )
        for changes in invalid:
            with self.subTest(changes=changes):
                self.assertFalse(matches_trigger(trigger, self._event(**changes)))

    def test_poll_end_requires_valid_end_details(self):
        trigger = {"type": "channel.poll", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(
            "channel.poll.end", ended_at="2026-12-27T12:06:00Z")))
        self.assertTrue(matches_trigger(trigger, self._event(
            "channel.poll.end", ended_at="2026-12-27T12:06:00Z", winning_vote_id=None)))
        self.assertFalse(matches_trigger(trigger, self._event(
            "channel.poll.end", ended_at="2026-12-27T12:06:00Z",
            winning_vote_id=None, status="TERMINATED")))

        self.assertFalse(matches_trigger(trigger, self._event(
            "channel.poll.end", ended_at="2026-12-27T12:06:00Z", winning_vote_id="unknown")))


class TwitchPollVotingPayloadValidationTests(unittest.TestCase):
    def _event(self, data):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.poll.progress",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="poll-voting-validation",
            data={
                "broadcaster_user_id": "100", "id": "poll-1", "title": "Choose",
                "status": "ACTIVE", "started_at": "2026-12-27T12:00:00Z",
                "ends_at": "2026-12-27T12:05:00Z", "total_votes": 0,
                "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
                "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
                "choices": [
                    {"id": "a", "title": "A", "votes": 0, "channel_points_votes": 0, "bits_votes": 0},
                    {"id": "b", "title": "B", "votes": 0, "channel_points_votes": 0, "bits_votes": 0},
                ],
                **data,
            },
        )

    def test_poll_rejects_malformed_voting_configuration(self):
        trigger = {"type": "channel.poll", "config": {}}
        invalid = (
            {"is_enabled": "yes", "amount_per_vote": 1},
            {"is_enabled": True, "amount_per_vote": 0},
            {"is_enabled": False, "amount_per_vote": 1},
            {"is_enabled": True, "amount_per_vote": True},
            {"is_enabled": True, "amount_per_vote": 1, "unexpected": 2},
        )
        for field in ("bits_voting", "channel_points_voting"):
            for value in invalid:
                with self.subTest(field=field, value=value):
                    self.assertFalse(matches_trigger(trigger, self._event({field: value})))

    def test_poll_rejects_paid_votes_exceeding_total(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = self._event({"choices": [{
            "id": "choice-1", "title": "A", "votes": 3,
            "channel_points_votes": 2, "bits_votes": 2,
        }]})
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_accepts_valid_voting_configuration_and_counts(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = self._event({
            "bits_voting": {"is_enabled": True, "amount_per_vote": 1},
            "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
            "total_votes": 3,
            "choices": [
                {"id": "choice-1", "title": "A", "votes": 3,
                 "channel_points_votes": 2, "bits_votes": 1},
                {"id": "choice-2", "title": "B", "votes": 0,
                 "channel_points_votes": 0, "bits_votes": 0},
            ],
        })
        self.assertTrue(matches_trigger(trigger, event))


class TwitchLifecycleTriggerTimestampContractTests(unittest.TestCase):
    def _event(self, event_type, timestamps):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="timestamp-contract",
            data={
                "broadcaster_user_id": "100", "id": "goal-1", "type": "follower",
                "description": "Followers", "current_amount": 10, "target_amount": 100,
                "started_at": "2026-12-27T12:00:00Z", "title": "Community goal",
                "status": "ACTIVE", "ends_at": "2026-12-27T12:05:00Z",
                "locks_at": "2026-12-27T12:05:00Z",
                "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
                "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
                "total_votes": 0,
                "choices": [
                    {"id": "choice-1", "title": "Yes", "votes": 0,
                     "channel_points_votes": 0, "bits_votes": 0},
                    {"id": "choice-2", "title": "No", "votes": 0,
                     "channel_points_votes": 0, "bits_votes": 0},
                ],
                "outcomes": [
                    {"id": "outcome-1", "title": "Yes", "color": "BLUE", "channel_points": 0, "users": 0},
                    {"id": "outcome-2", "title": "No", "color": "PINK", "channel_points": 0, "users": 0},
                ],
                **timestamps,
            },
        )

    def test_poll_lifecycle_timestamps(self):
        trigger = {"type": "channel.poll", "config": {}}
        for field in ("started_at", "ends_at", "ended_at"):
            self.assertFalse(matches_trigger(trigger, self._event(
                "channel.poll.begin", {field: "not-a-time"})))
        self.assertTrue(matches_trigger(trigger, self._event("channel.poll.begin", {
            "started_at": "2026-12-27T13:00:00+01:00",
            "ends_at": "2026-12-27T13:05:00+01:00",
        })))

    def test_prediction_lifecycle_timestamps(self):
        trigger = {"type": "channel.prediction", "config": {}}
        for field in ("started_at", "locks_at", "locked_at", "ended_at"):
            self.assertFalse(matches_trigger(trigger, self._event(
                "channel.prediction.begin", {field: "not-a-time"})))
        self.assertTrue(matches_trigger(trigger, self._event("channel.prediction.begin", {
            "started_at": "2026-12-27T13:00:00+01:00",
            "locks_at": "2026-12-27T13:05:00+01:00",
        })))

    def test_goal_lifecycle_timestamps(self):
        trigger = {"type": "channel.goal", "config": {}}
        for field in ("started_at", "ended_at"):
            self.assertFalse(matches_trigger(trigger, self._event(
                "channel.goal.begin", {field: "not-a-time"})))
        self.assertTrue(matches_trigger(trigger, self._event("channel.goal.begin", {
            "started_at": "2026-12-27T13:00:00+01:00",
        })))


class TwitchPollPredictionGoalPayloadScopeRegressionTests(unittest.TestCase):
    def _event(self, trigger_type, suffix, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100"}
        if trigger_type == "channel.poll":
            payload.update({
                "id": "poll-1", "title": "Choose a game", "status": "ACTIVE",
                "started_at": "2026-12-27T12:00:00Z",
                "ends_at": "2026-12-27T12:05:00Z", "total_votes": 10,
                "bits_voting": {"is_enabled": False, "amount_per_vote": 0},
                "channel_points_voting": {"is_enabled": False, "amount_per_vote": 0},
                "choices": [
                    {"id": "choice-1", "title": "Yes", "votes": 10,
                     "channel_points_votes": 0, "bits_votes": 0},
                    {"id": "choice-2", "title": "No", "votes": 0,
                     "channel_points_votes": 0, "bits_votes": 0},
                ],
            })
        elif trigger_type == "channel.prediction":
            payload.update({
                "id": "prediction-1", "title": "Who wins?",
                "started_at": "2026-12-27T12:00:00Z",
                "locks_at": "2026-12-27T12:05:00Z",
                "outcomes": [
                    {"id": "outcome-1", "title": "Yes", "color": "BLUE",
                     "channel_points": 100, "users": 2},
                    {"id": "outcome-2", "title": "No", "color": "PINK",
                     "channel_points": 0, "users": 0},
                ],
            })
            if suffix in {"lock", "end"}:
                payload["locked_at"] = "2026-12-27T12:06:00Z"
        else:
            payload.update({"id": "goal-1", "type": "follower", "description": "Followers", "current_amount": 10, "target_amount": 100, "started_at": "2026-12-27T12:00:00Z"})
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10849", provider="twitch", event_type=f"{trigger_type}.{suffix}",
            channel_id=channel_id, account_id=channel_id, data=payload)

    def test_poll_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.poll", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event("channel.poll", "begin"), channel_id="999"))

    def test_poll_rejects_unknown_event_name(self):
        trigger = {"type": "channel.poll", "config": {}}
        event = replace(self._event("channel.poll", "begin"), event_type="channel.poll.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_poll_accepts_valid_progress(self):
        trigger = {"type": "channel.poll", "config": {"status": "ACTIVE"}}
        self.assertTrue(matches_trigger(trigger, self._event("channel.poll", "progress")))

    def test_prediction_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.prediction", "config": {}}
        self.assertFalse(matches_trigger(trigger,
            self._event("channel.prediction", "begin"), channel_id="999"))

    def test_prediction_rejects_unknown_event_name(self):
        trigger = {"type": "channel.prediction", "config": {}}
        event = replace(self._event("channel.prediction", "begin"), event_type="channel.prediction.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_prediction_accepts_valid_lock(self):
        trigger = {"type": "channel.prediction", "config": {"event_types": ["lock"]}}
        self.assertTrue(matches_trigger(trigger, self._event("channel.prediction", "lock")))

    def test_goal_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.goal", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event("channel.goal", "begin"), channel_id="999"))

    def test_goal_rejects_unknown_event_name(self):
        trigger = {"type": "channel.goal", "config": {}}
        event = replace(self._event("channel.goal", "begin"), event_type="channel.goal.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_goal_accepts_valid_progress(self):
        trigger = {"type": "channel.goal", "config": {"minimum_amount": 5}}
        self.assertTrue(matches_trigger(trigger, self._event("channel.goal", "progress")))


class TwitchStreamMarkerAdBreakScopeRegressionTests(unittest.TestCase):
    def _marker(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "user_id": "200",
            "user_login": "moderator", "user_name": "Moderator",
            "id": "marker-1", "created_at": "2026-12-27T12:00:00Z",
            "description": "Interesting moment", "position_seconds": 120}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10904", provider="twitch", event_type="channel.stream.marker.create",
            channel_id=channel_id, data=payload)

    def test_stream_marker_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._marker(), channel_id="999"))

    def test_stream_marker_rejects_unknown_event_name(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = replace(self._marker(), event_type="channel.stream.marker.unknown")
        self.assertFalse(matches_trigger(trigger, event))

    def test_stream_marker_accepts_valid_scoped_marker(self):
        trigger = {"type": "channel.stream_marker", "config": {"minimum_position_seconds": 60}}
        self.assertTrue(matches_trigger(trigger, self._marker()))

    def _ad_break(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "requester_user_id": "200",
            "requester_user_login": "moderator", "requester_user_name": "Moderator",
            "duration_seconds": 60, "is_automatic": False,
            "started_at": "2026-12-27T12:00:00Z"}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=payload.get("requester_user_id"), occurred_at=None, delivery_id="test-event-10929", provider="twitch", event_type="channel.ad_break.begin",
            channel_id=channel_id, account_id=channel_id, data=payload)

    def test_ad_break_requires_broadcaster_channel_identity(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._ad_break({"broadcaster_user_id": None})))

    def test_ad_break_rejects_non_boolean_automatic_flag(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._ad_break({"is_automatic": 1})))

    def test_ad_break_rejects_invalid_requester_id(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._ad_break({"requester_user_id": "bad"})))

    def test_ad_break_accepts_valid_scoped_event(self):
        trigger = {"type": "channel.ad_break.begin", "config": {"minimum_duration_seconds": 30}}
        self.assertTrue(matches_trigger(trigger, self._ad_break()))


class TwitchCheerRaidPayloadRegressionTests(unittest.TestCase):
    def _cheer(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "cheerer", "user_name": "Cheerer", "bits": 100,
            "message": "Cheer message", "is_anonymous": False}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-10957", provider="twitch", event_type="channel.cheer",
            channel_id=channel_id, account_id=channel_id, data=payload)

    def test_cheer_rejects_wrong_event_name(self):
        trigger = {"type": "channel.cheer", "config": {}}
        event = replace(self._cheer(), event_type="channel.cheer.other")
        self.assertFalse(matches_trigger(trigger, event))

    def test_cheer_rejects_non_boolean_anonymous_flag(self):
        trigger = {"type": "channel.cheer", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._cheer({"is_anonymous": 1})))

    def test_cheer_accepts_anonymous_cheer(self):
        trigger = {"type": "channel.cheer", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._cheer({
            "user_id": None, "user_login": None, "user_name": None, "is_anonymous": True})))

    def _raid(self, data=None, channel_id="200"):
        payload = {"from_broadcaster_user_id": "100", "from_broadcaster_user_login": "source",
            "from_broadcaster_user_name": "Source", "to_broadcaster_user_id": "200",
            "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target", "viewers": 50}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=payload.get("from_broadcaster_user_id"),
            occurred_at=None, delivery_id="test-event-10981", provider="twitch", event_type="channel.raid",
            channel_id=channel_id, account_id=payload.get("to_broadcaster_user_id"), data=payload)

    def test_raid_requires_distinct_source_and_target_ids(self):
        trigger = {"type": "channel.raid", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._raid({"target_channel_id": "100"})))

    def test_raid_rejects_channel_outside_raid_pair(self):
        trigger = {"type": "channel.raid", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._raid(), channel_id="999"))

    def test_raid_is_scoped_to_target_broadcaster_channel(self):
        trigger = {"type": "channel.raid", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._raid()))
        self.assertFalse(matches_trigger(trigger, self._raid(channel_id="100")))
        self.assertFalse(matches_trigger(trigger, self._raid(channel_id="999")))


class TwitchChannelUpdateScopeRegressionTests(unittest.TestCase):
    def _event(self, data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "title": "Current title",
            "category_id": "42", "category_name": "Game", "language": "en",
            "content_classification_labels": []}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-11006", provider="twitch", event_type="channel.update",
            channel_id=channel_id, account_id=payload.get("broadcaster_user_id"), data=payload)

    def test_channel_update_rejects_broadcaster_channel_mismatch(self):
        trigger = {"type": "channel.update", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_channel_update_requires_broadcaster_id(self):
        trigger = {"type": "channel.update", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event({"broadcaster_user_id": None})))

    def test_channel_update_rejects_wrong_event_name(self):
        trigger = {"type": "channel.update", "config": {}}
        event = replace(self._event(), event_type="channel.update.other")
        self.assertFalse(matches_trigger(trigger, event))

    def test_channel_update_accepts_valid_scoped_update(self):
        trigger = {"type": "channel.update", "config": {"title_contains": "current"}}
        self.assertTrue(matches_trigger(trigger, self._event()))


class TwitchRewardRedemptionPayloadValidationRegressionTests(unittest.TestCase):
    def _event(self, trigger_type="channel.reward_redemption", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
            "redemption_id": "redemption-1", "status": "unfulfilled", "user_input": "hello",
            "redeemed_at": "2026-12-30T12:00:00Z",
            "reward": {"id": "12345", "title": "VIP", "cost": 1000, "prompt": "Say hello"}}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=payload.get("user_id"), occurred_at=None, delivery_id="test-event-11036", provider="twitch", event_type=trigger_type,
            channel_id=channel_id, account_id=payload.get("broadcaster_user_id"), data=payload)

    def test_redemption_requires_matching_broadcaster_channel(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(), channel_id="999"))

    def test_redemption_requires_user_identity(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"user_id": None})))

    def test_redemption_rejects_missing_reward_definition(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"reward": None})))

    def test_redemption_rejects_invalid_cost_and_status(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={
            "reward": {"id": "12345", "title": "VIP", "cost": True},
            "status": "pending"})))

    def test_redemption_update_requires_update_event_name(self):
        trigger = {"type": "channel.reward_redemption_update", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event()))

    def test_redemption_accepts_valid_update(self):
        trigger = {"type": "channel.reward_redemption_update", "config": {"status": "fulfilled"}}
        self.assertTrue(matches_trigger(trigger, self._event(
            "channel.reward_redemption_update", {"status": "fulfilled"})))


class TwitchSubscriptionLifecyclePayloadValidationTests(unittest.TestCase):
    def _event(self, event_type="channel.subscription.message", data=None, channel_id="100"):
        payload = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200",
            "user_login": "subscriber", "user_name": "Subscriber", "tier": "1000",
            "is_gift": False, "is_anonymous": False, "cumulative_months": 2,
            "streak_months": 2, "duration_months": 1, "message": {"text": "Thanks"}}
        if data:
            payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-11076", provider="twitch", event_type=event_type,
            channel_id=channel_id, data=payload)

    def test_subscription_rejects_unknown_event(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event("channel.subscription.unknown")))

    def test_subscription_event_type_filter_is_applied(self):
        trigger = {"type": "channel.subscription", "config": {
            "event_types": ["channel.subscribe"]}}
        self.assertFalse(matches_trigger(trigger, self._event()))

    def test_subscription_requires_broadcaster_channel_scope(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(channel_id="999")))

    def test_subscription_requires_tier(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"tier": "invalid"})))

    def test_subscription_rejects_boolean_month_counter(self):
        trigger = {"type": "channel.subscription", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(data={"cumulative_months": True})))

    def test_subscription_allows_anonymous_gift_without_user_identity(self):
        trigger = {"type": "channel.subscription", "config": {}}
        event = self._event("channel.subscription.gift", {
            "is_gift": True, "is_anonymous": True, "total": 3,
            "user_id": None, "user_login": None, "user_name": None})
        self.assertTrue(matches_trigger(trigger, event))



class TwitchEnumPayloadTypeRegressionTests(unittest.TestCase):
    def test_unban_request_rejects_unhashable_status_values(self):
        for index, status in enumerate((None, 1, [], {}, ["pending"])):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.unban_request.create", channel_id="100",
                    actor_id="200", occurred_at=None,
                    delivery_id=f"unban-status-type-{index}",
                    data={"broadcaster_user_id": "100", "user_id": "200",
                          "status": status, "text": "please unban me"},
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("unban", "channel.unban_request"),
                ]), [])

    def test_suspicious_user_rejects_unhashable_low_trust_status_values(self):
        for index, status in enumerate((None, 1, [], {}, ["restricted"])):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.suspicious_user.message", channel_id="100",
                    actor_id="200", occurred_at=None,
                    delivery_id=f"suspicious-status-type-{index}",
                    data={"broadcaster_user_id": "100", "user_id": "200",
                          "low_trust_status": status},
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("suspicious", "channel.suspicious_user"),
                ]), [])


class TwitchStreamAndPollEnumTypeRegressionTests(unittest.TestCase):
    def test_stream_online_rejects_non_string_stream_type(self):
        for index, stream_type in enumerate((None, 1, [], {}, ["live"])):
            with self.subTest(stream_type=stream_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="stream.online",
                    channel_id="100", actor_id="100", occurred_at=None,
                    delivery_id=f"stream-type-{index}",
                    data={"broadcaster_user_id": "100", "stream_id": "stream-1",
                          "stream_type": stream_type},
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("stream-online", "stream.online"),
                ]), [])

    def test_poll_rejects_non_string_status(self):
        for index, status in enumerate((None, 1, [], {}, ["ACTIVE"])):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.poll.progress", channel_id="100",
                    actor_id="100", occurred_at=None,
                    delivery_id=f"poll-status-{index}",
                    data={"broadcaster_user_id": "100", "status": status},
                )
                self.assertEqual(NativeActionTriggerRouter().route(event, [
                    action("poll", "channel.poll"),
                ]), [])


    def test_guest_star_trigger_matches_moderator_scoped_event_and_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_guest.update",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-star-1",
            data={"broadcaster_user_id": "100", "session_id": "session-1",
                  "guest_user_id": "200", "state": "ready", "slot_id": "slot-1"},
        )
        trigger = {"type": "channel.guest_star", "enabled": True, "config": {
            "event_types": ["guest.update"], "session_id": "session-1",
            "guest_user_id": "200", "state": "ready",
        }}
        self.assertTrue(router._matches(trigger, event))
        trigger["config"]["state"] = "live"
        self.assertFalse(router._matches(trigger, event))

    def test_guest_star_trigger_rejects_foreign_provider_and_cross_channel(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="other", platform="other",
            event_type="channel.guest_star_session.begin",
            channel_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-star-2",
            data={"broadcaster_user_id": "100", "session_id": "session-1"},
        )
        trigger = {"type": "channel.guest_star", "enabled": True, "config": {}}
        self.assertFalse(router._matches(trigger, event))
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_session.begin",
            channel_id="999", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-star-3",
            data={"broadcaster_user_id": "100", "session_id": "session-1"},
        )
        self.assertFalse(router._matches(trigger, event))


    def test_guest_star_settings_trigger_matches_without_session_id(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_settings.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-settings-1",
            data={"broadcaster_user_id": "100",
                  "is_moderator_send_live_enabled": True,
                  "is_browser_source_audio_enabled": False,
                  "slot_count": 4, "group_layout": "tiled"},
        )
        trigger = {"type": "channel.guest_star", "enabled": True, "config": {
            "event_types": ["settings.update"], "slot_count": 4,
            "group_layout": "tiled", "is_moderator_send_live_enabled": True,
        }}
        self.assertTrue(NativeActionTriggerRouter()._matches(trigger, event))


class NativeGuestStarTriggerDispatchContractTests(unittest.TestCase):
    def test_guest_star_settings_event_reaches_native_trigger_context(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_settings.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-settings-1",
            data={
                "broadcaster_user_id": "100",
                "is_moderator_send_live_enabled": True,
                "is_browser_source_audio_enabled": False,
                "slot_count": 4, "group_layout": "tiled",
            },
        )
        matches = router.route(event, [
            action("guest-settings", "channel.guest_star", config={
                "event_types": ["settings.update"], "slot_count": 4,
                "group_layout": "tiled",
            }),
        ])
        self.assertEqual(len(matches), 1)
        for malformed_layout in ([], {}):
            with self.subTest(group_layout=malformed_layout):
                self.assertEqual(router.route(event, [
                    action("bad-layout", "channel.guest_star", config={
                        "event_types": ["settings.update"],
                        "group_layout": malformed_layout,
                    }),
                ]), [])
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["event_type"], "channel.guest_star_settings.update")
        self.assertEqual(arguments["event"]["slot_count"], 4)
        self.assertEqual(arguments["delivery_id"], "guest-settings-1")

    def test_guest_star_settings_rejects_malformed_delivered_layout(self):
        router = NativeActionTriggerRouter()
        for malformed_layout in ([], {}):
            with self.subTest(group_layout=malformed_layout):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.guest_star_settings.update",
                    channel_id="100", account_id="100", actor_id=None,
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id="guest-settings-malformed-layout",
                    data={"broadcaster_user_id": "100", "slot_count": 4,
                          "group_layout": malformed_layout},
                )
                self.assertEqual(router.route(event, [
                    action("guest-star", "channel.guest_star"),
                ]), [])

    def test_unsupported_guest_star_session_update_is_not_routable(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(actor_id=None, 
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_session.update",
            channel_id="100", account_id="100",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-session-update",
            data={"broadcaster_user_id": "100", "session_id": "session-1"},
        )
        self.assertEqual(router.route(event, [
            action("guest-star", "channel.guest_star"),
        ]), [])


class NativeAutoModActionContextValidationTests(unittest.TestCase):
    def test_malformed_automod_status_is_omitted_from_action_context(self):
        router = NativeActionTriggerRouter()
        for malformed_status in ([], {}):
            with self.subTest(status=malformed_status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="automod.message.update", channel_id="100",
                    actor_id="200", occurred_at="2026-12-28T12:00:00Z",
                    delivery_id="automod-malformed-status",
                    data={
                        "broadcaster_user_id": "100",
                        "broadcaster_user_login": "broadcaster",
                        "broadcaster_user_name": "Broadcaster",
                        "moderator_user_id": "300",
                        "moderator_user_login": "moderator",
                        "moderator_user_name": "Moderator",
                        "user_id": "200", "user_login": "viewer",
                        "user_name": "Viewer",
                        "message_id": "00000000-0000-4000-8000-000000000001",
                        "message": {"text": "held message"},
                        "held_at": "2026-12-28T11:59:00Z",
                        "status": malformed_status,
                    },
                )
                matches = router.route(event, [
                    action("automod-update", "twitch.automod.message.update"),
                ])
                self.assertEqual(len(matches), 1)
                arguments = matches[0][1].arguments.snapshot()
                self.assertNotIn("automodDecision", arguments)
                self.assertNotIn("automodStatus", arguments)


class NativeAutoModHeldTimestampTests(unittest.TestCase):
    def test_only_valid_timezone_aware_rfc3339_held_at_is_exposed(self):
        router = NativeActionTriggerRouter()
        for held_at, expected in (
            ("2026-12-28T12:00:00Z", True),
            ("2026-12-28T12:00:00.123+01:00", True),
            ("2026-99-28T12:00:00Z", False),
            ("2026-12-28T12:00:00", False),
            ("not-a-timestamp", False),
            (None, False),
            (123, False),
            ([], False),
            ({}, False),
        ):
            with self.subTest(held_at=held_at):
                event = automod_event(
                    delivery_id=f"automod-held-time-{str(expected)}-{str(held_at)}",
                    data={"held_at": held_at},
                )
                matches = router.route(event, [
                    action("automod-hold", "twitch.automod.message.hold"),
                ])
                self.assertEqual(len(matches), 1)
                arguments = matches[0][1].arguments.snapshot()
                self.assertEqual("automodHeldAt" in arguments, expected)


class CanonicalEventMetadataContextTests(unittest.TestCase):
    def test_native_twitch_trigger_context_exposes_canonical_metadata(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.guest_star_settings.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-settings-context-1",
            data={
                "broadcaster_user_id": "100", "slot_count": 4,
                "is_moderator_send_live_enabled": True,
                "is_browser_source_audio_enabled": False,
                "group_layout": "tiled",
                "meta": {
                    "custom_adapter_field": "preserved", "event_type": "stale",
                    "actor_id": "spoofed-actor", "broadcaster_id": "999",
                },
            },
        )
        matches = router.route(event, [
            action("guest-star-settings", "channel.guest_star"),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        expected = {
            "provider": "twitch", "platform": "twitch",
            "event_type": "channel.guest_star_settings.update",
            "delivery_id": "guest-settings-context-1",
            "channel_id": "100", "account_id": "100",
            "actor_id": None, "actor_identity": None, "broadcaster_id": "100",
            "custom_adapter_field": "preserved",
        }
        self.assertEqual(arguments["event_meta"], expected)
        self.assertEqual(arguments["event"]["meta"], expected)
        self.assertEqual(arguments["event"]["slot_count"], 4)
        self.assertIsNone(arguments["event"]["actor_id"])
        self.assertEqual(arguments["event"]["broadcaster_id"], "100")
        self.assertEqual(arguments["event_type"], "channel.guest_star_settings.update")

    def test_custom_event_trigger_rejects_unbounded_or_controlled_names(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="custom", platform="custom", event_type="custom.event",
            channel_id=None, account_id=None, actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="custom-name-check",
            data={"event_name": "workflow.ready"},
        )
        self.assertTrue(router._matches(
            {"type": "custom.event", "enabled": True,
             "config": {"event_name": "workflow.ready"}}, event,
        ))
        for config in (
            {"event_name": ""},
            {"event_name": "   "},
            {"event_name": "ready\\nevent"},
            {"event_name": "x" * 129},
            {"event_name": ["workflow.ready"]},
            {},
        ):
            with self.subTest(config=config):
                self.assertFalse(router._matches(
                    {"type": "custom.event", "enabled": True, "config": config},
                    event,
                ))

    def test_custom_event_trigger_rejects_malformed_delivered_names(self):
        router = NativeActionTriggerRouter()
        for delivered in ("", "  ", "ready\\nevent", "x" * 129, 42, None):
            event = NormalizedEvent(
                provider="custom", platform="custom", event_type="custom.event",
                channel_id=None, account_id=None, actor_id=None,
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"custom-invalid-{type(delivered).__name__}",
                data={"event_name": delivered},
            )
            with self.subTest(delivered=delivered):
                self.assertFalse(router._matches(
                    {"type": "custom.event", "enabled": True,
                     "config": {"event_name": "workflow.ready"}}, event,
                ))

    def test_global_variable_triggers_reject_malformed_event_metadata(self):
        router = NativeActionTriggerRouter()
        base = {
            "name": "viewer.score", "scope": "global",
            "operation": "updated", "persisted": True,
        }
        trigger = {
            "type": "global.variable.changed", "enabled": True, "config": {},
        }
        for field, value in (
            ("name", ""), ("name", "  "), ("name", "bad\nname"),
            ("name", "x" * 257), ("name", 42),
            ("scope", "channel"), ("scope", None), ("scope", ["global"]),
            ("operation", "cleared"), ("operation", None), ("operation", ["updated"]),
            ("persisted", "true"), ("persisted", None),
        ):
            data = dict(base)
            data[field] = value
            event = NormalizedEvent(
                provider="native", platform="native", event_type="global.variable.changed",
                channel_id=None, account_id=None, actor_id=None,
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"bad-variable-{field}-{type(value).__name__}",
                data=data,
            )
            with self.subTest(field=field, value=value):
                self.assertFalse(router._matches(trigger, event))

    def test_global_variable_specific_triggers_enforce_event_scope_and_operation(self):
        router = NativeActionTriggerRouter()
        cases = (
            ("global.variable.created", "global", "created"),
            ("global.variable.updated", "global", "updated"),
            ("global.variable.deleted", "global", "deleted"),
            ("user.global.variable.updated", "user", "updated"),
        )
        for event_type, scope, operation in cases:
            trigger = {
                "type": event_type, "enabled": True, "config": {},
            }
            event = NormalizedEvent(
                provider="native", platform="native", event_type="global.variable.changed",
                channel_id=None, account_id=None, actor_id=None,
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"variable-{event_type}",
                data={"name": "viewer.score", "scope": scope,
                      "operation": operation, "persisted": False,
                      **({"user_identity": {"platform": "twitch", "actor_id": "123"}}
                         if scope == "user" else {})},
            )
            with self.subTest(event_type=event_type):
                self.assertTrue(router._matches(trigger, event))

    def test_user_global_variable_triggers_require_complete_valid_user_identity(self):
        router = NativeActionTriggerRouter()
        trigger = {
            "type": "user.global.variable.updated", "enabled": True, "config": {},
        }
        base = {
            "name": "viewer.score", "scope": "user",
            "operation": "updated", "persisted": True,
        }
        valid_identity = {"platform": "twitch", "actor_id": "123"}
        for identity in (
            None, {}, {"platform": "twitch"}, {"actor_id": "123"},
            {"platform": "", "actor_id": "123"},
            {"platform": "twitch\n", "actor_id": "123"},
            {"platform": "twitch", "actor_id": ""},
            {"platform": "twitch", "actor_id": 123},
            {"platform": True, "actor_id": "123"},
            {"platform": "x" * 65, "actor_id": "123"},
            {"platform": "twitch", "actor_id": "x" * 257},
        ):
            event = NormalizedEvent(
                provider="native", platform="native", event_type="global.variable.changed",
                channel_id=None, account_id=None, actor_id=None,
                occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"bad-user-variable-{len(str(identity))}",
                data={**base, "user_identity": identity},
            )
            with self.subTest(identity=identity):
                self.assertFalse(router._matches(trigger, event))
        valid_event = NormalizedEvent(
            provider="native", platform="native", event_type="global.variable.changed",
            channel_id=None, account_id=None, actor_id=None,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="valid-user-variable-identity",
            data={**base, "user_identity": valid_identity},
        )
        self.assertTrue(router._matches(trigger, valid_event))

    def test_non_twitch_event_also_gets_provider_neutral_metadata(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="custom", platform="custom", event_type="custom.event",
            channel_id=None, account_id=None, actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="custom-meta-1",
            data={"event_name": "sample"},
        )
        matches = router.route(event, [action("custom-action", "custom.event", config={"event_name": "sample"})])
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["event_meta"]["event_type"], "custom.event")
        self.assertEqual(arguments["event"]["meta"]["provider"], "custom")


class NativeShoutoutViewerRangeTests(unittest.TestCase):
    def test_shoutout_viewer_range_includes_boundaries_and_rejects_outside(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="123",
            account_id="123", actor_id="789",
            occurred_at="2026-12-27T00:00:00Z",
            delivery_id="shoutout-viewer-range",
            data={
                "broadcaster_user_id": "123", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "moderator_user_id": "789", "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator",
                "to_broadcaster_user_id": "456", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "started_at": "2026-12-27T00:00:00Z", "viewer_count": 50,
            },
        )
        self.assertEqual(len(router.route(event, [action(
            "inclusive", "channel.shoutout",
            config={"minimum_viewers": 50, "maximum_viewers": 50},
        )])), 1)
        self.assertEqual(router.route(event, [
            action("below", "channel.shoutout", config={"minimum_viewers": 51}),
            action("above", "channel.shoutout", config={"maximum_viewers": 49}),
        ]), [])

    def test_shoutout_viewer_range_rejects_invalid_and_reversed_bounds(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="123",
            account_id="123", actor_id="789",
            occurred_at="2026-12-27T00:00:00Z",
            delivery_id="shoutout-viewer-range-invalid",
            data={
                "broadcaster_user_id": "123", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "moderator_user_id": "789", "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator",
                "to_broadcaster_user_id": "456", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "started_at": "2026-12-27T00:00:00Z", "viewer_count": 50,
            },
        )
        for config in (
            {"maximum_viewers": -1},
            {"maximum_viewers": True},
            {"minimum_viewers": 60, "maximum_viewers": 40},
        ):
            with self.subTest(config=config):
                self.assertEqual(router.route(event, [
                    action("invalid", "channel.shoutout", config=config)
                ]), [])


class TwitchHypeTrainMaximumThresholdTests(unittest.TestCase):
    def test_hype_train_level_and_total_ranges_include_boundaries(self):
        trigger = {"type": "channel.hype_train", "config": {
            "minimum_level": 3, "maximum_level": 3,
            "minimum_total": 150, "maximum_total": 150,
        }}
        event = hype_train_event(delivery_id="hype-train-threshold-boundary",
            data={"level": 3, "total": 150}, channel_id="100")
        self.assertTrue(matches_trigger(trigger, event))

    def test_hype_train_rejects_values_above_maximum_thresholds(self):
        event = hype_train_event(delivery_id="hype-train-threshold-over",
            data={"level": 4, "total": 151}, channel_id="100")
        for config in ({"maximum_level": 3}, {"maximum_total": 150}):
            with self.subTest(config=config):
                self.assertFalse(matches_trigger({"type": "channel.hype_train",
                    "config": config}, event))

    def test_hype_train_rejects_invalid_or_reversed_ranges(self):
        event = hype_train_event(delivery_id="hype-train-invalid-threshold",
            data={"level": 3, "total": 150}, channel_id="100")
        for config in (
            {"maximum_level": True}, {"maximum_total": -1},
            {"minimum_level": 4, "maximum_level": 2},
            {"minimum_total": 200, "maximum_total": 100},
        ):
            with self.subTest(config=config):
                self.assertFalse(matches_trigger({"type": "channel.hype_train",
                    "config": config}, event))


class TwitchPollMaximumVoteFilterTests(unittest.TestCase):
    def test_total_vote_range_is_inclusive_and_rejects_outside_values(self):
        router = NativeActionTriggerRouter()
        def make_event(total, delivery):
            return poll_event(delivery_id=delivery, channel_id="100",
                event_type="channel.poll.progress", data={
                    "total_votes": total,
                    "choices": [
                        {"id": "yes", "title": "Yes", "votes": total,
                         "channel_points_votes": 0, "bits_votes": 0},
                        {"id": "no", "title": "No", "votes": 0,
                         "channel_points_votes": 0, "bits_votes": 0},
                    ],
                })
        config = {"minimum_votes": 5, "maximum_votes": 10}
        for total in (5, 10):
            self.assertEqual(len(router.route(make_event(total, f"poll-range-{total}"),
                [action("range", "channel.poll", config=config)])), 1)
        for total in (4, 11):
            self.assertEqual(router.route(make_event(total, f"poll-outside-{total}"),
                [action("range", "channel.poll", config=config)]), [])

    def test_choice_vote_range_and_invalid_configuration(self):
        router = NativeActionTriggerRouter()
        event = poll_event(delivery_id="poll-choice-range", channel_id="100",
            event_type="channel.poll.progress", data={
                "total_votes": 8,
                "choices": [
                    {"id": "yes", "title": "Yes", "votes": 8,
                     "channel_points_votes": 0, "bits_votes": 0},
                    {"id": "no", "title": "No", "votes": 0,
                     "channel_points_votes": 0, "bits_votes": 0},
                ],
            })
        self.assertEqual(len(router.route(event, [action("choice", "channel.poll",
            config={"choice_id": "yes", "minimum_choice_votes": 5,
                    "maximum_choice_votes": 8})])), 1)
        for config in ({"maximum_choice_votes": True},
                       {"minimum_choice_votes": -1},
                       {"minimum_choice_votes": 9, "maximum_choice_votes": 4},
                       {"maximum_choice_votes": 7, "choice_id": "yes"}):
            self.assertEqual(router.route(event, [action("invalid", "channel.poll",
                config=config)]), [])
        for config in ({"minimum_votes": True}, {"maximum_votes": -1},
                       {"minimum_votes": 9, "maximum_votes": 4}):
            self.assertEqual(router.route(event, [action("invalid-total", "channel.poll",
                config=config)]), [])


class TwitchPredictionMaximumThresholdTests(unittest.TestCase):
    def test_outcome_point_and_user_ranges_are_inclusive(self):
        router = NativeActionTriggerRouter()
        event = prediction_event(delivery_id="prediction-max-thresholds",
            channel_id="100", event_type="channel.prediction.progress",
            data={"outcomes": [
                {"id": "yes", "title": "Yes", "color": "BLUE", "channel_points": 50, "users": 5},
                {"id": "no", "title": "No", "color": "PINK", "channel_points": 20, "users": 2}]})
        config={"outcome_id":"yes","minimum_outcome_points":40,
                "maximum_outcome_points":50,"minimum_outcome_users":4,
                "maximum_outcome_users":5}
        self.assertEqual(len(router.route(event,[action("match","channel.prediction",config=config)])),1)
        for key,value in (("maximum_outcome_points",49),("maximum_outcome_users",4)):
            altered=dict(config);altered[key]=value
            self.assertEqual(router.route(event,[action("reject","channel.prediction",config=altered)]),[])

    def test_aggregate_maximum_thresholds_and_reversed_ranges_fail_closed(self):
        router = NativeActionTriggerRouter()
        event = prediction_event(delivery_id="prediction-aggregate-max",
            channel_id="100", event_type="channel.prediction.progress",
            data={"outcomes":[
                {"id":"yes","title":"Yes","color":"BLUE","channel_points":50,"users":5},
                {"id":"no","title":"No","color":"PINK","channel_points":20,"users":2}]})
        self.assertEqual(len(router.route(event,[action("match","channel.prediction",
            config={"maximum_points":50,"maximum_users":5})])),1)
        for config in ({"maximum_points":49},{"maximum_users":4},
                       {"minimum_points":51,"maximum_points":50},
                       {"minimum_users":6,"maximum_users":5},
                       {"maximum_outcome_points":True},
                       {"minimum_outcome_users":6,"maximum_outcome_users":5}):
            self.assertEqual(router.route(event,[action("reject","channel.prediction",config=config)]),[])


class TwitchGoalMaximumThresholdTests(unittest.TestCase):
    def make_event(self, current, target, delivery):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.goal.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery,
            data={"broadcaster_user_id":"100","id":"goal-1","type":"follower",
                  "description":"Follower goal","current_amount":current,"target_amount":target,
                  "started_at":"2026-12-27T11:00:00Z"})

    def test_amount_range_is_inclusive_and_rejects_outside(self):
        router=NativeActionTriggerRouter()
        config={"minimum_amount":40,"maximum_amount":60}
        for amount in (40,60):
            self.assertEqual(len(router.route(self.make_event(amount,100,f"goal-amount-{amount}"),
                [action("match","channel.goal",config=config)])),1)
        for amount in (39,61):
            self.assertEqual(router.route(self.make_event(amount,100,f"goal-amount-{amount}"),
                [action("reject","channel.goal",config=config)]),[])

    def test_progress_range_and_invalid_ranges(self):
        router=NativeActionTriggerRouter()
        config={"minimum_progress_percent":40,"maximum_progress_percent":60}
        self.assertEqual(len(router.route(self.make_event(50,100,"goal-progress-boundary"),
            [action("match","channel.goal",config=config)])),1)
        for current,delivery in ((39,"goal-progress-low"),(61,"goal-progress-high")):
            self.assertEqual(router.route(self.make_event(current,100,delivery),
                [action("reject","channel.goal",config=config)]),[])
        for invalid in ({"minimum_amount":61,"maximum_amount":60},
                        {"minimum_progress_percent":61,"maximum_progress_percent":60},
                        {"maximum_amount":True},{"maximum_progress_percent":101}):
            self.assertEqual(router.route(self.make_event(50,100,"goal-invalid-"+str(len(invalid))+str(list(invalid))),
                [action("invalid","channel.goal",config=invalid)]),[])


class TwitchCharityMaximumAmountTests(unittest.TestCase):
    def test_donation_amount_range_is_inclusive(self):
        router=NativeActionTriggerRouter()
        def event(value,delivery):
            return NormalizedEvent(provider="twitch",platform="twitch",
                event_type="channel.charity_campaign.donate",channel_id="100",
                account_id="100",actor_id="200",occurred_at="2026-12-27T12:00:00Z",
                delivery_id=delivery,data={"broadcaster_user_id":"100","campaign_id":"campaign-1","user_id":"200",
                    "amount":{"value":value,"currency":"USD"}})
        config={"minimum_amount":5,"maximum_amount":10,"currency":"USD"}
        for amount in (5,10):
            self.assertEqual(len(router.route(event(amount,f"charity-donation-{amount}"),
                [action("match","channel.charity",config=config)])),1)
        for amount in (4,11):
            self.assertEqual(router.route(event(amount,f"charity-donation-{amount}"),
                [action("reject","channel.charity",config=config)]),[])

    def test_maximum_and_reversed_charity_amount_filters(self):
        router=NativeActionTriggerRouter()
        event=NormalizedEvent(provider="twitch",platform="twitch",
            event_type="channel.charity_campaign.progress",channel_id="100",
            account_id="100",actor_id=None,occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-campaign-max",
            data={"broadcaster_user_id":"100","id":"campaign-1","current_amount":{"value":50,"currency":"USD"}})
        self.assertEqual(len(router.route(event,[action("match","channel.charity",
            config={"maximum_amount":50})])),1)
        for config in ({"maximum_amount":49},{"minimum_amount":60,"maximum_amount":50},
                       {"maximum_amount":True}):
            self.assertEqual(router.route(event,[action("reject","channel.charity",config=config)]),[])


class TwitchRaidChannelDisplayNameFilterTests(unittest.TestCase):
    def make_event(self, delivery="raid-display-name"):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.raid", channel_id="200", account_id="200",
            actor_id="100", occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery, data={"source_channel_id":"100",
                "source_channel_login":"source_login", "source_channel_name":"Source Name",
                "target_channel_id":"200", "target_channel_login":"target_login",
                "target_channel_name":"Target Name", "viewers":25})

    def test_source_and_target_display_names_match_case_insensitively(self):
        router=NativeActionTriggerRouter()
        configs = ({"source_channel_name":"source name"},
                   {"target_channel_name":"TARGET NAME"},
                   {"source_channel_name":"SOURCE NAME","target_channel_name":"target name"})
        for index, config in enumerate(configs):
            # The router intentionally deduplicates delivery IDs. Each
            # independent matching assertion must represent a distinct
            # EventSub delivery rather than replaying the same event.
            self.assertEqual(len(router.route(self.make_event(
                delivery=f"raid-display-name-match-{index}"),
                [action("match","channel.raid",config=config)])),1)

    def test_display_name_filters_reject_mismatch_missing_and_invalid_values(self):
        router=NativeActionTriggerRouter()
        configs = ({"source_channel_name":"Other"},
                   {"target_channel_name":"Other"},
                   {"source_channel_name":""},
                   {"target_channel_name":None},
                   {"source_channel_name":"x"*101})
        for index, config in enumerate(configs):
            self.assertEqual(router.route(self.make_event(
                delivery=f"raid-display-name-reject-{index}"),
                [action("reject","channel.raid",config=config)]),[])
        missing=NormalizedEvent(provider="twitch",platform="twitch",event_type="channel.raid",
            channel_id="200",account_id="200",actor_id="100",occurred_at="2026-12-27T12:00:00Z",
            delivery_id="raid-display-name-missing",data={"source_channel_id":"100",
            "source_channel_login":"source_login","target_channel_id":"200",
            "target_channel_login":"target_login","viewers":25})
        self.assertEqual(router.route(missing,[action("reject","channel.raid",
            config={"source_channel_name":"Source Name"})]),[])


class TwitchModeratorDisplayNameParityTests(unittest.TestCase):
    def test_ban_trigger_can_filter_moderator_display_name(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.ban", channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-27T12:00:00Z", delivery_id="ban-mod-name",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "target", "user_name": "Target",
                  "moderator_user_id": "300", "moderator_user_login": "mod",
                  "moderator_user_name": "Moderator Display",
                  "banned_at": "2026-12-27T12:00:00Z", "is_permanent": True})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match", "channel.ban",
            config={"moderator_user_name": "moderator display"})])), 1)
        self.assertEqual(router.route(event, [action("miss", "channel.ban",
            config={"moderator_user_name": "Other"})]), [])

    def test_shoutout_can_filter_moderator_display_name(self):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="100", account_id="100",
            actor_id="300", occurred_at="2026-12-27T12:00:00Z", delivery_id="shoutout-mod-name",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer", "to_broadcaster_user_id": "200",
                  "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target",
                  "moderator_user_id": "300", "moderator_user_login": "mod",
                  "moderator_user_name": "Moderator Display", "viewer_count": 10,
                  "started_at": "2026-12-27T12:00:00Z"})
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [action("match", "channel.shoutout",
            config={"moderator_user_name": "moderator display"})])), 1)
        self.assertEqual(router.route(event, [action("miss", "channel.shoutout",
            config={"moderator_user_name": "Other"})]), [])


class TwitchFollowTimestampParityTests(unittest.TestCase):
    def make_event(self, followed_at):
        return NormalizedEvent(provider="twitch",platform="twitch",event_type="channel.follow",
            channel_id="123",account_id="123",actor_id="456",
            occurred_at=followed_at,delivery_id=f"follow-time-{followed_at}",data={
                "broadcaster_user_id":"123","broadcaster_user_login":"broadcaster",
                "broadcaster_user_name":"Broadcaster","user_id":"456",
                "user_login":"follower","user_name":"Follower","followed_at":followed_at})

    def test_accepts_rfc3339_offset_and_utc_follow_timestamps(self):
        for timestamp in ("2026-12-27T00:00:00+02:00","2026-12-26T22:00:00Z"):
            # Each independent timestamp case needs its own delivery ledger;
            # production correctly suppresses repeated delivery IDs.
            router=NativeActionTriggerRouter()
            event=self.make_event(timestamp)
            self.assertEqual(len(router.route(event,[action("match","channel.follow")])),1)

    def test_rejects_missing_invalid_and_non_rfc3339_follow_timestamps(self):
        router=NativeActionTriggerRouter()
        for timestamp in (None,"2026-12-27T00:00:00","2026-13-40T00:00:00Z"):
            event=self.make_event(timestamp)
            if timestamp is None:
                payload = dict(event.data)
                payload.pop("followed_at")
                event = replace(event, data=payload)
            self.assertEqual(router.route(event,[action("reject","channel.follow")]),[])


class TwitchShoutoutTimestampParityTests(unittest.TestCase):
    def make_event(self, *, started_at="2026-12-27T00:00:00+02:00",
                   cooldown_ends_at=None, include_cooldown=False,
                   cooldown_field="cooldown_ends_at", delivery_id="shoutout-time"):
        data={"broadcaster_user_id":"123","broadcaster_user_login":"broadcaster",
            "broadcaster_user_name":"Broadcaster","viewer_count":12,
            "moderator_user_id":"300","moderator_user_login":"mod",
            "moderator_user_name":"Moderator","to_broadcaster_user_id":"456",
            "to_broadcaster_user_login":"targetchannel","to_broadcaster_user_name":"Target"}
        if started_at is not None:
            data["started_at"]=started_at
        if include_cooldown:
            data[cooldown_field]=cooldown_ends_at
        return NormalizedEvent(provider="twitch",platform="twitch",
            event_type="channel.shoutout.create",channel_id="123",account_id="123",
            actor_id="300",occurred_at=started_at,delivery_id=delivery_id,
            data=data)

    def test_accepts_offset_timestamp_and_null_optional_cooldown(self):
        router=NativeActionTriggerRouter()
        event=self.make_event(include_cooldown=True)
        self.assertEqual(len(router.route(event,[action("match","channel.shoutout")])),1)

    def test_requires_start_timestamp_and_validates_cooldown_chronology(self):
        invalid_events = (
            self.make_event(started_at=None, delivery_id="missing-start"),
            self.make_event(cooldown_ends_at="2026-12-26T21:59:59Z",
                            include_cooldown=True, delivery_id="early-global-cooldown"),
            self.make_event(cooldown_ends_at="not-a-timestamp",
                            include_cooldown=True, delivery_id="invalid-global-cooldown"),
            self.make_event(cooldown_ends_at="2026-12-26T21:59:59Z",
                            include_cooldown=True, cooldown_field="target_cooldown_ends_at",
                            delivery_id="early-target-cooldown"),
            self.make_event(cooldown_ends_at="not-a-timestamp",
                            include_cooldown=True, cooldown_field="target_cooldown_ends_at",
                            delivery_id="invalid-target-cooldown"),
        )
        for event in invalid_events:
            # Keep each malformed payload independent so duplicate-delivery
            # suppression cannot make a later assertion pass accidentally.
            router=NativeActionTriggerRouter()
            self.assertEqual(router.route(event,[action("reject","channel.shoutout")]),[])


class TwitchShoutoutRequiredPayloadParityTests(unittest.TestCase):
    def _event(self, event_type, data):
        actor_id = (data.get("moderator_user_id") if event_type == "channel.shoutout.create"
                    else data.get("from_broadcaster_user_id"))
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event_type, channel_id="123", account_id="123",
            actor_id=actor_id, occurred_at="2026-12-27T00:00:00Z",
            delivery_id="shoutout-required-fields", data=data)

    def test_create_requires_moderator_target_and_started_at_fields(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        complete = {
            "broadcaster_user_id": "123", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "viewer_count": 12,
            "moderator_user_id": "789", "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator", "to_broadcaster_user_id": "456",
            "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target",
            "started_at": "2026-12-27T00:00:00Z",
        }
        self.assertTrue(matches_trigger(trigger, self._event("channel.shoutout.create", complete)))
        for missing in ("moderator_user_id", "moderator_user_login", "moderator_user_name",
                        "to_broadcaster_user_login", "to_broadcaster_user_name", "started_at"):
            data = dict(complete)
            data.pop(missing)
            with self.subTest(missing=missing):
                self.assertFalse(matches_trigger(trigger, self._event("channel.shoutout.create", data)))

    def test_receive_requires_sender_details_and_started_at(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        complete = {
            "broadcaster_user_id": "123", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "viewer_count": 12,
            "from_broadcaster_user_id": "789", "from_broadcaster_user_login": "sender",
            "from_broadcaster_user_name": "Sender", "started_at": "2026-12-27T00:00:00Z",
        }
        self.assertTrue(matches_trigger(trigger, self._event("channel.shoutout.receive", complete)))
        mismatched_actor = replace(
            self._event("channel.shoutout.receive", complete), actor_id="456")
        self.assertFalse(matches_trigger(trigger, mismatched_actor))
        for missing in ("from_broadcaster_user_login", "from_broadcaster_user_name", "started_at"):
            data = dict(complete)
            data.pop(missing)
            with self.subTest(missing=missing):
                self.assertFalse(matches_trigger(trigger, self._event("channel.shoutout.receive", data)))

    def test_shoutout_rejects_fields_from_opposite_direction(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        create = {
            "broadcaster_user_id": "123", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "viewer_count": 12,
            "moderator_user_id": "789", "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator", "to_broadcaster_user_id": "456",
            "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target",
            "started_at": "2026-12-27T00:00:00Z",
            "from_broadcaster_user_id": "789",
        }
        self.assertFalse(matches_trigger(trigger, self._event("channel.shoutout.create", create)))


class TwitchShoutoutDisplayNameFilterTests(unittest.TestCase):
    def make_event(self, event_type="channel.shoutout.create", delivery=None):
        if delivery is None:
            delivery = f"shoutout-display-name-{event_type.rsplit('.', 1)[-1]}"
        data={"broadcaster_user_id":"123","broadcaster_user_login":"broadcaster",
            "broadcaster_user_name":"Broadcaster","viewer_count":12,
            "started_at":"2026-12-27T00:00:00Z"}
        if event_type.endswith("create"):
            data.update({"moderator_user_id":"300","moderator_user_login":"moderator",
                "moderator_user_name":"Moderator","to_broadcaster_user_id":"456",
                "to_broadcaster_user_login":"targetchannel","to_broadcaster_user_name":"Target Channel"})
            actor_id = "300"
        else:
            data.update({"from_broadcaster_user_id":"789","from_broadcaster_user_login":"sourcechannel",
                "from_broadcaster_user_name":"Source Channel"})
            actor_id = "789"
        return NormalizedEvent(provider="twitch",platform="twitch",event_type=event_type,
            channel_id="123",account_id="123",actor_id=actor_id,occurred_at="2026-12-27T00:00:00Z",
            delivery_id=delivery,data=data)

    def test_create_and_receive_display_names_match_case_insensitively(self):
        router=NativeActionTriggerRouter()
        for event,config in ((self.make_event(),{"to_broadcaster_user_name":"target channel"}),
                (self.make_event("channel.shoutout.receive"),{"from_broadcaster_user_name":"SOURCE CHANNEL"})):
            self.assertEqual(len(router.route(event,[action("match","channel.shoutout",config=config)])),1)

    def test_display_name_filters_reject_mismatch_missing_and_invalid_values(self):
        router=NativeActionTriggerRouter()
        event=self.make_event()
        for config in ({"to_broadcaster_user_name":"Different"},
                {"to_broadcaster_user_name":""},{"from_broadcaster_user_name":None},
                {"to_broadcaster_user_name":"x"*101}):
            self.assertEqual(router.route(event,[action("reject","channel.shoutout",config=config)]),[])
        missing=self.make_event()
        payload = dict(missing.data)
        payload.pop("to_broadcaster_user_name")
        missing = replace(missing, data=payload)
        self.assertEqual(router.route(missing,[action("reject","channel.shoutout",
            config={"to_broadcaster_user_name":"Target Channel"})]),[])


class TwitchCheerIdentityParityTests(unittest.TestCase):
    def make_event(self, *, anonymous=False, **overrides):
        data={"broadcaster_user_id":"100","broadcaster_user_login":"broadcaster",
            "broadcaster_user_name":"Broadcaster","bits":250,"message":"cheers",
            "is_anonymous":anonymous,"user_id":None if anonymous else "200",
            "user_login":None if anonymous else "cheerer",
            "user_name":None if anonymous else "Cheerer"}
        data.update(overrides)
        return NormalizedEvent(provider="twitch",platform="twitch",event_type="channel.cheer",
            channel_id="100",account_id="100",actor_id=None if anonymous else "200",
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id=f"cheer-identity-{'anonymous' if anonymous else 'identified'}",data=data)

    def test_accepts_anonymous_and_identified_cheers_with_exact_identity_shape(self):
        router=NativeActionTriggerRouter()
        for event in (self.make_event(anonymous=True),self.make_event()):
            self.assertEqual(len(router.route(event,[action("match","channel.cheer")])),1)

    def test_rejects_actor_and_account_identity_mismatches(self):
        router=NativeActionTriggerRouter()
        for event in (self.make_event(anonymous=False, actor_id_override=True),
                      self.make_event(anonymous=True, actor_id_override=True)):
            wrong_actor = "200" if event.data["is_anonymous"] else "201"
            event = replace(event, actor_id=wrong_actor)
            self.assertEqual(router.route(event,[action("reject","channel.cheer")]),[])
        mismatched=replace(self.make_event(), account_id="101")
        self.assertEqual(router.route(mismatched,[action("reject","channel.cheer")]),[])

    def test_rejects_missing_anonymity_flag_and_inconsistent_identity(self):
        router=NativeActionTriggerRouter()
        missing_flag = self.make_event()
        missing_payload = dict(missing_flag.data)
        missing_payload.pop("is_anonymous")
        missing_flag = replace(missing_flag, data=missing_payload)
        for event in (missing_flag,
                self.make_event(anonymous=True,user_id="200"),
                self.make_event(anonymous=False,user_login=None),
                self.make_event(anonymous=False,user_name=None)):
            self.assertEqual(router.route(event,[action("reject","channel.cheer")]),[])


class TwitchCheerDisplayNameFilterTests(unittest.TestCase):
    def test_cheerer_display_name_filter_matches_case_insensitively(self):
        event=NormalizedEvent(provider="twitch",platform="twitch",event_type="channel.cheer",
            channel_id="100",account_id="100",actor_id="200",occurred_at="2026-12-27T12:00:00Z",
            delivery_id="cheer-display-name",data={"broadcaster_user_id":"100",
            "user_id":"200","user_login":"cheerer","user_name":"Some Cheerer", "is_anonymous":False,
            "bits":250,"message":"cheers"})
        router=NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event,[action("match","channel.cheer",
            config={"user_name":"some cheerer"})])),1)
        for config in ({"user_name":"Other"},{"user_name":""},{"user_name":None},
                       {"user_name":"x"*101}):
            self.assertEqual(router.route(event,[action("reject","channel.cheer",config=config)]),[])
        missing_payload = dict(event.data)
        missing_payload.pop("user_name")
        missing_event = replace(event, data=missing_payload)
        self.assertEqual(router.route(missing_event,[action("missing","channel.cheer",
            config={"user_name":"Some Cheerer"})]),[])


class TwitchCharityAmountPrecisionRuntimeTests(unittest.TestCase):
    def make_event(self, *, current_decimals=2, target_decimals=2, delivery="charity-precision"):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.progress", channel_id="100",
            account_id="100", actor_id=None, occurred_at="2026-12-27T12:00:00Z",
            delivery_id=delivery, data={"broadcaster_user_id":"100","campaign_id":"campaign-123",
                "current_amount":{"value":2500,"decimal_places":current_decimals,"currency":"USD"},
                "target_amount":{"value":10000,"decimal_places":target_decimals,"currency":"USD"}})

    def test_campaign_amount_precision_must_be_valid_and_consistent(self):
        router=NativeActionTriggerRouter()
        valid=self.make_event()
        self.assertEqual(len(router.route(valid,[action("valid","channel.charity")])),1)
        for current_decimals,target_decimals in ((True,2),(5,2),(2,-1),(2,True),(2,3)):
            with self.subTest(current=current_decimals,target=target_decimals):
                event=self.make_event(current_decimals=current_decimals,
                    target_decimals=target_decimals,
                    delivery=f"charity-precision-{current_decimals}-{target_decimals}")
                self.assertEqual(router.route(event,[action("reject","channel.charity")]),[])

    def test_donation_amount_precision_rejects_boolean_and_out_of_range(self):
        router=NativeActionTriggerRouter()
        for decimals in (True,-1,5):
            event=NormalizedEvent(provider="twitch",platform="twitch",
                event_type="channel.charity_campaign.donate",channel_id="100",
                account_id="100",actor_id="200",occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"charity-donation-precision-{decimals}",
                data={"broadcaster_user_id":"100","user_id":"200",
                    "amount":{"value":500,"decimal_places":decimals,"currency":"USD"}})
            self.assertEqual(router.route(event,[action("reject","channel.charity")]),[])


class TwitchCharityCampaignIdentityRouterTests(unittest.TestCase):
    def test_campaign_id_filter_matches_only_selected_campaign(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(actor_id=None, provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.progress", channel_id="100",
            account_id="100", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-campaign-filter", data={
                "broadcaster_user_id": "100", "id": "campaign-123",
                "charity_name": "Example Charity", "started_at": "2026-12-27T11:00:00Z",
                "current_amount": {"value": 500, "decimal_places": 2, "currency": "USD"},
                "target_amount": {"value": 1000, "decimal_places": 2, "currency": "USD"}})
        selected = action("selected", "channel.charity")
        selected["triggers"][0]["config"] = {"campaign_id": "campaign-123"}
        other = action("other", "channel.charity")
        other["triggers"][0]["config"] = {"campaign_id": "campaign-456"}
        self.assertEqual([item[0] for item in router.route(event, [selected, other])], ["selected"])


class TwitchCharityEventIdentityConsistencyTests(unittest.TestCase):
    def test_campaign_id_aliases_must_agree_when_both_are_present(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(actor_id=None, provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.progress", channel_id="100",
            account_id="100", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-id-alias-mismatch", data={
                "broadcaster_user_id": "100", "id": "campaign-1",
                "campaign_id": "campaign-2",
                "current_amount": {"value": 10, "decimal_places": 2, "currency": "USD"},
                "target_amount": {"value": 100, "decimal_places": 2, "currency": "USD"}})
        self.assertEqual(router.route(event, [action("reject", "channel.charity")]), [])

    def test_donation_actor_must_match_donor_identity(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.donate", channel_id="100",
            account_id="100", actor_id="201", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-donor-actor-mismatch", data={
                "broadcaster_user_id": "100", "campaign_id": "campaign-1",
                "user_id": "200", "amount": {"value": 500, "decimal_places": 2, "currency": "USD"}})
        self.assertEqual(router.route(event, [action("reject", "channel.charity")]), [])

class TwitchCharityCampaignStartAmountTests(unittest.TestCase):
    def test_campaign_start_uses_target_amount_for_amount_filters(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(actor_id=None, provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.start", channel_id="100",
            account_id="100", occurred_at="2026-12-27T12:00:00Z",
            delivery_id="charity-start-target-amount", data={
                "broadcaster_user_id": "100", "id": "campaign-1",
                "charity_name": "Example Charity",
                "target_amount": {"value": 5000, "decimal_places": 2, "currency": "USD"}})
        self.assertEqual(len(router.route(event, [action("match", "channel.charity",
            config={"minimum_amount": 5000, "maximum_amount": 5000})])), 1)

class TwitchCharityDonationIdentityRegressionTests(unittest.TestCase):
    def test_donation_id_is_not_mistaken_for_campaign_id(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.donate", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-28T12:00:00Z",
            delivery_id="charity-donation-distinct-identities",
            data={
                "broadcaster_user_id": "100",
                "id": "donation-456",
                "campaign_id": "campaign-123",
                "user_id": "200",
                "user_login": "donor",
                "user_name": "Donor",
                "charity_name": "Example Charity",
                "amount": {"value": 500, "decimal_places": 2, "currency": "USD"},
            })
        matched = router.route(event, [action("donation", "channel.charity",
            config={"event_types": ["donate"], "campaign_id": "campaign-123"})])
        self.assertEqual(len(matched), 1)

    def test_donation_requires_explicit_campaign_id(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.charity_campaign.donate", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-28T12:00:00Z",
            delivery_id="charity-donation-missing-campaign",
            data={
                "broadcaster_user_id": "100",
                "id": "donation-456",
                "user_id": "200",
                "user_login": "donor",
                "user_name": "Donor",
                "charity_name": "Example Charity",
                "amount": {"value": 500, "decimal_places": 2, "currency": "USD"},
            })
        self.assertEqual(router.route(event, [action("reject", "channel.charity")]), [])

class TwitchCommunityGiftParticipantRoleTests(unittest.TestCase):
    def test_community_gift_gifter_is_not_misidentified_as_recipient(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.community_gift",
            channel_id="100", account_id="100", actor_id="700",
            occurred_at="2026-12-28T13:00:00Z",
            delivery_id="community-gift-participant-roles",
            data={
                "broadcaster_user_id": "100",
                "user_id": "700",
                "user_login": "gifter_login",
                "user_name": "Gifter Name",
                "tier": "1000",
                "total": 5,
                "is_gift": True,
            },
        )
        self.assertTrue(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"gifter_user_id": "700",
                       "gifter_user_login": "gifter_login"},
        }, event))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"recipient_user_id": "700"},
        }, event))
        self.assertFalse(router._matches({
            "type": "channel.subscription", "enabled": True,
            "config": {"subscriber_user_id": "700"},
        }, event))


class TwitchPayItForwardNotificationTests(unittest.TestCase):
    def test_dedicated_pay_it_forward_trigger_matches_native_notice_types(self):
        router = NativeActionTriggerRouter()
        for index, notice_type in enumerate(("community_pay_it_forward", "shared_chat_pay_it_forward")):
            event = NormalizedEvent(actor_id=None, provider="twitch", platform="twitch",
                event_type="channel.chat.notification", channel_id="100",
                account_id="100", occurred_at="2026-12-28T14:00:00Z",
                delivery_id=f"pay-it-forward-{index}",
                data={"notice_type": notice_type, "chatter_user_id": "200"})
            self.assertTrue(router._matches({
                "type": "channel.subscription.pay_it_forward", "enabled": True,
                "config": {}}, event))
            self.assertTrue(router._matches({
                "type": "channel.chat.notification", "enabled": True,
                "config": {"notice_types": [notice_type]}}, event))

    def test_subscription_notice_does_not_match_pay_it_forward_trigger(self):
        router = NativeActionTriggerRouter()
        event = NormalizedEvent(actor_id=None, provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", occurred_at="2026-12-28T14:00:00Z",
            delivery_id="not-pay-it-forward", data={"notice_type": "sub"})
        self.assertFalse(router._matches({
            "type": "channel.subscription.pay_it_forward", "enabled": True,
            "config": {}}, event))




class TwitchRaidAndUnraidActionVariableTests(unittest.TestCase):
    def test_raid_chat_notification_exposes_is_raid_and_raider_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-29T11:00:00Z", delivery_id="raid-notice-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "moderator", "chatter_user_name": "Moderator",
                "chatter_is_anonymous": False, "notice_type": "raid",
                "notice_data": {"raid": {
                    "user_id": "300", "user_login": "raider",
                    "user_name": "Raider", "viewer_count": 42,
                }},
                "system_message": "Raider is raiding!",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("raid-notice-vars", "channel.chat.notification",
                          config={"notice_types": ["raid"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertTrue(args["isRaid"])
        self.assertEqual(args["raidUserId"], "300")
        self.assertEqual(args["raidUserLogin"], "raider")
        self.assertEqual(args["raidUserName"], "Raider")
        self.assertEqual(args["viewers"], 42)
        self.assertNotIn("isUnraid", args)

    def test_chat_raid_notice_exposes_raider_target_and_shared_chat_context(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="200", account_id="200", actor_id="100",
            occurred_at="2026-12-28T15:00:00Z", delivery_id="chat-raid-vars",
            data={
                "from_broadcaster_user_id": "100",
                "from_broadcaster_user_login": "raider",
                "from_broadcaster_user_name": "Raider Display",
                "to_broadcaster_user_id": "200",
                "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target Display",
                "viewers": 37, "shared_chat": True,
                "raid_notice_type": "shared_chat_raid",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("raid-vars", "channel.raid")])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["userId"], "100")
        self.assertEqual(args["userName"], "raider")
        self.assertEqual(args["user"], "Raider Display")
        self.assertEqual(args["broadcastUserId"], "200")
        self.assertEqual(args["viewers"], 37)
        self.assertEqual(args["raidNoticeType"], "shared_chat_raid")
        self.assertTrue(args["isSharedChatRaid"])

    def test_unraid_notice_exposes_notice_semantics_without_inventing_raider(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T15:00:00Z", delivery_id="unraid-notice-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "moderator", "chatter_user_name": "Moderator",
                "chatter_is_anonymous": False, "notice_type": "unraid",
                "notice_data": {"unraid": {}},
                "system_message": "The raid has ended.",
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("unraid-vars", "channel.chat.notification",
                          config={"notice_types": ["unraid"]})])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["noticeType"], "unraid")
        self.assertTrue(args["isUnraid"])
        self.assertEqual(args["systemMessage"], "The raid has ended.")
        self.assertNotIn("raidUserId", args)
        self.assertNotIn("viewers", args)


class TwitchExtendedChatNoticeActionVariableTests(unittest.TestCase):
    def test_subscription_notice_types_expose_semantic_boolean_flags(self):
        cases = (
            ("sub_gift", "isGift"),
            ("community_sub_gift", "isCommunityGift"),
            ("shared_chat_sub_gift", "isGift"),
            ("shared_chat_community_sub_gift", "isCommunityGift"),
            ("gift_paid_upgrade", "isGiftUpgrade"),
            ("shared_chat_gift_paid_upgrade", "isGiftUpgrade"),
            ("prime_paid_upgrade", "isPrimeUpgrade"),
            ("shared_chat_prime_paid_upgrade", "isPrimeUpgrade"),
            ("resub", "isResubscription"),
            ("shared_chat_resub", "isResubscription"),
        )
        for notice_type, flag in cases:
            with self.subTest(notice_type=notice_type):
                args = self._route_notice(notice_type, {})
                self.assertIs(args[flag], True)
                other_flags = {
                    "isGift", "isCommunityGift", "isGiftUpgrade",
                    "isPrimeUpgrade", "isResubscription",
                } - {flag}
                for other_flag in other_flags:
                    self.assertNotIn(other_flag, args)

    def test_subscription_lifecycle_notices_expose_is_subscribed(self):
        notice_types = (
            "sub", "resub", "shared_chat_sub", "shared_chat_resub",
            "gift_paid_upgrade", "prime_paid_upgrade",
            "shared_chat_gift_paid_upgrade", "shared_chat_prime_paid_upgrade",
        )
        for notice_type in notice_types:
            with self.subTest(notice_type=notice_type):
                args = self._route_notice(notice_type, {})
                self.assertIs(args["isSubscribed"], True)

    def test_extended_notice_types_expose_semantic_boolean_flags(self):
        cases = (
            ("announcement", "isAnnouncement"),
            ("shared_chat_announcement", "isAnnouncement"),
            ("charity_donation", "isCharityDonation"),
            ("watch_streak", "isWatchStreak"),
            ("modiversary", "isModiversary"),
            ("shared_chat_modiversary", "isModiversary"),
            ("gifted_drops_summary", "isGiftedDropsSummary"),
            ("shared_chat_gifted_drops_summary", "isGiftedDropsSummary"),
            ("bits_badge_tier", "isBitsBadgeTier"),
        )
        for notice_type, flag in cases:
            with self.subTest(notice_type=notice_type):
                args = self._route_notice(notice_type, {})
                self.assertIs(args[flag], True)
                other_flags = {
                    "isAnnouncement", "isCharityDonation", "isWatchStreak",
                    "isModiversary", "isGiftedDropsSummary", "isBitsBadgeTier",
                } - {flag}
                for other_flag in other_flags:
                    self.assertNotIn(other_flag, args)

    def _route_notice(self, notice_type, payload):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T15:30:00Z",
            delivery_id=f"{notice_type}-notice-vars",
            data={
                "broadcaster_user_id": "100",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "chatter_user_id": "200",
                "chatter_user_login": "viewer",
                "chatter_user_name": "Viewer",
                "chatter_is_anonymous": False,
                "notice_type": notice_type,
                "notice_data": {notice_type: payload},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action(f"{notice_type}-vars", "channel.chat.notification",
                           config={"notice_types": [notice_type]})])
        self.assertEqual(len(matches), 1)
        return matches[0][1].arguments.snapshot()

    def test_watch_streak_exposes_streak_and_total(self):
        args = self._route_notice("watch_streak", {"streak": 7, "total": 42})
        self.assertEqual(args["watchStreak"], 7)
        self.assertEqual(args["watchStreakTotal"], 42)

    def test_modiversary_exposes_valid_user_and_months(self):
        args = self._route_notice("modiversary", {
            "user_id": "300", "user_login": "moderator",
            "user_name": "Moderator Display", "months": 24,
        })
        self.assertEqual(args["modiversaryUserId"], "300")
        self.assertEqual(args["modiversaryUserLogin"], "moderator")
        self.assertEqual(args["modiversaryUserName"], "Moderator Display")
        self.assertEqual(args["modiversaryMonths"], 24)

    def test_gifted_drops_summary_exposes_campaign_gifter_and_total(self):
        args = self._route_notice("gifted_drops_summary", {
            "campaign_id": "campaign-1", "total_drops": 12,
            "gifter_user_id": "300", "gifter_user_login": "gifter",
            "gifter_user_name": "Gift Giver",
        })
        self.assertEqual(args["giftedDropsCampaignId"], "campaign-1")
        self.assertEqual(args["giftedDropsTotal"], 12)
        self.assertEqual(args["giftedDropsGifterId"], "300")
        self.assertEqual(args["giftedDropsGifterLogin"], "gifter")
        self.assertEqual(args["giftedDropsGifterName"], "Gift Giver")

    def test_invalid_optional_counts_and_identity_are_not_projected(self):
        args = self._route_notice("gifted_drops_summary", {
            "campaign_id": "campaign-1", "total_drops": True,
            "gifter_user_id": "not-an-id", "gifter_user_login": "bad login",
            "gifter_user_name": "x" * 101,
        })
        self.assertNotIn("giftedDropsTotal", args)
        self.assertNotIn("giftedDropsGifterId", args)
        self.assertNotIn("giftedDropsGifterLogin", args)
        self.assertNotIn("giftedDropsGifterName", args)


class TwitchBitsBadgeTierActionVariableTests(unittest.TestCase):
    def test_bits_badge_tier_notice_exposes_valid_threshold(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T15:40:00Z", delivery_id="bits-badge-tier-vars",
            data={
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "chatter_is_anonymous": False, "notice_type": "bits_badge_tier",
                "notice_data": {"bits_badge_tier": {"tier": 10000}},
            },
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("bits-tier-vars", "channel.chat.notification",
                           config={"notice_types": ["bits_badge_tier"]})])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].arguments.lookup("bitsBadgeTier").value, 10000)

    def test_invalid_bits_badge_tier_is_omitted(self):
        event = NormalizedEvent(actor_id=None, 
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="100",
            account_id="100", occurred_at="2026-12-28T15:40:00Z",
            delivery_id="bits-badge-tier-invalid",
            data={"notice_type": "bits_badge_tier",
                  "notice_data": {"bits_badge_tier": {"tier": True}}},
        )
        matches = NativeActionTriggerRouter().route(
            event, [action("bits-tier-invalid", "channel.chat.notification")])
        self.assertEqual(len(matches), 1)
        self.assertNotIn("bitsBadgeTier", matches[0][1].arguments.snapshot())


class TwitchSubscriptionLifecycleWithoutTierTests(unittest.TestCase):
    def test_lifecycle_flags_do_not_depend_on_optional_tier_metadata(self):
        cases = (
            ("channel.subscribe", True, False, False),
            ("channel.subscription.message", True, False, False),
            ("channel.subscription.end", False, True, False),
            ("channel.subscription.gift_upgrade", True, False, True),
            ("channel.subscription.prime_upgrade", True, False, True),
        )
        for index, (event_type, subscribed, ended, upgraded) in enumerate(cases):
            with self.subTest(event_type=event_type):
                payload = {
                    "broadcaster_user_id": "100",
                    "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel",
                    "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
                }
                if event_type in {"channel.subscribe", "channel.subscription.end"}:
                    payload["is_gift"] = False
                if event_type == "channel.subscription.message":
                    payload.update({
                        "cumulative_months": 2, "duration_months": 1,
                        "streak_months": 1, "message": {"text": ""},
                    })
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-28T16:00:00Z",
                    delivery_id=f"subscription-no-tier-{index}", data=payload,
                )
                matches = NativeActionTriggerRouter().route(
                    event, [action("subscription-no-tier", "channel.subscription")])
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                self.assertEqual(args["isSubscribed"], subscribed)
                self.assertEqual(args.get("subscriptionEnded", False), ended)
                self.assertEqual(args.get("subscriptionUpgraded", False), upgraded)
                self.assertNotIn("monthsSubscribed", args)



class TwitchSubscriptionChatNoticeAliasTests(unittest.TestCase):
    def test_chat_notification_triggers_match_subscription_and_resubscription_events(self):
        cases = (
            ("channel.subscribe", "shared_chat_sub"),
            ("channel.subscription.message", "shared_chat_resub"),
        )
        for index, (event_type, notice_type) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-29T12:00:00Z",
                    delivery_id=f"shared-chat-notice-{index}",
                    data={
                        "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                        "broadcaster_user_name": "Channel",
                        "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
                        "tier": "1000", "is_gift": False,
                        "notice_type": notice_type, "notice_data": {},
                        "chatter_is_anonymous": False, "chatter_user_id": "300",
                        **({"cumulative_months": 2, "streak_months": 1,
                            "duration_months": 1, "message": {"text": ""}}
                           if event_type == "channel.subscription.message" else {}),
                    },
                )
                matches = NativeActionTriggerRouter().route(event, [
                    action("shared-chat-notice", "channel.chat.notification",
                           config={"notice_type": notice_type}),
                ])
                self.assertEqual(len(matches), 1)


class TwitchGenericSubscriptionEnvelopeTests(unittest.TestCase):
    def _route(self, subtype, extra=None, delivery_id="generic-subscription", config=None):
        data = {
            "event_type": subtype,
            "broadcaster_user_id": "100",
            "broadcaster_user_name": "Channel",
            "broadcaster_user_login": "channel",
            "user_id": "300",
            "user_name": "Viewer",
            "user_login": "viewer",
        }
        data.update(extra or {})
        if subtype == "channel.subscription.end":
            data.setdefault("is_gift", False)
        # Twitch anonymous community-gift batches explicitly null the user
        # identity fields. They must not carry a normalized actor identity.
        anonymous_gift = (
            subtype == "channel.subscription.community_gift"
            and data.get("is_anonymous") is True
        )
        if anonymous_gift:
            data.update({"user_id": None, "user_login": None, "user_name": None})
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription", channel_id="100",
            account_id="100", actor_id=None if anonymous_gift else "300",
            occurred_at="2026-12-28T16:30:00Z",
            delivery_id=delivery_id, data=data,
        )
        return NativeActionTriggerRouter().route(
            event, [action("generic-subscription", "channel.subscription", config=config or {})])

    def test_generic_envelope_projects_resubscription_lifecycle_and_message(self):
        matches = self._route(
            "channel.subscription.message",
            {"tier": "1000", "cumulative_months": 8, "streak_months": 4,
             "duration_months": 2, "message": {"text": "hello"}},
        )
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["subscriptionEventType"], "channel.subscription.message")
        self.assertTrue(args["isSubscribed"])
        self.assertTrue(args["isResubscription"])
        self.assertEqual(args["monthsSubscribed"], 8)
        self.assertEqual(args["monthStreak"], 4)
        self.assertEqual(args["message"], "hello")

    def test_generic_envelope_projects_community_gift_and_anonymous_identity(self):
        matches = self._route(
            "channel.subscription.community_gift",
            {"is_anonymous": True, "total": 5, "cumulative_total": 21,
             "tier": "1000"},
        )
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["subscriptionEventType"], "channel.subscription.community_gift")
        self.assertTrue(args["isGift"])
        self.assertTrue(args["isCommunityGift"])
        self.assertTrue(args["anonymous"])
        self.assertEqual(args["totalGifts"], 5)
        self.assertEqual(args["totalSubsGifted"], 21)
        self.assertEqual(self._route(
            "channel.subscription.message", config={"event_types": None}), [])
        self.assertNotIn("userId", args)
        self.assertNotIn("gifterId", args)

    def test_generic_envelope_end_and_upgrade_flags_follow_subtype(self):
        for index, subtype, expected in (
            (0, "channel.subscription.end", {"isSubscribed": False, "subscriptionEnded": True}),
            (1, "channel.subscription.gift_upgrade", {"isSubscribed": True, "subscriptionUpgraded": True}),
            (2, "channel.subscription.prime_upgrade", {"isSubscribed": True, "subscriptionUpgraded": True}),
        ):
            with self.subTest(subtype=subtype):
                matches = self._route(subtype, delivery_id=f"generic-lifecycle-{index}")
                self.assertEqual(len(matches), 1)
                args = matches[0][1].arguments.snapshot()
                self.assertEqual(args["subscriptionEventType"], subtype)
                for key, value in expected.items():
                    self.assertEqual(args[key], value)



class NativeTwitchChatCommandPayloadTests(unittest.TestCase):
    def test_command_trigger_reads_canonical_eventsub_message_field(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="native-command-message-field",
            data={"message": "!song play Daft Punk", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("native-command", "chat.command",
                   config={"command": "!song", "minimum_arguments": 2}),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["command"], "!song")
        self.assertEqual(arguments["arguments"], "play Daft Punk")
        self.assertEqual(arguments["argumentCount"], 3)

    def test_command_trigger_matches_twitch_viewer_identity_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="native-command-identity-filter",
            data={"message": "!song play", "user_id": "200",
                  "user_login": "Viewer_One", "user_name": "Viewer One"},
        )
        # Each route call models an independent delivery. Reuse of the same
        # delivery ID on one router is intentionally suppressed by exactly-once
        # admission and must not be used to test multiple filter configurations.
        for config in (
            {"command": "!song", "user_id": "200"},
            {"command": "!song", "user_login": "viewer_one"},
            {"command": "!song", "user_name": "viewer one"},
            {"command": "!song", "user_id": "200", "user_login": "VIEWER_ONE",
             "user_name": "VIEWER ONE"},
        ):
            with self.subTest(config=config):
                router = NativeActionTriggerRouter()
                self.assertEqual(len(router.route(event, [
                    action("identity-match", "chat.command", config=config),
                ])), 1)
        for config in (
            {"command": "!song", "user_id": "201"},
            {"command": "!song", "user_login": "someone_else"},
            {"command": "!song", "user_name": "Someone Else"},
        ):
            with self.subTest(config=config):
                router = NativeActionTriggerRouter()
                self.assertEqual(router.route(event, [
                    action("identity-miss", "chat.command", config=config),
                ]), [])

    def test_legacy_text_field_remains_supported(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="legacy-command-text-field",
            data={"text": "!song play"},
        )
        self.assertEqual(len(NativeActionTriggerRouter().route(event, [
            action("legacy-command", "chat.command", config={"command": "!song"}),
        ])), 1)

    def test_chat_message_length_filters_read_canonical_eventsub_message(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="native-chat-length-filter",
            data={"message": "hello from Twitch", "user_id": "200"},
        )
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [
            action("length-match", "chat.message",
                   config={"minimum_length": 10, "minimum_words": 3}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("length-miss", "chat.message",
                   config={"minimum_length": 100}),
        ]), [])

class NativeTwitchChatFilterContextTests(unittest.TestCase):
    def test_generic_message_text_filters_read_eventsub_message(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="native-chat-message-filter",
            data={"message": "hello native Twitch", "user_id": "200"},
        )
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(event, [
            action("contains", "chat.message",
                   config={"message_contains": "native Twitch"}),
        ])), 1)
        self.assertEqual(router.route(event, [
            action("not-contains", "chat.message",
                   config={"message_contains": "not present"}),
        ]), [])

    def test_command_context_is_built_from_eventsub_message(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z",
            delivery_id="native-command-context",
            data={"message": "!song play Daft Punk", "user_id": "200"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("command-context", "chat.command", config={"command": "!song"}),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["command"], "!song")
        self.assertEqual(arguments["arguments"], "play Daft Punk")
        self.assertEqual(arguments["argumentTokens"], ["play", "Daft", "Punk"])

class NativeTwitchEventSubToNativeActionPipelineTests(unittest.TestCase):
    def test_eventsub_chat_fragments_reach_native_action_trigger_context(self):
        from twitch_eventsub import normalize_chat_notification
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        fragments = [
            {"type": "text", "text": "hello "},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25"}},
            {"type": "mention", "text": "@viewer", "mention": {"user_id": "300"}},
        ]
        frame = {
            "metadata": {
                "message_id": "eventsub-delivery-1", "message_type": "notification",
                "subscription_type": "channel.chat.message",
                "subscription_version": "1",
                "message_timestamp": "2026-12-28T12:00:00Z",
            },
            "payload": {"event": {
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "200",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "message_id": "chat-message-1",
                "message_type": "power_ups_gigantified_emote",
                "message": {"text": "hello Kappa @viewer", "fragments": fragments},
                "first_message": True,
                "badges": [{"set_id": "subscriber", "id": "1", "info": "12"}],
                "cheer": {"bits": 100},
                "reply": {
                    "parent_message_id": "parent-message-1",
                    "parent_user_id": "300",
                    "parent_user_login": "parent",
                    "parent_user_name": "Parent",
                    "parent_message_body": "original message",
                    "thread_message_id": "thread-message-1",
                    "thread_user_id": "300",
                },
            }},
        }
        normalized = normalize_chat_notification(
            frame, broadcaster_user_id="100", bot_user_id="999",
        )
        runtime_event = normalized_twitch_event_to_runtime(normalized)
        runtime_data = runtime_event["data"]
        user = runtime_data["user"]
        message = runtime_data["message"]
        action_event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.message", channel_id="100",
            account_id="100", actor_id=user["userId"],
            occurred_at=runtime_event["timestamp"],
            delivery_id=runtime_event["delivery_id"],
            data={
                "message": message["text"], "message_data": message,
                "message_id": message["message_id"],
                "broadcaster_user_id": runtime_data["broadcaster"]["userId"],
                "user_id": user["userId"], "user_login": user["userLogin"],
                "user_name": user["userName"], "roles": user["roles"],
                "badges": user["badges"],
                "first_message": runtime_data["first_message"],
                "message_type": message["message_type"],
                "reply": runtime_data["reply"],
            },
        )
        matches = NativeActionTriggerRouter().route(action_event, [
            action("eventsub-fragments", "chat.message",
                   config={"first_message": True}),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(json.loads(arguments["messageFragments"]), fragments)
        self.assertEqual(arguments["messageFragmentCount"], 3)
        self.assertEqual(arguments["bits"], 100)
        self.assertIs(arguments["firstMessage"], True)
        self.assertEqual(arguments["messageType"], "chat")
        self.assertEqual(arguments["twitchMessageType"], "power_ups_gigantified_emote")
        self.assertEqual(arguments["msgId"], "chat-message-1")
        self.assertEqual(arguments["role"], 1)
        self.assertEqual(arguments["replyParentMessageId"], "parent-message-1")
        self.assertEqual(arguments["replyParentUserId"], "300")
        self.assertEqual(arguments["replyParentUserLogin"], "parent")
        self.assertEqual(arguments["replyParentUserName"], "Parent")
        self.assertEqual(arguments["replyParentMessageBody"], "original message")
        self.assertEqual(arguments["replyThreadMessageId"], "thread-message-1")
        self.assertEqual(arguments["replyThreadUserId"], "300")


class NativeTwitchChatFragmentActionContextTests(unittest.TestCase):
    def test_chat_fragments_are_exposed_as_bounded_json_action_arguments(self):
        fragments = [
            {"type": "text", "text": "hello "},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25"}},
            {"type": "mention", "text": "@viewer", "mention": {"user_id": "300"}},
            {"type": "cheermote", "text": "Cheer100", "cheermote": {"bits": 100, "tier": 1}},
        ]
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="chat-fragments-1",
            data={"message": "hello Kappa @viewer Cheer100", "user_id": "200",
                  "message_data": {"fragments": fragments, "message_type": "chat"}},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("fragments", "chat.message"),
        ])
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(json.loads(arguments["messageFragments"]), fragments)
        self.assertEqual(arguments["messageFragmentCount"], 4)
        self.assertEqual(arguments["messageType"], "chat")

    def test_twitch_message_subtype_is_exposed_to_native_action_arguments(self):
        for subtype in (
            "text", "channel_points_highlighted", "channel_points_sub_only",
            "power_ups_message_effect", "power_ups_gigantified_emote",
        ):
            with self.subTest(subtype=subtype):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-28T12:00:00Z",
                    delivery_id=f"chat-subtype-{subtype}",
                    data={"message": "hello", "user_id": "200",
                          "message_data": {"fragments": [], "message_type": "chat",
                                           "twitch_message_type": subtype}},
                )
                matches = NativeActionTriggerRouter().route(event, [
                    action("subtype", "chat.message"),
                ])
                self.assertEqual(len(matches), 1)
                arguments = matches[0][1].arguments.snapshot()
                self.assertEqual(arguments["messageType"], "chat")
                self.assertEqual(arguments["twitchMessageType"], subtype)

    def test_twitch_reply_context_is_projected_to_native_action_arguments(self):
        reply = {
            "parentMessageId": "parent-message-1",
            "parentUserId": "300",
            "parentUserLogin": "parent",
            "parentUserName": "Parent",
            "parentMessageBody": "original message",
            "threadMessageId": "thread-message-1",
            "threadUserId": "300",
        }
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="chat-reply-context",
            data={"message": "replying", "user_id": "200", "reply": reply},
        )
        arguments = NativeActionTriggerRouter().route(event, [
            action("reply-context", "chat.message"),
        ])[0][1].arguments.snapshot()
        self.assertEqual(arguments["replyParentMessageId"], "parent-message-1")
        self.assertEqual(arguments["replyParentUserId"], "300")
        self.assertEqual(arguments["replyParentUserLogin"], "parent")
        self.assertEqual(arguments["replyParentUserName"], "Parent")
        self.assertEqual(arguments["replyParentMessageBody"], "original message")
        self.assertEqual(arguments["replyThreadMessageId"], "thread-message-1")
        self.assertEqual(arguments["replyThreadUserId"], "300")

    def test_incomplete_twitch_reply_context_is_not_partially_projected(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="chat-reply-incomplete",
            data={"message": "replying", "user_id": "200",
                  "reply": {"parent_message_id": "parent-message-1"}},
        )
        arguments = NativeActionTriggerRouter().route(event, [
            action("reply-context-incomplete", "chat.message"),
        ])[0][1].arguments.snapshot()
        self.assertFalse(any(key.startswith("reply") for key in arguments))

    def test_unknown_twitch_message_subtype_is_not_exposed_to_native_actions(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="chat-subtype-unknown",
            data={"message": "hello", "user_id": "200",
                  "message_data": {"fragments": [], "message_type": "chat",
                                   "twitch_message_type": "unknown"}},
        )
        arguments = NativeActionTriggerRouter().route(event, [
            action("subtype-unknown", "chat.message"),
        ])[0][1].arguments.snapshot()
        self.assertNotIn("twitchMessageType", arguments)

    def test_oversized_chat_fragments_are_not_exposed_to_action_arguments(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="chat-fragments-oversized",
            data={"message": "hello", "user_id": "200",
                  "message_data": {"fragments": [{"type": "text", "text": "x" * 9_000}]}},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("fragments-oversized", "chat.message"),
        ])
        arguments = matches[0][1].arguments.snapshot()
        self.assertNotIn("messageFragments", arguments)
        self.assertNotIn("messageFragmentCount", arguments)


class NativeTwitchFirstMessageEventSubTests(unittest.TestCase):
    def test_chatter_is_first_time_matches_first_message_trigger_filter(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="first-time-chat-1",
            data={"message": "hello", "user_id": "200",
                  "chatter_is_first_time": True},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("first-time", "chat.message",
                   config={"first_message": True}),
        ])
        self.assertEqual(len(matches), 1)
        self.assertIs(matches[0][1].arguments.snapshot()["firstMessage"], True)

    def test_explicit_legacy_first_message_value_takes_precedence(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="first-time-chat-2",
            data={"message": "hello", "user_id": "200",
                  "first_message": False, "chatter_is_first_time": True},
        )
        self.assertEqual(NativeActionTriggerRouter().route(event, [
            action("not-first", "chat.message",
                   config={"first_message": True}),
        ]), [])

class NativeTwitchCheerPayloadTests(unittest.TestCase):
    def test_chat_message_minimum_bits_reads_eventsub_cheer_object(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="cheer-bits-1",
            data={"message": "cheer100", "user_id": "200",
                  "cheer": {"bits": 100}},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("cheer", "chat.message", config={"minimum_bits": 100}),
        ])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].arguments.snapshot()["bits"], 100)

    def test_runtime_chat_channel_scope_supplies_broadcaster_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="chat-channel-scope",
            data={
                "message": "hello", "user_id": "200", "user_login": "viewer",
                "roles": ["moderator"], "broadcaster_user_id": "100",
            },
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("broadcaster-filter", "chat.message", config={
                "broadcaster_user_id": "100", "required_roles": ["moderator"],
            }),
        ])
        self.assertEqual(len(matches), 1)
        args = matches[0][1].arguments.snapshot()
        self.assertEqual(args["broadcastUserId"], "100")
        self.assertEqual(args["userId"], "200")
        self.assertEqual(args["role"], 3)

    def test_runtime_chat_message_data_bits_are_used_for_cheer_filters(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="cheer-runtime-envelope",
            data={"message": "cheer100", "message_data": {
                "text": "cheer100", "bits": 100,
            }, "user_id": "200"},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("runtime-cheer", "chat.message", config={"minimum_bits": 100}),
        ])
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][1].arguments.snapshot()["bits"], 100)

    def test_flat_legacy_bits_field_remains_supported(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", actor_id="200",
            occurred_at="2026-12-28T12:00:00Z", delivery_id="cheer-bits-2",
            data={"message": "cheer100", "user_id": "200", "bits": 100},
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("cheer-legacy", "chat.message", config={"minimum_bits": 100}),
        ])
        self.assertEqual(len(matches), 1)


class TwitchAdBreakEnvelopeIdentityTests(unittest.TestCase):
    def _event(self, *, account_id="100", actor_id="200", requester_user_id="200"):
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.ad_break.begin", channel_id="100",
            account_id=account_id, actor_id=actor_id,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="ad-break-envelope-" + str(account_id) + "-" + str(actor_id),
            data={
                "broadcaster_user_id": "100",
                "requester_user_id": requester_user_id,
                "duration_seconds": 60,
                "started_at": "2026-12-27T12:00:00Z",
                "is_automatic": False,
            },
        )

    def test_ad_break_requires_account_to_match_broadcaster(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(account_id="999")))
        self.assertTrue(matches_trigger(trigger, self._event()))

    def test_ad_break_actor_must_match_optional_requester(self):
        trigger = {"type": "channel.ad_break.begin", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(actor_id="999")))
        self.assertTrue(matches_trigger(trigger, self._event(requester_user_id=None, actor_id=None)))
        self.assertFalse(matches_trigger(trigger, self._event(requester_user_id=None, actor_id="200")))
        self.assertFalse(matches_trigger(trigger, self._event(requester_user_id="200", actor_id=None)))


class TwitchGuestStarEnvelopeIdentityTests(unittest.TestCase):
    def _event(self, event_type="channel.guest_star_session.begin", *,
               account_id="100", actor_id=None, data=None):
        payload = {
            "broadcaster_user_id": "100",
            "session_id": "guest-session-1",
            "started_at": "2026-12-27T12:00:00Z",
        }
        if event_type == "channel.guest_star_session.end":
            payload.update({
                "started_at": "2026-12-27T11:00:00Z",
                "ended_at": "2026-12-27T12:00:00Z",
                "host_user_id": "200",
                "host_user_login": "host",
                "host_user_name": "Host",
            })
        if data:
            payload.update(data)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id=account_id, actor_id=actor_id,
            occurred_at="2026-12-27T12:00:00Z",
            delivery_id="guest-star-envelope-" + event_type.rsplit(".", 1)[-1],
            data=payload,
        )

    def test_guest_star_requires_account_identity_to_match_broadcaster(self):
        trigger = {"type": "channel.guest_star", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(account_id="999")))
        self.assertTrue(matches_trigger(trigger, self._event()))

    def test_guest_star_session_begin_cannot_have_an_actor(self):
        trigger = {"type": "channel.guest_star", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(actor_id="200")))
        self.assertTrue(matches_trigger(trigger, self._event(actor_id=None)))

    def test_guest_star_session_end_actor_must_be_host(self):
        trigger = {"type": "channel.guest_star", "config": {}}
        self.assertFalse(matches_trigger(trigger, self._event(
            "channel.guest_star_session.end", actor_id="999")))
        self.assertTrue(matches_trigger(trigger, self._event(
            "channel.guest_star_session.end", actor_id="200")))

    def test_guest_star_rejects_explicit_null_event_type_filter(self):
        trigger = {"type": "channel.guest_star", "config": {"event_types": None}}
        self.assertFalse(matches_trigger(trigger, self._event()))

class TwitchModeratorVipEnvelopeIdentityTests(unittest.TestCase):
    def _event(self, event_type="channel.moderator.add", *, account_id="100", actor_id=None):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id=account_id, actor_id=actor_id,
            occurred_at="2026-12-29T12:00:00Z",
            delivery_id=f"membership-{event_type}-{account_id}-{actor_id}",
            data={"broadcaster_user_id": "100", "user_id": "200",
                  "user_login": "viewer", "user_name": "Viewer"},
        )

    def test_moderator_and_vip_membership_events_require_broadcaster_account(self):
        for event_type in ("channel.moderator.add", "channel.moderator.remove",
                           "channel.vip.add", "channel.vip.remove"):
            with self.subTest(event_type=event_type):
                trigger_type = "channel.moderator" if ".moderator." in event_type else "channel.vip"
                trigger = {"type": trigger_type, "config": {}}
                self.assertTrue(matches_trigger(trigger, self._event(event_type)))
                self.assertFalse(matches_trigger(
                    trigger, self._event(event_type, account_id="999")))

    def test_moderator_and_vip_membership_events_reject_unexpected_actor(self):
        for event_type in ("channel.moderator.add", "channel.moderator.remove",
                           "channel.vip.add", "channel.vip.remove"):
            with self.subTest(event_type=event_type):
                trigger_type = "channel.moderator" if ".moderator." in event_type else "channel.vip"
                trigger = {"type": trigger_type, "config": {}}
                self.assertTrue(matches_trigger(trigger, self._event(event_type)))
                self.assertFalse(matches_trigger(
                    trigger, self._event(event_type, actor_id="999")))


    def test_moderator_and_vip_reject_explicit_null_event_type_filter(self):
        for event_type in ("channel.moderator.add", "channel.moderator.remove",
                           "channel.vip.add", "channel.vip.remove"):
            with self.subTest(event_type=event_type):
                trigger = {"type": event_type, "config": {"event_types": None}}
                self.assertFalse(matches_trigger(trigger, self._event(event_type)))



class TwitchRfc3339OffsetRoutingParityRegressionTests(unittest.TestCase):
    def test_automod_hold_accepts_timezone_offset(self):
        trigger = {"type": "channel.chat.user_message_hold", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13141", provider="twitch", event_type="channel.chat.user_message_hold",
            channel_id="123", data={"held_at": "2026-12-27T13:00:00+01:00",
                "broadcaster_user_id": "123", "user_id": "456", "user_login": "viewer",
                "user_name": "Viewer", "message_id": "message-1", "message": {"text": "hello"},
                "level": 1, "category": "spam"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_shoutout_accepts_timezone_offset(self):
        trigger = {"type": "channel.shoutout.create", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13150", provider="twitch", event_type="channel.shoutout.create",
            channel_id="123", data={"started_at": "2026-12-27T13:00:00+01:00",
                "broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer", "viewer_count": 1,
                "moderator_user_id": "789", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator", "to_broadcaster_user_id": "456",
                "to_broadcaster_user_login": "target", "to_broadcaster_user_name": "Target"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_reward_redemption_accepts_timezone_offset(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13161", provider="twitch", event_type="channel.reward_redemption",
            channel_id="123", data={"redeemed_at": "2026-12-27T13:00:00+01:00",
                "broadcaster_user_id": "123", "reward": {"id": "12345",
                    "title": "Reward", "prompt": "Redeem this reward", "cost": 100}, "status": "unfulfilled"})
        self.assertTrue(matches_trigger(trigger, event))



class TwitchRfc3339OffsetRoutingParityRegressionTests(unittest.TestCase):
    def test_automod_hold_accepts_timezone_offset(self):
        trigger = {"type": "channel.chat.message_moderation", "config": {}}
        event = NormalizedEvent(platform="twitch", channel_id="123", account_id="123",
            actor_id="456", occurred_at=None, delivery_id="test-event-13172",
            provider="twitch", event_type="channel.chat.user_message_hold",
            data={"held_at": "2026-12-27T13:00:00+01:00",
                "broadcaster_user_id": "123", "user_id": "456",
                "user_login": "viewer", "user_name": "Viewer",
                "message_id": "message-1", "message": {"text": "hello"}})
        self.assertTrue(matches_trigger(trigger, event))

    def test_shoutout_accepts_timezone_offset(self):
        trigger = {"type": "channel.shoutout", "config": {}}
        event = NormalizedEvent(platform="twitch", channel_id="123", account_id="123",
            actor_id="789", occurred_at=None, delivery_id="test-event-13178",
            provider="twitch", event_type="channel.shoutout.create",
            data={"started_at": "2026-12-27T13:00:00+01:00", "viewer_count": 1,
                "broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer", "moderator_user_id": "789",
                "moderator_user_login": "mod", "moderator_user_name": "Moderator",
                "to_broadcaster_user_id": "456", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target"})
        self.assertTrue(matches_trigger(trigger, event))

    def test_reward_redemption_accepts_timezone_offset(self):
        trigger = {"type": "channel.reward_redemption", "config": {}}
        event = NormalizedEvent(platform="twitch", channel_id="123", account_id="123",
            actor_id="456", occurred_at=None, delivery_id="test-event-13185",
            provider="twitch", event_type="channel.reward_redemption",
            data={"redeemed_at": "2026-12-27T13:00:00+01:00",
                "redemption_id": "redemption-1", "broadcaster_user_id": "123",
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "user_id": "456", "user_login": "viewer", "user_name": "Viewer",
                "user_input": "", "status": "unfulfilled",
                "reward": {"id": "12345", "title": "Reward",
                    "prompt": "Redeem this reward", "cost": 100}})
        self.assertTrue(matches_trigger(trigger, event))



class TwitchStreamMarkerRequiredPayloadRegressionTests(unittest.TestCase):
    def test_stream_marker_rejects_each_missing_required_eventsub_field(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        required = {
            "id": "marker-1",
            "description": "Moment",
            "position_seconds": 10,
            "created_at": "2026-12-27T12:00:00Z",
        }
        for missing in required:
            with self.subTest(missing=missing):
                data = {"broadcaster_user_id": "123", **required}
                data.pop(missing)
                event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13205", provider="twitch",
                    event_type="channel.stream.marker.create", channel_id="123", data=data)
                self.assertFalse(matches_trigger(trigger, event))


class TwitchStreamMarkerUnicodeParityRegressionTests(unittest.TestCase):
    def _event(self, **data):
        payload = {"broadcaster_user_id": "123", "id": "marker-1",
            "description": "Moment", "created_at": "2026-12-27T12:00:00Z",
            "position_seconds": 1}
        payload.update(data)
        return NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13216", provider="twitch", event_type="channel.stream.marker.create",
            channel_id="123", data=payload)

    def test_stream_marker_description_matches_eventsub_control_policy(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event(description="Moment\u007f")))
        with self.assertRaisesRegex(ValueError, "invalid Unicode surrogate"):
            self._event(description="Moment\ud800")

    def test_stream_marker_url_rejects_unpaired_surrogate(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        with self.assertRaisesRegex(ValueError, "invalid Unicode surrogate"):
            self._event(url="https://example.com/\ud800")

    def test_stream_marker_id_matches_eventsub_unicode_policy(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event(id="marker\u007f")))
        with self.assertRaisesRegex(ValueError, "invalid Unicode surrogate"):
            self._event(id="marker\ud800")

    def test_stream_marker_user_name_matches_eventsub_unicode_policy(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        self.assertTrue(matches_trigger(trigger, self._event(user_name="Creator\u007f")))
        with self.assertRaisesRegex(ValueError, "invalid Unicode surrogate"):
            self._event(user_name="Creator\ud800")
        self.assertFalse(matches_trigger(trigger, self._event(user_name="Creator\nName")))



class TwitchEventSubRfc3339CaseParityRegressionTests(unittest.TestCase):
    def test_shared_parser_accepts_lowercase_utc_and_offsets(self):
        from action_trigger_router import _parse_rfc3339_timestamp, _is_rfc3339_timestamp
        for value in ("2026-12-27t13:00:00z", "2026-12-27t13:00:00+01:00"):
            with self.subTest(value=value):
                self.assertTrue(_is_rfc3339_timestamp(value))
                self.assertIsNotNone(_parse_rfc3339_timestamp(value).tzinfo)

    def test_stream_marker_accepts_lowercase_rfc3339_t_and_z(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13251", provider="twitch", event_type="channel.stream.marker.create",
            channel_id="123", data={"broadcaster_user_id": "123",
                "id": "marker-1", "description": "Moment",
                "created_at": "2026-12-27t13:00:00z", "position_seconds": 10})
        self.assertTrue(matches_trigger(trigger, event))

    def test_stream_marker_accepts_lowercase_rfc3339_t_with_offset(self):
        trigger = {"type": "channel.stream_marker", "config": {}}
        event = NormalizedEvent(platform="twitch", actor_id=None, occurred_at=None, delivery_id="test-event-13259", provider="twitch", event_type="channel.stream.marker.create",
            channel_id="123", data={"broadcaster_user_id": "123",
                "id": "marker-1", "description": "Moment",
                "created_at": "2026-12-27t13:00:00+01:00", "position_seconds": 10})
        self.assertTrue(matches_trigger(trigger, event))

class TwitchRewardRedemptionStatusFilterCaseTests(unittest.TestCase):
    def _event(self, status):
        return NormalizedEvent(delivery_id="test-event-13267", 
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update", channel_id="100",
            account_id="100", actor_id="123456789",
            occurred_at="2026-12-23T12:20:00Z",
            data={
                "redemption_id": "redemption-123",
                "broadcaster_user_id": "100",
                "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "user_id": "123456789", "user_login": "viewer_login",
                "user_name": "Viewer", "user_input": "", "status": status,
                "redeemed_at": "2026-12-23T12:20:00Z",
                "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250},
            },
        )

    def test_status_filter_is_case_insensitive_for_supported_values(self):
        trigger = {"type": "channel.reward_redemption_update",
                   "enabled": True, "config": {"status": "FULFILLED"}}
        self.assertTrue(matches_trigger(trigger, self._event("fulfilled")))

    def test_status_filter_rejects_unknown_values(self):
        trigger = {"type": "channel.reward_redemption_update",
                   "enabled": True, "config": {"status": "pending"}}
        self.assertFalse(matches_trigger(trigger, self._event("fulfilled")))


class TwitchRewardRedemptionRequiredPayloadParityTests(unittest.TestCase):
    def _event(self, data):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.reward_redemption", channel_id="100", account_id="100",
            actor_id="123456789", occurred_at="2026-12-23T12:20:00Z",
            delivery_id="reward-required-fields", data=data)

    def _complete(self):
        return {
            "redemption_id": "redemption-123",
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster",
            "user_id": "123456789", "user_login": "viewer_login",
            "user_name": "Viewer", "user_input": "", "status": "unfulfilled",
            "redeemed_at": "2026-12-23T12:20:00Z",
            "reward": {"id": "12345", "title": "VIP", "prompt": "", "cost": 250},
        }

    def test_reward_redemption_requires_every_normalized_top_level_field(self):
        trigger = {"type": "channel.reward_redemption", "enabled": True, "config": {}}
        complete = self._complete()
        self.assertTrue(matches_trigger(trigger, self._event(complete)))
        for missing in complete:
            data = dict(complete)
            data.pop(missing)
            with self.subTest(missing=missing):
                self.assertFalse(matches_trigger(trigger, self._event(data)))

    def test_reward_redemption_requires_complete_reward_definition(self):
        trigger = {"type": "channel.reward_redemption", "enabled": True, "config": {}}
        for missing in ("id", "title", "prompt", "cost"):
            data = self._complete()
            data["reward"] = dict(data["reward"])
            data["reward"].pop(missing)
            with self.subTest(missing=missing):
                self.assertFalse(matches_trigger(trigger, self._event(data)))


class TwitchFollowIdentityProjectionRegressionTests(unittest.TestCase):
    def test_follow_projects_validated_actor_identity_without_name_error(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="123", account_id="123", actor_id="456",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="follow-projection",
            data={
                "broadcaster_user_id": "123",
                "broadcaster_user_name": "Broadcaster",
                "broadcaster_user_login": "broadcaster",
                "user_id": "456", "user_name": "Viewer", "user_login": "viewer",
            },
        )
        matches = NativeActionTriggerRouter().route(event, [
            action("follow", "channel.follow"),
        ])
        self.assertEqual(len(matches), 1)
        arguments = matches[0][1].arguments.snapshot()
        self.assertEqual(arguments["broadcastUserId"], "123")
        self.assertEqual(arguments["userId"], "456")
        self.assertEqual(arguments["user"], "Viewer")
        self.assertEqual(arguments["userName"], "viewer")
        self.assertEqual(arguments["userType"], "twitch")

class TwitchAutoModNormalizedPayloadCompletenessTests(unittest.TestCase):
    def _data(self):
        return {
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster",
            "moderator_user_id": "300", "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator",
            "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "message-123", "message": {"text": "held message"},
            "held_at": "2026-12-29T12:00:00Z", "level": 2, "category": "SPAM",
        }

    def _route(self, event_type, data):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event_type, channel_id="100", account_id="100",
            actor_id="200", occurred_at="2026-12-29T12:00:00Z",
            delivery_id="automod-completeness", data=data)
        trigger_type = ("twitch.automod.message.hold" if event_type == "automod.message.hold"
                        else "twitch.automod.message.update")
        return NativeActionTriggerRouter().route(event, [action("automod-complete", trigger_type)])

    def test_hold_requires_all_normalized_fields(self):
        complete = self._data()
        self.assertEqual(len(self._route("automod.message.hold", complete)), 1)
        for missing in complete:
            data = dict(complete)
            data.pop(missing)
            with self.subTest(missing=missing):
                self.assertEqual(self._route("automod.message.hold", data), [])

    def test_decision_requires_common_fields_and_decision_status(self):
        complete = self._data()
        for key in ("held_at", "level", "category"):
            complete.pop(key)
        complete["status"] = "approved"
        self.assertEqual(len(self._route("automod.message.update", complete)), 1)
        for missing in ("broadcaster_user_login", "moderator_user_name", "user_login",
                        "message_id", "message", "status"):
            data = dict(complete)
            data.pop(missing)
            with self.subTest(missing=missing):
                self.assertEqual(self._route("automod.message.update", data), [])

    def test_hold_and_decision_reject_opposite_direction_fields(self):
        hold = self._data()
        hold["status"] = "approved"
        self.assertEqual(self._route("automod.message.hold", hold), [])
        decision = self._data()
        decision.pop("held_at")
        decision.pop("level")
        decision.pop("category")
        decision["status"] = "approved"
        decision["category"] = "SPAM"
        self.assertEqual(self._route("automod.message.update", decision), [])

class TwitchSubscriptionIdentityParityRegressionTests(unittest.TestCase):
    def _event(self, event_type, data, actor_id="200"):
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event_type, channel_id="100", account_id="100",
            actor_id=actor_id, occurred_at="2026-12-29T12:00:00Z",
            delivery_id="subscription-identity-parity", data=data)

    def test_subscriber_lifecycle_requires_complete_identity_and_matching_actor(self):
        data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
            "is_gift": False,
        }
        trigger = action("subscription", "channel.subscription")
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(self._event("channel.subscribe", data), [trigger])), 1)
        for missing in ("broadcaster_user_login", "broadcaster_user_name",
                        "user_login", "user_name"):
            invalid = dict(data)
            invalid.pop(missing)
            with self.subTest(missing=missing):
                self.assertEqual(router.route(self._event("channel.subscribe", invalid), [trigger]), [])
        self.assertEqual(router.route(self._event("channel.subscribe", data, actor_id="999"), [trigger]), [])

    def test_anonymous_gift_requires_no_actor_and_valid_gift_count(self):
        data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "user_id": None,
            "user_login": None, "user_name": None, "tier": "1000",
            "is_anonymous": True, "total": 3, "cumulative_total": 10,
        }
        trigger = action("subscription", "channel.subscription")
        router = NativeActionTriggerRouter()
        self.assertEqual(len(router.route(self._event("channel.subscription.gift", data, actor_id=None), [trigger])), 1)
        self.assertEqual(router.route(self._event("channel.subscription.gift", data, actor_id="200"), [trigger]), [])
        for invalid_total in (0, -1, 10_000_001, True):
            invalid = dict(data)
            invalid["total"] = invalid_total
            with self.subTest(total=invalid_total):
                self.assertEqual(router.route(self._event("channel.subscription.gift", invalid, actor_id=None), [trigger]), [])


class TwitchSubscriptionOptionalMetadataParityTests(unittest.TestCase):
    def _data(self):
        return {
            "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
            "message": {"text": "Thanks!"}, "cumulative_months": 6,
            "duration_months": 1, "streak_months": 2,
        }

    def _route(self, data):
        event = NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.subscription.message", channel_id="100",
            account_id="100", actor_id="200", occurred_at="2026-12-29T12:00:00Z",
            delivery_id="subscription-optional-metadata", data=data)
        return NativeActionTriggerRouter().route(event, [
            action("subscription", "channel.subscription"),
        ])

    def test_streak_months_matches_eventsub_positive_range(self):
        self.assertEqual(len(self._route(self._data())), 1)
        for streak in (0, -1, True):
            data = self._data()
            data["streak_months"] = streak
            with self.subTest(streak=streak):
                self.assertEqual(self._route(data), [])

    def test_optional_boolean_metadata_rejects_non_boolean_values(self):
        for field in ("is_free_trial", "is_prime", "gifter_is_sub_tenure"):
            data = self._data()
            data[field] = "false"
            with self.subTest(field=field):
                self.assertEqual(self._route(data), [])

    def test_gifter_identity_is_all_or_none_and_tenure_requires_identity(self):
        data = self._data()
        data["gifter_user_id"] = "300"
        self.assertEqual(self._route(data), [])
        data = self._data()
        data["gifter_is_sub_tenure"] = True
        self.assertEqual(self._route(data), [])
        data = self._data()
        data.update({
            "gifter_user_id": "300", "gifter_user_login": "gifter",
            "gifter_user_name": "Gift Sender", "gifter_is_sub_tenure": True,
        })
        self.assertEqual(len(self._route(data)), 1)


class TwitchShoutoutDirectionalIdentityConfigurationTests(unittest.TestCase):
    def make_event(self, event_type):
        data = {
            "broadcaster_user_id": "123",
            "broadcaster_user_login": "broadcaster",
            "broadcaster_user_name": "Broadcaster",
            "viewer_count": 25,
            "started_at": "2026-12-30T12:00:00Z",
        }
        if event_type == "channel.shoutout.create":
            data.update({
                "moderator_user_id": "222",
                "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator",
                "to_broadcaster_user_id": "456",
                "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
            })
        else:
            data.update({
                "from_broadcaster_user_id": "789",
                "from_broadcaster_user_login": "source",
                "from_broadcaster_user_name": "Source",
            })
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="123", account_id="123", actor_id=None,
            occurred_at="2026-12-30T12:00:00Z",
            delivery_id="shoutout-direction-" + event_type.rsplit(".", 1)[-1],
            data=data,
        )

    def test_both_directional_filters_can_coexist_for_create_and_receive(self):
        router = NativeActionTriggerRouter()
        config = {
            "event_types": ["create", "receive"],
            "from_broadcaster_user_id": "789",
            "from_broadcaster_user_login": "source",
            "from_broadcaster_user_name": "Source",
            "to_broadcaster_user_id": "456",
            "to_broadcaster_user_login": "target",
            "to_broadcaster_user_name": "Target",
            "moderator_user_id": "222",
            "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator",
        }
        for event_type in ("channel.shoutout.create", "channel.shoutout.receive"):
            with self.subTest(event_type=event_type):
                event = self.make_event(event_type)
                self.assertEqual(
                    [item[0] for item in router.route(
                        event, [action("both-directions", "channel.shoutout", config=config)]
                    )],
                    ["both-directions"],
                )

    def test_directional_filter_still_rejects_mismatch_on_its_own_event(self):
        router = NativeActionTriggerRouter()
        create = self.make_event("channel.shoutout.create")
        receive = self.make_event("channel.shoutout.receive")
        self.assertEqual(router.route(create, [action(
            "bad-target", "channel.shoutout",
            config={"to_broadcaster_user_id": "999"},
        )]), [])
        self.assertEqual(router.route(receive, [action(
            "bad-source", "channel.shoutout",
            config={"from_broadcaster_user_login": "other"},
        )]), [])
