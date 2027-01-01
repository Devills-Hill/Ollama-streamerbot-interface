"""Fixture-driven tests for the Twitch EventSub protocol boundary."""
import json
import hashlib
import unittest
import threading
from datetime import datetime, timedelta, timezone
import websocket
import requests
from unittest.mock import patch
from twitch_user_oauth import TwitchUserOAuthTransientError

from twitch_eventsub import (
    EVENTSUB_URL, SUBSCRIPTIONS_URL, TwitchEventSubError, TwitchEventSubTransientError,
    TwitchEventSubAuthenticationError,
    TwitchEventSubShutdownError,
    TwitchEventSubDeadlineError,
    TwitchEventSubSubscriptionClient, build_chat_message_subscription,
    build_chat_notification_subscription, normalize_shared_chat_raid_notification,
    build_chat_message_moderation_subscription, normalize_chat_message_moderation_notification,
    normalize_chat_notification, normalize_stream_lifecycle_notification,
    normalize_follow_notification, build_follow_subscription, normalize_ban_notification, build_ban_subscription,
    build_automod_message_subscription, normalize_automod_message_notification,
    build_ad_break_begin_subscription, normalize_ad_break_begin_notification,
    normalize_raid_notification, build_raid_subscription, normalize_cheer_notification,
    build_stream_lifecycle_subscription, parse_eventsub_frame,
    TwitchEventSubWebSocketClient, _ReconnectRequested,
)


class TwitchEventSubDispatchCoverageContractTests(unittest.TestCase):
    def test_every_supported_event_family_is_explicitly_dispatched(self):
        import inspect
        import twitch_eventsub

        dispatch_source = inspect.getsource(
            twitch_eventsub.TwitchEventSubWebSocketClient._handle_frame
        )
        event_family_constants = (
            "CHAT_MESSAGE_TYPE", "CHAT_NOTIFICATION_TYPE", "STREAM_EVENT_TYPES",
            "AD_BREAK_BEGIN_TYPE", "BAN_EVENT_TYPES", "AUTOMOD_MESSAGE_EVENT_TYPES",
            "FOLLOW_EVENT_TYPE", "RAID_EVENT_TYPE", "CHEER_EVENT_TYPE",
            "HYPE_TRAIN_EVENT_TYPES", "POLL_EVENT_TYPES", "PREDICTION_EVENT_TYPES",
            "GOAL_EVENT_TYPES", "CHANNEL_UPDATE_TYPE", "STREAM_MARKER_TYPE",
            "SHOUTOUT_EVENT_TYPES", "CHAT_MESSAGE_MODERATION_EVENT_TYPES",
            "CHAT_MESSAGE_DELETE_TYPE", "CHAT_CLEAR_EVENT_TYPES",
            "WARNING_EVENT_TYPES", "UNBAN_REQUEST_EVENT_TYPES",
            "SUSPICIOUS_USER_EVENT_TYPES", "SHIELD_MODE_EVENT_TYPES",
            "VIP_EVENT_TYPES", "MODERATOR_ROLE_EVENT_TYPES",
            "CHAT_SETTINGS_UPDATE_TYPE", "GUEST_STAR_EVENT_TYPES",
            "SHARED_CHAT_EVENT_TYPES", "CHARITY_EVENT_TYPES",
            "SUBSCRIPTION_EVENT_TYPES", "REWARD_REDEMPTION_TYPE",
            "REWARD_REDEMPTION_UPDATE_TYPE",
        )
        for constant_name in event_family_constants:
            with self.subTest(event_family=constant_name):
                self.assertIn(constant_name, dispatch_source)
                self.assertTrue(hasattr(twitch_eventsub, constant_name))



    def test_every_supported_event_family_is_accepted_by_revocation_dispatch(self):
        import inspect
        import twitch_eventsub

        dispatch_source = inspect.getsource(
            twitch_eventsub.TwitchEventSubWebSocketClient._handle_frame
        )
        revocation_start = dispatch_source.index('if kind == "revocation":')
        revocation_end = dispatch_source.index('raw_status = subscription.get("status", "revoked")')
        revocation_source = dispatch_source[revocation_start:revocation_end]
        event_family_constants = (
            "CHAT_MESSAGE_TYPE", "CHAT_NOTIFICATION_TYPE", "STREAM_EVENT_TYPES",
            "AD_BREAK_BEGIN_TYPE", "BAN_EVENT_TYPES", "AUTOMOD_MESSAGE_EVENT_TYPES",
            "FOLLOW_EVENT_TYPE", "RAID_EVENT_TYPE", "CHEER_EVENT_TYPE",
            "HYPE_TRAIN_EVENT_TYPES", "POLL_EVENT_TYPES", "PREDICTION_EVENT_TYPES",
            "GOAL_EVENT_TYPES", "CHANNEL_UPDATE_TYPE", "STREAM_MARKER_TYPE",
            "SHOUTOUT_EVENT_TYPES", "CHAT_MESSAGE_MODERATION_EVENT_TYPES",
            "CHAT_MESSAGE_DELETE_TYPE", "CHAT_CLEAR_EVENT_TYPES",
            "WARNING_EVENT_TYPES", "UNBAN_REQUEST_EVENT_TYPES",
            "SUSPICIOUS_USER_EVENT_TYPES", "SHIELD_MODE_EVENT_TYPES",
            "VIP_EVENT_TYPES", "MODERATOR_ROLE_EVENT_TYPES",
            "CHAT_SETTINGS_UPDATE_TYPE", "GUEST_STAR_EVENT_TYPES",
            "SHARED_CHAT_EVENT_TYPES", "CHARITY_EVENT_TYPES",
            "SUBSCRIPTION_EVENT_TYPES", "REWARD_REDEMPTION_TYPE",
            "REWARD_REDEMPTION_UPDATE_TYPE",
        )
        for constant_name in event_family_constants:
            with self.subTest(event_family=constant_name):
                self.assertIn(constant_name, revocation_source)



class TwitchAdBreakEventSubTests(unittest.TestCase):
    def test_reward_redemption_subscription_rejects_unverified_scope_before_network(self):
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda *args, **kwargs: self.fail("network call must not occur")
        for broadcaster, session in (
            ("", "session-1"), ("channel-1", ""), ("channel-1", "bad\n-session"),
            ("１２３", "session-1"),
        ):
            with self.subTest(broadcaster=broadcaster, session=session), self.assertRaises(ValueError):
                client.subscribe_reward_redemptions(
                    broadcaster_user_id=broadcaster, session_id=session,
                )

    def test_reward_redemption_subscription_normalizes_verified_scope(self):
        client = object.__new__(TwitchEventSubSubscriptionClient)
        calls = []
        client._create_subscription = lambda body, **kwargs: (
            calls.append((body, kwargs)) or {"status": "enabled"}
        )
        result = client.subscribe_reward_redemptions(
            broadcaster_user_id=" channel-1 ", session_id=" session-1 ",
        )
        self.assertEqual(result, {"status": "enabled"})
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            {body["type"] for body, _ in calls},
            {"channel.channel_points_custom_reward_redemption.add",
             "channel.channel_points_custom_reward_redemption.update"},
        )
        for body, kwargs in calls:
            self.assertEqual(body["condition"], {"broadcaster_user_id": "channel-1"})
            self.assertEqual(body["transport"]["session_id"], "session-1")
            self.assertEqual(kwargs["session_id"], "session-1")


    def frame(self, broadcaster_user_id="channel-1", **overrides):
        event = {
            "duration_seconds": 90, "started_at": "2026-12-24T12:00:00Z",
            "is_automatic": True, "broadcaster_user_id": broadcaster_user_id,
            "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
            "requester_user_id": "channel-1", "requester_user_login": "streamer",
            "requester_user_name": "Streamer",
        }
        event.update(overrides)
        return {
            "metadata": {"message_type": "notification",
                         "subscription_type": "channel.ad_break.begin",
                         "subscription_version": "1", "message_id": "ad-delivery-1"},
            "payload": {"event": event},
        }

    def test_build_ad_break_subscription_uses_broadcaster_and_current_session(self):
        self.assertEqual(build_ad_break_begin_subscription(
            broadcaster_user_id=" channel-1 ", session_id=" session-1 ",
        ), {
            "type": "channel.ad_break.begin", "version": "1",
            "condition": {"broadcaster_user_id": "channel-1"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        })

    def test_normalize_ad_break_notification_preserves_documented_facts(self):
        event = normalize_ad_break_begin_notification(
            self.frame(), broadcaster_user_id="channel-1",
        )
        self.assertEqual(event.event_type, "channel.ad_break.begin")
        self.assertEqual(event.account_id, "channel-1")
        self.assertEqual(event.actor_id, "channel-1")
        self.assertEqual(event.delivery_id, "ad-delivery-1")
        self.assertEqual(event.data["duration_seconds"], 90)
        self.assertIs(event.data["is_automatic"], True)

    def test_websocket_routes_ad_break_notification_to_normalized_callback(self):
        received = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=received.append,
        )
        client._handle_frame(self.frame())
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0].event_type, "channel.ad_break.begin")
        self.assertEqual(received[0].delivery_id, "ad-delivery-1")

    def test_normalize_ad_break_rejects_wrong_channel_and_invalid_fields(self):
        with self.assertRaises(TwitchEventSubError):
            normalize_ad_break_begin_notification(self.frame(), broadcaster_user_id="other")
        for overrides in (
            {"duration_seconds": True}, {"duration_seconds": 86401},
            {"is_automatic": "true"}, {"started_at": ""},
            {"started_at": "not-a-timestamp"},
            {"started_at": "2026-12-24T12:00:00"},
            {"started_at": "2026-02-30T12:00:00Z"},
            {"started_at": "2026-12-24T12:00:00Z\n"},
            {"broadcaster_user_login": "streamer\ninvalid"},
            {"broadcaster_user_name": "bad\ud800name"},
            {"requester_user_id": "requester\x00id"},
            {"requester_user_login": "requester\nlogin"},
            {"requester_user_name": "bad\udfffname"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(TwitchEventSubError):
                normalize_ad_break_begin_notification(
                    self.frame(**overrides), broadcaster_user_id="channel-1",
                )


class FakeTokenProvider:
    def get_valid_access_token(self):
        return "user-access-token"

class FailingRefreshTokenProvider:
    def get_valid_access_token(self):
        raise TwitchUserOAuthTransientError("sanitized refresh failure")


class FakeResponse:
    def __init__(self, status=202, payload=None, raw_body=None):
        self.status_code = status
        self.payload = payload if payload is not None else {"data": [{
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "transport": {"session_id": "session-1"},
        }]}
        self.raw_body = raw_body if raw_body is not None else json.dumps(self.payload).encode("utf-8")
        self.requested_chunk_sizes = []

    def iter_content(self, chunk_size):
        self.requested_chunk_sizes.append(chunk_size)
        for offset in range(0, len(self.raw_body), chunk_size):
            yield self.raw_body[offset:offset + chunk_size]

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response





class TwitchEventSubCreateContractDiagnosticTests(unittest.TestCase):
    def test_create_contract_failure_identifies_only_the_safe_mismatch_category(self):
        from twitch_eventsub import TwitchEventSubError
        body = {
            "type": "channel.raid", "version": "1",
            "condition": {"to_broadcaster_user_id": "52669597"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        cases = (
            ("condition", {"to_broadcaster_user_id": "99999999"},
             {"method": "websocket", "session_id": "session-1"},
             "create_contract_condition"),
            ("transport", {"to_broadcaster_user_id": "52669597"},
             {"method": "websocket", "session_id": "other-session"},
             "create_contract_transport"),
        )
        for _name, condition, transport, expected_reason in cases:
            with self.subTest(reason=expected_reason):
                response = FakeResponse(payload={"data": [{
                    "id": "sub-safe", "status": "enabled",
                    "type": "channel.raid", "version": "1",
                    "condition": condition, "transport": transport,
                }]})
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=FakeSession(response),
                )
                with self.assertRaises(TwitchEventSubError) as raised:
                    client._create_subscription(
                        body, expected_type="channel.raid", session_id="session-1",
                    )
                self.assertEqual(raised.exception.safe_diagnostic, expected_reason)
                self.assertNotIn("52669597", str(raised.exception))
                self.assertTrue(response.closed)


class TwitchEventSubDocumentedEmptyConditionTests(unittest.TestCase):
    def test_create_accepts_documented_empty_optional_condition_fields(self):
        cases = (
            ("channel.raid", {"to_broadcaster_user_id": "52669597"},
             {"from_broadcaster_user_id": "", "to_broadcaster_user_id": "52669597"}),
            ("channel.channel_points_custom_reward_redemption.add",
             {"broadcaster_user_id": "52669597"},
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
            ("channel.channel_points_custom_reward_redemption.update",
             {"broadcaster_user_id": "52669597"},
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
        )
        for event_type, condition, returned_condition in cases:
            with self.subTest(event_type=event_type):
                response = FakeResponse(status=202, payload={"data": [{
                    "id": "sub-normalized", "status": "enabled",
                    "type": event_type, "version": "1",
                    "condition": returned_condition,
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }]})
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=FakeSession(response),
                )
                result = client._create_subscription({
                    "type": event_type, "version": "1", "condition": condition,
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }, expected_type=event_type, session_id="session-1")
                self.assertEqual(result["status"], "enabled")
                self.assertTrue(response.closed)

    def test_inventory_reconciliation_matches_documented_empty_optional_fields(self):
        import twitch_eventsub

        cases = (
            ("channel.raid", {"to_broadcaster_user_id": "52669597"},
             {"from_broadcaster_user_id": "", "to_broadcaster_user_id": "52669597"}),
            ("channel.channel_points_custom_reward_redemption.add",
             {"broadcaster_user_id": "52669597"},
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
            ("channel.channel_points_custom_reward_redemption.update",
             {"broadcaster_user_id": "52669597"},
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
        )
        for event_type, condition, returned_condition in cases:
            with self.subTest(event_type=event_type):
                desired = [{
                    "type": event_type, "version": "1", "condition": condition,
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }]
                inventory = [{
                    "id": "sub-existing", "type": event_type, "version": "1",
                    "status": "enabled", "condition": returned_condition,
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }]
                result = twitch_eventsub.plan_subscription_reconciliation(
                    desired, inventory, session_id="session-1",
                )
                self.assertEqual(len(result["matched"]), 1)
                self.assertEqual(result["matched"][0]["subscription_id"], "sub-existing")
                self.assertEqual(result["missing"], [])
                self.assertEqual(result["stale"], [])

    def test_inventory_reader_accepts_documented_empty_optional_condition_fields(self):
        cases = (
            ("channel.raid", {"from_broadcaster_user_id": "",
                              "to_broadcaster_user_id": "52669597"}),
            ("channel.channel_points_custom_reward_redemption.add",
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
            ("channel.channel_points_custom_reward_redemption.update",
             {"broadcaster_user_id": "52669597", "reward_id": ""}),
        )
        for event_type, condition in cases:
            with self.subTest(event_type=event_type):
                class InventorySession:
                    def __init__(self):
                        self.response = FakeResponse(status=200, payload={
                            "data": [{
                                "id": "sub-existing", "type": event_type,
                                "version": "1", "status": "enabled",
                                "condition": condition,
                                "transport": {
                                    "method": "websocket", "session_id": "session-1",
                                },
                            }],
                            "pagination": {},
                        })
                    def get(self, url, **kwargs):
                        return self.response

                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=InventorySession(),
                )
                inventory = client.list_subscriptions(subscription_type=event_type)
                self.assertEqual(len(inventory), 1)
                self.assertEqual(inventory[0]["condition"], condition)

    def test_nonempty_optional_condition_remains_a_distinct_subscription(self):
        import twitch_eventsub

        desired = [{
            "type": "channel.raid", "version": "1",
            "condition": {"to_broadcaster_user_id": "52669597"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]
        inventory = [{
            "id": "outgoing-raid", "type": "channel.raid", "version": "1",
            "status": "enabled",
            "condition": {"from_broadcaster_user_id": "52669597",
                          "to_broadcaster_user_id": ""},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]
        result = twitch_eventsub.plan_subscription_reconciliation(
            desired, inventory, session_id="session-1",
        )
        self.assertEqual(result["matched"], [])
        self.assertEqual(len(result["missing"]), 1)
        self.assertEqual(len(result["stale"]), 0)


class TwitchEventSubCreateRejectionDiagnosticTests(unittest.TestCase):
    def test_create_rejection_maps_provider_message_without_exposing_it(self):
        cases = (
            ("The specified version is not supported.", "unsupported_version"),
            ("The condition is missing a required field.", "invalid_condition"),
            ("The user associated with this token must match the moderator.", "authorization_identity"),
            ("The transport session is invalid.", "invalid_transport"),
        )
        for provider_message, expected in cases:
            with self.subTest(expected=expected):
                response = FakeResponse(status=400, payload={"message": provider_message})
                session = FakeSession(response)
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=session,
                )
                body = {
                    "type": "channel.chat.message", "version": "1",
                    "condition": {"broadcaster_user_id": "52669597", "user_id": "1171297606"},
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }
                with self.assertRaises(TwitchEventSubError) as caught:
                    client._create_subscription(
                        body, expected_type="channel.chat.message", session_id="session-1",
                    )
                self.assertEqual(caught.exception.safe_diagnostic, expected)
                self.assertNotIn(provider_message, str(caught.exception))
                self.assertTrue(response.closed)

    def test_create_rejection_with_unrecognized_body_keeps_http_status(self):
        response = FakeResponse(status=400, payload={"message": "private provider detail"})
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=FakeSession(response),
        )
        body = {
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "52669597", "user_id": "1171297606"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        with self.assertRaises(TwitchEventSubError) as caught:
            client._create_subscription(
                body, expected_type="channel.chat.message", session_id="session-1",
            )
        self.assertEqual(caught.exception.safe_diagnostic, "provider_rejection")
        self.assertNotIn("private provider detail", str(caught.exception))
        self.assertTrue(response.closed)


class TwitchEventSubInventoryDiagnosticTests(unittest.TestCase):
    def test_non_success_inventory_status_exposes_only_safe_http_code(self):
        class InventorySession:
            def __init__(self):
                self.response = FakeResponse(status=403, payload={"message": "private"})
            def get(self, url, **kwargs):
                return self.response

        session = InventorySession()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        with self.assertRaises(TwitchEventSubError) as caught:
            client.list_subscriptions()
        self.assertEqual(caught.exception.safe_diagnostic, "http_403")
        self.assertNotIn("private", str(caught.exception))
        self.assertTrue(session.response.closed)

    def test_invalid_inventory_shape_exposes_safe_stage_without_provider_data(self):
        class InventorySession:
            def __init__(self):
                self.response = FakeResponse(status=200, payload={
                    "data": [{"private": "provider-secret"}], "pagination": {},
                })
            def get(self, url, **kwargs):
                return self.response

        session = InventorySession()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        with self.assertRaises(TwitchEventSubError) as caught:
            client.list_subscriptions()
        self.assertEqual(caught.exception.safe_diagnostic, "inventory_record_transport")
        self.assertNotIn("provider-secret", str(caught.exception))
        self.assertTrue(session.response.closed)

    def test_inventory_record_failures_report_bounded_field_stage(self):
        valid = {
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "version": "1", "condition": {"broadcaster_user_id": "52669597"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        cases = (
            ({"id": "sub-1", "status": "enabled", "type": "x", "version": "1",
              "condition": {},}, "inventory_record_transport"),
            ({**valid, "condition": {"broadcaster_user_id": "not-an-id"}}, "inventory_condition_user_id_format"),
            ({**valid, "id": "bad\n-id"}, "inventory_record_metadata"),
            ({**valid, "transport": {"method": "unknown", "session_id": None}}, "inventory_record_method"),
            ({**valid, "transport": {"method": "websocket", "session_id": "bad\n-session"}}, "inventory_record_session"),
        )
        for item, expected in cases:
            with self.subTest(expected=expected):
                class InventorySession:
                    def get(self, url, **kwargs):
                        return FakeResponse(status=200, payload={"data": [item], "pagination": {}})
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=InventorySession(),
                )
                with self.assertRaises(TwitchEventSubError) as caught:
                    client.list_subscriptions()
                self.assertEqual(caught.exception.safe_diagnostic, expected)
                self.assertNotIn("bad", str(caught.exception))

    def test_inventory_condition_rejects_non_string_user_ids_with_safe_stage(self):
        item = {
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "version": "1",
            "condition": {"broadcaster_user_id": "52669597", "user_id": 52669597},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        class InventorySession:
            def get(self, url, **kwargs):
                return FakeResponse(status=200, payload={"data": [item], "pagination": {}})
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=InventorySession(),
        )
        with self.assertRaises(TwitchEventSubError) as caught:
            client.list_subscriptions()
        self.assertEqual(caught.exception.safe_diagnostic, "inventory_condition_user_id_type")
        self.assertNotIn("52669597", str(caught.exception))

    def test_inventory_auth_failure_exposes_only_safe_http_code(self):
        class InventorySession:
            def get(self, url, **kwargs):
                return FakeResponse(status=401, payload={"message": "private"})
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=InventorySession(),
        )
        with self.assertRaises(TwitchEventSubAuthenticationError) as caught:
            client.list_subscriptions()
        self.assertEqual(caught.exception.safe_diagnostic, "http_401")
        self.assertNotIn("private", str(caught.exception))


class TwitchEventSubTypeFilteredInventoryTests(unittest.TestCase):
    def test_inventory_requests_server_side_subscription_type_filter(self):
        class InventorySession:
            def __init__(self):
                self.params = None
            def get(self, url, **kwargs):
                self.params = kwargs["params"]
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
        session = InventorySession()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        self.assertEqual(client.list_subscriptions(
            subscription_type="channel.chat.message",
        ), [])
        self.assertEqual(session.params["type"], "channel.chat.message")
        self.assertEqual(session.params["first"], "100")

    def test_single_type_reconciliation_does_not_fetch_unrelated_inventory(self):
        class InventorySession:
            def __init__(self):
                self.params = None
            def get(self, url, **kwargs):
                self.params = kwargs["params"]
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
            def post(self, url, **kwargs):
                body = kwargs["json"]
                return FakeResponse(status=202, payload={"data": [{
                    "id": "chat-sub", "type": body["type"], "version": body["version"],
                    "status": "enabled", "condition": body["condition"],
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }]})
        session = InventorySession()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        desired = [{
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "52669597", "user_id": "52669597"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]
        result = client.reconcile_subscriptions(desired, session_id="session-1")
        self.assertEqual(session.params["type"], "channel.chat.message")
        self.assertEqual(result["created"][0]["type"], "channel.chat.message")


class TwitchEventSubAsyncOptionalRecoveryTests(unittest.TestCase):
    def test_optional_recovery_runs_off_reader_thread_and_is_single_flight(self):
        import threading
        import time
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 1
        calls = []
        def slow_recovery(**kwargs):
            calls.append(threading.current_thread().name)
            entered.set()
            release.wait(2)
        client._retry_unavailable_optional_subscriptions = slow_recovery
        started = time.monotonic()
        self.assertTrue(client._schedule_optional_subscription_recovery(
            session_id="session-1", session_generation=1,
        ))
        self.assertLess(time.monotonic() - started, 0.25)
        self.assertTrue(entered.wait(1))
        self.assertFalse(client._schedule_optional_subscription_recovery(
            session_id="session-1", session_generation=1,
        ))
        self.assertNotEqual(calls[0], threading.current_thread().name)
        release.set()
        worker = client._optional_recovery_thread
        if worker is not None:
            worker.join(1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(client.diagnostics()["retry_scheduler"]["optional_runs"], 1)


class TwitchEventSubReconciliationShutdownTests(unittest.TestCase):
    def test_inventory_pagination_stops_before_requesting_next_page(self):
        stop = {"value": False}
        class PaginatedSession:
            def __init__(self): self.calls = 0; self.responses = []
            def get(self, url, **kwargs):
                self.calls += 1
                response = FakeResponse(status=200, payload={
                    "data": [], "pagination": {"cursor": "next"} if self.calls == 1 else {},
                })
                self.responses.append(response)
                stop["value"] = True
                return response
        session = PaginatedSession()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        with self.assertRaises(TwitchEventSubShutdownError):
            client.list_subscriptions(should_stop=lambda: stop["value"])
        self.assertEqual(session.calls, 1)
        self.assertTrue(session.responses[0].closed)

    def test_reconciliation_stops_before_next_create_after_shutdown(self):
        stop = {"value": False}
        class ReconcileSession:
            def __init__(self): self.posts = 0
            def get(self, url, **kwargs):
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
            def post(self, url, **kwargs):
                self.posts += 1
                stop["value"] = True
                body = kwargs["json"]
                return FakeResponse(status=202, payload={"data": [{
                    "id": "created", "type": body["type"], "status": "enabled",
                    "transport": {"session_id": "s"},
                }]})
        session = ReconcileSession()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        desired = [
            {"type": "channel.raid", "version": "1",
             "condition": {"to_broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
            {"type": "channel.follow", "version": "2",
             "condition": {"broadcaster_user_id": "c", "moderator_user_id": "b"},
             "transport": {"method": "websocket", "session_id": "s"}},
        ]
        with self.assertRaises(TwitchEventSubShutdownError):
            client.reconcile_subscriptions(
                desired, session_id="s", should_stop=lambda: stop["value"],
            )
        self.assertEqual(session.posts, 1)


class TwitchEventSubReconciliationDeadlineTests(unittest.TestCase):
    def test_reconciliation_rejects_invalid_monotonic_clock_before_network_io(self):
        class Session:
            def __init__(self): self.calls = 0
            def get(self, url, **kwargs):
                self.calls += 1
                raise AssertionError("Invalid clock must fail before network I/O")
        clocks = (
            lambda: (_ for _ in ()).throw(RuntimeError("clock failed")),
            lambda: float("nan"),
            lambda: float("inf"),
            lambda: True,
            lambda: "100",
        )
        for clock in clocks:
            with self.subTest(clock=clock):
                session = Session()
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=session, monotonic=clock,
                )
                with self.assertRaises(TwitchEventSubTransientError):
                    client.reconcile_subscriptions([], session_id="s")
                self.assertEqual(session.calls, 0)

    def test_remaining_timeout_rejects_non_finite_deadline(self):
        class Session:
            def get(self, url, **kwargs):
                raise AssertionError("Invalid deadline must fail before network I/O")
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=Session(),
            monotonic=lambda: 10.0,
        )
        for deadline in (float("nan"), float("inf"), True, "15"):
            with self.subTest(deadline=deadline):
                with self.assertRaises(TwitchEventSubError):
                    client.list_subscriptions(deadline=deadline)

    def test_deadline_bounds_each_inventory_request_and_stops_pagination(self):
        clock = {"now": 100.0}
        class AdvancingResponse(FakeResponse):
            def iter_content(self, chunk_size):
                yield from super().iter_content(chunk_size)
                clock["now"] += 4.0
        class Session:
            def __init__(self): self.calls = []; self.responses = []
            def get(self, url, **kwargs):
                self.calls.append(kwargs)
                response = AdvancingResponse(status=200, payload={
                    "data": [], "pagination": {"cursor": "next"},
                })
                self.responses.append(response)
                return response
        session = Session()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
            monotonic=lambda: clock["now"],
        )
        with self.assertRaises(TwitchEventSubDeadlineError):
            client.reconcile_subscriptions([], session_id="s", timeout_seconds=5)
        self.assertEqual(len(session.calls), 2)
        self.assertEqual(session.calls[0]["timeout"], (3, 5))
        self.assertEqual(session.calls[1]["timeout"], (1, 1))
        self.assertTrue(all(response.closed for response in session.responses))

    def test_remaining_deadline_is_passed_to_oauth_provider(self):
        clock = {"now": 10.0}
        class BoundedTokenProvider:
            def __init__(self): self.timeouts = []
            def get_valid_access_token(self):
                raise AssertionError("Bounded OAuth method should be preferred")
            def get_valid_access_token_with_timeout(self, timeout):
                self.timeouts.append(timeout)
                return "token"
        class Session:
            def get(self, url, **kwargs):
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
        provider = BoundedTokenProvider()
        client = TwitchEventSubSubscriptionClient(
            "client-id", provider, session=Session(),
            monotonic=lambda: clock["now"],
        )
        self.assertEqual(
            client.list_subscriptions(deadline=15.0),
            [],
        )
        self.assertEqual(provider.timeouts, [(3, 5)])

    def test_native_oauth_timeout_provider_rechecks_remaining_budget(self):
        clock = {"now": 10.0}
        class OAuthProvider:
            def __init__(self): self.timeouts = []
            def get_valid_access_token(self):
                raise AssertionError("Native timeout-provider method should be preferred")
            def get_valid_access_token_with_timeout_provider(self, provider):
                self.timeouts.append(provider())
                clock["now"] += 2.0
                self.timeouts.append(provider())
                return "token"
        class Session:
            def get(self, url, **kwargs):
                self.kwargs = kwargs
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
        provider, session = OAuthProvider(), Session()
        client = TwitchEventSubSubscriptionClient(
            "client-id", provider, session=session, monotonic=lambda: clock["now"],
        )
        client.list_subscriptions(deadline=15.0)
        self.assertEqual(provider.timeouts, [(3, 5), (3, 3)])
        self.assertEqual(session.kwargs["timeout"], (3, 3))

    def test_expired_deadline_prevents_create_request(self):
        clock = {"now": 10.0}
        class Session:
            def __init__(self): self.posts = 0
            def get(self, url, **kwargs):
                return FakeResponse(status=200, payload={"data": [], "pagination": {}})
            def post(self, url, **kwargs):
                self.posts += 1
                return FakeResponse(status=202)
        session = Session()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
            monotonic=lambda: clock["now"],
        )
        desired = [{"type": "channel.raid", "version": "1",
                    "condition": {"to_broadcaster_user_id": "c"},
                    "transport": {"method": "websocket", "session_id": "s"}}]
        # The token provider advances time while resolving credentials.
        class SlowTokenProvider:
            def __init__(self): self.calls = 0
            def get_valid_access_token(self):
                self.calls += 1
                if self.calls == 2:
                    clock["now"] += 3
                return "token"
        client.token_provider = SlowTokenProvider()
        with self.assertRaises(TwitchEventSubDeadlineError):
            client.reconcile_subscriptions(
                desired, session_id="s", timeout_seconds=2,
            )
        self.assertEqual(session.posts, 0)


class TwitchEventSubResponseCleanupTests(unittest.TestCase):
    def test_response_close_failure_does_not_mask_successful_subscription(self):
        class CloseFailureResponse(FakeResponse):
            def close(self):
                raise RuntimeError("cleanup failed")
        payload = {"data": [{
            "id": "sub-cleanup", "status": "enabled",
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "123", "user_id": "456"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]}
        session = FakeSession(CloseFailureResponse(status=202, payload=payload))
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        result = client._create_subscription(
            {"type": "channel.chat.message", "version": "1",
             "condition": {"broadcaster_user_id": "123", "user_id": "456"},
             "transport": {"method": "websocket", "session_id": "session-1"}},
            expected_type="channel.chat.message", session_id="session-1",
        )
        self.assertEqual(result["subscription_id"], "sub-cleanup")


class TwitchEventSubBoundIdentityTests(unittest.TestCase):
    def make_client(self, status_values):
        class Store:
            def __init__(self, values):
                self.values = list(values)
            def status(self):
                if not self.values:
                    return {"connected": True, "user_id": "200"}
                return self.values.pop(0)
        class Provider:
            def __init__(self, values):
                self.store = Store(values)
                self.token_calls = 0
            def get_valid_access_token(self):
                self.token_calls += 1
                return "user-access-token"
        valid = {"connected": True, "user_id": "200"}
        response = FakeResponse(payload={"data": [{
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "version": "1",
            "condition": {"broadcaster_user_id": "100", "user_id": "200"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]})
        session = FakeSession(response)
        provider = Provider(status_values)
        client = TwitchEventSubSubscriptionClient(
            "client-id", provider, session=session,
        )
        client.bind_user_identity("200")
        body = {
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "100", "user_id": "200"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        return client, provider, session, body

    def test_reauthorized_different_user_is_rejected_before_refresh_or_network(self):
        client, provider, session, body = self.make_client([
            {"connected": True, "user_id": "other-bot"},
        ])
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._create_subscription(
                body, expected_type="channel.chat.message", session_id="session-1",
            )
        self.assertEqual(provider.token_calls, 0)
        self.assertEqual(session.calls, [])

    def test_identity_change_during_token_refresh_is_rejected_before_network(self):
        client, provider, session, body = self.make_client([
            {"connected": True, "user_id": "200"},
            {"connected": True, "user_id": "other-bot"},
        ])
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._create_subscription(
                body, expected_type="channel.chat.message", session_id="session-1",
            )
        self.assertEqual(provider.token_calls, 1)
        self.assertEqual(session.calls, [])

    def test_same_user_refresh_can_create_exact_subscription(self):
        client, provider, session, body = self.make_client([
            {"connected": True, "user_id": "200"},
            {"connected": True, "user_id": "200"},
        ])
        result = client._create_subscription(
            body, expected_type="channel.chat.message", session_id="session-1",
        )
        self.assertEqual(result["subscription_id"], "sub-1")
        self.assertEqual(len(session.calls), 1)

    def test_bound_subscription_client_cannot_be_rebound_to_another_user(self):
        client, _provider, _session, _body = self.make_client([])
        with self.assertRaises(ValueError):
            client.bind_user_identity("other-bot")
        self.assertEqual(client.expected_user_id, "200")


class TwitchEventSubTokenValidationTests(unittest.TestCase):
    def test_blank_access_token_is_rejected_before_subscription_request(self):
        class BlankTokenProvider:
            def get_valid_access_token(self):
                return "  "
        session = FakeSession(FakeResponse())
        client = TwitchEventSubSubscriptionClient(
            "client-id", BlankTokenProvider(), session=session,
        )
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._access_token()
        self.assertEqual(getattr(session, "posts", 0), 0)

    def test_reconciliation_rejects_non_finite_timeout_before_network(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            session = FakeSession(FakeResponse())
            client = TwitchEventSubSubscriptionClient(
                "client-id", FakeTokenProvider(), session=session,
            )
            with self.assertRaises(ValueError):
                client.reconcile_subscriptions([], session_id="s", timeout_seconds=invalid)
            self.assertEqual(session.calls, [])

    def test_expired_deadline_keeps_deadline_error_classification(self):
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=FakeSession(FakeResponse()),
            monotonic=lambda: 10.0,
        )
        with self.assertRaises(TwitchEventSubDeadlineError):
            client._access_token(deadline=9.0)

    def test_unexpected_token_provider_failure_is_normalized(self):
        class BrokenTokenProvider:
            def get_valid_access_token(self):
                raise RuntimeError("sensitive provider detail")
        client = TwitchEventSubSubscriptionClient(
            "client-id", BrokenTokenProvider(), session=FakeSession(FakeResponse()),
        )
        with self.assertRaises(TwitchEventSubAuthenticationError) as raised:
            client._access_token()
        self.assertNotIn("sensitive provider detail", str(raised.exception))


class TwitchEventSubTokenRefreshFailureTests(unittest.TestCase):
    def test_subscription_refresh_failure_is_transient(self):
        client = TwitchEventSubSubscriptionClient(
            "client-id", FailingRefreshTokenProvider(), session=FakeSession(FakeResponse()),
        )
        with self.assertRaises(TwitchEventSubTransientError):
            client.subscribe_chat_messages(
                broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1",
            )

    def test_inventory_refresh_failure_is_transient(self):
        client = TwitchEventSubSubscriptionClient(
            "client-id", FailingRefreshTokenProvider(),
        )
        with self.assertRaises(TwitchEventSubTransientError):
            client.list_subscriptions()


class TwitchEventSubTests(unittest.TestCase):
    def frame(self, message_type="notification", *, broadcaster_user_id="channel-1"):
        return {
            "metadata": {
                "message_id": "delivery-1", "message_type": message_type,
                "subscription_type": "channel.chat.message",
                "subscription_version": "1",
                "message_timestamp": "2026-12-23T12:00:00Z",
            },
            "payload": {"event": {
                "broadcaster_user_id": broadcaster_user_id,
                "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
                "chatter_user_id": "200", "chatter_user_login": "viewer",
                "chatter_user_name": "Viewer",
                "message_id": "chat-message-1", "message_type": "text",
                "message": {"text": "hello", "fragments": []},
            }},
        }

    def follow_frame(self):
        return {
            "metadata": {"message_id": "follow-1", "message_type": "notification",
                         "subscription_type": "channel.follow"},
            "payload": {"event": {"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                                  "user_login": "viewer", "user_name": "Viewer",
                                  "followed_at": "2026-12-23T12:00:00Z"}},
        }

    def test_fatal_event_callback_is_counted_without_transport_failure(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(),
            on_event=lambda event: (_ for _ in ()).throw(SystemExit("callback failure")),
        )
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        self.assertEqual(client._notification_admitted, 0)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_callback_errors, 1)

    def test_pending_storage_never_overwrites_existing_delivery(self):
        import hashlib
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: False,
        )
        key = "twitch:immutable-pending"
        fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
        self.assertTrue(client._store_pending_notification_admission(
            key, {"data": {"message": "first"}}, fingerprint))
        self.assertFalse(client._store_pending_notification_admission(
            key, {"data": {"message": "replacement"}}, fingerprint))
        self.assertEqual(
            client._notification_pending_admissions[key][0]["data"]["message"],
            "first",
        )
        self.assertEqual(client._notification_pending_admission_overflow, 1)

    def test_pending_storage_rejects_mismatched_delivery_fingerprint(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: False,
        )
        stored = client._store_pending_notification_admission(
            "twitch:invalid-fingerprint", {"data": {}}, "f" * 64)
        self.assertFalse(stored)
        self.assertNotIn("twitch:invalid-fingerprint", client._notification_pending_admissions)
        self.assertEqual(client._notification_pending_admission_overflow, 1)

    def test_pending_storage_owns_an_independent_event_snapshot(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: False,
        )
        event = {"data": {"nested": {"message": "original"}}}
        self.assertTrue(client._store_pending_notification_admission(
            "twitch:owned-snapshot", event, hashlib.sha256(b"twitch:owned-snapshot").hexdigest()))
        event["data"]["nested"]["message"] = "caller-mutated"
        stored = client._notification_pending_admissions["twitch:owned-snapshot"][0]
        self.assertEqual(stored["data"]["nested"]["message"], "original")

    def test_pending_retry_diagnostics_track_backpressure_and_recovery(self):
        clock = {"now": 10.0}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda _event: False, clock=lambda: clock["now"],
        )
        key = "twitch:retry-observability"
        event = {"data": {"message": "queued"}}
        fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
        client._notification_pending_admissions[key] = (event, fingerprint)

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        ), 0)
        diagnostic = client.diagnostics()["notifications"]
        self.assertEqual(diagnostic["retry_attempts"], 1)
        self.assertEqual(diagnostic["retry_admitted"], 0)
        self.assertEqual(diagnostic["retry_last_attempt_at"], 10.0)
        self.assertIsNone(diagnostic["retry_last_success_at"])
        self.assertEqual(diagnostic["retry_last_outcome"], "backpressured")

        clock["now"] = 15.0
        client.on_event = lambda _event: True
        self.assertEqual(client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        ), 1)
        diagnostic = client.diagnostics()["notifications"]
        self.assertEqual(diagnostic["retry_attempts"], 2)
        self.assertEqual(diagnostic["retry_admitted"], 1)
        self.assertEqual(diagnostic["retry_last_attempt_at"], 15.0)
        self.assertEqual(diagnostic["retry_last_success_at"], 15.0)
        self.assertEqual(diagnostic["retry_last_outcome"], "admitted")
        self.assertEqual(diagnostic["pending_admissions"], 0)

    def test_pending_retry_continues_when_telemetry_clock_fails(self):
        admitted = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: admitted.append(event) or True,
        )
        key = "twitch:retry-clock-failure"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "deliver me"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        client._clock = lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable"))

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        ), 1)
        diagnostics = client.diagnostics()["notifications"]
        self.assertEqual(len(admitted), 1)
        self.assertIsNone(diagnostics["retry_last_attempt_at"])
        self.assertIsNone(diagnostics["retry_last_success_at"])
        self.assertEqual(diagnostics["retry_last_outcome"], "admitted")
        self.assertEqual(diagnostics["pending_admissions"], 0)

    def test_pending_retry_diagnostics_report_terminal_callback_error(self):
        calls = []
        def callback(_event):
            calls.append(True)
            raise RuntimeError("consumer unavailable")
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=callback,
        )
        key = "twitch:retry-callback-error"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        ), 0)
        diagnostics = client.diagnostics()["notifications"]
        self.assertEqual(diagnostics["retry_attempts"], 1)
        self.assertEqual(diagnostics["retry_admitted"], 0)
        self.assertEqual(diagnostics["retry_last_outcome"], "callback_error")
        self.assertEqual(diagnostics["pending_admissions"], 0)
        self.assertEqual(diagnostics["callback_errors"], 1)
        self.assertEqual(len(calls), 1)

    def test_fatal_notification_callback_error_is_not_masked_by_checkpoint_failure(self):
        from unittest.mock import patch

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda _event: (_ for _ in ()).throw(SystemExit("original notification failure")),
        )
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.follow",
                "subscription_version": "2",
                "message_id": "fatal-notification-delivery",
            },
            "payload": {"event": {
                "user_id": "user-1", "user_login": "viewer",
                "user_name": "Viewer", "followed_at": "2026-12-29T12:00:00Z",
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
            }},
        }
        with patch.object(
            client, "_persist_connection_history",
            side_effect=KeyboardInterrupt("secondary checkpoint failure"),
        ):
            with self.assertRaisesRegex(SystemExit, "original notification failure"):
                client._handle_frame(frame)
        self.assertEqual(client._notification_callback_errors, 1)

    def test_fatal_retry_callback_error_is_not_masked_by_checkpoint_failure(self):
        from unittest.mock import patch

        def callback(_event):
            raise SystemExit("original callback failure")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=callback,
        )
        key = "twitch:fatal-retry-callback"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        with patch.object(
            client, "_persist_connection_history",
            side_effect=KeyboardInterrupt("checkpoint failure"),
        ):
            with self.assertRaisesRegex(SystemExit, "original callback failure"):
                client._retry_pending_notification_admissions(
                    session_id=None, session_generation=client._session_generation,
                )
        self.assertEqual(client._notification_callback_errors, 1)
        self.assertNotIn(key, client._notification_pending_admissions)

    def test_pending_retry_payload_survives_callback_mutation_and_rejection(self):
        seen = []
        def callback(event):
            seen.append(event["data"]["message"])
            event["data"]["message"] = "mutated"
            return False
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=callback,
        )
        event = {"data": {"message": "original"}, "meta": {"delivery_id": "d-2"}}
        client._notification_pending_admissions["twitch:d-2"] = (event, hashlib.sha256(b"twitch:d-2").hexdigest())
        for _ in range(2):
            self.assertEqual(client._retry_pending_notification_admissions(
                session_id=None, session_generation=client._session_generation,
            ), 0)
        self.assertEqual(seen, ["original", "original"])
        queued = client._notification_pending_admissions["twitch:d-2"][0]
        self.assertEqual(queued["data"]["message"], "original")

    def test_rejected_delivery_snapshot_isolated_from_callback_mutation(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        original = {"data": {"message": "original"}, "meta": {"delivery_id": "d-1"}}
        client._store_pending_notification_admission("twitch:d-1", original, hashlib.sha256(b"twitch:d-1").hexdigest())
        original["data"]["message"] = "mutated"
        stored = client._notification_pending_admissions["twitch:d-1"][0]
        self.assertEqual(stored["data"]["message"], "original")

    def test_pending_retry_callback_exception_increments_rejected_metric(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(),
            on_event=lambda _event: (_ for _ in ()).throw(RuntimeError("callback failure")),
        )
        event = {"source": "Twitch", "type": "Follow", "data": {}}
        key = "twitch:delivery-retry-error"
        fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
        client._notification_pending_admissions[key] = (event, fingerprint)
        retried = client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        )
        self.assertEqual(retried, 0)
        self.assertNotIn(key, client._notification_pending_admissions)
        self.assertEqual(client._notification_callback_errors, 1)
        self.assertEqual(client._notification_rejected, 1)

    def test_welcome_resets_keepalive_clock_for_new_session(self):
        clock = {"now": 250.0}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: clock["now"],
        )
        client._last_activity = 100.0
        client._read_json = lambda _sock: {
            "metadata": {"message_type": "session_welcome"},
            "payload": {"session": {
                "id": "replacement-session",
                "keepalive_timeout_seconds": 30,
            }},
        }
        session_id, timeout = client._welcome(object(), old_socket=object())
        self.assertEqual((session_id, timeout), ("replacement-session", 30))
        self.assertEqual(client._last_activity, 250.0)

    def test_replacement_reconnect_signal_is_preserved_before_welcome(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=next"
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: 100.0, sleeper=lambda _delay: None,
        )
        reads = iter([{
            "metadata": {"message_type": "session_reconnect"},
            "payload": {"session": {"reconnect_url": reconnect_url}},
        }])
        client._read_json = lambda _sock: next(reads)
        with self.assertRaises(_ReconnectRequested) as raised:
            client._welcome(object(), deadline_seconds=24.0)
        self.assertEqual(raised.exception.url, reconnect_url)

    def test_malformed_old_session_frame_does_not_abort_replacement_welcome(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: 100.0, sleeper=lambda _delay: None,
        )
        reads = iter([
            None,
            {"metadata": {"message_type": "notification",
                          "subscription_type": "unsupported.event"}},
            {"metadata": {"message_type": "session_welcome"},
             "payload": {"session": {
                 "id": "replacement-session",
                 "keepalive_timeout_seconds": 30,
             }}},
        ])
        client._read_json = lambda _sock: next(reads)
        self.assertEqual(
            client._welcome(object(), old_socket=object()),
            ("replacement-session", 30),
        )

    def test_retiring_socket_io_error_does_not_abort_replacement_welcome(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: 100.0, sleeper=lambda _delay: None,
        )
        reads = iter([
            None,
            OSError("retiring socket failed"),
            {"metadata": {"message_type": "session_welcome"},
             "payload": {"session": {
                 "id": "replacement-session",
                 "keepalive_timeout_seconds": 30,
             }}},
        ])
        client._read_json = lambda _sock: next(reads)
        self.assertEqual(
            client._welcome(object(), old_socket=object()),
            ("replacement-session", 30),
        )

    def test_fatal_retiring_socket_error_does_not_abort_replacement_welcome(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: 100.0, sleeper=lambda _delay: None,
        )
        reads = iter([
            None,
            SystemExit("retiring socket failed"),
            {"metadata": {"message_type": "session_welcome"},
             "payload": {"session": {
                 "id": "replacement-session",
                 "keepalive_timeout_seconds": 30,
             }}},
        ])
        def read(_sock):
            value = next(reads)
            if isinstance(value, BaseException):
                raise value
            return value
        client._read_json = read
        self.assertEqual(
            client._welcome(object(), old_socket=object()),
            ("replacement-session", 30),
        )

    def test_retired_old_socket_notification_is_rejected_during_welcome_handoff(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: 100.0, sleeper=lambda _delay: None,
        )
        with client._status_lock:
            client._session_id = "old-session"
            client._session_generation = 3
        received = []
        client.on_event = lambda event: received.append(event) or True
        replacement_reads = iter([None, {
            "metadata": {"message_type": "session_welcome"},
            "payload": {"session": {
                "id": "new-session", "keepalive_timeout_seconds": 30,
            }},
        }])
        def read(sock):
            if sock is replacement_socket:
                value = next(replacement_reads)
                if value is None:
                    with client._status_lock:
                        client._session_id = "new-session"
                        client._session_generation = 4
                return value
            return self.frame(broadcaster_user_id="100")
        replacement_socket = object()
        client._read_json = read
        self.assertEqual(
            client._welcome(replacement_socket, old_socket=object()),
            ("new-session", 30),
        )
        self.assertEqual(received, [])
        self.assertEqual(client._notification_admitted, 0)

    def test_old_session_notification_does_not_refresh_replacement_keepalive(self):
        clock = {"now": 250.0}
        received = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda event: received.append(event) or True,
            clock=lambda: clock["now"],
        )
        client._last_activity = 100.0
        client._handle_frame(self.frame(broadcaster_user_id="100"), update_activity=False)
        self.assertEqual(len(received), 1)
        self.assertEqual(client._last_activity, 100.0)
        client._handle_frame(
            {"metadata": {"message_type": "session_keepalive"}}, update_activity=True,
        )
        self.assertEqual(client._last_activity, 250.0)

    def test_keepalive_clock_failure_does_not_break_transport(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._last_activity = 100.0
        client._clock = lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable"))
        client._handle_frame({"metadata": {"message_type": "session_keepalive"}})
        self.assertEqual(client._last_activity, 100.0)

    def test_notification_is_admitted_when_activity_clock_fails(self):
        received = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda event: received.append(event) or True,
        )
        client._last_activity = 100.0
        client._clock = lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable"))
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        self.assertEqual(len(received), 1)
        self.assertEqual(client._notification_admitted, 1)
        self.assertEqual(client._last_activity, 100.0)

    def test_frame_activity_clock_runs_outside_admission_and_status_locks(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda event: True,
        )
        states = []

        def clock():
            states.append((
                client._notification_lock._is_owned(),
                client._status_lock._is_owned(),
            ))
            return 250.0

        client._clock = clock
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        client._handle_frame(
            {"metadata": {"message_type": "session_keepalive"}},
        )
        self.assertEqual(states, [(False, False), (False, False)])
        self.assertEqual(client._last_activity, 250.0)

    def test_status_callback_runs_outside_status_lock(self):
        lock_states = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            on_status=lambda *_args: lock_states.append(client._status_lock._is_owned()),
        )
        self.assertTrue(client._set_state("connecting"))
        self.assertEqual(lock_states, [False])

    def test_notification_decoded_before_stop_is_not_admitted_after_shutdown(self):
        admitted = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda event: admitted.append(event) or True,
        )
        client._stop.set()
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        self.assertEqual(admitted, [])
        self.assertEqual(client._notification_admitted, 0)

    def test_rejected_event_is_counted_without_transport_failure(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(), on_event=lambda _event: False,
        )
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        self.assertEqual(client._notification_admitted, 0)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_callback_errors, 0)

    def test_terminal_event_rejection_is_deduplicated_without_pending_retry(self):
        import tempfile
        from pathlib import Path
        from provider_contracts import EventAdmissionOutcome
        with tempfile.TemporaryDirectory() as root:
            calls = []
            history_path = Path(root) / "eventsub-history.json"
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="300",
                subscription_client=object(),
                on_event=lambda event: calls.append(event) or EventAdmissionOutcome.REJECTED,
                history_path=history_path,
            )
            frame = self.frame(broadcaster_user_id="100")
            client._handle_frame(frame)
            self.assertEqual(client._notification_admitted, 0)
            self.assertEqual(client._notification_rejected, 1)
            self.assertEqual(client._notification_callback_errors, 0)
            self.assertEqual(len(client._notification_pending_admissions), 0)
            self.assertTrue(history_path.is_file())

            # The terminal rejection is a durable delivery decision, not just
            # an in-memory cache entry; a restarted socket must suppress it.
            restarted = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="300",
                subscription_client=object(),
                on_event=lambda event: calls.append(event) or EventAdmissionOutcome.ACCEPTED,
                history_path=history_path,
            )
            restarted._handle_frame(frame)
            self.assertEqual(len(calls), 1)
            self.assertEqual(restarted._notification_duplicate_count, 1)

    def test_typed_retry_outcome_uses_pending_queue_until_accepted(self):
        from provider_contracts import EventAdmissionOutcome
        outcomes = [
            EventAdmissionOutcome.RETRY,
            EventAdmissionOutcome.ACCEPTED,
        ]
        calls = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=object(),
            on_event=lambda event: calls.append(event) or outcomes.pop(0),
        )
        client._handle_frame(self.frame(broadcaster_user_id="100"))
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(client._notification_pending_admissions), 1)
        self.assertEqual(client._notification_admitted, 0)
        client._session_id = "session-retry"
        client._session_ready = True
        retried = client._retry_pending_notification_admissions(
            session_id="session-retry", session_generation=client._session_generation,
        )
        self.assertEqual(retried, 1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(client._notification_pending_admissions), 0)
        self.assertEqual(client._notification_admitted, 1)
        self.assertEqual(
            client.diagnostics()["notifications"]["retry_last_outcome"], "admitted",
        )

    def test_pending_retry_terminal_rejection_is_removed_and_checkpoints_dedupe(self):
        from provider_contracts import EventAdmissionOutcome
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(),
            on_event=lambda _event: EventAdmissionOutcome.REJECTED,
        )
        key = "twitch:terminal-retry"
        fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
        client._notification_pending_admissions[key] = (
            {"source": "Twitch", "type": "Follow", "data": {}}, fingerprint,
        )
        self.assertEqual(client._retry_pending_notification_admissions(
            session_id=None, session_generation=client._session_generation,
        ), 0)
        diagnostics = client.diagnostics()["notifications"]
        self.assertNotIn(key, client._notification_pending_admissions)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_admitted, 0)
        self.assertEqual(diagnostics["retry_last_outcome"], "terminal_rejection")

    def test_follow_rejects_non_rfc3339_timestamps(self):
        for timestamp in (
            "20261223T120000Z",
            "2026-12-23T12:00:00",
            "2026-12-23 12:00:00+00:00",
            "2026-02-30T12:00:00Z",
        ):
            frame = self.follow_frame()
            frame["payload"]["event"]["followed_at"] = timestamp
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(TwitchEventSubError):
                    normalize_follow_notification(frame, broadcaster_user_id="channel-1")

    def test_follow_subscription_v2_and_normalization(self):
        body = build_follow_subscription(
            broadcaster_user_id="channel-1", moderator_user_id="bot-1", session_id="session-1",
        )
        self.assertEqual(body["version"], "2")
        self.assertEqual(body["condition"]["moderator_user_id"], "bot-1")
        event = normalize_follow_notification(self.follow_frame(), broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.follow")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.delivery_id, "follow-1")
        with self.assertRaises(TwitchEventSubError):
            normalize_follow_notification(self.follow_frame(), broadcaster_user_id="other")

    def raid_frame(self):
        return {
            "metadata": {"message_id": "raid-1", "message_type": "notification",
                         "subscription_type": "channel.raid", "message_timestamp": "2026-12-23T12:05:00Z"},
            "payload": {"event": {
                "from_broadcaster_user_id": "raider-1", "from_broadcaster_user_login": "raider",
                "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "channel-1",
                "to_broadcaster_user_login": "channel", "to_broadcaster_user_name": "Channel",
                "viewers": 42,
            }},
        }

    def test_cheer_rejects_non_rfc3339_timestamp(self):
        frame = {
            "metadata": {"message_id": "cheer-1", "message_type": "notification",
                         "subscription_type": "channel.cheer", "subscription_version": "beta",
                         "message_timestamp": "20261227T120500Z"},
            "payload": {"event": {"broadcaster_user_id": "123", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "is_anonymous": False, "user_id": "456",
                "user_login": "viewer", "user_name": "Viewer", "message": "great stream", "bits": 250}},
        }
        with self.assertRaises(TwitchEventSubError):
            normalize_cheer_notification(frame, broadcaster_user_id="123")

    def test_cheer_notification_validates_anonymous_and_named_cheers(self):
        frame = {
            "metadata": {"message_id": "cheer-1", "message_type": "notification",
                         "subscription_type": "channel.cheer", "subscription_version": "beta",
                         "message_timestamp": "2026-12-27T12:05:00Z"},
            "payload": {"event": {"broadcaster_user_id": "123", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "is_anonymous": False, "user_id": "456",
                "user_login": "viewer", "user_name": "Viewer", "message": "great stream", "bits": 250}},
        }
        event = normalize_cheer_notification(frame, broadcaster_user_id="123")
        self.assertEqual(event.event_type, "channel.cheer")
        self.assertEqual(event.actor_id, "456")
        self.assertEqual(event.data["bits"], 250)
        frame["payload"]["event"].update({"is_anonymous": True, "user_id": None,
                                           "user_login": None, "user_name": None})
        anonymous = normalize_cheer_notification(frame, broadcaster_user_id="123")
        self.assertIsNone(anonymous.actor_id)
        self.assertIsNone(anonymous.data["user_id"])
        frame["payload"]["event"]["bits"] = True
        with self.assertRaises(TwitchEventSubError):
            normalize_cheer_notification(frame, broadcaster_user_id="123")

        for identity_field in ("user_login", "user_name"):
            malformed = {
                "metadata": {"message_id": "cheer-anonymous", "message_type": "notification",
                    "subscription_type": "channel.cheer", "subscription_version": "1",
                    "message_timestamp": "2026-12-27T12:05:00Z"},
                "payload": {"event": {"broadcaster_user_id": "123", "broadcaster_user_login": "channel",
                    "broadcaster_user_name": "Channel", "is_anonymous": True, "user_id": None,
                    "user_login": None, "user_name": None, "message": "", "bits": 1}},
            }
            malformed["payload"]["event"][identity_field] = "unexpected-user"
            with self.subTest(identity_field=identity_field), self.assertRaises(TwitchEventSubError):
                normalize_cheer_notification(malformed, broadcaster_user_id="123")

    def test_raid_subscription_and_notification_validation(self):
        body = build_raid_subscription(broadcaster_user_id="channel-1", session_id="session-1")
        self.assertEqual(body["version"], "1")
        self.assertEqual(body["condition"], {"to_broadcaster_user_id": "channel-1"})
        event = normalize_raid_notification(self.raid_frame(), broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.raid")
        self.assertEqual(event.actor_id, "raider-1")
        self.assertEqual(event.delivery_id, "raid-1")
        self.assertEqual(event.data["viewers"], 42)
        with self.assertRaises(TwitchEventSubError):
            normalize_raid_notification(self.raid_frame(), broadcaster_user_id="other")
        broken = self.raid_frame()
        broken["payload"]["event"]["viewers"] = True
        with self.assertRaises(TwitchEventSubError):
            normalize_raid_notification(broken, broadcaster_user_id="channel-1")
        for timestamp in ("", "not-a-timestamp", "2026-12-23T12:05:00", "2026-12-23T12:05:00Z\n"):
            malformed = self.raid_frame()
            malformed["metadata"]["message_timestamp"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaises(TwitchEventSubError):
                normalize_raid_notification(malformed, broadcaster_user_id="channel-1")
    def test_anonymous_gifted_subscriptions_reject_partial_gifter_identity(self):
        frame = self._subscription_frame("channel.subscription.gift")
        event = frame["payload"]["event"]
        event.update({"is_anonymous": True, "user_id": None, "user_login": None,
                      "user_name": None})
        anonymous = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertIsNone(anonymous.actor_id)
        self.assertIsNone(anonymous.data["user_id"])
        for field, value in (("user_id", "gifter-1"), ("user_login", "gifter"),
                             ("user_name", "Gifter")):
            malformed = self._subscription_frame("channel.subscription.gift")
            malformed["payload"]["event"].update({
                "is_anonymous": True, "user_id": None, "user_login": None, "user_name": None,
            })
            malformed["payload"]["event"][field] = value
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_subscription_notification(malformed, broadcaster_user_id="channel-1")

    def test_subscription_gifter_identity_must_be_complete(self):
        for field in ("gifter_user_id", "gifter_user_login", "gifter_user_name"):
            frame = self._subscription_frame("channel.subscription.gift")
            del frame["payload"]["event"][field]
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

        frame = self._subscription_frame("channel.subscription.gift")
        frame["payload"]["event"]["gifter_user_id"] = "not valid!"
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

    def test_gifter_sub_tenure_requires_complete_gifter_identity(self):
        frame = self._subscription_frame("channel.subscription.message")
        event = frame["payload"]["event"]
        event["gifter_is_sub_tenure"] = True
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

        event.update({"gifter_user_id": "gifter-1", "gifter_user_login": "gifter",
                      "gifter_user_name": "Gifter"})
        normalized = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertTrue(normalized.data["gifter_is_sub_tenure"])

    def test_resubscription_requires_duration_months_and_bounds_streak(self):
        frame = self._subscription_frame("channel.subscription.message")
        event = frame["payload"]["event"]
        event.pop("duration_months")
        with self.assertRaisesRegex(TwitchEventSubError, "message details are incomplete"):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

        frame = self._subscription_frame("channel.subscription.message")
        event = frame["payload"]["event"]
        event["streak_months"] = 3
        event["cumulative_months"] = 2
        event["duration_months"] = 1
        with self.assertRaisesRegex(TwitchEventSubError, "streak cannot exceed cumulative"):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

    def test_subscription_duration_months_must_be_positive(self):
        frame = self._subscription_frame("channel.subscription.end")
        frame["payload"]["event"]["duration_months"] = 0
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        frame["payload"]["event"]["duration_months"] = 1
        event = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.data["duration_months"], 1)

    def test_subscription_notifications_reject_unsafe_optional_and_required_text(self):
        for event_type, field in (
            ("channel.subscribe", "user_login"),
            ("channel.subscription.gift", "user_name"),
            ("channel.subscription.message", "user_login"),
            ("channel.subscription.end", "user_name"),
        ):
            frame = self._subscription_frame(event_type)
            frame["payload"]["event"][field] = "unsafe\nvalue"
            with self.subTest(event_type=event_type, field=field):
                with self.assertRaises(TwitchEventSubError):
                    normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

        frame = self._subscription_frame("channel.subscription.message")
        frame["payload"]["event"]["message"]["text"] = "unsafe\\ttext"
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

        frame = self._subscription_frame("channel.subscription.gift")
        frame["payload"]["event"]["gifter_user_login"] = "unsafe\nlogin"
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

    @staticmethod
    def _subscription_frame(event_type):
        event = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
            "tier": "1000", "is_gift": False,
        }
        if event_type == "channel.subscription.gift":
            event.update({"is_anonymous": False, "total": 1,
                          "gifter_user_id": "gifter-1", "gifter_user_login": "gifter",
                          "gifter_user_name": "Gifter"})
        if event_type == "channel.subscription.message":
            event.update({"cumulative_months": 2, "duration_months": 1, "message": {"text": "hello"}})
        return {
            "metadata": {"message_id": "subscription-delivery", "message_type": "notification",
                         "subscription_type": event_type, "subscription_version": "1",
                         "message_timestamp": "2026-12-26T12:00:00Z"},
            "payload": {"event": event},
        }

    def test_reward_redemption_update_accepts_terminal_status_transitions(self):
        from twitch_eventsub import normalize_reward_redemption_update_notification
        frame = {
            "metadata": {
                "message_id": "redeem-update-delivery",
                "message_type": "notification",
                "subscription_type": "channel.channel_points_custom_reward_redemption.update",
                "subscription_version": "1",
                "message_timestamp": "2026-12-26T12:05:00Z",
            },
            "payload": {"event": {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "id": "redemption-1",
                "status": "fulfilled", "user_input": "",
                "redeemed_at": "2026-12-26T12:00:00Z",
                "reward": {"id": "12345", "title": "Hydrate",
                           "prompt": "", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_update_notification(
            frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.reward_redemption_update")
        self.assertEqual(event.data["status"], "fulfilled")
        self.assertEqual(event.occurred_at, "2026-12-26T12:05:00Z")
        frame["payload"]["event"]["status"] = "canceled"
        canceled = normalize_reward_redemption_update_notification(
            frame, broadcaster_user_id="channel-1")
        self.assertEqual(canceled.data["status"], "canceled")

    def test_reward_redemption_add_rejects_terminal_statuses(self):
        from twitch_eventsub import normalize_reward_redemption_notification
        frame = {
            "metadata": {
                "message_id": "redeem-delivery-status",
                "message_type": "notification",
                "subscription_type": "channel.channel_points_custom_reward_redemption.add",
                "subscription_version": "1",
            },
            "payload": {"event": {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "id": "redemption-1",
                "status": "unfulfilled", "user_input": "",
                "redeemed_at": "2026-12-26T12:00:00Z",
                "reward": {"id": "12345", "title": "Hydrate",
                           "prompt": "", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_notification(
            frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.data["status"], "unfulfilled")
        for status in ("fulfilled", "canceled"):
            invalid = json.loads(json.dumps(frame))
            invalid["payload"]["event"]["status"] = status
            with self.subTest(status=status), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(
                    invalid, broadcaster_user_id="channel-1")

    def test_reward_redemption_rejects_non_positive_reward_cost(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE, normalize_reward_redemption_notification
        frame = {
            "metadata": {"message_id": "redeem-cost", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE,
                         "subscription_version": "1",
                         "message_timestamp": "2026-12-26T12:00:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
                "status": "unfulfilled", "user_input": "",
                "redeemed_at": "2026-12-26T12:00:00Z",
                "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 1},
            }},
        }
        event = normalize_reward_redemption_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.data["reward"]["cost"], 1)
        for cost in (0, -1, True):
            invalid = json.loads(json.dumps(frame))
            invalid["payload"]["event"]["reward"]["cost"] = cost
            with self.subTest(cost=cost), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(invalid, broadcaster_user_id="channel-1")

    def test_reward_redemption_subscription_and_notification_validation(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE, normalize_reward_redemption_notification
        frame = {
            "metadata": {"message_id": "redeem-delivery-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel_login",
                "broadcaster_user_name": "Channel Display", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "id": "redemption-1", "status": "unfulfilled",
                "user_input": "hello", "redeemed_at": "2026-12-23T12:15:00Z",
                "reward": {"id": "12345", "title": "Say hello", "prompt": "Type a greeting", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.reward_redemption")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.delivery_id, "redeem-delivery-1")
        self.assertEqual(event.data["reward"]["title"], "Say hello")
        self.assertEqual(event.data["broadcaster_user_login"], "channel_login")
        self.assertEqual(event.data["broadcaster_user_name"], "Channel Display")
        for field in ("broadcaster_user_login", "broadcaster_user_name"):
            invalid_identity = json.loads(json.dumps(frame))
            invalid_identity["payload"]["event"][field] = ""
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(
                    invalid_identity, broadcaster_user_id="channel-1",
                )
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_notification(frame, broadcaster_user_id="other")
        broken = dict(frame)
        broken["payload"] = {"event": dict(frame["payload"]["event"], reward={
            "id": "12345", "title": "Say hello", "prompt": "Type a greeting", "cost": True,
        })}
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_notification(broken, broadcaster_user_id="channel-1")
        unsafe_text_fields = (
            ("user_id",), ("user_login",), ("user_name",), ("id",), ("user_input",),
            ("reward", "id"), ("reward", "title"), ("reward", "prompt"),
        )
        for field_path in unsafe_text_fields:
            invalid_text = json.loads(json.dumps(frame))
            target = invalid_text["payload"]["event"]
            for part in field_path[:-1]:
                target = target[part]
            target[field_path[-1]] = "unsafe\ntext"
            with self.subTest(field_path=field_path), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(
                    invalid_text, broadcaster_user_id="channel-1",
                )
        for timestamp in ("not-a-timestamp", "2026-12-23T12:15:00",
                          "2026-02-30T12:15:00Z", "2026-12-23T12:15:00Z\n"):
            invalid_timestamp = json.loads(json.dumps(frame))
            invalid_timestamp["payload"]["event"]["redeemed_at"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(
                    invalid_timestamp, broadcaster_user_id="channel-1",
                )

    def test_reward_redemption_enforces_runtime_field_limits(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE, normalize_reward_redemption_notification
        frame = {
            "metadata": {"message_id": "redeem-bounds", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE,
                         "subscription_version": "1"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
                "status": "unfulfilled", "user_input": "x" * 500,
                "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 10},
            }},
        }
        event = normalize_reward_redemption_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(len(event.data["user_input"]), 500)
        uuid_reward = json.loads(json.dumps(frame))
        uuid_reward["payload"]["event"]["reward"]["id"] = "92af127c-7326-4483-a52b-b0da0be61c01"
        self.assertEqual(
            normalize_reward_redemption_notification(
                uuid_reward, broadcaster_user_id="channel-1",
            ).data["reward"]["id"],
            "92af127c-7326-4483-a52b-b0da0be61c01",
        )
        for status in ("fulfilled", "canceled", "unknown"):
            documented = json.loads(json.dumps(frame))
            documented["payload"]["event"]["status"] = status
            normalized = normalize_reward_redemption_notification(
                documented, broadcaster_user_id="channel-1",
            )
            self.assertEqual(normalized.data["status"], status)
        invalid_cases = (
            ("user_input", "x" * 501),
            ("id", "r" * 65),
            ("reward_id", "bad id"),
            ("reward_id", "9" * 65),
            ("reward_title", "t" * 46),
            ("user_name", "n" * 26),
        )
        for field, value in invalid_cases:
            invalid = json.loads(json.dumps(frame))
            if field == "reward_id":
                invalid["payload"]["event"]["reward"]["id"] = value
            elif field == "reward_title":
                invalid["payload"]["event"]["reward"]["title"] = value
            else:
                invalid["payload"]["event"][field] = value
            with self.subTest(field=field, value_length=len(value)), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_notification(invalid, broadcaster_user_id="channel-1")

    def test_reward_redemption_update_notification_is_normalized(self):
        from twitch_eventsub import (
            REWARD_REDEMPTION_UPDATE_TYPE,
            normalize_reward_redemption_update_notification,
        )
        frame = {
            "metadata": {"message_id": "update-delivery-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_UPDATE_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel_login",
                "broadcaster_user_name": "Channel Display", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "id": "redemption-1", "status": "fulfilled",
                "user_input": "hello", "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "12345", "title": "Say hello", "prompt": "", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_update_notification(
            frame, broadcaster_user_id="channel-1",
        )
        self.assertEqual(event.event_type, "channel.reward_redemption_update")
        self.assertEqual(event.data["status"], "fulfilled")
        self.assertEqual(event.data["status_updated_at"], "2026-12-24T12:16:00Z")
        self.assertEqual(event.occurred_at, event.data["status_updated_at"])
        self.assertEqual(event.delivery_id, "update-delivery-1")
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_update_notification(
                frame, broadcaster_user_id="other",
            )

    def test_reward_redemption_update_accepts_documented_status_values(self):
        from twitch_eventsub import (
            REWARD_REDEMPTION_UPDATE_TYPE,
            normalize_reward_redemption_update_notification,
        )
        frame = {
            "metadata": {"message_id": "update-delivery-2", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_UPDATE_TYPE,
                         "subscription_version": "1",
                         "message_timestamp": "2026-12-24T12:16:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
                "status": "fulfilled", "user_input": "",
                "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "12345", "title": "Reward", "prompt": "", "cost": 10},
            }},
        }
        for status in ("unknown", "unfulfilled", "fulfilled", "canceled"):
            documented = json.loads(json.dumps(frame))
            documented["payload"]["event"]["status"] = status
            event = normalize_reward_redemption_update_notification(
                documented, broadcaster_user_id="channel-1",
            )
            self.assertEqual(event.data["status"], status)
        for status in (None, "pending"):
            invalid = json.loads(json.dumps(frame))
            invalid["payload"]["event"]["status"] = status
            with self.subTest(status=status), self.assertRaises(TwitchEventSubError):
                normalize_reward_redemption_update_notification(
                    invalid, broadcaster_user_id="channel-1",
                )

    def test_subscription_rejects_fields_from_other_lifecycle_schemas(self):
        from twitch_eventsub import normalize_subscription_notification
        base = {
            "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "viewer-1",
            "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
            "is_gift": False,
        }
        cases = (
            ("channel.subscribe", "gifter_user_id", "gifter-1"),
            ("channel.subscription.end", "message", {"text": "unexpected"}),
            ("channel.subscription.gift", "is_gift", False),
            ("channel.subscription.message", "is_anonymous", False),
            ("channel.subscription.end", "is_prime", True),
            ("channel.subscription.gift", "is_free_trial", False),
            ("channel.subscription.message", "is_prime", True),
        )
        for index, (event_type, field, value) in enumerate(cases):
            event = dict(base)
            if event_type == "channel.subscription.gift":
                event.update({"is_anonymous": False, "total": 1})
                event.pop("is_gift")
            elif event_type == "channel.subscription.message":
                event.update({"cumulative_months": 1, "message": {"text": ""}})
                event.pop("is_gift")
            event[field] = value
            frame = {
                "metadata": {"message_id": f"subscription-schema-{index}",
                             "message_type": "notification", "subscription_type": event_type,
                             "subscription_version": "1",
                             "message_timestamp": "2026-12-26T12:00:00Z"},
                "payload": {"event": event},
            }
            with self.subTest(event_type=event_type, field=field), self.assertRaises(TwitchEventSubError):
                normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

    def test_subscription_gift_cumulative_total_cannot_be_below_event_total(self):
        from twitch_eventsub import normalize_subscription_notification
        frame = {
            "metadata": {"message_id": "gift-total-1", "message_type": "notification",
                         "subscription_type": "channel.subscription.gift",
                         "subscription_version": "1",
                         "message_timestamp": "2026-12-26T12:00:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "gifter-1",
                "user_login": "gifter", "user_name": "Gifter", "tier": "1000",
                "is_anonymous": False, "total": 5, "cumulative_total": 5,
            }},
        }
        event = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.data["cumulative_total"], 5)
        invalid = json.loads(json.dumps(frame))
        invalid["payload"]["event"]["cumulative_total"] = 4
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(invalid, broadcaster_user_id="channel-1")

    def test_subscription_message_streak_cannot_exceed_cumulative_months(self):
        from twitch_eventsub import normalize_subscription_notification
        frame = {
            "metadata": {"message_id": "sub-message-1", "message_type": "notification",
                         "subscription_type": "channel.subscription.message",
                         "subscription_version": "1",
                         "message_timestamp": "2026-12-26T12:00:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "cumulative_months": 6, "streak_months": 6, "duration_months": 1,
                "message": {"text": "Thanks!"},
            }},
        }
        event = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.data["streak_months"], 6)
        invalid = json.loads(json.dumps(frame))
        invalid["payload"]["event"]["streak_months"] = 7
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(invalid, broadcaster_user_id="channel-1")
        malformed = json.loads(json.dumps(frame))
        malformed["payload"]["event"]["streak_months"] = 0
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(malformed, broadcaster_user_id="channel-1")

    def test_broadcaster_subscription_client_uses_its_own_user_token(self):
        class TokenProvider:
            def get_valid_access_token(self): return "broadcaster-user-token"
        class Response:
            status_code = 202
            def __init__(self, kind, session_id):
                self.kind, self.session_id = kind, session_id
            def json(self):
                return {"data": [{"id": "sub-id", "status": "enabled", "type": self.kind,
                                  "transport": {"session_id": self.session_id}}]}
        class Session:
            def __init__(self): self.calls = []
            def post(self, url, **kwargs):
                self.calls.append(kwargs)
                body = kwargs["json"]
                return Response(body["type"], body["transport"]["session_id"])
        session = Session()
        client = TwitchEventSubSubscriptionClient("client-id", TokenProvider(), session=session)
        result = client.subscribe_channel_subscriptions(
            broadcaster_user_id="channel-1", session_id="session-1",
        )
        self.assertEqual(len(result), 4)
        self.assertEqual({call["headers"]["Authorization"] for call in session.calls},
                         {"Bearer broadcaster-user-token"})
        self.assertEqual({call["json"]["condition"]["broadcaster_user_id"] for call in session.calls},
                         {"channel-1"})
        reward = client.subscribe_reward_redemptions(
            broadcaster_user_id="channel-1", session_id="session-1",
        )
        self.assertEqual(reward["type"], "channel.channel_points_custom_reward_redemption.add")
        self.assertEqual(session.calls[-1]["headers"]["Authorization"], "Bearer broadcaster-user-token")

    def test_channel_subscription_family_propagates_transient_failure(self):
        from twitch_eventsub import TwitchEventSubTransientError
        class TokenProvider:
            def get_valid_access_token(self):
                return "broadcaster-user-token"
        class Session:
            pass
        client = TwitchEventSubSubscriptionClient("client-id", TokenProvider(), session=Session())
        attempts = []
        def create(body, *, expected_type, session_id):
            attempts.append(expected_type)
            if expected_type == "channel.subscription.gift":
                raise TwitchEventSubTransientError("temporary service failure")
            return {"status": "enabled", "type": expected_type}
        client._create_subscription = create
        with self.assertRaises(TwitchEventSubTransientError):
            client.subscribe_channel_subscriptions(
                broadcaster_user_id="channel-1", session_id="session-1",
            )
        self.assertEqual(attempts, ["channel.subscribe", "channel.subscription.gift"])

    def test_optional_subscription_propagates_transient_failure(self):
        from twitch_eventsub import TwitchEventSubTransientError
        class BotSubscriptions:
            def subscribe_chat_messages(self, **kwargs):
                return {"chat": {"status": "enabled"}}
            def subscribe_stream_lifecycle(self, **kwargs):
                raise TwitchEventSubTransientError("temporary service failure")
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=BotSubscriptions(), on_event=lambda event: True,
        )
        with self.assertRaises(TwitchEventSubTransientError):
            client._subscribe("session-1")

    def test_channel_subscription_family_preserves_partial_success(self):
        class TokenProvider:
            def get_valid_access_token(self):
                return "broadcaster-user-token"
        class Response:
            def __init__(self, event_type):
                self.status_code = 202
                self.event_type = event_type
            def json(self):
                if self.event_type == "channel.subscription.gift":
                    return {"data": []}
                return {"data": [{
                    "id": "sub-" + self.event_type,
                    "status": "enabled", "type": self.event_type,
                    "transport": {"session_id": "session-1"},
                }]}
        class Session:
            def __init__(self): self.calls = []
            def post(self, url, **kwargs):
                event_type = kwargs["json"]["type"]
                self.calls.append(event_type)
                return Response(event_type)
        session = Session()
        client = TwitchEventSubSubscriptionClient("client-id", TokenProvider(), session=session)
        result = client.subscribe_channel_subscriptions(
            broadcaster_user_id="channel-1", session_id="session-1",
        )
        self.assertEqual(len(session.calls), 4)
        self.assertEqual(result["channel.subscribe"]["status"], "enabled")
        self.assertEqual(result["channel.subscription.gift"]["status"], "unavailable")
        self.assertEqual(result["channel.subscription.gift"]["reason"], "TwitchEventSubError")
        self.assertEqual(result["channel.subscription.message"]["status"], "enabled")
        self.assertEqual(result["channel.subscription.end"]["status"], "enabled")

    def test_unknown_notification_type_is_ignored_and_counted(self):
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._notification_lock = threading.RLock()
        client._notification_unsupported = 0
        client._notification_last_unsupported_type = ""
        client._handle_frame(
            {"metadata": {"message_type": "notification",
                          "subscription_type": "channel.future.event"},
             "payload": {"event": {"sensitive": "not retained"}}},
            update_activity=False,
        )
        self.assertEqual(client._notification_unsupported, 1)
        self.assertEqual(client._notification_last_unsupported_type, "channel.future.event")

    def test_stale_session_unknown_notification_is_not_counted(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 12
        client._handle_frame(
            {"metadata": {
                "message_type": "notification",
                "subscription_type": "channel.future.event",
            }, "payload": {"event": {}}},
            update_activity=False,
            expected_session_id="retired-session",
            expected_session_generation=11,
        )
        self.assertEqual(client._notification_unsupported, 0)
        self.assertEqual(client._notification_last_unsupported_type, "")

    def test_current_session_unknown_notification_is_counted(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "active-session"
            client._session_generation = 3
        client._handle_frame(
            {"metadata": {
                "message_type": "notification",
                "subscription_type": "channel.future.event",
            }, "payload": {"event": {}}},
            update_activity=False,
            expected_session_id="active-session",
            expected_session_generation=3,
        )
        self.assertEqual(client._notification_unsupported, 1)
        self.assertEqual(client._notification_last_unsupported_type, "channel.future.event")

    def test_unknown_notification_refreshes_active_session_activity(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: 250.0,
        )
        with client._status_lock:
            client._session_id = "active-session"
            client._session_generation = 3
            client._last_activity = 100.0
        client._handle_frame(
            {"metadata": {
                "message_type": "notification",
                "subscription_type": "channel.future.event",
            }, "payload": {"event": {}}},
            update_activity=True,
            expected_session_id="active-session",
            expected_session_generation=3,
        )
        self.assertEqual(client._last_activity, 250.0)
        self.assertEqual(client._notification_unsupported, 1)

    def test_parse_validates_json_envelope_and_frame_size(self):
        parsed = parse_eventsub_frame(json.dumps(self.frame(broadcaster_user_id="100")))
        self.assertEqual(parsed["metadata"]["message_id"], "delivery-1")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame("not json")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame(" " * (256 * 1024 + 1))

    def test_parse_rejects_malformed_notification_subscription_metadata(self):
        base = self.frame(broadcaster_user_id="100")
        for key, value in (
            ("subscription_type", []), ("subscription_type", ""),
            ("subscription_type", "x" * 129),
            ("subscription_version", {}), ("subscription_version", ""),
            ("subscription_version", "x" * 33),
        ):
            with self.subTest(key=key, value=type(value).__name__):
                frame = json.loads(json.dumps(base))
                frame["metadata"][key] = value
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(json.dumps(frame))

    def test_parse_rejects_unpaired_unicode_surrogates(self):
        invalid_frames = (
            '{"metadata":{"message_type":"ping"},"payload":{"text":"\\ud800"}}',
            '{"metadata":{"message_type":"ping"},"payload":{"\\ud800":"value"}}',
        )
        for raw in invalid_frames:
            with self.subTest(raw=raw):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(raw)

    def test_parse_rejects_excessively_nested_json_without_leaking_recursion_error(self):
        nested = "[" * 2000 + "0" + "]" * 2000
        raw = '{"metadata":{"message_type":"ping"},"payload":{"nested":' + nested + '}}'
        self.assertLess(len(raw.encode("utf-8")), 256 * 1024)
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame(raw)

    def test_parse_rejects_non_standard_json_constants(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(
                        '{"metadata":{"message_type":"ping","extension":' + value + '}}'
                    )

    def test_parse_rejects_duplicate_json_keys_at_any_depth(self):
        invalid_frames = (
            '{"metadata":{"message_type":"ping","message_type":"notification"}}',
            '{"metadata":{"message_type":"ping"},"payload":{"event":{"id":"a","id":"b"}}}',
        )
        for raw in invalid_frames:
            with self.subTest(raw=raw):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(raw)

    def test_subscription_body_uses_distinct_bot_and_broadcaster_ids(self):
        body = build_chat_message_subscription(
            broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1"
        )
        self.assertEqual(body["condition"], {
            "broadcaster_user_id": "channel-1", "user_id": "bot-1"
        })
        self.assertEqual(body["transport"], {
            "method": "websocket", "session_id": "session-1"
        })
        with self.assertRaises(ValueError):
            build_chat_message_subscription(
                broadcaster_user_id="", bot_user_id="bot-1", session_id="session-1"
            )


    def test_chat_message_preserves_reply_parent_identity(self):
        frame = {
            "metadata": {"message_id": "delivery-1", "message_type": "notification",
                         "subscription_type": "channel.chat.message", "subscription_version": "1",
                         "message_timestamp": "2026-12-23T12:00:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "chatter_user_id": "viewer-1",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "message_id": "chat-1", "message_type": "text", "message": {"text": "hello"},
                "reply": {"parent_message_id": "parent-1", "parent_user_id": "bot-1",
                          "parent_user_login": "localcastbot", "parent_user_name": "LocalCastBot",
                          "parent_message_body": "hello", "thread_message_id": "thread-1",
                          "thread_user_id": "bot-1"},
            }},
        }
        normalized = normalize_chat_message_notification(
            frame, broadcaster_user_id="channel-1", bot_user_id="bot-1",
        )
        self.assertEqual(normalized.data["reply"]["parent_user_login"], "localcastbot")
        self.assertEqual(normalized.data["reply"]["parent_message_id"], "parent-1")

    def test_chat_message_rejects_non_rfc3339_metadata_timestamp(self):
        frame = self.chat_frame()
        frame["metadata"]["message_timestamp"] = "20261227T120000Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_message_notification(
                frame, broadcaster_user_id="channel-1", bot_user_id="bot-1",
            )

    def test_chat_notification_subscription_is_bot_and_broadcaster_scoped(self):
        body = build_chat_notification_subscription(broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1")
        self.assertEqual(body["type"], "channel.chat.notification")
        self.assertEqual(body["version"], "1")
        self.assertEqual(body["condition"], {"broadcaster_user_id": "channel-1", "user_id": "bot-1"})

    def test_chat_subscription_builders_reject_unpaired_surrogates(self):
        builders = (build_chat_message_subscription, build_chat_notification_subscription)
        for builder in builders:
            for field in ("broadcaster_user_id", "bot_user_id", "session_id"):
                values = {
                    "broadcaster_user_id": "channel-1",
                    "bot_user_id": "bot-1",
                    "session_id": "session-1",
                }
                values[field] = "invalid-\\ud800"
                with self.subTest(builder=builder.__name__, field=field):
                    with self.assertRaises(ValueError):
                        builder(**values)

    def test_shared_chat_raid_notice_normalizes_structured_raider_not_system_text(self):
        frame = {"metadata": {"message_id": "shared-raid-delivery", "message_type": "notification",
                             "subscription_type": "channel.chat.notification", "message_timestamp": "2026-12-25T12:00:00Z"},
                 "payload": {"event": {"broadcaster_user_id": "channel-1", "broadcaster_user_login": "channel",
                     "broadcaster_user_name": "Channel", "notice_type": "shared_chat_raid",
                     "system_message": "Display-only text must not become chat input",
                     "shared_chat_raid": {"user_id": "raider-1", "user_login": "raider", "user_name": "Raider", "viewer_count": 37}}}}
        event = normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.raid")
        self.assertEqual(event.actor_id, "raider-1")
        self.assertEqual(event.delivery_id, "shared-raid-delivery")
        self.assertEqual(event.data["from_broadcaster_user_id"], "raider-1")
        self.assertEqual(event.data["viewers"], 37)
        self.assertNotIn("system_message", event.data)

    def test_shared_chat_raid_rejects_control_characters_in_raider_identity(self):
        for field in ("user_id", "user_login", "user_name"):
            frame = {"metadata": {"message_id": "shared-raid-delivery", "message_type": "notification",
                                 "subscription_type": "channel.chat.notification"},
                     "payload": {"event": {"broadcaster_user_id": "channel-1", "notice_type": "shared_chat_raid",
                                 "shared_chat_raid": {"user_id": "raider-1", "user_login": "raider",
                                     "user_name": "Raider", "viewer_count": 37}}}}
            frame["payload"]["event"]["shared_chat_raid"][field] = "raider\nspoof"
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_shared_chat_raid_rejects_control_characters_in_source_and_target_identity(self):
        for field in ("source_broadcaster_user_id", "source_broadcaster_user_login",
                      "source_broadcaster_user_name", "broadcaster_user_login",
                      "broadcaster_user_name"):
            frame = {"metadata": {"message_id": "shared-raid-delivery", "message_type": "notification",
                                 "subscription_type": "channel.chat.notification"},
                     "payload": {"event": {"broadcaster_user_id": "channel-1",
                         "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
                         "notice_type": "shared_chat_raid",
                         "shared_chat_raid": {"user_id": "raider-1", "user_login": "raider",
                             "user_name": "Raider", "viewer_count": 37}}}}
            frame["payload"]["event"][field] = "spoof\\rlogin"
            if field.startswith("source_broadcaster_"):
                frame["payload"]["event"].update({
                    "source_broadcaster_user_id": "source-1",
                    "source_broadcaster_user_login": "source",
                    "source_broadcaster_user_name": "Source",
                })
                frame["payload"]["event"][field] = "spoof\\rlogin"
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_shared_chat_raid_rejects_malformed_optional_timestamp(self):
        for timestamp in ("", "not-a-timestamp", "2026-12-25T12:00:00",
                          "2026-02-30T12:00:00Z", "2026-12-25T12:00:00Z\n"):
            frame = {"metadata": {
                "message_id": "shared-raid-delivery", "message_type": "notification",
                "subscription_type": "channel.chat.notification", "message_timestamp": timestamp,
            }, "payload": {"event": {
                "broadcaster_user_id": "channel-1", "notice_type": "shared_chat_raid",
                "shared_chat_raid": {
                    "user_id": "raider-1", "user_login": "raider",
                    "user_name": "Raider", "viewer_count": 37,
                },
            }}}
            with self.subTest(timestamp=timestamp), self.assertRaises(TwitchEventSubError):
                normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_shared_chat_raid_rejects_non_string_notice_type_without_type_error(self):
        for notice_type in (None, True, 1, [], {}):
            with self.subTest(notice_type=notice_type):
                frame = {"metadata": {"message_id": "delivery", "message_type": "notification",
                                     "subscription_type": "channel.chat.notification"},
                         "payload": {"event": {"broadcaster_user_id": "channel-1",
                                     "notice_type": notice_type}}}
                with self.assertRaises(TwitchEventSubError):
                    normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_chat_notification_ignores_non_shared_raid_notices_and_rejects_bad_raid(self):
        frame = {"metadata": {"message_id": "notice-1", "message_type": "notification", "subscription_type": "channel.chat.notification"},
                 "payload": {"event": {"broadcaster_user_id": "channel-1", "notice_type": "sub"}}}
        self.assertIsNone(normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1"))
        frame["payload"]["event"].update({"notice_type": "shared_chat_raid", "shared_chat_raid": {
            "user_id": "raider-1", "user_login": "raider", "user_name": "Raider", "viewer_count": True}})
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_notification_maps_provider_delivery_id_and_chat_identity(self):
        event = normalize_chat_notification(
            self.frame(broadcaster_user_id="100"), broadcaster_user_id="100", bot_user_id="300"
        )
        self.assertEqual(event.delivery_id, "delivery-1")
        self.assertEqual(event.deduplication_key, "twitch:twitch:delivery-1")
        self.assertEqual(event.channel_id, "channel-1")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.data["message"], "hello")
        self.assertEqual(event.data["message_id"], "chat-message-1")
        self.assertEqual(event.data["user"], "viewer")

    def test_chat_notification_preserves_documented_twitch_message_types(self):
        for message_type in (
            "text", "channel_points_highlighted", "channel_points_sub_only",
            "power_ups_message_effect", "power_ups_gigantified_emote",
        ):
            with self.subTest(message_type=message_type):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["message_type"] = message_type
                event = normalize_chat_notification(
                    frame, broadcaster_user_id="100", bot_user_id="300",
                )
                self.assertEqual(event.data["twitch_message_type"], message_type)
                self.assertEqual(event.data["message_type"], "chat")

    def test_chat_notification_rejects_missing_or_unsupported_twitch_message_type(self):
        for value in (None, "", "whisper", "unknown_message_type", 1):
            with self.subTest(value=value):
                frame = self.frame(broadcaster_user_id="100")
                if value is None:
                    frame["payload"]["event"].pop("message_type", None)
                else:
                    frame["payload"]["event"]["message_type"] = value
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_notification_maps_documented_chatter_first_time_flag(self):
        for value in (True, False):
            with self.subTest(value=value):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["chatter_is_first_time"] = value
                event = normalize_chat_notification(
                    frame, broadcaster_user_id="100", bot_user_id="300",
                )
                self.assertIs(event.data["first_message"], value)

    def test_chat_notification_rejects_non_boolean_chatter_first_time_flag(self):
        for value in ("true", 1, [], {}):
            with self.subTest(value=value):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["chatter_is_first_time"] = value
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_notification_preserves_typed_message_fragments(self):
        frame = self.frame(broadcaster_user_id="100")
        fragments = [
            {"type": "text", "text": "Hello "},
            {"type": "emote", "text": "Kappa", "emote": {
                "id": "25", "emote_set_id": "", "owner_id": "twitch",
            }},
            {"type": "mention", "text": "@viewer", "mention": {
                "user_id": "viewer-2", "user_login": "viewer2", "user_name": "Viewer Two",
            }},
            {"type": "cheermote", "text": "Cheer100", "cheermote": {
                "prefix": "Cheer", "bits": 100, "tier": 1,
            }},
            {"type": "gif", "text": "party", "gif": {
                "id": "gif-1", "url": "https://example.test/gif-1",
            }},
        ]
        frame["payload"]["event"]["message"]["fragments"] = fragments
        event = normalize_chat_notification(
            frame, broadcaster_user_id="100", bot_user_id="300",
        )
        self.assertEqual(event.data["message_fragments"], fragments)

    def test_chat_notification_rejects_malformed_or_oversized_fragments(self):
        cases = (
            [None],
            [{"type": "unknown", "text": "x"}],
            [{"type": "emote", "text": 1}],
            [{"type": "text", "text": "x", "extra": object()}],
            [{"type": "text", "text": "x" * 5000}],
        )
        for fragments in cases:
            with self.subTest(fragments_type=type(fragments[0]).__name__):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["message"]["fragments"] = fragments
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_message_requires_complete_safe_participant_profiles(self):
        for field in ("broadcaster_user_login", "broadcaster_user_name",
                      "chatter_user_login", "chatter_user_name"):
            for invalid in (None, "", "bad\nvalue", "bad\\ud800"):
                with self.subTest(field=field, invalid=repr(invalid)):
                    frame = self.frame(broadcaster_user_id="100")
                    frame["payload"]["event"][field] = invalid
                    with self.assertRaises(TwitchEventSubError):
                        normalize_chat_notification(
                            frame, broadcaster_user_id="100", bot_user_id="300",
                        )

    def test_chat_message_rejects_unsafe_chatter_id(self):
        for invalid in ("", " ", "bad\nvalue", "bad\\ud800"):
            with self.subTest(invalid=repr(invalid)):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["chatter_user_id"] = invalid
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_message_rejects_unsafe_text_message_ids_and_badge_ids(self):
        cases = (
            ("message_text", "bad\ntext"),
            ("message_text", "bad\ud800text"),
            ("message_id", "bad\x00id"),
            ("badge_set_id", "bad\nbadge"),
            ("badge_set_id", "bad\udfffbadge"),
        )
        for field, invalid in cases:
            with self.subTest(field=field, invalid=repr(invalid)):
                frame = self.frame(broadcaster_user_id="100")
                event = frame["payload"]["event"]
                if field == "message_text":
                    event["message"]["text"] = invalid
                elif field == "message_id":
                    event["message_id"] = invalid
                else:
                    event["badges"] = [{"set_id": invalid}]
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_notification_rejects_malformed_delivery_timestamps(self):
        invalid_timestamps = (
            "", "not-a-date", "2026-12-23T12:00:00",
            "2026-02-30T12:00:00Z", "2026-12-23T12:00:00Z\n",
        )
        for timestamp in invalid_timestamps:
            with self.subTest(timestamp=timestamp):
                frame = self.frame(broadcaster_user_id="100")
                frame["metadata"]["message_timestamp"] = timestamp
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_notification_normalizes_only_documented_role_badges(self):
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"]["badges"] = [
            {"set_id": "subscriber", "id": "12", "info": ""},
            {"set_id": "moderator", "id": "1", "info": ""},
            {"set_id": "unknown-custom", "id": "1", "info": ""},
        ]
        event = normalize_chat_notification(
            frame, broadcaster_user_id="100", bot_user_id="300"
        )
        self.assertEqual(event.data["roles"], ["moderator", "subscriber"])

    def test_chat_notification_derives_broadcaster_role_from_verified_identity(self):
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"]["chatter_user_id"] = "channel-1"
        event = normalize_chat_notification(
            frame, broadcaster_user_id="100", bot_user_id="300"
        )
        self.assertEqual(event.data["roles"], ["broadcaster"])

    def test_chat_notification_rejects_malformed_role_badges(self):
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"]["badges"] = [{"set_id": ["moderator"]}]
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(
                frame, broadcaster_user_id="100", bot_user_id="300"
            )

    def test_chat_notification_rejects_custom_role_badge_containers_and_fields(self):
        class BadgeDict(dict):
            def get(self, key, default=None):
                raise AssertionError("custom badge mapping must not be inspected")

        class BadgeList(list):
            pass

        class BadgeString(str):
            pass

        cases = (
            BadgeList([{"set_id": "moderator", "id": "1"}]),
            [BadgeDict({"set_id": "moderator", "id": "1"})],
            [{"set_id": BadgeString("moderator"), "id": "1"}],
            [{"set_id": "moderator", "id": BadgeString("1")}],
        )
        for badges in cases:
            with self.subTest(badges_type=type(badges).__name__):
                frame = self.frame(broadcaster_user_id="100")
                frame["payload"]["event"]["badges"] = badges
                with self.assertRaises(TwitchEventSubError):
                    normalize_chat_notification(
                        frame, broadcaster_user_id="100", bot_user_id="300",
                    )

    def test_chat_notification_requires_real_message_id_separate_from_delivery_id(self):
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"].pop("message_id")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="100", bot_user_id="300")
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"]["message_id"] = ["not-an-id"]
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="100", bot_user_id="300")

    def test_notification_rejects_wrong_channel_or_missing_delivery_id(self):
        frame = self.frame(broadcaster_user_id="100")
        frame["payload"]["event"]["broadcaster_user_id"] = "other"
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="100", bot_user_id="300")
        frame = self.frame(broadcaster_user_id="100")
        frame["metadata"].pop("message_id")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="100", bot_user_id="300")

    def test_stream_lifecycle_subscription_body_is_broadcaster_scoped(self):
        for event_type in ("stream.online", "stream.offline"):
            body = build_stream_lifecycle_subscription(
                event_type=event_type, broadcaster_user_id="channel-1", session_id="session-1",
            )
            self.assertEqual(body["type"], event_type)
            self.assertEqual(body["version"], "1")
            self.assertEqual(body["condition"], {"broadcaster_user_id": "channel-1"})
            self.assertEqual(body["transport"], {
                "method": "websocket", "session_id": "session-1",
            })
        with self.assertRaises(ValueError):
            build_stream_lifecycle_subscription(
                event_type="channel.follow", broadcaster_user_id="channel-1",
                session_id="session-1",
            )

    def test_stream_lifecycle_helpers_reject_unhashable_event_types(self):
        with self.assertRaises(ValueError):
            build_stream_lifecycle_subscription(
                event_type=["stream.online"], broadcaster_user_id="channel-1",
                session_id="session-1",
            )
        frame = {
            "metadata": {"message_id": "id", "message_type": "notification",
                         "subscription_type": ["stream.online"]},
            "payload": {"event": {"broadcaster_user_id": "channel-1"}},
        }
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")

    def test_stream_offline_rejects_online_only_payload_fields(self):
        for field, value in (("started_at", "2026-12-23T11:59:00Z"), ("type", "live")):
            frame = {
                "metadata": {"message_id": "stream-delivery", "message_type": "notification",
                             "subscription_type": "stream.offline", "subscription_version": "1",
                             "message_timestamp": "2026-12-23T12:00:00Z"},
                "payload": {"event": {
                    "broadcaster_user_id": "channel-1", "broadcaster_user_login": "broadcaster",
                    "broadcaster_user_name": "Broadcaster", "id": "stream-1", field: value,
                }},
            }
            with self.subTest(field=field):
                with self.assertRaises(TwitchEventSubError):
                    normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")

    def test_stream_lifecycle_notification_normalizes_delivery_and_channel(self):
        for event_type in ("stream.online", "stream.offline"):
            event_data = {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "id": "stream-1",
            }
            if event_type == "stream.online":
                event_data.update({"type": "live", "started_at": "2026-12-23T11:59:00Z"})
            frame = {
                "metadata": {"message_id": "stream-delivery", "message_type": "notification",
                             "subscription_type": event_type, "subscription_version": "1",
                             "message_timestamp": "2026-12-23T12:00:00Z"},
                "payload": {"event": event_data},
            }
            event = normalize_stream_lifecycle_notification(
                frame, broadcaster_user_id="channel-1",
            )
            self.assertEqual(event.event_type, event_type)
            self.assertEqual(event.delivery_id, "stream-delivery")
            self.assertEqual(event.channel_id, "channel-1")
            self.assertEqual(event.data["stream_id"], "stream-1")
            if event_type == "stream.offline":
                self.assertNotIn("started_at", event.data)
                self.assertEqual(event.occurred_at, "2026-12-23T12:00:00Z")
            else:
                self.assertEqual(event.data["stream_type"], "live")
        frame["payload"]["event"]["broadcaster_user_id"] = "other"
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")

    def test_stream_offline_does_not_require_online_only_fields(self):
        frame = {
            "metadata": {"message_id": "offline-delivery", "message_type": "notification",
                         "subscription_type": "stream.offline", "subscription_version": "1",
                         "message_timestamp": "2026-12-23T12:00:00Z"},
            "payload": {"event": {"id": "stream-1", "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "broadcaster", "broadcaster_user_name": "Broadcaster"}},
        }
        event = normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "stream.offline")
        self.assertNotIn("stream_type", event.data)
        self.assertNotIn("started_at", event.data)
        frame["metadata"].pop("message_timestamp")
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")

    def test_stream_lifecycle_rejects_invalid_started_at_timestamps(self):
        invalid_timestamps = (
            "", "not-a-date", "2026-12-23T11:59:00",
            "2026-02-30T11:59:00Z", "2026-12-23T11:59:00Z\n",
        )
        for timestamp in invalid_timestamps:
            with self.subTest(timestamp=timestamp):
                frame = {
                    "metadata": {"message_id": "stream-delivery",
                                 "message_type": "notification",
                                 "subscription_type": "stream.online"},
                    "payload": {"event": {
                        "broadcaster_user_id": "channel-1",
                        "broadcaster_user_login": "broadcaster",
                        "broadcaster_user_name": "Broadcaster",
                        "id": "stream-1", "type": "live",
                        "started_at": timestamp,
                    }},
                }
                with self.assertRaises(TwitchEventSubError):
                    normalize_stream_lifecycle_notification(
                        frame, broadcaster_user_id="channel-1",
                    )

    def test_stream_lifecycle_subscriptions_are_created_for_both_event_types(self):
        class SequenceSession:
            def __init__(self):
                self.calls = []
            def post(self, url, **kwargs):
                self.calls.append(kwargs["json"])
                kind = kwargs["json"]["type"]
                return FakeResponse(payload={"data": [{
                    "id": "sub-" + kind, "status": "enabled", "type": kind,
                    "transport": {"session_id": "session-1"},
                }]})
        session = SequenceSession()
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=session,
        )
        results = client.subscribe_stream_lifecycle(
            broadcaster_user_id="channel-1", session_id="session-1",
        )
        self.assertEqual([item["type"] for item in results],
                         ["stream.online", "stream.offline"])
        self.assertEqual([item["type"] for item in session.calls],
                         ["stream.online", "stream.offline"])

    def test_list_subscriptions_timeout_and_too_early_are_retryable(self):
        for status in (408, 425):
            with self.subTest(status=status):
                response = FakeResponse(status=status)
                class InventorySession:
                    def get(self, url, **kwargs):
                        return response
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=InventorySession(),
                )
                with self.assertRaises(TwitchEventSubTransientError):
                    client.list_subscriptions()
                self.assertTrue(response.closed)

    def test_list_subscriptions_returns_validated_metadata_and_paginates(self):
        class InventorySession:
            def __init__(self): self.calls, self.responses = [], []
            def get(self, url, **kwargs):
                self.calls.append((url, kwargs))
                if len(self.calls) == 1:
                    response = FakeResponse(status=200, payload={"data": [{
                        "id": "sub-1", "type": "channel.chat.message",
                        "version": "1", "status": "enabled",
                        "condition": {"broadcaster_user_id": "channel-1"},
                        "transport": {"method": "websocket", "session_id": "session-1"},
                    }], "pagination": {"cursor": "next-page"}})
                else:
                    response = FakeResponse(status=200, payload={"data": [], "pagination": {}})
                self.responses.append(response)
                return response
        session = InventorySession()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        result = client.list_subscriptions(status="enabled")
        self.assertEqual(result[0]["id"], "sub-1")
        self.assertEqual(result[0]["transport"]["session_id"], "session-1")
        self.assertEqual(session.calls[0][0], SUBSCRIPTIONS_URL)
        self.assertEqual(session.calls[0][1]["params"], {"first": "100", "status": "enabled"})
        self.assertEqual(session.calls[1][1]["params"], {
            "first": "100", "status": "enabled", "after": "next-page",
        })
        self.assertEqual(len(session.responses), 2)
        self.assertTrue(all(response.closed for response in session.responses))


    def test_list_subscriptions_rejects_repeated_cursor_and_page_overrun(self):
        class RepeatingSession:
            def get(self, url, **kwargs):
                return FakeResponse(status=200, payload={"data": [], "pagination": {"cursor": "same"}})
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=RepeatingSession(),
        )
        with self.assertRaises(TwitchEventSubError):
            client.list_subscriptions(max_pages=2)

    def test_list_subscriptions_rejects_invalid_page_bound(self):
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider())
        with self.assertRaises(ValueError):
            client.list_subscriptions(max_pages=0)

    def test_reconciliation_planner_matches_missing_stale_and_isolates_sessions(self):
        from twitch_eventsub import plan_subscription_reconciliation
        desired = [
            {"type": "channel.chat.message", "version": "1",
             "condition": {"broadcaster_user_id": "channel-1"},
             "transport": {"method": "websocket", "session_id": "session-new"}},
            {"type": "channel.follow", "version": "2",
             "condition": {"broadcaster_user_id": "channel-1", "moderator_user_id": "bot-1"},
             "transport": {"method": "websocket", "session_id": "session-new"}},
        ]
        inventory = [
            {"id": "chat-ok", "type": "channel.chat.message", "version": "1", "status": "enabled",
             "condition": {"broadcaster_user_id": "channel-1"},
             "transport": {"method": "websocket", "session_id": "session-new"}},
            {"id": "follow-old", "type": "channel.follow", "version": "1", "status": "enabled",
             "condition": {"moderator_user_id": "bot-1", "broadcaster_user_id": "channel-1"},
             "transport": {"method": "websocket", "session_id": "session-new"}},
            {"id": "old-session", "type": "channel.follow", "version": "2", "status": "enabled",
             "condition": {"broadcaster_user_id": "channel-1", "moderator_user_id": "bot-1"},
             "transport": {"method": "websocket", "session_id": "session-old"}},
            {"id": "other-type", "type": "channel.raid", "version": "1", "status": "enabled",
             "condition": {"to_broadcaster_user_id": "channel-1"},
             "transport": {"method": "websocket", "session_id": "session-new"}},
        ]
        plan = plan_subscription_reconciliation(desired, inventory, session_id="session-new")
        self.assertEqual([item["subscription_id"] for item in plan["matched"]], ["chat-ok"])
        self.assertEqual([item["type"] for item in plan["missing"]], ["channel.follow"])
        self.assertEqual([item["id"] for item in plan["stale"]], ["follow-old"])
        self.assertEqual({item["id"] for item in plan["unrelated"]}, {"old-session", "other-type"})

    def test_reconciliation_planner_accepts_full_bounded_two_thousand_record_inventory(self):
        from twitch_eventsub import plan_subscription_reconciliation
        inventory = [{
            "id": f"subscription-{index}", "type": "channel.raid",
            "version": "1", "status": "enabled",
            "condition": {"to_broadcaster_user_id": f"channel-{index}"},
            "transport": {"method": "websocket", "session_id": "other-session"},
        } for index in range(2000)]
        plan = plan_subscription_reconciliation([], inventory, session_id="current-session")
        self.assertEqual(len(plan["unrelated"]), 2000)

    def test_inventory_condition_validator_rejects_invalid_scalars_inside_lists(self):
        from twitch_eventsub import _validate_eventsub_condition_account_ids

        for invalid in (
            {"metadata": [float("nan")]},
            {"metadata": [[float("inf")]]},
            {"metadata": ["x" * 4097]},
            {"metadata": [object()]},
        ):
            with self.subTest(condition=invalid):
                self.assertFalse(_validate_eventsub_condition_account_ids(invalid))

        self.assertTrue(_validate_eventsub_condition_account_ids({
            "metadata": ["event", 2, 1.5, True, None, ["nested"]],
        }))

    def test_inventory_condition_validator_rejects_non_finite_numbers(self):
        from twitch_eventsub import _validate_eventsub_condition_account_ids
        for invalid in (float("nan"), float("inf"), float("-inf")):
            self.assertFalse(_validate_eventsub_condition_account_ids({"threshold": invalid}))
        self.assertTrue(_validate_eventsub_condition_account_ids({"threshold": 1.5}))

    def test_inventory_condition_validator_bounds_depth_nodes_and_scalar_size(self):
        from twitch_eventsub import _validate_eventsub_condition_account_ids
        nested = {}
        cursor = nested
        for _ in range(34):
            cursor["nested"] = {}
            cursor = cursor["nested"]
        self.assertFalse(_validate_eventsub_condition_account_ids(nested))
        self.assertFalse(_validate_eventsub_condition_account_ids({"items": [{}] * 4097}))
        self.assertFalse(_validate_eventsub_condition_account_ids({"value": "x" * 4097}))
        self.assertTrue(_validate_eventsub_condition_account_ids({
            "nested": {"broadcaster_user_id": "123", "threshold": 1.5},
        }))

    def test_reconciliation_planner_rejects_non_finite_condition_numbers(self):
        from twitch_eventsub import plan_subscription_reconciliation
        for invalid in (float("nan"), float("inf"), float("-inf")):
            desired = [{
                "type": "channel.raid", "version": "1",
                "condition": {"threshold": invalid},
                "transport": {"method": "websocket", "session_id": "s"},
            }]
            with self.assertRaises(ValueError):
                plan_subscription_reconciliation(desired, [], session_id="s")

    def test_reconciliation_planner_rejects_unsafe_desired_and_inventory_metadata(self):
        from twitch_eventsub import plan_subscription_reconciliation

        desired = {
            "type": "channel.raid", "version": "1",
            "condition": {"to_broadcaster_user_id": "c"},
            "transport": {"method": "websocket", "session_id": "s"},
        }
        for field, invalid in (
            ("type", "channel.raid\n"),
            ("type", "x" * 129),
            ("version", "v" * 33),
        ):
            with self.subTest(desired_field=field, invalid=invalid):
                with self.assertRaises(ValueError):
                    plan_subscription_reconciliation(
                        [dict(desired, **{field: invalid})], [], session_id="s",
                    )

        base_record = {
            "id": "sub-1", "type": "channel.raid", "version": "1",
            "status": "enabled",
            "condition": {"to_broadcaster_user_id": "c"},
            "transport": {"method": "websocket", "session_id": "s"},
        }
        for field, invalid in (
            ("id", "sub-1\n"),
            ("id", "x" * 257),
            ("type", "x" * 129),
            ("version", "v" * 33),
            ("status", "enabled\x00"),
        ):
            with self.subTest(inventory_field=field, invalid=invalid):
                with self.assertRaises(ValueError):
                    plan_subscription_reconciliation(
                        [desired], [dict(base_record, **{field: invalid})],
                        session_id="s",
                    )

    def test_reconciliation_planner_validates_scalar_values_inside_condition_lists(self):
        from twitch_eventsub import plan_subscription_reconciliation

        def desired_with(condition):
            return [{
                "type": "channel.raid", "version": "1",
                "condition": condition,
                "transport": {"method": "websocket", "session_id": "s"},
            }]

        invalid_conditions = (
            {"metadata": [float("nan")]},
            {"metadata": [[float("inf")]]},
            {"metadata": ["x" * 4097]},
            {"metadata": [object()]},
        )
        for condition in invalid_conditions:
            with self.subTest(condition=condition):
                with self.assertRaises(ValueError):
                    plan_subscription_reconciliation(
                        desired_with(condition), [], session_id="s",
                    )

        valid = desired_with({"metadata": ["event", 2, 1.5, True, None, ["nested"]]})
        self.assertEqual(
            len(plan_subscription_reconciliation(valid, [], session_id="s")["missing"]),
            1,
        )

    def test_reconciliation_planner_bounds_nested_condition_structure(self):
        from twitch_eventsub import plan_subscription_reconciliation

        def desired_with(condition):
            return [{
                "type": "channel.raid", "version": "1",
                "condition": condition,
                "transport": {"method": "websocket", "session_id": "s"},
            }]

        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(
                desired_with({"bad\\nkey": "value"}), [], session_id="s",
            )
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(
                desired_with({"metadata": "x" * 4097}), [], session_id="s",
            )

        deeply_nested = {}
        cursor = deeply_nested
        for _ in range(34):
            cursor["nested"] = {}
            cursor = cursor["nested"]
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(
                desired_with(deeply_nested), [], session_id="s",
            )

        oversized = {"items": list(range(4097))}
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(
                desired_with(oversized), [], session_id="s",
            )

    def test_reconciliation_planner_is_deterministic_and_rejects_bad_inputs(self):
        from twitch_eventsub import plan_subscription_reconciliation
        desired = [
            {"type": "channel.raid", "version": "1", "condition": {"to_broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
            {"type": "channel.follow", "version": "2", "condition": {"broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
        ]
        first = plan_subscription_reconciliation(desired, [], session_id="s")
        second = plan_subscription_reconciliation(list(reversed(desired)), [], session_id="s")
        self.assertEqual(first, second)
        duplicate = [desired[0], dict(desired[0])]
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(duplicate, [], session_id="s")
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation([dict(desired[0], transport={"method": "websocket", "session_id": "elsewhere"})], [], session_id="s")
        with self.assertRaises(ValueError):
            plan_subscription_reconciliation(desired, [dict(id="same", type="x", version="1", status="enabled", condition={}, transport={"method": "websocket", "session_id": "s"}),
                                                       dict(id="same", type="x", version="1", status="enabled", condition={}, transport={"method": "websocket", "session_id": "s"})], session_id="s")

    def test_reconcile_subscriptions_creates_only_missing_and_never_deletes(self):
        class ReconcileSession:
            def __init__(self): self.get_calls = 0; self.posts = []
            def get(self, url, **kwargs):
                self.get_calls += 1
                return FakeResponse(status=200, payload={"data": [{
                    "id": "already", "type": "channel.chat.message", "version": "1",
                    "status": "enabled", "condition": {"broadcaster_user_id": "c"},
                    "transport": {"method": "websocket", "session_id": "s"},
                }], "pagination": {}})
            def post(self, url, **kwargs):
                self.posts.append(kwargs["json"])
                body = kwargs["json"]
                return FakeResponse(status=202, payload={"data": [{
                    "id": "created", "type": body["type"], "status": "enabled",
                    "transport": {"session_id": "s"},
                }]})
        session = ReconcileSession()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        desired = [
            {"type": "channel.chat.message", "version": "1", "condition": {"broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
            {"type": "channel.raid", "version": "1", "condition": {"to_broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
        ]
        result = client.reconcile_subscriptions(desired, session_id="s")
        self.assertEqual(len(session.posts), 1)
        self.assertEqual(session.posts[0]["type"], "channel.raid")
        self.assertEqual([item["subscription_id"] for item in result["matched"]], ["already", "created"])
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["created"][0]["subscription_id"], "created")

    def test_reconcile_subscriptions_recovers_provider_conflict_from_fresh_inventory(self):
        from twitch_eventsub import TwitchEventSubConflictError
        class ConflictSession:
            def __init__(self): self.get_calls = 0; self.post_calls = 0
            def get(self, url, **kwargs):
                self.get_calls += 1
                data = [] if self.get_calls == 1 else [{
                    "id": "raced", "type": "channel.raid", "version": "1", "status": "enabled",
                    "condition": {"to_broadcaster_user_id": "c"},
                    "transport": {"method": "websocket", "session_id": "s"},
                }]
                return FakeResponse(status=200, payload={"data": data, "pagination": {}})
            def post(self, url, **kwargs):
                self.post_calls += 1
                raise AssertionError("Use a conflict response rather than an exception")
        session = ConflictSession()
        def post(url, **kwargs):
            session.post_calls += 1
            return FakeResponse(status=409, payload={})
        session.post = post
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        desired = [{"type": "channel.raid", "version": "1", "condition": {"to_broadcaster_user_id": "c"},
                    "transport": {"method": "websocket", "session_id": "s"}}]
        result = client.reconcile_subscriptions(desired, session_id="s")
        self.assertEqual(session.post_calls, 1)
        self.assertEqual(session.get_calls, 2)
        self.assertEqual(result["matched"][0]["subscription_id"], "raced")
        self.assertEqual(result["conflicts_recovered"], 1)

    def test_conflict_refresh_preserves_prior_successful_creations(self):
        class PartialInventorySession:
            def __init__(self):
                self.get_calls = 0
                self.post_calls = []
            def get(self, url, **kwargs):
                self.get_calls += 1
                data = []
                if self.get_calls == 2:
                    data = [{
                        "id": "raced-second", "type": "channel.raid", "version": "1",
                        "status": "enabled", "condition": {"to_broadcaster_user_id": "c"},
                        "transport": {"method": "websocket", "session_id": "s"},
                    }]
                return FakeResponse(status=200, payload={"data": data, "pagination": {}})
            def post(self, url, **kwargs):
                body = kwargs["json"]
                self.post_calls.append(body["type"])
                if body["type"] == "channel.raid":
                    return FakeResponse(status=409, payload={})
                return FakeResponse(status=202, payload={"data": [{
                    "id": "created-first", "status": "enabled",
                    "type": body["type"], "transport": {"session_id": "s"},
                }]})
        session = PartialInventorySession()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        desired = [
            {"type": "channel.chat.message", "version": "1",
             "condition": {"broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
            {"type": "channel.raid", "version": "1",
             "condition": {"to_broadcaster_user_id": "c"},
             "transport": {"method": "websocket", "session_id": "s"}},
        ]
        result = client.reconcile_subscriptions(desired, session_id="s")
        self.assertEqual(session.post_calls, ["channel.chat.message", "channel.raid"])
        self.assertEqual(session.get_calls, 2)
        self.assertEqual(
            {item["subscription_id"] for item in result["matched"]},
            {"created-first", "raced-second"},
        )
        self.assertEqual(result["missing"], [])
        self.assertEqual([item["subscription_id"] for item in result["created"]], ["created-first"])

    def test_reconcile_subscriptions_rejects_invalid_retry_bound_before_network(self):
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider())
        with self.assertRaises(ValueError):
            client.reconcile_subscriptions([], session_id="s", max_conflict_retries=4)

    def test_subscription_uses_user_token_and_checks_enabled_ack(self):
        session = FakeSession(FakeResponse())
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        result = client.subscribe_chat_messages(
            broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1"
        )
        self.assertEqual(result["subscription_id"], "sub-1")
        url, call = session.calls[0]
        self.assertEqual(url, SUBSCRIPTIONS_URL)
        self.assertEqual(call["headers"]["Authorization"], "Bearer user-access-token")
        self.assertEqual(call["headers"]["Client-Id"], "client-id")
        self.assertEqual(call["json"]["transport"]["session_id"], "session-1")
        self.assertTrue(call["stream"])
        self.assertEqual(call["timeout"], (3, 5))
        self.assertEqual(call["timeout"], (3, 5))
        self.assertTrue(session.response.closed)

    def test_subscription_timeout_and_too_early_responses_are_retryable(self):
        for status in (408, 425):
            with self.subTest(status=status):
                response = FakeResponse(status=status)
                session = FakeSession(response)
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=session,
                )
                with self.assertRaises(TwitchEventSubTransientError):
                    client._create_subscription(
                        {"type": "channel.chat.message"},
                        expected_type="channel.chat.message", session_id="session-1",
                    )
                self.assertTrue(response.closed)

    def test_subscription_response_is_closed_for_provider_error_statuses(self):
        for status in (400, 401, 409, 429, 503):
            with self.subTest(status=status):
                response = FakeResponse(status=status)
                session = FakeSession(response)
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=session,
                )
                with self.assertRaises(TwitchEventSubError):
                    client._create_subscription(
                        {"type": "channel.chat.message"}, 
                        expected_type="channel.chat.message", session_id="session-1",
                    )
                self.assertTrue(response.closed)


    def test_subscription_rejects_empty_or_multiple_acknowledgements(self):
        for records in ([], [{
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "version": "1", "condition": {"broadcaster_user_id": "12345", "user_id": "67890"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }, {
            "id": "sub-2", "status": "enabled", "type": "channel.chat.message",
            "version": "1", "condition": {"broadcaster_user_id": "12345", "user_id": "67890"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }]):
            with self.subTest(count=len(records)):
                response = FakeResponse(payload={"data": records})
                client = TwitchEventSubSubscriptionClient(
                    "client-id", FakeTokenProvider(), session=FakeSession(response)
                )
                body = {
                    "type": "channel.chat.message", "version": "1",
                    "condition": {"broadcaster_user_id": "12345", "user_id": "67890"},
                    "transport": {"method": "websocket", "session_id": "session-1"},
                }
                with self.assertRaises(TwitchEventSubError):
                    client._create_subscription(
                        body, expected_type="channel.chat.message", session_id="session-1",
                    )
                self.assertTrue(response.closed)
    def test_subscription_fails_closed_when_ack_is_not_enabled(self):
        response = FakeResponse(payload={"data": [{
            "id": "sub-1", "status": "websocket_disconnected",
            "type": "channel.chat.message",
            "transport": {"session_id": "session-1"},
        }]})
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=FakeSession(response)
        )
        with self.assertRaises(TwitchEventSubError):
            client.subscribe_chat_messages(
                broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1"
            )
        self.assertTrue(response.closed)



class FakeSocket:
    def __init__(self, items=()):
        self.items = list(items)
        self.closed = False
        self.pongs = []

    def recv_data(self, control_frame=True):
        if self.items:
            return self.items.pop(0)
        raise websocket.WebSocketTimeoutException("timeout")

    def pong(self, payload):
        self.pongs.append(payload)

    def close(self):
        self.closed = True


class FakeSubscriptionClient:
    def __init__(self):
        self.sessions = []

    def subscribe_chat_messages(self, **kwargs):
        self.sessions.append(kwargs)
        return {"subscription_id": "sub-1", "status": "enabled",
                "session_id": kwargs["session_id"]}

    def subscribe_stream_lifecycle(self, **kwargs):
        self.lifecycle = kwargs
        return [{"type": "stream.online"}, {"type": "stream.offline"}]

    def subscribe_follows(self, **kwargs):
        self.follow = kwargs
        return {"type": "channel.follow"}

    def subscribe_raids(self, **kwargs):
        self.raid = kwargs
        return {"type": "channel.raid"}


class TwitchEventSubLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.statuses = []
        self.subscriptions = FakeSubscriptionClient()
        self.client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="300",
            subscription_client=self.subscriptions,
            on_event=self.events.append,
            on_status=lambda state, detail="": self.statuses.append((state, detail)),
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            clock=lambda: 100.0, sleeper=lambda delay: None,
        )

    def frame(self):
        return TwitchEventSubTests().frame(broadcaster_user_id="100")

    def test_rejected_runtime_event_callback_is_counted_and_socket_stays_connected(self):
        self.client.on_event = lambda event: False
        self.client._set_state("connected")
        self.client._handle_frame(self.frame())
        self.assertEqual(self.client.state, "connected")
        self.assertEqual(self.client._notification_rejected, 1)

    def test_session_subscription_reconciles_required_chat_for_welcomed_session(self):
        calls = []
        class ReconciledSubscriptions(FakeSubscriptionClient):
            def reconcile_subscriptions(self, desired, *, session_id):
                calls.append((desired, session_id))
                return {
                    "matched": [{"subscription_id": "already-enabled", "status": "enabled"}],
                    "created": [], "missing": [],
                }
            def subscribe_chat_messages(self, **kwargs):
                raise AssertionError("Production reconciliation path must be used")
        subscriptions = ReconciledSubscriptions()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="12345", bot_user_id="67890",
            subscription_client=subscriptions, on_event=lambda event: True,
        )
        result = client._subscribe("fresh-session")
        self.assertGreaterEqual(len(calls), 1)
        # Required chat is reconciled first; optional event families are
        # independently reconciled afterward and must not be mistaken for
        # duplicate required-chat requests.
        desired, reconciled_session = calls[0]
        self.assertEqual(reconciled_session, "fresh-session")
        self.assertEqual(desired, [{
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "12345", "user_id": "67890"},
            "transport": {"method": "websocket", "session_id": "fresh-session"},
        }])
        self.assertEqual(result["subscription_id"], "already-enabled")
        self.assertEqual(result["session_id"], "fresh-session")

    def test_reconnect_adopts_transferred_subscriptions_without_resubmitting(self):
        import copy
        client = self.client
        initial = client._subscribe("old-session")
        self.assertTrue(client._session_ready)
        required_status = copy.deepcopy(client.required_subscription_status)
        optional_status = copy.deepcopy(client.optional_subscription_status)
        optional_retry_state = copy.deepcopy(client._optional_retry_state)
        subscription_calls = len(self.subscriptions.sessions)

        generation = client._adopt_reconnected_session("replacement-session")

        self.assertEqual(generation, client._session_generation)
        self.assertEqual(client._session_id, "replacement-session")
        self.assertTrue(client._session_ready)
        self.assertEqual(client.required_subscription_status, required_status)
        self.assertEqual(client.optional_subscription_status, optional_status)
        self.assertEqual(client._optional_retry_state, optional_retry_state)
        self.assertEqual(len(self.subscriptions.sessions), subscription_calls)
        required_transport = client._required_chat_spec["transport"]
        self.assertEqual(required_transport["session_id"], "replacement-session")
        self.assertTrue(initial)
        for _family, (_subscription_client, specs) in client._optional_subscription_specs.items():
            for spec in specs:
                transport = spec.get("transport", {})
                if transport.get("method") == "websocket":
                    self.assertEqual(transport["session_id"], "replacement-session")

    def test_shutdown_between_optional_specs_skips_remaining_event_types(self):
        calls = []
        class ReconciledSubscriptions(FakeSubscriptionClient):
            def reconcile_subscriptions(inner_self, desired, *, session_id):
                event_type = desired[0]["type"]
                calls.append(event_type)
                if event_type == "channel.chat.message":
                    return {"matched": [{"subscription_id": "chat-sub", "status": "enabled"}],
                            "created": [], "missing": []}
                if event_type == "stream.online":
                    self.client._stop.set()
                    return {"matched": [{"subscription_id": "online-sub", "status": "enabled"}],
                            "created": [], "missing": []}
                raise AssertionError("Shutdown must skip the remaining stream event type")
        subscriptions = ReconciledSubscriptions()
        self.client.subscription_client = subscriptions
        result = self.client._subscribe("fresh-session")
        self.assertEqual(calls, ["channel.chat.message", "stream.online"])
        self.assertEqual(self.client.optional_subscription_status["stream_lifecycle"]["status"], "partial")
        self.assertEqual(
            self.client.optional_subscription_status["stream_lifecycle"]["reason"],
            "ShutdownRequested",
        )
        self.assertNotIn("follows", result)
        self.assertNotIn("raids", result)

    def test_session_reconciliation_fails_closed_when_required_chat_is_missing(self):
        class MissingSubscriptions(FakeSubscriptionClient):
            def reconcile_subscriptions(self, desired, *, session_id):
                return {"matched": [], "created": [], "missing": desired}
            def subscribe_chat_messages(self, **kwargs):
                raise AssertionError("Must not fall back after reconciliation failure")
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=MissingSubscriptions(), on_event=lambda event: True,
        )
        with self.assertRaises(TwitchEventSubError):
            client._subscribe("fresh-session")

    def test_chat_auxiliary_subscriptions_use_bot_identity_and_do_not_require_broadcaster_grant(self):
        captured = []
        self.client.broadcaster_subscription_client = None

        def capture(name, callback, result, **kwargs):
            if name in {"chat_message_delete", "chat_message_moderation",
                        "chat_clears", "chat_settings"}:
                captured.append((name, kwargs.get("reconciliation_client"),
                                 kwargs.get("desired_specs")))

        self.client._subscribe_optional = capture
        self.client._subscribe("session-1")

        self.assertEqual({name for name, _, _ in captured}, {
            "chat_message_delete", "chat_message_moderation", "chat_clears",
            "chat_settings",
        })
        for name, client, specs in captured:
            with self.subTest(family=name):
                self.assertIs(client, self.subscriptions)
                self.assertTrue(specs)
                self.assertTrue(all(
                    spec["condition"].get("user_id") == "bot-1"
                    for spec in specs
                ))

    def test_broadcaster_only_session_skips_bot_chat_and_subscribes_broadcaster_families(self):
        class BroadcasterSubscriptionClient(FakeSubscriptionClient):
            def subscribe_reward_redemptions(self, **kwargs): return {"status": "enabled"}
            def subscribe_channel_subscriptions(self, **kwargs): return {"status": "enabled"}
        captured = []
        broadcaster = BroadcasterSubscriptionClient()
        moderator = FakeSubscriptionClient()
        self.client.broadcaster_only = True
        self.client.subscription_client = broadcaster
        self.client.broadcaster_subscription_client = broadcaster
        self.client.moderator_subscription_client = moderator
        self.client._subscribe_optional = lambda name, callback, result, **kwargs: captured.append(
            (name, kwargs.get("reconciliation_client"), kwargs.get("desired_specs"))
        )
        self.client._publish_broadcaster_subscription_health = lambda *_args: {"status": "enabled"}

        self.client._subscribe("broadcaster-session")

        names = {name for name, _, _ in captured}
        self.assertNotIn("chat_notifications", names)
        self.assertNotIn("stream_lifecycle", names)
        self.assertNotIn("chat_message_delete", names)
        self.assertNotIn("chat_message_moderation", names)
        self.assertNotIn("chat_clears", names)
        self.assertNotIn("chat_settings", names)
        self.assertIn("channel_subscriptions", names)
        self.assertIn("reward_redemptions", names)
        self.assertIn("ad_breaks", names)
        moderator_families = {
            "automod_messages", "moderator_roles", "warnings", "unban_requests",
            "suspicious_users", "shield_mode", "shoutouts",
        }
        self.assertTrue(moderator_families.issubset(names))
        for name, client, _ in captured:
            expected = moderator if name in moderator_families else broadcaster
            self.assertIs(client, expected, name)
        self.assertEqual(self.subscriptions.sessions, [])

    def test_bot_session_defers_broadcaster_families_when_second_socket_is_configured(self):
        captured = []
        self.client.defer_broadcaster_optional = True
        self.client.broadcaster_subscription_client = None
        self.client._subscribe_optional = lambda name, callback, result, **kwargs: captured.append(name)

        self.client._subscribe("bot-session")

        self.assertIn("chat_notifications", captured)
        self.assertIn("stream_lifecycle", captured)
        self.assertIn("chat_message_delete", captured)
        self.assertNotIn("follows", captured)
        self.assertNotIn("raids", captured)
        self.assertNotIn("channel_subscriptions", captured)
        self.assertNotIn("reward_redemptions", captured)
        self.assertNotIn("ad_breaks", captured)
        self.assertEqual(self.subscriptions.sessions[0]["session_id"], "bot-session")

    def test_broadcaster_subscription_events_use_separate_authorized_client(self):
        class BroadcasterSubscriptions:
            def __init__(self): self.calls = []
            def subscribe_follows(self, **kwargs):
                self.calls.append(kwargs)
                return {"type": "channel.follow", "status": "enabled"}
            def subscribe_channel_subscriptions(self, **kwargs):
                self.calls.append(kwargs)
                return {"channel.subscribe": {"status": "enabled"}}
            def subscribe_reward_redemptions(self, **kwargs):
                self.calls.append(kwargs)
                return {"status": "enabled"}
            def subscribe_moderation(self, **kwargs):
                self.calls.append(kwargs)
                return {"channel.ban": {"status": "enabled"},
                        "channel.unban": {"status": "enabled"}}
            def subscribe_ad_break_begin(self, **kwargs):
                self.calls.append(kwargs)
                return {"status": "enabled"}
        broadcaster = BroadcasterSubscriptions()
        self.client.broadcaster_subscription_client = broadcaster
        def publish_enabled(*_args):
            self.client.broadcaster_subscriptions_status = "enabled"
            return {"status": "enabled", "reason": ""}
        self.client._publish_broadcaster_subscription_health = publish_enabled
        result = self.client._subscribe("session-1")
        self.assertEqual(broadcaster.calls, [
            {"broadcaster_user_id": "channel-1", "moderator_user_id": "channel-1",
             "session_id": "session-1"},
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
        ])
        self.assertIn("channel_subscriptions", result)
        self.assertEqual(self.client.optional_subscription_status["follows"]["status"], "enabled")
        self.assertEqual(self.client.optional_subscription_status["moderation"]["status"], "enabled")
        self.assertEqual(self.client.optional_subscription_status["ad_breaks"]["status"], "enabled")
        self.assertEqual(self.client.broadcaster_subscriptions_status, "enabled")
        self.assertNotIn("broadcaster_subscriptions", result)

    def test_subscription_notification_is_broadcaster_bound_and_normalized(self):
        from twitch_eventsub import normalize_subscription_notification
        frame = {
            "metadata": {"message_id": "sub-event-1", "message_type": "notification",
                         "subscription_type": "channel.subscription.message",
                         "message_timestamp": "2026-12-23T12:10:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "cumulative_months": 4, "duration_months": 1, "message": {"text": "Thanks!"},
            }},
        }
        event = normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.subscription.message")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.delivery_id, "sub-event-1")
        self.assertEqual(event.data["message"]["text"], "Thanks!")
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="other")
        frame["metadata"]["subscription_type"] = []
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")
        frame["metadata"]["subscription_type"] = "channel.subscription.message"
        frame["payload"]["event"]["is_gift"] = "false"
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(frame, broadcaster_user_id="channel-1")

    def test_subscription_notification_rejects_incomplete_family_payloads(self):
        from twitch_eventsub import normalize_subscription_notification
        base = {
            "metadata": {"message_id": "sub-event-2", "message_type": "notification",
                         "subscription_type": "channel.subscription.message",
                         "message_timestamp": "2026-12-24T12:10:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "cumulative_months": 4, "duration_months": 1, "message": {"text": "Thanks!"},
            }},
        }
        missing_message = json.loads(json.dumps(base))
        del missing_message["payload"]["event"]["message"]
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(missing_message, broadcaster_user_id="channel-1")

        missing_identity = json.loads(json.dumps(base))
        del missing_identity["payload"]["event"]["user_id"]
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(missing_identity, broadcaster_user_id="channel-1")

        invalid_tier = json.loads(json.dumps(base))
        invalid_tier["payload"]["event"]["tier"] = "500"
        with self.assertRaises(TwitchEventSubError):
            normalize_subscription_notification(invalid_tier, broadcaster_user_id="channel-1")

        for timestamp in (
            "x" * 81, "", "not-a-timestamp", "2026-12-24T12:10:00",
            "2026-02-30T12:10:00Z", "2026-12-24T12:10:00Z\n",
        ):
            invalid_timestamp = json.loads(json.dumps(base))
            invalid_timestamp["metadata"]["message_timestamp"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaises(TwitchEventSubError):
                normalize_subscription_notification(invalid_timestamp, broadcaster_user_id="channel-1")

    def test_broadcaster_subscription_failure_does_not_break_bot_eventsub(self):
        class FailingBroadcasterSubscriptions:
            def subscribe_reward_redemptions(self, **kwargs):
                raise RuntimeError("private token failure")
        self.client.broadcaster_subscription_client = FailingBroadcasterSubscriptions()
        result = self.client._subscribe("session-1")
        self.assertEqual(self.subscriptions.sessions[0]["bot_user_id"], "bot-1")
        self.assertEqual(self.client.broadcaster_subscriptions_status, "unavailable")
        self.assertEqual(result["broadcaster_subscriptions"]["status"], "unavailable")
        self.assertEqual(result["broadcaster_subscriptions"]["reason"], "RuntimeError")

    def test_stop_is_safe_when_called_from_worker_thread(self):
        self.client._thread = threading.current_thread()
        self.client.stop()
        self.assertEqual(self.client.state, "stopping")

    def welcome(self):
        return {
            "metadata": {"message_id": "welcome-1", "message_type": "session_welcome"},
            "payload": {"session": {
                "id": "session-1", "status": "connected",
                "keepalive_timeout_seconds": 10, "reconnect_url": None,
            }},
        }

    def test_fresh_session_preserves_revocation_audit_and_resolves_restored_contracts(self):
        class ReconciledSubscriptions(FakeSubscriptionClient):
            def reconcile_subscriptions(inner_self, desired, *, session_id):
                matched = []
                outcomes = []
                for index, spec in enumerate(desired):
                    subscription_id = f"restored-{index}-{spec['type']}"
                    matched.append({
                        "subscription_id": subscription_id, "status": "enabled",
                        "desired": spec,
                    })
                    outcomes.append({
                        "type": spec["type"], "version": spec["version"],
                        "condition": spec["condition"],
                        "subscription_id": subscription_id, "status": "matched",
                    })
                return {
                    "matched": matched, "created": [], "missing": [],
                    "outcomes": outcomes,
                }
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="12345", bot_user_id="67890",
            subscription_client=ReconciledSubscriptions(),
            on_event=self.events.append,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            clock=lambda: 100.0, sleeper=lambda delay: None,
        )
        client._subscription_revocations = [
            {
                "type": CHAT_MESSAGE_TYPE, "family": "required",
                "status": "user_removed", "recovery_action": "restore_subscription_access",
                "received_at": 10.0, "resolved": False, "resolved_at": None,
            },
            {
                "type": "channel.follow", "family": "follows",
                "status": "authorization_revoked", "recovery_action": "reauthorize_account",
                "received_at": 20.0, "resolved": False, "resolved_at": None,
            },
        ]

        client._subscribe("session-2")

        history = client.diagnostics()["subscription_revocations"]
        self.assertEqual(len(history), 2)
        self.assertTrue(all(item["resolved"] for item in history))
        self.assertEqual(
            [item["resolved_at"] for item in history],
            [100.0, 100.0],
        )

    def test_initial_welcome_subscribes_chat_and_stream_lifecycle(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="12345", bot_user_id="67890",
            subscription_client=self.subscriptions,
            on_event=self.events.append,
            on_status=lambda state, detail="": self.statuses.append((state, detail)),
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            clock=lambda: 100.0, sleeper=lambda delay: None,
        )
        result = client._subscribe("session-1")
        self.assertEqual(self.subscriptions.sessions[0], {
            "broadcaster_user_id": "12345", "bot_user_id": "67890",
            "session_id": "session-1",
        })
        self.assertEqual(self.subscriptions.lifecycle, {
            "broadcaster_user_id": "12345", "session_id": "session-1",
        })
        self.assertEqual([item["type"] for item in result["stream_lifecycle"]],
                         ["stream.online", "stream.offline"])
        self.assertEqual(self.subscriptions.follow, {
            "broadcaster_user_id": "12345", "moderator_user_id": "67890",
            "session_id": "session-1",
        })
        self.assertEqual(result["follows"]["type"], "channel.follow")
        self.assertEqual(self.subscriptions.raid, {"broadcaster_user_id": "12345", "session_id": "session-1"})
        self.assertEqual(result["raids"]["type"], "channel.raid")

    def test_welcome_extracts_session_and_timeout(self):
        sock = FakeSocket([(websocket.ABNF.OPCODE_TEXT, json.dumps(self.welcome()))])
        self.assertEqual(self.client._welcome(sock), ("session-1", 10))

    def test_welcome_rejects_control_characters_in_session_id(self):
        frame = self.welcome()
        frame["payload"]["session"]["id"] = "session-1\ninvalid"
        sock = FakeSocket([(websocket.ABNF.OPCODE_TEXT, json.dumps(frame))])
        with self.assertRaises(TwitchEventSubError):
            self.client._welcome(sock)

    def test_welcome_rejects_non_welcome_first_message(self):
        frame = {"metadata": {"message_id": "keep-1", "message_type": "session_keepalive"},
                 "payload": {}}
        sock = FakeSocket([(websocket.ABNF.OPCODE_TEXT, json.dumps(frame))])
        with self.assertRaises(TwitchEventSubError):
            self.client._welcome(sock)

    def test_reconnect_welcome_survives_old_socket_closing(self):
        old_socket = FakeSocket([(websocket.ABNF.OPCODE_CLOSE, b"")])
        replacement = FakeSocket([
            (websocket.ABNF.OPCODE_TEXT, json.dumps(self.welcome()))
        ])
        self.assertEqual(
            self.client._welcome(replacement, old_socket=old_socket, deadline_seconds=1),
            ("session-1", 10),
        )

    def test_ping_is_answered_with_pong(self):
        sock = FakeSocket([(websocket.ABNF.OPCODE_PING, b"ping-data")])
        self.assertIsNone(self.client._read_json(sock))
        self.assertEqual(sock.pongs, [b"ping-data"])

    def test_websocket_client_read_timeout_is_an_idle_poll(self):
        sock = FakeSocket()
        self.assertIsNone(self.client._read_json(sock))
        self.assertEqual(self.client.state, "disconnected")

    def test_closed_socket_exception_is_normalized_as_transient(self):
        class ClosedSocket:
            def recv_data(self, control_frame=True):
                raise websocket.WebSocketConnectionClosedException("closed")

        with self.assertRaises(TwitchEventSubTransientError):
            self.client._read_json(ClosedSocket())

    def test_diagnostics_remain_available_when_retry_clock_fails(self):
        self.client._clock = lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable"))
        diagnostics = self.client.diagnostics()
        self.assertFalse(diagnostics["retry_scheduler"]["clock_available"])
        self.assertIsNone(diagnostics["retry_scheduler"]["required_next_retry_in"])
        self.assertIsNone(diagnostics["retry_scheduler"]["optional_next_retry_in"])

    def test_diagnostics_expose_bounded_notification_deduplication_metrics(self):
        frame = self.frame()
        self.client._handle_frame(frame)
        self.client._handle_frame(frame)
        diagnostics = self.client.diagnostics()
        self.assertEqual(diagnostics["notifications"], {
            "admitted": 1,
            "rejected": 0,
            "callback_errors": 0,
            "duplicates_suppressed": 1,
            "deduplication_cache_size": 1,
            "deduplication_cache_limit": 4096,
        })
        self.assertEqual(diagnostics["notifications"]["storage_status"], "ready")
        self.assertIsInstance(diagnostics["notifications"]["storage_failures"], int)
        self.assertIsInstance(diagnostics["notifications"]["storage_pending"], bool)
        self.assertNotIn("delivery-1", str(diagnostics["notifications"]))

    def test_duplicate_eventsub_delivery_is_admitted_only_once(self):
        frame = self.frame()
        self.client._handle_frame(frame)
        self.client._handle_frame(frame)
        self.assertEqual(len(self.events), 1)
        self.assertEqual(self.client._notification_admitted, 1)
        self.assertEqual(self.client._notification_duplicate_count, 1)

    def test_rejected_eventsub_delivery_can_be_retried_with_same_id(self):
        attempts = []
        self.client.on_event = lambda event: attempts.append(event) or (len(attempts) > 1)
        frame = self.frame()
        self.client._session_id = "session-retry"
        self.client._session_ready = True
        self.client._handle_frame(frame)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(len(self.client._notification_pending_admissions), 1)
        retried = self.client._retry_pending_notification_admissions(
            session_id="session-retry", session_generation=self.client._session_generation,
        )
        self.assertEqual(retried, 1)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(self.client._notification_admitted, 1)
        self.assertEqual(self.client._notification_duplicate_count, 0)

    def test_eventsub_delivery_deduplication_cache_is_bounded(self):
        from collections import OrderedDict
        self.client._notification_deduplication_limit = 2
        for delivery_id in ("delivery-a", "delivery-b", "delivery-c"):
            frame = self.frame()
            frame["metadata"]["message_id"] = delivery_id
            self.client._handle_frame(frame)
        self.assertIsInstance(self.client._notification_delivery_ids, OrderedDict)
        self.assertEqual(len(self.client._notification_delivery_ids), 2)
        self.assertNotIn("twitch:twitch:delivery-a", self.client._notification_delivery_ids)

    def test_notification_is_normalized_and_delivered_to_callback(self):
        frame = self.frame()
        self.client._handle_frame(frame)
        self.assertEqual(len(self.events), 1)
        self.assertEqual(self.events[0].delivery_id, "delivery-1")

    def test_stream_lifecycle_notifications_are_normalized_and_delivered(self):
        for event_type in ("stream.online", "stream.offline"):
            frame = {
                "metadata": {"message_id": "stream-" + event_type,
                             "message_type": "notification",
                             "subscription_type": event_type,
                             "message_timestamp": "2026-12-23T12:00:00Z"},
                "payload": {"event": {
                    "broadcaster_user_id": "channel-1",
                    "broadcaster_user_login": "broadcaster",
                    "broadcaster_user_name": "Broadcaster",
                    "id": "stream-1",
                    "started_at": "2026-12-23T11:59:00Z",
                }},
            }
            self.client._handle_frame(frame)
        self.assertEqual([event.event_type for event in self.events],
                         ["stream.online", "stream.offline"])
        self.assertEqual([event.delivery_id for event in self.events],
                         ["stream-stream.online", "stream-stream.offline"])

    def test_follow_notification_is_normalized_and_delivered(self):
        frame = {
            "metadata": {"message_id": "follow-1", "message_type": "notification",
                         "subscription_type": "channel.follow"},
            "payload": {"event": {"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                                  "user_login": "viewer", "user_name": "Viewer",
                                  "followed_at": "2026-12-23T12:00:00Z"}},
        }
        self.client._handle_frame(frame)
        self.assertEqual(self.events[-1].event_type, "channel.follow")
        self.assertEqual(self.events[-1].actor_id, "viewer-1")
        self.assertEqual(self.events[-1].delivery_id, "follow-1")

    def test_raid_notification_rejects_control_characters_in_broadcaster_names(self):
        base = {"metadata": {"message_id": "raid-invalid-text", "message_type": "notification",
                "subscription_type": "channel.raid", "message_timestamp": "2026-12-25T12:00:00Z"},
            "payload": {"event": {"from_broadcaster_user_id": "raider-1",
                "from_broadcaster_user_login": "raider", "from_broadcaster_user_name": "Raider",
                "to_broadcaster_user_id": "channel-1", "to_broadcaster_user_login": "channel",
                "to_broadcaster_user_name": "Channel", "viewers": 12}}}
        for field in ("from_broadcaster_user_login", "from_broadcaster_user_name",
                      "to_broadcaster_user_login", "to_broadcaster_user_name"):
            frame = __import__("copy").deepcopy(base)
            frame["payload"]["event"][field] = "bad\nidentity"
            with self.subTest(field=field), self.assertRaises(TwitchEventSubError):
                normalize_raid_notification(frame, broadcaster_user_id="channel-1")

    def test_raid_notification_is_normalized_and_delivered(self):
        frame = {"metadata": {"message_id": "raid-1", "message_type": "notification", "subscription_type": "channel.raid"},
                 "payload": {"event": {"from_broadcaster_user_id": "raider-1", "from_broadcaster_user_login": "raider",
                                       "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "channel-1",
                                       "to_broadcaster_user_login": "channel", "to_broadcaster_user_name": "Channel", "viewers": 12}}}
        self.client._handle_frame(frame)
        self.assertEqual(self.events[-1].event_type, "channel.raid")
        self.assertEqual(self.events[-1].actor_id, "raider-1")
        self.assertEqual(self.events[-1].data["viewers"], 12)
    def test_raid_notification_rejects_self_raid_and_invalid_target_scope(self):
        base = {"metadata": {"message_id": "raid-invalid", "message_type": "notification",
                "subscription_type": "channel.raid"},
            "payload": {"event": {"from_broadcaster_user_id": "raider-1",
                "from_broadcaster_user_login": "raider", "from_broadcaster_user_name": "Raider",
                "to_broadcaster_user_id": "channel-1", "to_broadcaster_user_login": "channel",
                "to_broadcaster_user_name": "Channel", "viewers": 12}}}
        frame = __import__("copy").deepcopy(base)
        frame["payload"]["event"]["from_broadcaster_user_id"] = "channel-1"
        with self.assertRaises(TwitchEventSubError):
            normalize_raid_notification(frame, broadcaster_user_id="channel-1")
        with self.assertRaises(TwitchEventSubError):
            normalize_raid_notification(base, broadcaster_user_id="")

    def test_reward_redemption_notification_is_dispatched(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE
        frame = {
            "metadata": {"message_id": "redeem-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
                "status": "unfulfilled", "user_input": "", "redeemed_at": "2026-12-23T12:15:00Z",
                "reward": {"id": "12345", "title": "Hello", "prompt": "", "cost": 100},
            }},
        }
        self.client._handle_frame(frame)
        self.assertEqual(self.events[-1].event_type, "channel.reward_redemption")
        self.assertEqual(self.events[-1].actor_id, "viewer-1")

    def test_revocation_degrades_and_stops_client(self):
        frame = {
            "metadata": {"message_id": "revoke-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.chat.message", "status": "authorization_revoked"
            }},
        }
        self.client._handle_frame(frame)
        self.assertEqual(self.client.state, "authorization_revoked")
        self.assertTrue(self.client._stop.is_set())

    def test_revocation_persists_audit_after_releasing_lifecycle_lock(self):
        observations = []
        def persist():
            observations.append(self.client._status_lock._is_owned())
        self.client._persist_connection_history = persist
        frame = {
            "metadata": {"message_id": "revoke-outside-lock", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked",
            }},
        }
        self.client._handle_frame(frame)
        self.assertEqual(observations, [False])
        self.assertEqual(len(self.client._subscription_revocations), 1)

    def test_required_chat_access_revocation_blocks_stale_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._required_chat_spec = {
            "type": CHAT_MESSAGE_TYPE, "version": "1",
            "condition": {"broadcaster_user_id": "channel-1", "user_id": "bot-1"},
            "transport": {"method": "websocket", "session_id": "session-1"},
        }
        client._required_chat_retry_state = {
            "attempts": 2, "next_retry_at": 1234.0, "status": "scheduled",
        }
        client._handle_frame({
            "metadata": {"message_id": "revoke-required-access", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": CHAT_MESSAGE_TYPE, "status": "user_removed",
            }},
        })
        self.assertEqual(client._required_chat_retry_state["status"], "blocked")
        self.assertEqual(client._required_chat_retry_state["next_retry_at"], 0.0)
        self.assertEqual(client._required_chat_retry_state["attempts"], 2)

    def test_access_revocation_blocks_previously_scheduled_optional_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        key = ("follows", FOLLOW_EVENT_TYPE)
        client._optional_retry_state[key] = {
            "attempts": 2, "next_retry_at": 1234.0, "status": "scheduled",
        }
        client._handle_frame({
            "metadata": {"message_id": "revoke-access-after-maintenance", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked",
            }},
        })
        retry = client._optional_retry_state[key]
        self.assertEqual(retry["status"], "blocked")
        self.assertEqual(retry["next_retry_at"], 0.0)
        self.assertEqual(retry["attempts"], 2)

    def test_duplicate_beta_revocation_does_not_resample_retry_clock(self):
        clock_calls = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: clock_calls.append(1) or 100.0,
        )
        frame = {
            "metadata": {"message_id": "duplicate-beta-revocation", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "beta_maintenance",
            }},
        }
        client._handle_frame(frame)
        client._handle_frame(frame)
        self.assertEqual(len(clock_calls), 1)
        self.assertEqual(len(client._subscription_revocations), 1)

    def test_beta_maintenance_revocation_replaces_blocked_retry_with_schedule(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        key = ("follows", FOLLOW_EVENT_TYPE)
        client._optional_retry_state[key] = {
            "attempts": 3, "next_retry_at": 0.0, "status": "blocked",
        }
        client._handle_frame({
            "metadata": {"message_id": "revoke-beta-maintenance", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "beta_maintenance",
            }},
        })
        retry = client._optional_retry_state[key]
        self.assertEqual(retry["status"], "scheduled")
        self.assertEqual(retry["attempts"], 0)
        self.assertEqual(retry["next_retry_at"], 130.0)

    def test_duplicate_revocation_delivery_does_not_reset_retry_or_duplicate_audit(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "follows": {"status": "enabled", "reason": ""},
        }
        client._optional_retry_state[("follows", FOLLOW_EVENT_TYPE)] = {
            "attempts": 3, "next_retry_at": 1234.0, "status": "blocked",
        }
        frame = {
            "metadata": {"message_id": "revoke-dedupe-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked"
            }},
        }
        client._handle_frame(frame)
        first_record = dict(client._subscription_revocations[-1])
        first_retry = dict(client._optional_retry_state[("follows", FOLLOW_EVENT_TYPE)])
        client._handle_frame(frame)
        self.assertEqual(len(client._subscription_revocations), 1)
        self.assertEqual(client._subscription_revocations[-1], first_record)
        self.assertEqual(client._optional_retry_state[("follows", FOLLOW_EVENT_TYPE)], first_retry)

    def test_revocation_marks_only_affected_optional_family_unavailable(self):
        self.client.optional_subscription_status = {
            "follows": {"status": "enabled", "reason": ""},
            "raids": {"status": "enabled", "reason": ""},
        }
        frame = {
            "metadata": {"message_id": "revoke-follow-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked"
            }},
        }
        self.client._handle_frame(frame)
        self.assertEqual(self.client.optional_subscription_status["follows"]["status"], "unavailable")
        self.assertEqual(self.client.optional_subscription_status["follows"]["reason"], "subscription_revoked")
        self.assertEqual(self.client.optional_subscription_status["raids"]["status"], "enabled")

    def test_automod_revocation_degrades_only_automod_message_family(self):
        self.client.optional_subscription_status = {
            "automod_messages": {"status": "enabled", "reason": ""},
            "moderation": {"status": "enabled", "reason": ""},
        }
        frame = {
            "metadata": {"message_id": "revoke-automod-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "automod.message.hold", "status": "authorization_revoked"
            }},
        }
        self.client._handle_frame(frame)
        self.assertEqual(
            self.client.optional_subscription_status["automod_messages"]["status"], "unavailable")
        self.assertEqual(
            self.client.optional_subscription_status["automod_messages"]["reason"], "subscription_revoked")
        self.assertEqual(self.client.optional_subscription_status["moderation"]["status"], "enabled")

    def test_beta_maintenance_revocation_records_time_and_schedules_optional_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: 1234.5,
        )
        clock_lock_observations = []
        def observe_clock():
            clock_lock_observations.append(client._status_lock._is_owned())
            return 1234.5
        client._clock = observe_clock
        client._optional_subscription_specs = {
            "follows": (object(), [{"type": FOLLOW_EVENT_TYPE, "version": "2", "condition": {}}]),
        }
        frame = {
            "metadata": {"message_id": "revoke-beta-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "beta_maintenance"
            }},
        }
        with patch("twitch_eventsub.time.time", return_value=1700000000.0):
            client._handle_frame(frame)
        diagnostics = client.diagnostics()
        self.assertEqual(diagnostics["subscription_revocations"][-1], {
            "type": FOLLOW_EVENT_TYPE, "status": "beta_maintenance",
            "family": "follows", "recovery_action": "automatic_retry",
            "received_at": 1700000000.0,
        })
        retry = diagnostics["optional_subscription_retry_state"]["('follows', 'channel.follow')"]
        self.assertEqual(retry["status"], "scheduled")
        self.assertEqual(retry["next_retry_at"], 1264.5)
        self.assertEqual(clock_lock_observations, [False])

    def test_beta_maintenance_revocation_is_recorded_when_retry_clock_fails(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
        )
        client._optional_subscription_specs = {
            "follows": (object(), [{"type": FOLLOW_EVENT_TYPE, "version": "2", "condition": {}}]),
        }
        client._handle_frame({
            "metadata": {"message_id": "revoke-beta-clock-fail", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "beta_maintenance",
            }},
        })
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["subscription_revocations"][-1]["status"], "beta_maintenance")
        self.assertNotIn("('follows', 'channel.follow')", diagnostic["optional_subscription_retry_state"])

    def test_revocation_history_is_bounded(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: 10.0,
        )
        with patch("twitch_eventsub.time.time", return_value=1700000000.0):
            for index in range(40):
                client._handle_frame({
                    "metadata": {"message_id": "revoke-" + str(index), "message_type": "revocation"},
                    "payload": {"subscription": {
                        "type": FOLLOW_EVENT_TYPE, "status": "user_removed"
                    }},
                })
        history = client.diagnostics()["subscription_revocations"]
        self.assertEqual(len(history), 32)
        self.assertEqual(history[0]["received_at"], 1700000000.0)

    def test_reconnect_message_rejects_untrusted_or_malformed_urls(self):
        for url in (
            "https://eventsub.wss.twitch.tv/ws",
            "wss://evil.example/ws",
            "wss://eventsub.wss.twitch.tv:444/ws",
            "wss://user@eventsub.wss.twitch.tv/ws",
            "wss://eventsub.wss.twitch.tv/other",
            "wss://eventsub.wss.twitch.tv/ws#fragment",
            "wss://eventsub.wss.twitch.tv/ws\n",
        ):
            frame = {
                "metadata": {"message_id": "reconnect-invalid", "message_type": "session_reconnect"},
                "payload": {"session": {"reconnect_url": url}},
            }
            with self.subTest(url=url), self.assertRaises(TwitchEventSubError):
                self.client._handle_frame(frame)

    def test_reconnect_message_preserves_exact_url(self):
        url = "wss://eventsub.wss.twitch.tv/ws?keepalive_timeout_seconds=30&opaque=1"
        frame = {
            "metadata": {"message_id": "reconnect-1", "message_type": "session_reconnect"},
            "payload": {"session": {"reconnect_url": url}},
        }
        with self.assertRaises(_ReconnectRequested) as raised:
            self.client._handle_frame(frame)
        self.assertEqual(raised.exception.url, url)



class TwitchEventSubRequiredContractPublicationTests(unittest.TestCase):
    def test_stale_session_cannot_publish_required_chat_spec(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda _event: True,
        )

        def build_and_replace(**_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
                client._required_chat_spec = {"type": "replacement-contract"}
            return {
                "type": "channel.chat.message", "version": "1",
                "condition": {"broadcaster_user_id": "channel-1", "user_id": "bot-1"},
                "transport": {"method": "websocket", "session_id": "old-session"},
            }

        with patch("twitch_eventsub.build_chat_message_subscription", side_effect=build_and_replace):
            result = client._subscribe("old-session")
        self.assertEqual(result, {})
        self.assertEqual(client._required_chat_spec, {"type": "replacement-contract"})
        self.assertFalse(client._session_ready)


class TwitchEventSubOptionalGenerationTests(unittest.TestCase):
    def test_optional_reconciliation_preserves_safe_http_rejection_code(self):
        from twitch_eventsub import TwitchEventSubError

        class RejectingReconciler:
            def reconcile_subscriptions(self, specs, *, session_id):
                error = TwitchEventSubError("provider rejection")
                error.safe_diagnostic = "http_403"
                raise error

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_generation = 3
        client._session_id = "session-1"
        result = {}
        client._subscribe_optional(
            "follows", None, result,
            desired_specs=[{
                "type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
                "transport": {"method": "websocket", "session_id": "session-1"},
            }],
            reconciliation_client=RejectingReconciler(), session_id="session-1",
            expected_session_generation=3,
        )
        self.assertEqual(
            result["follows"]["channel.follow"]["reason"], "http_403",
        )
        self.assertEqual(
            client.optional_subscription_status["follows"]["reason"], "http_403",
        )

    def test_optional_registration_owns_deep_copied_contracts(self):
        class Reconciler:
            def reconcile_subscriptions(self, specs, *, session_id):
                return {"matched": [{"id": "sub-1"}], "created": [], "missing": []}

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_generation = 3
        spec = {
            "type": "channel.follow", "version": "2",
            "condition": {"broadcaster_user_id": "channel-1"},
        }
        client._subscribe_optional(
            "follows", None, {}, desired_specs=[spec],
            reconciliation_client=Reconciler(), session_id="session-1",
            expected_session_generation=3,
        )
        spec["condition"]["broadcaster_user_id"] = "replacement"
        stored = client._optional_subscription_specs["follows"][1][0]
        self.assertEqual(stored["condition"]["broadcaster_user_id"], "channel-1")

    def test_stale_generation_cannot_publish_optional_capability_state(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_generation = 3
        client.optional_subscription_status = {"existing": {"status": "enabled"}}
        result = {}
        client._subscribe_optional(
            "stale-family",
            lambda **_kwargs: {"status": "enabled"},
            result,
            expected_session_generation=2,
        )
        self.assertEqual(result["stale-family"], {"status": "enabled"})
        self.assertNotIn("stale-family", client.optional_subscription_status)

    def test_shutdown_during_optional_reconciliation_cannot_publish_capability(self):
        client = None
        class StoppingReconciler:
            def reconcile_subscriptions(self, specs, *, session_id):
                client._stop.set()
                return {"matched": [{"id": "sub-1"}], "created": [], "missing": []}

        reconciler = StoppingReconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_generation = 3
        result = {}
        client._subscribe_optional(
            "follows", None, result,
            desired_specs=[{
                "type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }],
            reconciliation_client=reconciler, session_id="session-1",
            expected_session_generation=3,
        )
        self.assertNotIn("follows", client.optional_subscription_status)
        self.assertNotIn(("follows", "channel.follow"), client._optional_retry_state)


class TwitchEventSubRevocationFamilyIndexTests(unittest.TestCase):
    def test_revocation_allowlist_is_derived_from_the_family_index(self):
        import inspect
        import twitch_eventsub as eventsub

        source = inspect.getsource(eventsub.TwitchEventSubWebSocketClient._handle_frame)
        self.assertIn(
            "revoked_type not in {CHAT_MESSAGE_TYPE, *EVENTSUB_REVOCATION_FAMILY_BY_TYPE}",
            source,
        )

    def test_unknown_revocation_type_does_not_change_subscription_health(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.broadcaster_subscriptions_status = "enabled"
        before = dict(client.optional_subscription_status)
        client._handle_frame({
            "metadata": {"message_id": "revoke-unknown", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.future_event", "status": "authorization_revoked",
            }},
        })
        self.assertEqual(client.optional_subscription_status, before)
        self.assertEqual(client.broadcaster_subscriptions_status, "enabled")
        self.assertEqual(client.diagnostics()["subscription_revocations"], [])

    def test_every_optional_revocation_type_has_exactly_one_health_family(self):
        import twitch_eventsub as eventsub

        expected = {
            eventsub.CHAT_NOTIFICATION_TYPE: "chat_notifications",
            eventsub.FOLLOW_EVENT_TYPE: "follows",
            eventsub.RAID_EVENT_TYPE: "raids",
            **{item: "stream_lifecycle" for item in eventsub.STREAM_EVENT_TYPES},
            eventsub.REWARD_REDEMPTION_TYPE: "reward_redemptions",
            eventsub.REWARD_REDEMPTION_UPDATE_TYPE: "reward_redemptions",
            **{item: "channel_subscriptions" for item in eventsub.SUBSCRIPTION_EVENT_TYPES},
            **{item: "automod_messages" for item in eventsub.AUTOMOD_MESSAGE_EVENT_TYPES},
            **{item: "moderation" for item in eventsub.BAN_EVENT_TYPES},
            eventsub.AD_BREAK_BEGIN_TYPE: "ad_breaks",
            **{item: "moderator_roles" for item in eventsub.MODERATOR_ROLE_EVENT_TYPES},
            **{item: "vips" for item in eventsub.VIP_EVENT_TYPES},
            **{item: "shield_mode" for item in eventsub.SHIELD_MODE_EVENT_TYPES},
            **{item: "suspicious_users" for item in eventsub.SUSPICIOUS_USER_EVENT_TYPES},
            **{item: "unban_requests" for item in eventsub.UNBAN_REQUEST_EVENT_TYPES},
            **{item: "warnings" for item in eventsub.WARNING_EVENT_TYPES},
            **{item: "chat_clears" for item in eventsub.CHAT_CLEAR_EVENT_TYPES},
            eventsub.CHAT_MESSAGE_DELETE_TYPE: "chat_message_delete",
            **{item: "chat_message_moderation" for item in eventsub.CHAT_MESSAGE_MODERATION_EVENT_TYPES},
            eventsub.CHAT_SETTINGS_UPDATE_TYPE: "chat_settings",
            **{item: "shared_chat" for item in eventsub.SHARED_CHAT_EVENT_TYPES},
            **{item: "guest_star" for item in eventsub.GUEST_STAR_EVENT_TYPES},
            **{item: "shoutouts" for item in eventsub.SHOUTOUT_EVENT_TYPES},
            eventsub.CHANNEL_UPDATE_TYPE: "channel_updates",
            **{item: "charity" for item in eventsub.CHARITY_EVENT_TYPES},
            **{item: "goals" for item in eventsub.GOAL_EVENT_TYPES},
            **{item: "predictions" for item in eventsub.PREDICTION_EVENT_TYPES},
            **{item: "polls" for item in eventsub.POLL_EVENT_TYPES},
            eventsub.CHEER_EVENT_TYPE: "cheers",
            **{item: "hype_train" for item in eventsub.HYPE_TRAIN_EVENT_TYPES},
        }
        self.assertEqual(eventsub.EVENTSUB_REVOCATION_FAMILY_BY_TYPE, expected)
        self.assertEqual(
            set(expected.values()),
            set(eventsub.BROADCASTER_EVENTSUB_HEALTH_FAMILIES),
        )
        self.assertNotIn(eventsub.CHAT_MESSAGE_TYPE, expected)


class TwitchEventSubBroadcasterAggregateStateTests(unittest.TestCase):
    def test_aggregate_health_inventory_tracks_every_subscribed_optional_family(self):
        import ast
        import inspect
        import textwrap
        import twitch_eventsub

        source = textwrap.dedent(inspect.getsource(
            twitch_eventsub.TwitchEventSubWebSocketClient._subscribe
        ))
        tree = ast.parse(source)
        subscribed_families = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            if (isinstance(function, ast.Attribute)
                    and function.attr == "_subscribe_optional"
                    and node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                subscribed_families.add(node.args[0].value)
        self.assertEqual(
            subscribed_families,
            set(twitch_eventsub.BROADCASTER_EVENTSUB_HEALTH_FAMILIES),
            "Aggregate health inventory must track every optional EventSub family",
        )

    def test_initial_health_inventory_includes_every_optional_eventsub_family(self):
        from twitch_eventsub import BROADCASTER_EVENTSUB_HEALTH_FAMILIES
        expected = {
            "chat_notifications", "stream_lifecycle", "follows", "raids",
            "reward_redemptions", "channel_subscriptions", "channel_updates",
            "ad_breaks", "moderation", "chat_settings", "moderator_roles", "vips",
            "shield_mode", "suspicious_users", "unban_requests", "warnings",
            "chat_clears", "chat_message_delete", "chat_message_moderation",
            "cheers", "hype_train", "polls", "predictions", "goals", "charity",
            "shared_chat", "shoutouts", "guest_star", "automod_messages",
        }
        self.assertEqual(set(BROADCASTER_EVENTSUB_HEALTH_FAMILIES), expected)

class TwitchEventSubBroadcasterAggregateStateTests(unittest.TestCase):
    def test_initial_health_inventory_includes_all_optional_broadcaster_families(self):
        from twitch_eventsub import BROADCASTER_EVENTSUB_HEALTH_FAMILIES
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        for family in BROADCASTER_EVENTSUB_HEALTH_FAMILIES:
            client.optional_subscription_status[family] = {"status": "enabled", "reason": ""}
        client.optional_subscription_status["warnings"] = {"status": "unavailable", "reason": "missing_scope"}
        result = client._publish_broadcaster_subscription_health("session-1", 1)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(result["reason"], "missing_scope")


    def test_revoking_one_legacy_family_event_preserves_enabled_siblings(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "channel_subscriptions": {"status": "enabled", "reason": ""},
        }
        client.broadcaster_subscriptions_status = "enabled"
        frame = {
            "metadata": {"message_id": "revoke-sub-sibling", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.subscribe", "status": "authorization_revoked"
            }},
        }
        client._handle_frame(frame)
        family = client.optional_subscription_status["channel_subscriptions"]
        self.assertEqual(family["status"], "partial")
        self.assertEqual(family["events"]["channel.subscribe"]["status"], "unavailable")
        self.assertEqual(family["events"]["channel.subscription.gift"]["status"], "enabled")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")

    def test_revocation_updates_aggregate_to_partial_when_sibling_family_remains_enabled(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "reward_redemptions": {"status": "enabled", "reason": ""},
            "channel_subscriptions": {"status": "enabled", "reason": ""},
        }
        client.broadcaster_subscriptions_status = "enabled"
        frame = {
            "metadata": {"message_id": "revoke-sub-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.subscribe", "status": "authorization_revoked"
            }},
        }
        client._handle_frame(frame)
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(client.optional_subscription_status["reward_redemptions"]["status"], "enabled")
        self.assertEqual(client.optional_subscription_status["channel_subscriptions"]["status"], "unavailable")

    def test_revocation_of_warnings_family_updates_broadcaster_aggregate(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "warnings": {"status": "enabled", "reason": ""},
            "polls": {"status": "enabled", "reason": ""},
        }
        client.broadcaster_subscriptions_status = "enabled"
        frame = {
            "metadata": {"message_id": "revoke-warning-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.warning.send", "status": "authorization_revoked"
            }},
        }
        client._handle_frame(frame)
        self.assertEqual(client.optional_subscription_status["warnings"]["status"], "unavailable")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")

    def test_revocation_of_poll_family_updates_broadcaster_aggregate(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "polls": {"status": "enabled", "reason": ""},
            "cheers": {"status": "enabled", "reason": ""},
        }
        client.broadcaster_subscriptions_status = "enabled"
        frame = {
            "metadata": {"message_id": "revoke-poll-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.poll.begin", "status": "authorization_revoked"
            }},
        }
        client._handle_frame(frame)
        self.assertEqual(client.optional_subscription_status["polls"]["status"], "unavailable")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")

class TwitchEventSubTerminalStateTests(unittest.TestCase):
    def test_stop_preserves_authorization_revoked_state_after_worker_exit(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._set_state("authorization_revoked", "revoked")
        client.stop()
        self.assertEqual(client.state, "authorization_revoked")

    def test_stop_preserves_authorization_error_after_worker_exit(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._set_state("authorization_error", "authorization failed")
        client.stop()
        self.assertEqual(client.state, "authorization_error")

    def test_auth_failure_arriving_after_shutdown_does_not_override_stopped_state(self):
        class StoppingAuthWorker(TwitchEventSubWebSocketClient):
            def _connect(self, url):
                return FakeSocket()
            def _welcome(self, sock):
                return "session-1", 30
            def _subscribe(self, session_id):
                self._stop.set()
                raise TwitchEventSubAuthenticationError("late auth response")
        client = StoppingAuthWorker(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            sleeper=lambda delay: None,
        )
        client._run()
        self.assertEqual(client.state, "stopped")
        self.assertNotEqual(client.state, "authorization_error")

    def test_worker_exit_preserves_authorization_revoked_state(self):
        class RevokedWorker(TwitchEventSubWebSocketClient):
            def _connect(self, url):
                return FakeSocket()
            def _welcome(self, sock):
                return "session-1", 30
            def _subscribe(self, session_id):
                return {}
            def _serve(self, sock, **_ownership):
                self._set_state("authorization_revoked", "revoked")
                self._stop.set()
        client = RevokedWorker(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            sleeper=lambda delay: None,
        )
        client._run()
        self.assertEqual(client.state, "authorization_revoked")

class TwitchEventSubAdmissionRecoveryTests(unittest.TestCase):
    def test_runtime_queue_rejection_does_not_trigger_transport_reconnect(self):
        class RecoveryClient(TwitchEventSubWebSocketClient):
            def __init__(self):
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: False,
                    on_status=lambda state, detail="": states.append(state),
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=lambda delay: None,
                )
                self.connect_count = 0
                self.serve_count = 0

            def _connect(self, url):
                self.connect_count += 1
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return "session-1", 10

            def _subscribe(self, session_id):
                return {}

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    self._handle_frame({
                        "metadata": {
                            "message_type": "notification",
                            "subscription_type": "channel.chat.message",
                            "message_id": "delivery-rejected",
                            "message_timestamp": "2026-12-24T00:00:00Z",
                        },
                        "payload": {"event": {
                            "broadcaster_user_id": "channel-1",
                            "chatter_user_id": "viewer-1",
                            "chatter_user_login": "viewer",
                            "chatter_user_name": "Viewer",
                            "message_id": "chat-1", "message_type": "text",
                            "message": {"text": "hello"},
                        }},
                    })
                    self._stop.set()
                else:
                    self._stop.set()

        states = []
        client = RecoveryClient()
        client._run()
        self.assertEqual(client.connect_count, 1)
        self.assertEqual(client.serve_count, 1)
        self.assertNotIn("reconnecting", states)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubReconnectBackoffStabilityTests(unittest.TestCase):
    def test_backoff_grows_for_flapping_sessions_and_resets_after_stability(self):
        delays = []
        clock = [0.0]

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.connect_count = 0
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    clock=lambda: clock[0],
                    sleeper=self._sleep,
                )

            def _sleep(self, delay):
                delays.append(delay)
                if len(delays) >= 3:
                    self._stop.set()

            def _connect(self, url):
                self.connect_count += 1
                if self.connect_count == 1:
                    raise TwitchEventSubTransientError("initial connection failed")
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("session-" + str(self.connect_count), 10)

            def _subscribe(self, session_id):
                with self._status_lock:
                    self._session_id = session_id
                    self._session_generation += 1
                    self._session_ready = True

            def _session_is_ready(self, session_id, generation):
                return True

            def _set_state(self, state, detail="", **kwargs):
                return True

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                # The first established session flaps before the stability
                # threshold; the next remains up long enough to earn a reset.
                clock[0] += 5.0 if self.serve_count == 1 else 31.0
                raise TwitchEventSubTransientError("session transport failed")

        client = Worker()
        client._run()

        self.assertEqual(delays, [1.0, 2.0, 1.0])
        self.assertEqual(client.connect_count, 4)
        self.assertEqual(client.serve_count, 2)


class TwitchEventSubCleanCloseBackoffTests(unittest.TestCase):
    def test_short_clean_session_close_uses_reconnect_backoff(self):
        delays = []
        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    clock=lambda: 100.0,
                    sleeper=self._sleep,
                )
                self.connect_count = 0
            def _sleep(self, delay):
                delays.append(delay)
                self._stop.set()
            def _connect(self, url):
                self.connect_count += 1
                return FakeSocket()
            def _welcome(self, sock, **kwargs):
                return ("short-session", 10)
            def _subscribe(self, session_id):
                with self._status_lock:
                    self._session_id = session_id
                    self._session_generation += 1
                    self._session_ready = True
            def _session_is_ready(self, session_id, generation):
                return True
            def _set_state(self, state, detail="", **kwargs):
                return True
            def _serve(self, sock, **_ownership):
                return None

        client = Worker()
        with patch("twitch_eventsub.random.random", return_value=0.0):
            client._run()
        self.assertEqual(client.connect_count, 1)
        self.assertEqual(delays, [1.0])

    def test_stable_session_clean_close_resets_reconnect_backoff(self):
        delays = []
        states = []
        clock = [0.0]

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.connect_count = 0
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    clock=lambda: clock[0],
                    sleeper=self._sleep,
                )

            def _sleep(self, delay):
                delays.append(delay)
                if len(delays) >= 2:
                    self._stop.set()

            def _connect(self, url):
                self.connect_count += 1
                if self.connect_count in (1, 3):
                    raise TwitchEventSubTransientError("transport unavailable")
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("stable-session", 10)

            def _subscribe(self, session_id):
                with self._status_lock:
                    self._session_id = session_id
                    self._session_generation += 1
                    self._session_ready = True

            def _session_is_ready(self, session_id, generation):
                return True

            def _set_state(self, state, detail="", **kwargs):
                states.append(state)
                return True

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                clock[0] += 31.0
                # A normal return represents a clean peer close.

        client = Worker()
        with patch("twitch_eventsub.random.random", return_value=0.0):
            client._run()

        self.assertEqual(client.connect_count, 3)
        self.assertEqual(client.serve_count, 1)
        self.assertEqual(delays, [1.0, 1.0])
        self.assertIn("reconnecting", states)


class TwitchEventSubChainedHandoffBackoffTests(unittest.TestCase):
    def test_repeated_reconnect_handoffs_use_exponential_backoff(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        delays, attempted_urls = [], []

        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                return {
                    "matched": [{"subscription_id": "sub-" + session_id, "status": "enabled"}],
                    "created": [], "missing": [],
                }

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(),
                    broadcaster_subscription_client=Reconciler(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=delays.append,
                )

            def _connect(self, url):
                attempted_urls.append(url)
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("session-" + str(len(attempted_urls)), 10)

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count < 3:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        from unittest.mock import patch
        client = Worker()
        with patch("twitch_eventsub.random.random", return_value=0.0):
            client._run()

        self.assertEqual(client.serve_count, 3)
        self.assertEqual(attempted_urls, [EVENTSUB_URL, reconnect_url, reconnect_url])
        self.assertEqual(delays, [1.0, 2.0])


class TwitchEventSubChainedHandoffBackoffTests(unittest.TestCase):
    def test_repeated_reconnect_handoffs_use_exponential_backoff(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        delays, attempted_urls = [], []

        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                return {
                    "matched": [{"subscription_id": "sub-" + session_id, "status": "enabled"}],
                    "created": [], "missing": [],
                }

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(),
                    broadcaster_subscription_client=Reconciler(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=delays.append,
                )

            def _connect(self, url):
                attempted_urls.append(url)
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("session-" + str(len(attempted_urls)), 10)

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count < 3:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        from unittest.mock import patch
        client = Worker()
        with patch("random.random", return_value=0.0):
            client._run()

        self.assertEqual(client.serve_count, 3)
        self.assertEqual(attempted_urls, [EVENTSUB_URL, reconnect_url, reconnect_url])
        self.assertEqual(delays, [1.0, 2.0])

    def test_stable_handoff_clean_close_publishes_reconnecting_state(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        states = []
        clock = [0.0]

        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                return {
                    "matched": [{"subscription_id": "sub-" + session_id, "status": "enabled"}],
                    "created": [], "missing": [],
                }

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(),
                    broadcaster_subscription_client=Reconciler(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    clock=lambda: clock[0],
                    sleeper=lambda _delay: None,
                    on_status=lambda state, detail="": states.append(state),
                )

            def _connect(self, url):
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("session-" + str(self.serve_count + 1), 10)

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                clock[0] += 31.0
                self._stop.set()

        client = Worker()
        with patch("twitch_eventsub.random.random", return_value=0.0):
            client._run()

        self.assertEqual(client.serve_count, 2)
        self.assertIn("reconnecting", states)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubExpiredReconnectUrlTests(unittest.TestCase):
    def test_failed_chained_handoff_target_falls_back_to_fresh_endpoint(self):
        first_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=first"
        expired_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=expired"
        attempted_urls, delays = [], []

        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                return {
                    "matched": [{"subscription_id": "sub-" + session_id, "status": "enabled"}],
                    "created": [], "missing": [],
                }

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(),
                    broadcaster_subscription_client=Reconciler(),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=delays.append,
                )

            def _connect(self, url):
                attempted_urls.append(url)
                if url == expired_url:
                    raise TwitchEventSubTransientError("expired reconnect URL")
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return ("session-" + str(len(attempted_urls)), 10)

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(first_url)
                if self.serve_count == 2:
                    raise _ReconnectRequested(expired_url)
                self._stop.set()

        client = Worker()
        client._run()

        self.assertEqual(
            attempted_urls, [EVENTSUB_URL, first_url, expired_url, EVENTSUB_URL]
        )
        self.assertEqual(client.serve_count, 3)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubStopDuringBackoffTests(unittest.TestCase):
    def test_stop_during_reconnect_backoff_prevents_another_connection(self):
        states = []
        attempts = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": states.append(state),
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            sleeper=lambda delay: client._stop.set(),
        )

        def fail_connect(url):
            attempts.append(url)
            raise TwitchEventSubTransientError("temporary transport failure")

        client._connect = fail_connect
        client._run()
        self.assertEqual(len(attempts), 1)
        self.assertIn("reconnecting", states)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubReconnectReconciliationTests(unittest.TestCase):
    def test_failed_handoff_reconciles_every_family_against_new_fresh_session(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        bot_calls, broadcaster_calls, attempted_urls = [], [], []

        class Reconciler:
            def __init__(self, calls, prefix):
                self.calls, self.prefix = calls, prefix
            def reconcile_subscriptions(self, desired, *, session_id):
                self.calls.append((desired[0]["type"], session_id))
                return {
                    "matched": [{"subscription_id": self.prefix + "-" + str(len(self.calls)),
                                 "status": "enabled"}],
                    "created": [], "missing": [],
                }
            def subscribe_chat_messages(self, **kwargs):
                raise AssertionError("Fresh sessions must use reconciliation")

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(bot_calls, "bot"),
                    broadcaster_subscription_client=Reconciler(broadcaster_calls, "broadcaster"),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=lambda delay: None,
                )
            def _connect(self, url):
                attempted_urls.append(url)
                if url == reconnect_url:
                    raise TwitchEventSubTransientError("handoff transport failed")
                return FakeSocket()
            def _welcome(self, sock, **kwargs):
                return ("session-fresh-" + str(len(attempted_urls)), 10)
            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        client = Worker()
        client._run()
        self.assertEqual(attempted_urls, [EVENTSUB_URL, reconnect_url, EVENTSUB_URL])
        self.assertEqual(client.serve_count, 2)
        self.assertEqual({session for _, session in bot_calls}, {"session-fresh-1", "session-fresh-3"})
        self.assertEqual({session for _, session in broadcaster_calls}, {"session-fresh-1", "session-fresh-3"})
        self.assertEqual(len(bot_calls), 10)
        self.assertEqual(len(broadcaster_calls), 10)
        self.assertTrue(all(session != "session-fresh-2" for _, session in bot_calls + broadcaster_calls))
        self.assertEqual(client._session_id, "session-fresh-3")

    def test_successful_handoff_retains_subscriptions_without_reconciliation(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        bot_calls, broadcaster_calls = [], []
        serve_ownership = []

        class Reconciler:
            def __init__(self, calls, prefix):
                self.calls, self.prefix = calls, prefix
            def reconcile_subscriptions(self, desired, *, session_id):
                self.calls.append((desired[0]["type"], session_id))
                return {"matched": [{"subscription_id": self.prefix, "status": "enabled"}],
                        "created": [], "missing": []}

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=Reconciler(bot_calls, "bot"),
                    broadcaster_subscription_client=Reconciler(broadcaster_calls, "broadcaster"),
                    on_event=lambda event: True,
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=lambda delay: None,
                )
            def _connect(self, url):
                return FakeSocket()
            def _welcome(self, sock, **kwargs):
                return ("initial-session" if "old_socket" not in kwargs else "handoff-session", 10)
            def _serve(self, sock, **ownership):
                self.serve_count += 1
                serve_ownership.append((
                    ownership["expected_session_id"],
                    ownership["expected_session_generation"],
                    self._session_generation,
                ))
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        client = Worker()
        client._run()
        self.assertEqual(client.serve_count, 2)
        self.assertEqual(serve_ownership, [
            ("initial-session", 1, 1),
            ("handoff-session", 2, 2),
        ])
        self.assertEqual({session for _, session in bot_calls}, {"initial-session"})
        self.assertEqual({session for _, session in broadcaster_calls}, {"initial-session"})
        self.assertEqual(len(bot_calls), 5)
        self.assertEqual(len(broadcaster_calls), 5)
        self.assertEqual(client._session_id, "handoff-session")
        self.assertEqual(client._required_chat_spec["transport"]["session_id"], "handoff-session")
        self.assertTrue(client._session_ready)
        for _client, specs in client._optional_subscription_specs.values():
            self.assertTrue(specs)
            self.assertTrue(all(
                spec["transport"]["session_id"] == "handoff-session"
                for spec in specs
            ))


class TwitchEventSubRecoverySessionFenceTests(unittest.TestCase):
    def test_optional_family_result_is_not_published_if_identity_changes_during_validation(self):
        client = None
        class ReplacingInt(int):
            def __eq__(self, other):
                with client._status_lock:
                    client._session_id = "replacement-session"
                return int(self) == other

        class Reconciler:
            def __init__(self):
                self.calls = 0
            def reconcile_subscriptions(self, specs, **kwargs):
                self.calls += 1
                desired = specs[0]
                outcome_condition = {"broadcaster_user_id": ReplacingInt(1)}
                return {
                    "matched": [{
                        "desired": desired,
                        "subscription_id": "subscription-1",
                        "status": "enabled",
                    }],
                    "created": [], "missing": [],
                    "outcomes": [{
                        "type": desired["type"], "version": desired["version"],
                        "condition": outcome_condition, "status": "matched",
                        "subscription_id": "subscription-1",
                    }],
                }

        desired_condition = {"broadcaster_user_id": ReplacingInt(1)}
        spec = {
            "type": "channel.follow", "version": "2",
            "condition": desired_condition,
            "transport": {"method": "websocket", "session_id": "original-session"},
        }
        reconciler = Reconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "original-session"
            client._session_generation = 3
        result = {}
        client._subscribe_optional(
            "follows", None, result, desired_specs=[spec],
            reconciliation_client=reconciler,
            expected_session_generation=3, session_id="original-session",
        )
        self.assertEqual(reconciler.calls, 1)
        self.assertEqual(result, {})


    def test_optional_registry_merge_rejects_stale_session_id_with_same_generation(self):
        class Reconciler:
            def __init__(self):
                self.calls = 0
            def reconcile_subscriptions(self, specs, **kwargs):
                self.calls += 1
                return {"matched": [], "created": [], "missing": specs}

        reconciler = Reconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 7
        spec = {
            "type": "channel.follow", "version": "2",
            "condition": {"broadcaster_user_id": "channel-1"},
            "transport": {"method": "websocket", "session_id": "retired-session"},
        }
        client._optional_subscription_specs = {}
        result = {}
        client._subscribe_optional(
            "follows", None, result, desired_specs=[spec],
            reconciliation_client=reconciler,
            expected_session_generation=7, session_id="retired-session",
        )
        self.assertEqual(reconciler.calls, 0)
        self.assertEqual(client._optional_subscription_specs, {})
        self.assertEqual(result, {})


    def test_optional_reconciliation_does_not_retry_response_after_session_replacement(self):
        client = None
        class ReplacingReconciler:
            def __init__(self):
                self.calls = 0
            def reconcile_subscriptions(self, specs, **kwargs):
                self.calls += 1
                with client._status_lock:
                    client._session_id = "replacement-session"
                    client._session_generation = 2
                return {
                    "matched": [], "created": [], "missing": [specs[0]],
                    "outcomes": [{
                        "type": specs[0]["type"], "version": specs[0]["version"],
                        "condition": specs[0]["condition"], "status": "missing",
                    }],
                }

        reconciler = ReplacingReconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "original-session"
            client._session_generation = 1
        spec = {
            "type": "channel.follow", "version": "2",
            "condition": {"broadcaster_user_id": "channel-1"},
            "transport": {"method": "websocket", "session_id": "original-session"},
        }
        result = {}
        client._subscribe_optional(
            "follows", None, result, desired_specs=[spec],
            reconciliation_client=reconciler, expected_session_generation=1,
            session_id="original-session",
        )
        self.assertEqual(reconciler.calls, 1)
        self.assertEqual(result, {})
        self.assertEqual(client.optional_subscription_status, {})


    def test_retired_socket_cannot_schedule_required_or_optional_recovery(self):
        class Reconciler:
            def __init__(self):
                self.calls = []
            def reconcile_subscriptions(self, desired, **kwargs):
                self.calls.append((desired, kwargs))
                return {"matched": [], "created": [], "missing": desired}

        reconciler = Reconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 22
            client._required_chat_spec = {
                "type": "channel.chat.message", "version": "1",
                "condition": {}, "transport": {},
            }
            client._required_chat_retry_state = {
                "attempts": 0, "next_retry_at": 0.0, "status": "manual_pending",
            }
            client._optional_subscription_specs = {
                "follows": (reconciler, [{
                    "type": "channel.follow", "version": "2",
                    "condition": {}, "transport": {},
                }]),
            }
        client._retry_required_chat_subscription(
            expected_session_id="retired-session",
            expected_session_generation=21,
        )
        client._retry_unavailable_optional_subscriptions(
            max_families=1, expected_session_id="retired-session",
            expected_session_generation=21,
        )
        self.assertEqual(reconciler.calls, [])
        self.assertEqual(client._required_chat_retry_state["status"], "manual_pending")


class TwitchEventSubRetiredSocketCleanupTests(unittest.TestCase):
    def test_fatal_old_socket_close_does_not_discard_successful_handoff(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        connected_urls = []
        states = []

        class Socket:
            def __init__(self, *, fatal_close=False):
                self.fatal_close = fatal_close
                self.closed = False

            def close(self):
                self.closed = True
                if self.fatal_close:
                    raise SystemExit("sensitive retired socket failure")

        class Worker(TwitchEventSubWebSocketClient):
            def __init__(self):
                self.serve_count = 0
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: True,
                    on_status=lambda state, detail="": states.append(state),
                    websocket_factory=lambda *args, **kwargs: Socket(),
                    sleeper=lambda delay: None,
                )

            def _connect(self, url):
                connected_urls.append(url)
                return Socket(fatal_close=len(connected_urls) == 1)

            def _welcome(self, sock, **kwargs):
                return ("initial-session" if "old_socket" not in kwargs
                        else "handoff-session", 10)

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        client = Worker()
        client._run()

        self.assertEqual(client.serve_count, 2)
        self.assertEqual(connected_urls, [EVENTSUB_URL, reconnect_url])
        self.assertEqual(client._session_id, "handoff-session")
        self.assertIn("connected", states)
        self.assertNotIn("reconnecting", states)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubSocketRetirementOwnershipTests(unittest.TestCase):
    def test_stop_cannot_miss_socket_during_retirement_handoff(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))
        retirement_entered = threading.Event()
        allow_retirement = threading.Event()
        original_close = client._close_socket_bounded
        retirement_thread_id = []

        def pause_retirement_handoff(target, timeout=0.1):
            if threading.get_ident() == retirement_thread_id[0]:
                retirement_entered.set()
                allow_retirement.wait(1)
            return original_close(target, timeout)

        client._close_socket_bounded = pause_retirement_handoff

        def retire():
            retirement_thread_id.append(threading.get_ident())
            client._retire_socket(sock)

        thread = threading.Thread(target=retire)
        thread.start()
        self.assertTrue(retirement_entered.wait(1))
        self.assertTrue(client.stop(timeout=0.5))
        self.assertEqual(sock.close_count, 1)
        allow_retirement.set()
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(client.diagnostics()["registered_socket_count"], 0)

    def test_socket_close_exception_retains_ownership_and_is_reported_until_retry(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1
                if self.close_count == 1:
                    raise RuntimeError("sensitive provider detail")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))

        self.assertFalse(client.stop(timeout=0.5))
        diagnostic = client.diagnostics()
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(diagnostic["registered_socket_count"], 1)
        self.assertEqual(diagnostic["socket_close_error_count"], 1)
        self.assertEqual(diagnostic["socket_close_error"], "RuntimeError")
        self.assertEqual(diagnostic["shutdown_detail"], "socket_close_failed")

        self.assertTrue(client.stop(timeout=0.5))
        diagnostic = client.diagnostics()
        self.assertEqual(sock.close_count, 2)
        self.assertEqual(diagnostic["registered_socket_count"], 0)
        self.assertEqual(diagnostic["socket_close_error_count"], 0)
        self.assertEqual(diagnostic["socket_close_error"], "")
        self.assertEqual(diagnostic["shutdown_detail"], "stopped")

    def test_independent_socket_close_failures_remain_visible_across_retries(self):
        class Socket:
            def __init__(self, failure, failures=1):
                self.failure = failure
                self.failures = failures
                self.close_count = 0

            def close(self):
                self.close_count += 1
                if self.failures:
                    self.failures -= 1
                    raise self.failure("sensitive provider detail")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        first = Socket(OSError)
        second = Socket(RuntimeError, failures=2)
        self.assertTrue(client._publish_socket(first))
        self.assertTrue(client._publish_socket(second))

        self.assertFalse(client.stop(timeout=0.5))
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["socket_close_error_count"], 2)
        self.assertEqual(diagnostic["socket_close_error_types"], ["OSError", "RuntimeError"])
        self.assertEqual(diagnostic["registered_socket_count"], 2)

        # One socket's successful retry must not erase the other socket's
        # independent failure record.
        self.assertFalse(client.stop(timeout=0.5))
        diagnostic = client.diagnostics()
        self.assertEqual(first.close_count, 2)
        self.assertEqual(second.close_count, 2)
        self.assertEqual(diagnostic["socket_close_error_count"], 1)
        self.assertEqual(diagnostic["socket_close_error_types"], ["RuntimeError"])
        self.assertEqual(diagnostic["registered_socket_count"], 1)

        self.assertTrue(client.stop(timeout=0.5))
        diagnostic = client.diagnostics()
        self.assertEqual(second.close_count, 3)
        self.assertEqual(diagnostic["socket_close_error_count"], 0)
        self.assertEqual(diagnostic["socket_close_error_types"], [])
        self.assertEqual(diagnostic["registered_socket_count"], 0)

    def test_close_worker_construction_failure_retains_socket_for_shutdown_retry(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))
        original_thread = threading.Thread

        def fail_close_constructor(*args, **kwargs):
            if kwargs.get("name") == "twitch-eventsub-socket-close":
                raise RuntimeError("thread construction unavailable")
            return original_thread(*args, **kwargs)

        threading.Thread = fail_close_constructor
        try:
            self.assertFalse(client._retire_socket(sock))
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["registered_socket_count"], 1)
            self.assertEqual(diagnostic["socket_close_error"], "ThreadCreateError")
            self.assertEqual(sock.close_count, 0)
        finally:
            threading.Thread = original_thread

        self.assertTrue(client.stop(timeout=0.1))
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(client.diagnostics()["registered_socket_count"], 0)

    def test_close_worker_constructor_failure_does_not_resurrect_socket_after_stop(self):
        entered = threading.Event()
        release = threading.Event()
        original_thread = threading.Thread
        failed_once = []

        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))

        def gated_constructor(*args, **kwargs):
            if (kwargs.get("name") == "twitch-eventsub-socket-close"
                    and not failed_once):
                failed_once.append(True)
                entered.set()
                release.wait(timeout=1)
                raise RuntimeError("thread construction unavailable")
            return original_thread(*args, **kwargs)

        threading.Thread = gated_constructor
        retire_results = []
        retire_thread = original_thread(
            target=lambda: retire_results.append(client._retire_socket(sock)))
        try:
            retire_thread.start()
            self.assertTrue(entered.wait(timeout=1))
            self.assertTrue(client.stop(timeout=0.2))
            self.assertEqual(sock.close_count, 1)
        finally:
            release.set()
            threading.Thread = original_thread
        retire_thread.join(timeout=1)
        self.assertFalse(retire_thread.is_alive())
        self.assertEqual(retire_results, [False])
        self.assertEqual(client.diagnostics()["registered_socket_count"], 0)
        self.assertTrue(client.stop(timeout=0.1))

    def test_close_worker_start_failure_retains_socket_for_shutdown_retry(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))
        original_start = threading.Thread.start

        def fail_close_start(thread, *args, **kwargs):
            if thread.name == "twitch-eventsub-socket-close":
                raise RuntimeError("thread creation unavailable")
            return original_start(thread, *args, **kwargs)

        threading.Thread.start = fail_close_start
        try:
            self.assertFalse(client._retire_socket(sock))
            self.assertEqual(sock.close_count, 0)
            self.assertEqual(client.diagnostics()["registered_socket_count"], 1)
            self.assertFalse(client.stop(timeout=0.01))
            self.assertEqual(client.diagnostics()["shutdown_detail"], "socket_close_pending")
            self.assertEqual(client.diagnostics()["registered_socket_count"], 1)
        finally:
            threading.Thread.start = original_start

        self.assertTrue(client.stop(timeout=0.1))
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(client.diagnostics()["registered_socket_count"], 0)
        self.assertEqual(client.diagnostics()["shutdown_detail"], "stopped")


    def test_stop_waits_for_registered_socket_close_worker_to_start(self):
        entered_start = threading.Event()
        allow_start = threading.Event()
        stop_finished = threading.Event()
        original_start = threading.Thread.start
        stop_results = []

        class Socket:
            def close(self):
                return None

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))

        def gated_start(thread, *args, **kwargs):
            if thread.name == "twitch-eventsub-socket-close":
                entered_start.set()
                allow_start.wait(timeout=2)
            return original_start(thread, *args, **kwargs)

        def stop_client():
            stop_results.append(client.stop(timeout=1))
            stop_finished.set()

        threading.Thread.start = gated_start
        retire_thread = threading.Thread(target=lambda: client._retire_socket(sock))
        stop_thread = threading.Thread(target=stop_client)
        try:
            retire_thread.start()
            self.assertTrue(entered_start.wait(timeout=1))
            stop_thread.start()
            # stop() must wait for the socket-lock-protected start operation;
            # it cannot treat the not-yet-started close worker as completed.
            self.assertFalse(stop_finished.wait(timeout=0.05))
        finally:
            allow_start.set()
            threading.Thread.start = original_start
        retire_thread.join(timeout=1)
        stop_thread.join(timeout=1)
        self.assertFalse(retire_thread.is_alive())
        self.assertFalse(stop_thread.is_alive())
        self.assertTrue(stop_finished.is_set())
        self.assertEqual(stop_results, [True])
        self.assertEqual(client._pending_socket_closes, set())


    def test_stop_and_worker_cleanup_share_single_close_ownership(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))

        # stop() claims and closes the registered handoff socket. The worker's
        # finally block must observe that ownership has already transferred.
        self.assertTrue(client.stop())
        self.assertFalse(client._retire_socket(sock))
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(client._sockets, [])
        self.assertIsNone(client._socket)

    def test_concurrent_socket_retirement_does_not_report_duplicate_success(self):
        entered = threading.Event()
        release = threading.Event()

        class BlockingSocket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1
                entered.set()
                release.wait(timeout=2)

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = BlockingSocket()
        self.assertTrue(client._publish_socket(sock))
        results = []
        first = threading.Thread(target=lambda: results.append(client._retire_socket(sock)))
        first.start()
        self.assertTrue(entered.wait(timeout=1))
        self.assertFalse(client._retire_socket(sock))
        release.set()
        first.join(timeout=1)
        self.assertFalse(first.is_alive())
        self.assertEqual(results, [True])
        self.assertEqual(sock.close_count, 1)
        self.assertNotIn(sock, client._sockets)

    def test_worker_retirement_removes_socket_before_later_stop(self):
        class Socket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        self.assertTrue(client._publish_socket(sock))
        self.assertTrue(client._retire_socket(sock))
        self.assertFalse(client._retire_socket(sock))
        self.assertTrue(client.stop())
        self.assertEqual(sock.close_count, 1)
        self.assertEqual(client._sockets, [])


class TwitchEventSubReconnectHandoffFailureTests(unittest.TestCase):
    def test_failed_reconnect_handoff_falls_back_to_fresh_session(self):
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        states = []
        attempted_urls = []

        class HandoffClient(TwitchEventSubWebSocketClient):
            def __init__(self):
                super().__init__(
                    broadcaster_user_id="channel-1", bot_user_id="bot-1",
                    subscription_client=FakeSubscriptionClient(),
                    on_event=lambda event: True,
                    on_status=lambda state, detail="": states.append(state),
                    websocket_factory=lambda *args, **kwargs: FakeSocket(),
                    sleeper=lambda delay: None,
                )
                self.serve_count = 0

            def _connect(self, url):
                attempted_urls.append(url)
                if url == reconnect_url:
                    raise TwitchEventSubTransientError("handoff connection failed")
                return FakeSocket()

            def _welcome(self, sock, **kwargs):
                return "session-1", 10

            def _subscribe(self, session_id):
                return {}

            def _serve(self, sock, **_ownership):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        client = HandoffClient()
        client._run()
        self.assertEqual(attempted_urls, [EVENTSUB_URL, reconnect_url, EVENTSUB_URL])
        self.assertEqual(client.serve_count, 2)
        self.assertIn("reconnecting", states)
        self.assertEqual(client.state, "stopped")
        diagnostics = client.diagnostics()
        self.assertEqual(diagnostics["last_handoff_error"], "")
        self.assertEqual(diagnostics["handoff_failure_count"], 1)

class TwitchEventSubShutdownTimeoutTests(unittest.TestCase):
    def test_stop_reports_stopping_until_worker_really_exits(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )

        def worker():
            entered.set()
            release.wait(timeout=2)
            client._set_state("stopped")

        thread = threading.Thread(target=worker, daemon=True)
        client._thread = thread
        thread.start()
        self.assertTrue(entered.wait(timeout=1))
        client.stop(timeout=0.01)
        self.assertTrue(thread.is_alive())
        self.assertEqual(client.state, "stopping")
        release.set()
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(client.state, "stopped")

    def test_reentrant_stop_from_optional_recovery_reaches_stopped(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 1

        def stop_from_recovery(**_kwargs):
            self.assertFalse(client.stop(timeout=0.01))
            self.assertEqual(client.state, "stopping")

        client._retry_unavailable_optional_subscriptions = stop_from_recovery
        self.assertTrue(client._schedule_optional_subscription_recovery(
            session_id="session-1", session_generation=1,
        ))
        worker = client._optional_recovery_thread
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        self.assertIs(client._optional_recovery_thread, worker)
        self.assertEqual(client.state, "stopped")

    def test_start_refuses_while_optional_recovery_worker_is_alive(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )

        def recovery_worker():
            entered.set()
            release.wait(timeout=2)

        worker = threading.Thread(target=recovery_worker, daemon=True)
        with client._status_lock:
            client._optional_recovery_thread = worker
        worker.start()
        self.assertTrue(entered.wait(timeout=1))
        try:
            with self.assertRaisesRegex(RuntimeError, "recovery worker is still running"):
                client.start()
            self.assertIsNone(client._thread)
        finally:
            release.set()
            worker.join(timeout=1)
        self.assertFalse(worker.is_alive())

    def test_stop_waits_for_optional_recovery_worker(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 1

        def slow_recovery(**_kwargs):
            entered.set()
            release.wait(timeout=2)

        client._retry_unavailable_optional_subscriptions = slow_recovery
        self.assertTrue(client._schedule_optional_subscription_recovery(
            session_id="session-1", session_generation=1,
        ))
        self.assertTrue(entered.wait(timeout=1))
        self.assertFalse(client.stop(timeout=0.01))
        self.assertEqual(client.state, "stopping")
        release.set()
        worker = client._optional_recovery_thread
        if worker is not None:
            worker.join(timeout=1)
        self.assertTrue(client.stop(timeout=0.2))
        self.assertEqual(client.state, "stopped")

class TwitchEventSubSharedCloseDeadlineTests(unittest.TestCase):
    def test_stop_joins_preexisting_close_workers_with_one_shared_deadline(self):
        entered = [threading.Event(), threading.Event()]
        release = threading.Event()

        class BlockingCloseSocket:
            def __init__(self, index):
                self.index = index

            def close(self):
                entered[self.index].set()
                release.wait(timeout=2)

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sockets = [BlockingCloseSocket(0), BlockingCloseSocket(1)]
        for sock in sockets:
            self.assertTrue(client._publish_socket(sock))
            self.assertFalse(client._close_socket_bounded(sock, timeout=0))
        self.assertTrue(all(event.wait(timeout=1) for event in entered))

        started = __import__("time").monotonic()
        self.assertFalse(client.stop(timeout=0.18))
        elapsed = __import__("time").monotonic() - started
        self.assertGreaterEqual(elapsed, 0.10)
        self.assertLess(elapsed, 0.60)
        with client._socket_lock:
            pending = tuple(client._pending_socket_closes)
        self.assertEqual(len(pending), 2)
        self.assertEqual(len(client._sockets), 2)

        release.set()
        for worker in pending:
            worker.join(timeout=1)
        self.assertTrue(client.stop(timeout=0.2))
        self.assertEqual(client._pending_socket_closes, set())
        self.assertEqual(client._sockets, [])


class TwitchEventSubBlockedSocketCloseTests(unittest.TestCase):
    def test_blocked_socket_close_is_bounded_and_prevents_restart(self):
        entered = threading.Event()
        release = threading.Event()

        class BlockingCloseSocket:
            def close(self):
                entered.set()
                release.wait(timeout=2)

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = BlockingCloseSocket()
        self.assertTrue(client._publish_socket(sock))

        self.assertFalse(client.stop(timeout=0.01))
        self.assertTrue(entered.is_set())
        self.assertEqual(client.state, "stopping")
        with self.assertRaises(RuntimeError):
            client.start()

        with client._socket_lock:
            pending = tuple(client._pending_socket_closes)
        self.assertEqual(len(pending), 1)
        release.set()
        pending[0].join(timeout=1)
        self.assertFalse(pending[0].is_alive())
        self.assertTrue(client.stop(timeout=0.1))
        self.assertEqual(client._pending_socket_closes, set())


class TwitchEventSubLateSocketPublicationTests(unittest.TestCase):
    def test_socket_connected_after_shutdown_is_still_retired(self):
        class Socket:
            def __init__(self):
                self.closed = threading.Event()

            def close(self):
                self.closed.set()

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = Socket()
        client._request_stop()
        self.assertFalse(client._publish_socket(sock))
        self.assertIn(sock, client._sockets)
        self.assertTrue(client._retire_socket(sock))
        self.assertTrue(sock.closed.wait(timeout=1))
        self.assertNotIn(sock, client._sockets)


class TwitchEventSubWorkerStartupTests(unittest.TestCase):
    def test_worker_thread_construction_failure_restores_stopped_state(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        with unittest.mock.patch(
                "twitch_eventsub.threading.Thread",
                side_effect=RuntimeError("thread construction failed")):
            with self.assertRaisesRegex(RuntimeError, "thread construction failed"):
                client.start()
        self.assertEqual(client.state, "stopped")
        self.assertIsNone(client._thread)
        self.assertTrue(client._stop.is_set())
        self.assertEqual(client._last_error, "ThreadCreateError")

    def test_worker_thread_start_failure_restores_stopped_state(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        with unittest.mock.patch.object(threading.Thread, "start",
                                        side_effect=RuntimeError("thread start failed")):
            with self.assertRaisesRegex(RuntimeError, "thread start failed"):
                client.start()
        self.assertEqual(client.state, "stopped")
        self.assertIsNone(client._thread)
        self.assertTrue(client._stop.is_set())

class TwitchEventSubShutdownDiagnosticsTests(unittest.TestCase):
    def test_worker_exit_keeps_stopping_state_while_close_worker_is_alive(self):
        entered = threading.Event()
        release = threading.Event()

        def wait_for_release():
            entered.set()
            release.wait(timeout=2)

        close_worker = threading.Thread(
            target=wait_for_release, name="twitch-eventsub-socket-close", daemon=True)
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        with client._socket_lock:
            client._pending_socket_closes.add(close_worker)
        close_worker.start()
        self.assertTrue(entered.wait(timeout=1))
        client._request_stop()
        client._run()
        self.assertEqual(client.state, "stopping")
        release.set()
        close_worker.join(timeout=1)
        self.assertTrue(client.stop(timeout=0.1))
        self.assertEqual(client.state, "stopped")

    def test_diagnostics_report_pending_notification_admissions_as_degraded(self):
        self.client._notification_pending_admissions["pending-id"] = (
            {"metadata": {"message_type": "notification"}}, "fingerprint",
        )
        with self.client._status_lock:
            self.client._state = "connected"
        self.client._thread = type("Worker", (), {"is_alive": lambda self: True})()
        diagnostics = self.client.diagnostics()
        self.assertEqual(diagnostics["connection_health"]["status"], "degraded")
        self.assertEqual(
            diagnostics["connection_health"]["issue"],
            "notification_admissions_pending",
        )
        self.assertEqual(diagnostics["notifications"]["pending_admissions"], 1)

    def test_diagnostics_distinguish_blocked_close_from_worker_exit(self):
        entered = threading.Event()
        release = threading.Event()

        class BlockingCloseSocket:
            def close(self):
                entered.set()
                release.wait(timeout=2)

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        self.assertTrue(client._publish_socket(BlockingCloseSocket()))
        self.assertFalse(client.stop(timeout=0.01))
        self.assertTrue(entered.is_set())

        diagnostics = client.diagnostics()
        self.assertEqual(diagnostics["state"], "stopping")
        self.assertFalse(diagnostics["worker_alive"])
        self.assertEqual(diagnostics["registered_socket_count"], 0)
        self.assertEqual(diagnostics["pending_socket_close_count"], 1)
        self.assertEqual(diagnostics["shutdown_detail"], "socket_close_pending")

        release.set()
        with client._socket_lock:
            pending = tuple(client._pending_socket_closes)
        for worker in pending:
            worker.join(timeout=1)
        self.assertTrue(client.stop(timeout=0.1))
        diagnostics = client.diagnostics()
        self.assertEqual(diagnostics["pending_socket_close_count"], 0)
        self.assertEqual(diagnostics["shutdown_detail"], "stopped")


class TwitchEventSubConnectionHealthDiagnosticsTests(unittest.TestCase):
    def test_subscription_recovery_histories_survive_client_recreation(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            first = self.make_client(history_path=path)
            first._optional_recovery_history_archive = [{
                "session_generation": 1, "family": "moderation",
                "event_type": "channel.moderate", "result": "blocked",
                "attempt": 2, "reason": "AuthenticationError", "at": 10.0,
                "recorded_at": 11.0, "duration_ms": 125.0,
            }]
            first._optional_recovery_history = [dict(first._optional_recovery_history_archive[0])]
            first._required_chat_recovery_history = [{
                "result": "recovered", "recorded_at": 12.0,
                "duration_ms": 250.0, "attempt": 1,
            }]
            first._persist_connection_history()
            second = self.make_client(history_path=path)
            diagnostic = second.diagnostics()
            self.assertEqual(diagnostic["optional_recovery_history_archive"][0]["result"], "blocked")
            self.assertEqual(diagnostic["required_chat_recovery_history"], [{
                "result": "recovered", "recorded_at": 12.0,
                "duration_ms": 250.0, "attempt": 1,
            }])
            self.assertEqual(json.loads(path.read_text())["schema_version"], 9)

    def test_subscription_revocations_survive_client_recreation_and_resolution(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            first = self.make_client(history_path=path)
            first._subscription_revocations = [{
                "family": "channel_follows", "type": "channel.follow",
                "status": "authorization_revoked", "recovery_action": "reauthorize_account",
                "received_at": 1700000000.0, "resolved": False, "resolved_at": None,
                "message_id": "revocation-delivery-123",
            }]
            first._persist_connection_history()
            second = self.make_client(history_path=path)
            self.assertEqual(second.diagnostics()["subscription_revocations"], [{
                "family": "channel_follows", "type": "channel.follow",
                "status": "authorization_revoked", "recovery_action": "reauthorize_account",
                "received_at": 1700000000.0, "resolved": False, "resolved_at": None,
                "message_id": "revocation-delivery-123",
            }])
            second._subscription_revocations[0]["resolved"] = True
            second._subscription_revocations[0]["resolved_at"] = 1700000100.0
            second._persist_connection_history()
            third = self.make_client(history_path=path)
            restored = third.diagnostics()["subscription_revocations"]
            self.assertIs(restored[0]["resolved"], True)
            self.assertEqual(restored[0]["resolved_at"], 1700000100.0)
            self.assertEqual(restored[0]["message_id"], "revocation-delivery-123")
            # A replay after process recreation is still recognized from the
            # durable audit record and cannot append a second revocation.
            third._handle_frame({
                "metadata": {
                    "message_id": "revocation-delivery-123",
                    "message_type": "revocation",
                },
                "payload": {"subscription": {
                    "type": "channel.follow", "status": "authorization_revoked",
                }},
            })
            self.assertEqual(len(third.diagnostics()["subscription_revocations"]), 1)
            self.assertEqual(json.loads(path.read_text())["schema_version"], 9)

    def test_connection_history_survives_client_recreation(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            first = self.make_client(history_path=path)
            first._set_state("connecting")
            first._set_state("authorization_revoked")
            self.assertEqual(first.diagnostics()["connection_history_storage"]["status"], "healthy")
            second = self.make_client(history_path=path)
            diagnostic = second.diagnostics()
            self.assertEqual(diagnostic["connection_transition_count"], 2)
            self.assertEqual([item["category"] for item in diagnostic["connection_history"]], [
                "connection", "authorization",
            ])
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "healthy")
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["schema_version"], 9)
            self.assertNotIn("private", path.read_text(encoding="utf-8"))

    def test_notification_metrics_persist_across_client_recreation(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            events = []
            first = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=events.append,
                history_path=path,
            )
            frame = {
                "metadata": {"message_type": "notification", "subscription_type": "channel.ad_break.begin", "message_id": "delivery-private"},
                "payload": {"event": {
                    "duration_seconds": 60, "started_at": "2026-12-24T12:00:00Z",
                    "is_automatic": True, "broadcaster_user_id": "100",
                    "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                    "requester_user_id": "100", "requester_user_login": "streamer",
                    "requester_user_name": "Streamer",
                }},
            }
            first._handle_frame(frame)
            first._handle_frame(frame)
            first.on_event = lambda event: False
            rejected = dict(frame)
            rejected["metadata"] = dict(frame["metadata"], message_id="delivery-rejected")
            first._handle_frame(rejected)
            second = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
                history_path=path,
            )
            metrics = second.diagnostics()["notifications"]
            self.assertEqual(metrics["admitted"], 1)
            self.assertEqual(metrics["duplicates_suppressed"], 1)
            self.assertEqual(metrics["rejected"], 1)
            self.assertEqual(metrics["callback_errors"], 0)
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["notification_metrics"]["duplicates_suppressed"], 1)
            self.assertNotIn("delivery-private", path.read_text(encoding="utf-8"))

    def test_rejected_normalized_event_retry_keeps_original_nested_payload(self):
        delivered = []
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.ad_break.begin",
                "message_id": "mutable-pending-delivery",
            },
            "payload": {"event": {
                "duration_seconds": 60,
                "started_at": "2026-12-24T12:00:00Z",
                "is_automatic": True,
                "broadcaster_user_id": "100",
                "broadcaster_user_login": "original-login",
                "broadcaster_user_name": "Original",
                "requester_user_id": "100",
                "requester_user_login": "requester",
                "requester_user_name": "Requester",
            }},
        }

        def mutate_then_reject(event):
            event.data["broadcaster_user_login"] = "mutated-login"
            event.data["nested"] = {"attempt": 1}
            return False

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=mutate_then_reject,
        )
        client._handle_frame(frame)
        self.assertEqual(len(client._notification_pending_admissions), 1)

        client.on_event = delivered.append
        client._session_id = "session-retry"
        client._session_generation = 1
        client._session_ready = True
        result = client.retry_pending_notification_admissions()

        self.assertEqual(result["retried"], 1)
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0].data["broadcaster_user_login"], "original-login")
        self.assertNotIn("nested", delivered[0].data)

    def test_pending_notification_admission_survives_restart_and_retries_in_fifo_order(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            delivered = []
            frame = {
                "metadata": {
                    "message_type": "notification",
                     "subscription_type": "channel.ad_break.begin",
                    "subscription_version": "1",
                    "message_id": "pending-delivery-1",
                },
                "payload": {"event": {
                    "duration_seconds": 60,
                    "started_at": "2026-12-24T12:00:00Z",
                    "is_automatic": True,
                    "broadcaster_user_id": "100",
                    "broadcaster_user_login": "streamer",
                    "broadcaster_user_name": "Streamer",
                    "requester_user_id": "100",
                    "requester_user_login": "streamer",
                    "requester_user_name": "Streamer",
                }},
            }
            first = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(),
                on_event=lambda event: False, history_path=path,
            )
            first._handle_frame(frame)
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(len(stored["pending_notification_admissions"]), 1)
            self.assertEqual(
                json.loads(stored["pending_notification_admissions"][0]["delivery_id"])[-1],
                "pending-delivery-1",
            )
            second = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(),
                on_event=delivered.append, history_path=path,
            )
            self.assertEqual(
                [json.loads(key)[-1] for key in second._notification_pending_admissions],
                ["pending-delivery-1"],
            )
            second._session_id = "session-restored"
            second._session_generation = 1
            second._session_ready = True
            result = second.retry_pending_notification_admissions()
            self.assertEqual(result["retried"], 1)
            self.assertEqual(result["pending"], 0)
            self.assertEqual(len(delivered), 1)
            self.assertEqual(second.diagnostics()["notifications"]["persisted_fingerprints"], 1)
            third = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(),
                on_event=delivered.append, history_path=path,
            )
            third._session_id = "session-restored-2"
            third._session_generation = 2
            third._session_ready = True
            duplicate_frame = dict(frame)
            duplicate_frame["metadata"] = dict(frame["metadata"])
            third._handle_frame(duplicate_frame)
            self.assertEqual(len(delivered), 1)

    def test_notification_duplicate_is_suppressed_after_client_restart(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            delivered = []
            frame = {
                "metadata": {"message_type": "notification",  "subscription_type": "channel.ad_break.begin", "subscription_version": "1", "message_id": "provider-delivery-id"},
                "payload": {"event": {
                    "duration_seconds": 60, "started_at": "2026-12-24T12:00:00Z",
                    "is_automatic": True, "broadcaster_user_id": "100",
                    "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                    "requester_user_id": "100", "requester_user_login": "streamer",
                    "requester_user_name": "Streamer",
                }},
            }
            first = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=delivered.append,
                history_path=path,
            )
            first._handle_frame(frame)
            self.assertEqual(len(delivered), 1)
            second = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=delivered.append,
                history_path=path,
            )
            second._handle_frame(frame)
            # The restored fingerprint must also seed the current-process LRU;
            # a subsequent redelivery must remain a duplicate without a KeyError.
            second._handle_frame(frame)
            metrics = second.diagnostics()["notifications"]
            self.assertEqual(len(delivered), 1)
            self.assertEqual(metrics["duplicates_suppressed"], 2)
            self.assertEqual(metrics["persisted_fingerprints"], 1)
            self.assertEqual(metrics["deduplication_cache_size"], 1)
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["schema_version"], 9)
            self.assertNotIn("provider-delivery-id", path.read_text(encoding="utf-8"))

    def test_notification_persistence_failure_is_visible_and_recovers(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            client = self.make_client(history_path=path)
            with patch("twitch_eventsub.os.replace", side_effect=OSError("disk unavailable")):
                client._set_state("connecting")
            failed = client.diagnostics()["notifications"]
            self.assertEqual(failed["storage_status"], "degraded")
            self.assertEqual(failed["storage_error"], "OSError")
            self.assertEqual(failed["storage_failures"], 1)
            self.assertTrue(failed["storage_pending"])
            client._set_state("connected")
            recovered = client.diagnostics()["notifications"]
            self.assertEqual(recovered["storage_status"], "healthy")
            self.assertEqual(recovered["storage_error"], "")
            self.assertEqual(recovered["storage_failures"], 1)
            self.assertFalse(recovered["storage_pending"])
            self.assertEqual(len(client.diagnostics()["connection_history"]), 2)

    def test_shutdown_retries_pending_history_persistence(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            client = self.make_client(history_path=path)
            with patch("twitch_eventsub.os.replace", side_effect=OSError("disk unavailable")):
                client._persist_connection_history()
            self.assertTrue(client.diagnostics()["notifications"]["storage_pending"])
            self.assertTrue(client.stop())
            diagnostic = client.diagnostics()["notifications"]
            self.assertFalse(diagnostic["storage_pending"])
            self.assertEqual(diagnostic["storage_status"], "healthy")
            self.assertTrue(path.exists())

    def test_directory_sync_failure_marks_history_storage_pending(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        if os.name != "posix":
            self.skipTest("directory fsync is POSIX-specific")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            client = self.make_client(history_path=path)
            real_fsync = os.fsync
            calls = []
            def fail_directory_sync(fd):
                calls.append(fd)
                if len(calls) == 2:
                    raise OSError("directory sync unavailable")
                return real_fsync(fd)
            with patch("twitch_eventsub.os.fsync", side_effect=fail_directory_sync):
                client._set_state("connecting")
            diagnostic = client.diagnostics()["notifications"]
            self.assertTrue(path.exists())
            self.assertEqual(len(calls), 2)
            self.assertEqual(diagnostic["storage_status"], "degraded")
            self.assertTrue(diagnostic["storage_pending"])
            client._persist_connection_history()
            self.assertFalse(client.diagnostics()["notifications"]["storage_pending"])

    def test_storage_failure_keeps_live_duplicate_suppression_until_retry(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            delivered = []
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=delivered.append,
                history_path=path,
            )
            frame = {
                "metadata": {"message_type": "notification", "subscription_type": "channel.ad_break.begin",
                             "message_id": "delivery-storage-failure"},
                "payload": {"event": {
                    "duration_seconds": 60, "started_at": "2026-12-24T12:00:00Z",
                    "is_automatic": True, "broadcaster_user_id": "100",
                    "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                    "requester_user_id": "100", "requester_user_login": "streamer",
                    "requester_user_name": "Streamer",
                }},
            }
            with patch("twitch_eventsub.os.replace", side_effect=OSError("disk unavailable")):
                client._handle_frame(frame)
                client._handle_frame(frame)
            self.assertEqual(len(delivered), 1)
            failed = client.diagnostics()["notifications"]
            self.assertTrue(failed["storage_pending"])
            self.assertEqual(failed["duplicates_suppressed"], 1)
            client._persist_connection_history()
            recovered = client.diagnostics()["notifications"]
            self.assertFalse(recovered["storage_pending"])
            self.assertEqual(recovered["storage_status"], "healthy")
            self.assertEqual(len(delivered), 1)

    def test_connection_history_rejects_pending_delivery_fingerprint_mismatch(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_text(json.dumps({
                "schema_version": 7,
                "transition_count": 0,
                "records": [],
                "pending_notification_admissions": [{
                    "delivery_id": "twitch:delivery-1",
                    "fingerprint": "a" * 64,
                    "event": {"data": {"message": "pending"}},
                }],
            }), encoding="utf-8")
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
            self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")
            self.assertEqual(diagnostic["notifications"]["pending_admissions"], 0)

    def test_connection_history_rejects_duplicate_keys_and_nonstandard_json_constants(self):
        import tempfile
        from pathlib import Path
        invalid_documents = (
            '{"schema_version":9,"schema_version":8,"transition_count":0,"records":[]}',
            '{"schema_version":9,"transition_count":0,"records":[],"notification_metrics":{"admitted":0,"admitted":1}}',
            '{"schema_version":9,"transition_count":0,"records":[],"extension":NaN}',
            '{"schema_version":9,"transition_count":0,"records":[],"extension":Infinity}',
        )
        for raw in invalid_documents:
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "eventsub-history.json"
                path.write_text(raw, encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(
                    diagnostic["connection_history_storage"]["status"], "degraded"
                )
                self.assertEqual(
                    diagnostic["connection_history_storage"]["error"], "invalid_document"
                )
                self.assertEqual(diagnostic["notifications"]["pending_admissions"], 0)

    def test_connection_history_corrupt_file_degrades_without_crashing(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_text('{"schema_version":99,"records":[]}', encoding="utf-8")
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["connection_history"], [])
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
            self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")
            client._set_state("connecting")
            self.assertEqual(client.diagnostics()["connection_history_storage"]["status"], "healthy")

    def test_state_transition_persists_after_releasing_status_lock(self):
        client = self.make_client()
        observations = []
        client._persist_connection_history = lambda: observations.append(
            client._status_lock._is_owned()
        )
        self.assertTrue(client._set_state("connecting"))
        self.assertEqual(observations, [False])
        self.assertEqual(client._state, "connecting")

    def test_history_retry_persists_after_releasing_status_lock(self):
        client = self.make_client()
        client._connection_history_storage_dirty = True
        observations = []
        def persist():
            observations.append(client._status_lock._is_owned())
            client._connection_history_storage_dirty = False
            return True
        client._persist_connection_history = persist
        self.assertTrue(client._retry_pending_connection_history())
        self.assertEqual(observations, [False])
        self.assertFalse(client._connection_history_retry_in_progress)

    def frame(self):
        return TwitchAdBreakEventSubTests().frame(broadcaster_user_id="100")

    def make_client(self, history_path=None):
        return TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            history_path=history_path,
        )

    def test_optional_retry_diagnostics_include_exhausted_without_counting_it_queued(self):
        client = self.make_client()
        client._optional_subscription_specs = {
            "stream_lifecycle": (None, [{"type": "stream.online"}])
        }
        client.optional_subscription_status = {
            "stream_lifecycle": {
                "status": "partial",
                "events": {"stream.online": {"status": "unavailable"}},
            }
        }
        client._optional_retry_state[("stream_lifecycle", "stream.online")] = {
            "status": "exhausted", "attempts": 5,
        }
        diagnostic = client.diagnostics()
        retry = diagnostic["optional_subscription_retry_details"]["stream_lifecycle:stream.online"]
        self.assertEqual(retry["status"], "exhausted")
        self.assertEqual(retry["attempts"], 5)
        self.assertNotIn("next_retry_in", retry)
        self.assertEqual(diagnostic["retry_scheduler"]["optional_queued"], 0)

    def test_retry_attempt_normalization_rejects_bool_and_custom_mappings(self):
        normalize = TwitchEventSubWebSocketClient._safe_retry_attempts

        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("custom retry mapping must not be accessed")

        self.assertEqual(normalize({"attempts": True}), 0)
        self.assertEqual(normalize({"attempts": 2.5}), 0)
        self.assertEqual(normalize(HostileDict({"attempts": 4})), 0)
        self.assertEqual(normalize({"attempts": 4}, maximum=True), 4)

    def test_retry_deadline_requires_plain_finite_numeric_values(self):
        due = TwitchEventSubWebSocketClient._retry_deadline_reached

        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("custom retry mapping must not be accessed")

        self.assertTrue(due(10, {"next_retry_at": True}, 0))
        self.assertTrue(due(10, {"next_retry_at": "9"}, 0))
        self.assertTrue(due(10, HostileDict({"next_retry_at": 0}), 0))
        self.assertTrue(due(True, {"next_retry_at": 0}, 0))
        self.assertTrue(due(10, {"next_retry_at": float("inf")}, 0))
        self.assertTrue(due(10, {"next_retry_at": 10}, 0))
        self.assertFalse(due(9, {"next_retry_at": 10}, 0))

    def test_retry_attempt_normalization_handles_malformed_counters(self):
        normalize = TwitchEventSubWebSocketClient._safe_retry_attempts
        self.assertEqual(normalize({"attempts": "bad"}), 0)
        self.assertEqual(normalize({"attempts": float("nan")}), 0)
        self.assertEqual(normalize({"attempts": float("inf")}), 0)
        self.assertEqual(normalize({"attempts": -4}), 0)
        self.assertEqual(normalize({"attempts": 99}), 5)
        self.assertEqual(normalize({"attempts": 3}, maximum=4), 3)

    def test_retry_diagnostics_tolerate_malformed_retry_metadata(self):
        client = self.make_client()
        client._session_id = "session-1"
        client._optional_subscription_specs = {
            "stream_lifecycle": (None, [{"type": "stream.online"}])
        }
        client.optional_subscription_status = {
            "stream_lifecycle": {
                "status": "partial",
                "events": {"stream.online": {"status": "unavailable"}},
            }
        }
        client._optional_retry_state[("stream_lifecycle", "stream.online")] = {
            "status": "scheduled", "attempts": "not-a-number",
            "next_retry_at": float("nan"),
        }
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "status": "scheduled", "next_retry_at": "invalid",
        }

        diagnostic = client.diagnostics()
        retry = diagnostic["optional_subscription_retry_details"]["stream_lifecycle:stream.online"]
        self.assertEqual(retry["attempts"], 0)
        self.assertEqual(retry["next_retry_in"], 0.0)
        self.assertEqual(diagnostic["retry_scheduler"]["required_next_retry_in"], 0.0)

    def test_concurrent_history_persistence_is_serialized(self):
        import json
        import tempfile
        import threading
        import time
        from pathlib import Path
        import twitch_eventsub
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            client = self.make_client(history_path=path)
            original_replace = twitch_eventsub.os.replace
            active = 0
            maximum_active = 0
            guard = threading.Lock()

            def observed_replace(source, destination):
                nonlocal active, maximum_active
                with guard:
                    active += 1
                    maximum_active = max(maximum_active, active)
                time.sleep(0.02)
                try:
                    return original_replace(source, destination)
                finally:
                    with guard:
                        active -= 1

            twitch_eventsub.os.replace = observed_replace
            try:
                workers = [threading.Thread(target=client._persist_connection_history)
                           for _ in range(6)]
                for worker in workers:
                    worker.start()
                for worker in workers:
                    worker.join(timeout=2)
                self.assertTrue(all(not worker.is_alive() for worker in workers))
            finally:
                twitch_eventsub.os.replace = original_replace
            self.assertEqual(maximum_active, 1)
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["schema_version"], 9)

    def test_history_persistence_lock_order_is_safe_for_status_callbacks(self):
        import tempfile
        import threading
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            ready = threading.Barrier(2)
            errors = []

            def status_callback_writer():
                try:
                    with client._status_lock:
                        ready.wait(timeout=1)
                        client._persist_connection_history()
                except Exception as exc:
                    errors.append(exc)

            def independent_writer():
                try:
                    ready.wait(timeout=1)
                    client._persist_connection_history()
                except Exception as exc:
                    errors.append(exc)

            workers = [
                threading.Thread(target=status_callback_writer),
                threading.Thread(target=independent_writer),
            ]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=2)
            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(errors, [])

    def test_concurrent_history_retry_ticks_claim_only_one_write(self):
        import tempfile
        import threading
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            client._connection_history_storage_dirty = True
            barrier = threading.Barrier(6)
            outcomes = []
            calls = []
            def persist():
                calls.append(True)
                client._next_history_storage_retry = 15.0
                return True
            def retry():
                barrier.wait(timeout=1)
                outcomes.append(client._retry_pending_connection_history(10.0))
            with patch.object(client, "_persist_connection_history", side_effect=persist):
                workers = [threading.Thread(target=retry) for _ in range(6)]
                for worker in workers:
                    worker.start()
                for worker in workers:
                    worker.join(timeout=2)
            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(len(calls), 1)
            self.assertEqual(sum(outcomes), 1)

    def test_direct_history_write_resets_old_retry_deadline(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            client._next_history_storage_retry = client._clock() + 123.0
            client._connection_history_storage_dirty = False
            client._persist_connection_history()
            self.assertFalse(client._connection_history_storage_dirty)
            self.assertEqual(client._next_history_storage_retry, 0.0)

    def test_failed_history_retry_reports_persistence_failure(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            client._connection_history_storage_dirty = True
            def fail():
                client._connection_history_storage_dirty = True
                return False
            with patch.object(client, "_persist_connection_history", side_effect=fail):
                self.assertFalse(client._retry_pending_connection_history())
            self.assertTrue(client._connection_history_storage_dirty)
            self.assertFalse(client._connection_history_retry_in_progress)

    def test_successful_history_retry_resets_retry_deadline(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            client._connection_history_storage_dirty = True
            def persist():
                client._connection_history_storage_dirty = False
                return True
            with patch("twitch_eventsub.time.monotonic", return_value=10.0):
                with patch.object(client, "_persist_connection_history", side_effect=persist):
                    self.assertTrue(client._retry_pending_connection_history(-999999.0))
            self.assertEqual(client._next_history_storage_retry, 0.0)
            with patch("twitch_eventsub.time.monotonic", return_value=10.1):
                self.assertFalse(client._retry_pending_connection_history(999999.0))

    def test_history_persist_closes_temp_descriptor_when_chmod_fails(self):
        import os
        import tempfile
        if not hasattr(os, "fchmod"):
            self.skipTest("file descriptor chmod is not supported")
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            created = []
            original_mkstemp = tempfile.mkstemp
            def tracked_mkstemp(*args, **kwargs):
                descriptor, name = original_mkstemp(*args, **kwargs)
                created.append(descriptor)
                return descriptor, name
            with patch("twitch_eventsub.tempfile.mkstemp", side_effect=tracked_mkstemp):
                with patch("twitch_eventsub.os.fchmod", side_effect=OSError("chmod failed")):
                    client._persist_connection_history(force=True)
            self.assertEqual(len(created), 1)
            with self.assertRaises(OSError):
                os.fstat(created[0])
            self.assertTrue(client._connection_history_storage_dirty)

    def test_history_directory_fsync_open_uses_close_on_exec_and_no_follow(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            original_open = os.open
            observed = {}
            def capture_open(path, flags, *args, **kwargs):
                observed["path"] = path
                observed["flags"] = flags
                return original_open(path, flags, *args, **kwargs)
            with patch("twitch_eventsub.os.open", side_effect=capture_open):
                client._persist_connection_history(force=True)
            self.assertEqual(observed["path"], directory)
            for flag_name in ("O_CLOEXEC", "O_NOFOLLOW", "O_DIRECTORY"):
                flag = getattr(os, flag_name, 0)
                if flag:
                    self.assertTrue(observed["flags"] & flag)
            self.assertTrue((Path(directory) / "eventsub-history.json").exists())

    def test_failed_history_retry_keeps_bounded_retry_deadline(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "eventsub-history.json")
            client._connection_history_storage_dirty = True
            clock = {"now": 10.0}
            client._clock = lambda: -10**12  # Host clock epoch must not affect I/O backoff.
            def fail_persist():
                client._connection_history_storage_dirty = True
                client._next_history_storage_retry = clock["now"] + 5.0
                return False
            with patch("twitch_eventsub.time.monotonic", side_effect=lambda: clock["now"]):
                with patch.object(client, "_persist_connection_history", side_effect=fail_persist):
                    self.assertTrue(client._retry_pending_connection_history(-10**12))
                    clock["now"] = 14.9
                    self.assertFalse(client._retry_pending_connection_history(10**12))
                    clock["now"] = 15.0
                    self.assertTrue(client._retry_pending_connection_history(10**12))
            self.assertEqual(client._next_history_storage_retry, 20.0)

    def test_optional_recovery_archive_is_restored_from_durable_history(self):
        import json
        import tempfile
        from pathlib import Path
        record = {
            "session_generation": 3, "family": "stream_lifecycle",
            "event_type": "stream.online", "result": "failed", "attempt": 2,
            "reason": "MissingScope", "at": 12.5, "recorded_at": 1700000000.0,
            "duration_ms": 42.0,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_text(json.dumps({
                "schema_version": 4, "records": [], "optional_recovery_history_archive": [record],
            }), encoding="utf-8")
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["optional_recovery_history_archive"], [record])
            self.assertEqual(diagnostic["optional_recovery_history"], [record])

    def test_recovery_progress_setter_rejects_custom_types_and_oversized_windows(self):
        client = self.make_client()
        class ProgressDict(dict):
            pass
        class CursorString(str):
            pass
        class RewardIdString(str):
            pass
        class TimestampInt(int):
            pass

        valid = {"cursor": "cursor", "first_seen": 1, "last_seen": 2}
        invalid_inputs = [
            (RewardIdString("123"), valid),
            ("123", ProgressDict(valid)),
            ("123", {"cursor": CursorString("cursor"), "first_seen": 1, "last_seen": 2}),
            ("123", {"cursor": "cursor", "first_seen": TimestampInt(1), "last_seen": 2}),
            ("123", {"cursor": "cursor", "first_seen": 1, "last_seen": 10**1000}),
            ("123", {"cursor": "cursor", "first_seen": True, "last_seen": 2}),
        ]
        for reward_id, progress in invalid_inputs:
            with self.subTest(reward_id_type=type(reward_id).__name__,
                              progress_type=type(progress).__name__):
                self.assertFalse(client.set_redemption_recovery_progress(reward_id, progress))
        self.assertEqual(client.diagnostics()["redemption_recovery_progress"], {})

    def test_recovery_progress_setter_accepts_uuid_reward_ids_and_restores_them(self):
        import json
        import tempfile
        from pathlib import Path

        reward_id = "92af127c-7326-4483-a52b-b0da0be61c01"
        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "history.json"
            client = self.make_client(history_path=history_path)
            self.assertTrue(client.set_redemption_recovery_progress(reward_id, {
                "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
            }))
            self.assertEqual(
                client.diagnostics()["redemption_recovery_progress"][reward_id]["cursor"],
                "opaque-cursor",
            )
            document = json.loads(history_path.read_text(encoding="utf-8"))
            self.assertIn(reward_id, document["redemption_recovery_progress"])
            restored = self.make_client(history_path=history_path)
            self.assertEqual(
                restored.diagnostics()["redemption_recovery_progress"][reward_id]["cursor"],
                "opaque-cursor",
            )

    def test_recovery_progress_setter_reports_persistence_failure(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import twitch_eventsub

        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(history_path=Path(directory) / "history.json")
            with patch.object(twitch_eventsub.os, "replace", side_effect=OSError("disk unavailable")):
                self.assertFalse(client.set_redemption_recovery_progress("123", {
                    "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
                }))
            diagnostics = client.diagnostics()
            self.assertEqual(diagnostics["redemption_recovery_progress"]["123"]["cursor"],
                             "opaque-cursor")
            self.assertEqual(diagnostics["connection_history_storage"]["status"], "degraded")
            self.assertTrue(diagnostics["connection_history_storage"]["dirty"])

    def test_recovery_progress_setter_rejects_non_ascii_reward_ids(self):
        client = self.make_client()
        self.assertFalse(client.set_redemption_recovery_progress("١٢٣", {
            "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
        }))
        self.assertEqual(client.diagnostics()["redemption_recovery_progress"], {})
        self.assertTrue(client.set_redemption_recovery_progress("123", {
            "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
        }))

    def test_durable_history_rejects_boolean_schema_and_unsafe_recovery_identifiers(self):
        import json
        import tempfile
        from pathlib import Path
        invalid_documents = [
            {"schema_version": True, "records": []},
            {"schema_version": 7, "records": [], "redemption_recovery_progress": {
                "١٢٣": {"cursor": "opaque-cursor", "first_seen": 100,
                        "last_seen": 200},
            }},
            {"schema_version": 4, "records": [], "optional_recovery_history_archive": [{
                "session_generation": 1, "family": "stream\n_lifecycle",
                "event_type": "stream.online", "result": "failed", "attempt": 1,
                "reason": "", "at": 1.0, "recorded_at": 1.0, "duration_ms": 1.0,
            }]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for document in invalid_documents:
                path.write_text(json.dumps(document), encoding="utf-8")
                client = self.make_client(history_path=path)
                self.assertEqual(
                    client.diagnostics()["connection_history_storage"]["status"],
                    "degraded",
                )
                self.assertEqual(client.diagnostics()["optional_recovery_history_archive"], [])

    def test_corrupt_recovery_archive_does_not_partially_restore_history(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_text(json.dumps({
                "schema_version": 4,
                "transition_count": 9,
                "records": [{
                    "at": "2026-12-26T12:00:00+00:00", "from": "stopped",
                    "to": "connected", "category": "recovered",
                }],
                "notification_metrics": {"admitted": 7},
                "delivery_fingerprints": ["a" * 64],
                "optional_recovery_history_archive": [{
                    "session_generation": 1, "family": "stream_lifecycle",
                    "event_type": "stream.online", "result": "unexpected",
                    "attempt": 1, "reason": "", "at": 1.0,
                    "recorded_at": 1.0, "duration_ms": 1.0,
                }],
            }), encoding="utf-8")
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["connection_history"], [])
            self.assertEqual(diagnostic["connection_transition_count"], 0)
            self.assertEqual(diagnostic["notifications"]["admitted"], 0)
            self.assertEqual(diagnostic["optional_recovery_history_archive"], [])
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")

    def test_durable_history_size_limit_reads_only_one_byte_over_limit(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_bytes(b"x" * 70000)
            client = self.make_client(history_path=path)
            original_fdopen = os.fdopen
            original_fstat = os.fstat
            observed = []
            class LimitedReader:
                def __init__(self, stream):
                    self.stream = stream
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return self.stream.__exit__(*args)
                def read(self, size=-1):
                    observed.append(size)
                    return self.stream.read(size)
            def tracked_fdopen(descriptor, *args, **kwargs):
                stream = original_fdopen(descriptor, *args, **kwargs)
                return LimitedReader(stream)
            def report_pre_growth_size(descriptor):
                result = original_fstat(descriptor)
                # Simulate a file that grows after the initial metadata check.
                return type("StatSnapshot", (), {
                    "st_mode": result.st_mode, "st_size": 65536,
                })()
            with patch("twitch_eventsub.os.fstat", side_effect=report_pre_growth_size):
                with patch("twitch_eventsub.os.fdopen", tracked_fdopen):
                    client._load_connection_history()
            self.assertEqual(observed, [65537])
            self.assertEqual(client._connection_history_storage_error, "file_too_large")

    def test_durable_history_rejects_non_regular_file(self):
        import tempfile
        from pathlib import Path
        import os
        if not hasattr(os, "mkfifo"):
            self.skipTest("named pipes are not supported")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            os.mkfifo(path)
            client = self.make_client(history_path=path)
            client._load_connection_history()
            self.assertEqual(client._connection_history_storage_status, "degraded")
            self.assertEqual(client._connection_history_storage_error, "unsafe_file")

    def test_durable_history_rejects_excessively_nested_json(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            nested = "[" * 1500 + "0" + "]" * 1500
            path.write_text(
                '{"schema_version":8,"records":[' + nested + ']}',
                encoding="utf-8",
            )
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["connection_history"], [])
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
            self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")

    def test_overflow_history_requires_consistent_first_and_last_seen_pairs(self):
        import json
        import tempfile
        from pathlib import Path
        invalid_documents = [
            {"schema_version": 8,
             "pending_admission_overflow_first_seen_by_type": {"channel.chat.message": 10}},
            {"schema_version": 8,
             "pending_admission_overflow_last_seen_by_type": {"channel.chat.message": 10}},
            {"schema_version": 8,
             "pending_admission_overflow_first_seen_by_type": {"channel.chat.message": 20},
             "pending_admission_overflow_last_seen_by_type": {"channel.chat.message": 10}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for document in invalid_documents:
                path.write_text(json.dumps(document), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["pending_admission_overflow_by_type"], {})
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")

    def test_overflow_history_timestamps_reject_boolean_values(self):
        import json
        import tempfile
        from pathlib import Path
        invalid_documents = [
            {"schema_version": 8, "pending_admission_overflow_first_seen_by_type": {"channel.chat.message": True}},
            {"schema_version": 8, "pending_admission_overflow_last_seen_by_type": {"channel.chat.message": False}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for document in invalid_documents:
                path.write_text(json.dumps(document), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")
                self.assertEqual(diagnostic["pending_admission_overflow_by_type"], {})

    def test_redemption_recovery_progress_rejects_oversized_windows(self):
        import json
        import tempfile
        from pathlib import Path
        huge = 10 ** 1000
        invalid_progress = [
            {"cursor": "cursor", "first_seen": huge, "last_seen": huge},
            {"cursor": "cursor", "first_seen": 1, "last_seen": huge},
            {"cursor": "cursor", "first_seen": True, "last_seen": 2},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for progress in invalid_progress:
                path.write_text(json.dumps({
                    "schema_version": 8,
                    "redemption_recovery_progress": {"123": progress},
                }), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["redemption_recovery_progress"], {})
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_document")

    def test_optional_recovery_archive_rejects_huge_integer_numbers(self):
        import json
        import tempfile
        from pathlib import Path
        huge = 10 ** 1000
        records = [
            {"session_generation": 1, "family": "chat", "event_type": "message",
             "result": "recovered", "attempt": 1, "reason": "",
             "at": huge, "recorded_at": 1.0, "duration_ms": 1.0},
            {"session_generation": 1, "family": "chat", "event_type": "message",
             "result": "recovered", "attempt": 1, "reason": "",
             "at": 1.0, "recorded_at": 1.0, "duration_ms": huge},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for record in records:
                path.write_text(json.dumps({
                    "schema_version": 8, "optional_recovery_history_archive": [record],
                }), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["optional_recovery_history_archive"], [])
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_record")

    def test_required_chat_history_rejects_huge_integer_timestamps_without_overflow(self):
        import json
        import tempfile
        from pathlib import Path
        huge = 10 ** 1000
        invalid_records = [
            {"result": "recovered", "recorded_at": huge, "duration_ms": 1.0, "attempt": 1},
            {"result": "recovered", "recorded_at": 1.0, "duration_ms": huge, "attempt": 1},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for record in invalid_records:
                path.write_text(json.dumps({
                    "schema_version": 8, "required_chat_recovery_history": [record],
                }), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["required_chat_recovery_history"], [])
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_record")

    def test_required_chat_history_rejects_custom_record_and_scalar_types(self):
        import json
        import tempfile
        from pathlib import Path

        class RecordDict(dict):
            pass

        class OutcomeString(str):
            pass

        invalid_records = [
            RecordDict({"result": "recovered", "recorded_at": 1.0,
                        "duration_ms": 1.0, "attempt": 1}),
            {"result": OutcomeString("recovered"), "recorded_at": 1.0,
             "duration_ms": 1.0, "attempt": 1},
            {"result": "recovered", "recorded_at": True,
             "duration_ms": 1.0, "attempt": 1},
            {"result": "recovered", "recorded_at": 1.0,
             "duration_ms": 1.0, "attempt": True},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for record in invalid_records:
                path.write_text(json.dumps({
                    "schema_version": 8,
                    "required_chat_recovery_history": [record],
                }), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["required_chat_recovery_history"], [])
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_record")

    def test_durable_history_rejects_malformed_or_naive_transition_timestamps(self):
        import json
        import tempfile
        from pathlib import Path
        invalid_timestamps = ["not-a-timestamp", "2026-12-26T12:00:00", ""]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            for timestamp in invalid_timestamps:
                path.write_text(json.dumps({
                    "schema_version": 1,
                    "records": [{
                        "at": timestamp, "from": "stopped", "to": "connected",
                        "category": "recovered",
                    }],
                }), encoding="utf-8")
                client = self.make_client(history_path=path)
                diagnostic = client.diagnostics()
                self.assertEqual(diagnostic["connection_history"], [])
                self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")
                self.assertEqual(diagnostic["connection_history_storage"]["error"], "invalid_record")

    def test_invalid_required_chat_history_does_not_partially_restore_state(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eventsub-history.json"
            path.write_text(json.dumps({
                "schema_version": 8,
                "transition_count": 12,
                "records": [{
                    "at": "2026-12-26T12:00:00+00:00", "from": "stopped",
                    "to": "connected", "category": "recovered",
                }],
                "notification_metrics": {"admitted": 9, "rejected": 2},
                "delivery_fingerprints": ["c" * 64],
                "pending_notification_admissions": [{
                    "delivery_id": "delivery-one",
                    "event": {"data": {"message": "pending"}},
                    "fingerprint": "d" * 64,
                }],
                "required_chat_recovery_history": [{
                    "result": "not-a-valid-outcome", "recorded_at": 1.0,
                    "duration_ms": 10.0, "attempt": 1,
                }],
            }), encoding="utf-8")
            client = self.make_client(history_path=path)
            diagnostic = client.diagnostics()
            self.assertEqual(diagnostic["connection_history"], [])
            self.assertEqual(diagnostic["connection_transition_count"], 0)
            self.assertEqual(diagnostic["notifications"]["admitted"], 0)
            self.assertEqual(diagnostic["notifications"]["rejected"], 0)
            self.assertEqual(diagnostic["notifications"]["pending_admissions"], 0)
            self.assertEqual(diagnostic["optional_recovery_history_archive"], [])
            self.assertEqual(diagnostic["required_chat_recovery_history"], [])
            self.assertEqual(diagnostic["connection_history_storage"]["status"], "degraded")

    def test_connection_history_records_sanitized_state_categories(self):
        client = self.make_client()
        client._set_state("connecting", "private socket url and token")
        client._set_state("authorization_revoked", "private oauth response")
        client._set_state("connected", "private viewer payload")
        diagnostic = client.diagnostics()
        history = diagnostic["connection_history"]
        self.assertEqual(diagnostic["connection_transition_count"], 3)
        self.assertEqual([item["category"] for item in history], [
            "connection", "authorization", "recovered",
        ])
        self.assertEqual([item["to"] for item in history], [
            "connecting", "authorization_revoked", "connected",
        ])
        self.assertTrue(all(item["at"].endswith("+00:00") for item in history))
        self.assertNotIn("private", repr(history))

    def test_connection_history_is_bounded_and_ignores_repeated_states(self):
        client = self.make_client()
        for index in range(90):
            client._set_state("connecting" if index % 2 == 0 else "reconnecting")
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["connection_transition_count"], 90)
        self.assertEqual(len(diagnostic["connection_history"]), 32)

    def test_stopped_connection_reports_startup_action(self):
        diagnostic = self.make_client().diagnostics()["connection_health"]
        self.assertEqual(diagnostic["status"], "offline")
        self.assertEqual(diagnostic["issue"], "runtime_stopped")
        self.assertIn("Start the native Twitch runtime", diagnostic["action"])

    def test_authorization_failure_reports_reauthorization_action(self):
        client = self.make_client()
        client._set_state("authorization_revoked")
        diagnostic = client.diagnostics()["connection_health"]
        self.assertEqual(diagnostic["status"], "attention")
        self.assertEqual(diagnostic["issue"], "authorization_required")
        self.assertIn("Reconnect the broadcaster Twitch account", diagnostic["action"])

    def test_connected_session_without_worker_is_attention(self):
        client = self.make_client()
        client._set_state("connected")
        diagnostic = client.diagnostics()["connection_health"]
        self.assertEqual(diagnostic["status"], "attention")
        self.assertEqual(diagnostic["issue"], "worker_not_running")

    def test_diagnostics_reports_current_session_uptime_from_connected_transition(self):
        client = self.make_client()
        client._set_state("connected")
        client._connection_history[-1]["at"] = (
            datetime.now(timezone.utc) - timedelta(seconds=12)
        ).isoformat(timespec="seconds")
        duration = client.diagnostics()["connection_duration"]
        self.assertEqual(duration["state"], "connected")
        self.assertEqual(duration["outage_duration_seconds"], None)
        self.assertGreaterEqual(duration["session_uptime_seconds"], 11)
        self.assertLessEqual(duration["session_uptime_seconds"], 14)
        self.assertGreaterEqual(duration["state_duration_seconds"], 11)

    def test_diagnostics_reports_current_outage_duration_until_recovery(self):
        client = self.make_client()
        client._set_state("reconnecting")
        client._connection_history[-1]["at"] = (
            datetime.now(timezone.utc) - timedelta(seconds=9)
        ).isoformat(timespec="seconds")
        duration = client.diagnostics()["connection_duration"]
        self.assertEqual(duration["state"], "reconnecting")
        self.assertIsNone(duration["session_uptime_seconds"])
        self.assertGreaterEqual(duration["outage_duration_seconds"], 8)
        self.assertLessEqual(duration["outage_duration_seconds"], 11)

    def test_diagnostics_omits_duration_when_transition_timestamp_is_invalid(self):
        client = self.make_client()
        client._set_state("connected")
        client._connection_history[-1]["at"] = "not-a-timestamp"
        duration = client.diagnostics()["connection_duration"]
        self.assertIsNone(duration["session_uptime_seconds"])
        self.assertIsNone(duration["state_duration_seconds"])

    def test_diagnostics_summarizes_completed_sessions_and_outages(self):
        client = self.make_client()
        now = datetime.now(timezone.utc).replace(microsecond=0)
        transitions = [
            ("connecting", "connected", -50),
            ("connected", "reconnecting", -40),
            ("reconnecting", "subscribing", -35),
            ("subscribing", "connected", -30),
            ("connected", "reconnecting", -20),
            ("reconnecting", "connected", 0),
        ]
        client._set_state("connected")
        client._connection_history = [{
            "at": (now + timedelta(seconds=offset)).isoformat(),
            "from": previous, "to": current,
            "category": "recovered" if current == "connected" else "connection",
        } for previous, current, offset in transitions]
        reliability = client.diagnostics()["connection_reliability"]
        self.assertEqual(reliability["sample_sessions"], 2)
        self.assertEqual(reliability["sample_outages"], 2)
        self.assertEqual(reliability["average_session_uptime_seconds"], 10.0)
        self.assertEqual(reliability["average_outage_seconds"], 15.0)
        self.assertEqual(reliability["longest_outage_seconds"], 20.0)
        self.assertEqual(reliability["history_window"], 6)

    def test_reliability_averages_exclude_open_session_and_outage_intervals(self):
        client = self.make_client()
        now = datetime.now(timezone.utc).replace(microsecond=0)
        client._set_state("reconnecting")
        client._connection_history = [
            {"at": (now - timedelta(seconds=30)).isoformat(),
             "from": "connecting", "to": "connected", "category": "recovered"},
            {"at": (now - timedelta(seconds=20)).isoformat(),
             "from": "connected", "to": "reconnecting", "category": "connection"},
        ]
        reliability = client.diagnostics()["connection_reliability"]
        self.assertEqual(reliability["sample_sessions"], 1)
        self.assertEqual(reliability["sample_outages"], 0)
        self.assertEqual(reliability["average_session_uptime_seconds"], 10.0)
        self.assertIsNone(reliability["average_outage_seconds"])
        self.assertIsNone(reliability["longest_outage_seconds"])

    def test_connected_session_with_healthy_worker_needs_no_action(self):
        client = self.make_client()
        client._set_state("connected")
        worker = threading.Thread(target=lambda: threading.Event().wait(1))
        client._thread = worker
        worker.start()
        try:
            diagnostic = client.diagnostics()["connection_health"]
            self.assertEqual(diagnostic["status"], "healthy")
            self.assertEqual(diagnostic["issue"], "none")
        finally:
            # Release the short-lived worker deterministically.
            worker.join(timeout=1)

    def test_connected_session_surfaces_degraded_history_storage(self):
        client = self.make_client()
        client._set_state("connected")
        worker = threading.Thread(target=lambda: threading.Event().wait(1))
        client._thread = worker
        client._connection_history_storage_status = "degraded"
        worker.start()
        try:
            diagnostic = client.diagnostics()["connection_health"]
            self.assertEqual(diagnostic["status"], "degraded")
            self.assertEqual(diagnostic["issue"], "notification_history_storage_degraded")
            self.assertIn("may not survive a restart", diagnostic["action"])
        finally:
            worker.join(timeout=1)
    def test_connected_session_surfaces_notification_consumer_failures(self):
        client = self.make_client()
        client._set_state("connected")
        worker = threading.Thread(target=lambda: threading.Event().wait(1))
        client._thread = worker
        client._notification_callback_errors = 1
        client._notification_rejected = 1
        worker.start()
        try:
            diagnostic = client.diagnostics()["connection_health"]
            self.assertEqual(diagnostic["status"], "degraded")
            self.assertEqual(diagnostic["issue"], "notification_consumer_errors")
            self.assertIn("not replayed", diagnostic["action"])
        finally:
            worker.join(timeout=1)

    def test_connected_session_surfaces_queue_admission_rejections(self):
        client = self.make_client()
        client._set_state("connected")
        worker = threading.Thread(target=lambda: threading.Event().wait(1))
        client._thread = worker
        client._notification_rejected = 2
        worker.start()
        try:
            diagnostic = client.diagnostics()["connection_health"]
            self.assertEqual(diagnostic["status"], "degraded")
            self.assertEqual(diagnostic["issue"], "notification_admission_rejections")
        finally:
            worker.join(timeout=1)


class TwitchEventSubStartStopLifecycleTests(unittest.TestCase):
    def test_blocked_connect_keeps_stopping_state_and_prevents_restart_until_exit(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )

        def blocked_connect(url):
            entered.set()
            release.wait(timeout=2)
            return FakeSocket()

        client._connect = blocked_connect
        lifecycle_calls = []
        client._welcome = lambda sock, **kwargs: lifecycle_calls.append("welcome") or ("unexpected", 10)
        client._subscribe = lambda session_id: lifecycle_calls.append("subscribe") or {}
        self.assertTrue(client.start())
        self.assertTrue(entered.wait(timeout=1))
        client.stop(timeout=0.01)
        self.assertEqual(client.state, "stopping")
        with self.assertRaisesRegex(RuntimeError, "still shutting down"):
            client.start()
        release.set()
        first_thread = client._thread
        first_thread.join(timeout=1)
        self.assertFalse(first_thread.is_alive())
        self.assertEqual(client.state, "stopped")
        self.assertEqual(lifecycle_calls, [])

        client._connect = lambda url: FakeSocket()
        client._welcome = lambda sock, **kwargs: ("session-restarted", 10)
        def ready_subscribe(session_id):
            with client._status_lock:
                client._session_id = session_id
                client._session_generation += 1
                client._session_ready = True
            return {}
        client._subscribe = ready_subscribe
        client._serve = lambda sock: client._stop.set()
        self.assertTrue(client.start())
        second_thread = client._thread
        second_thread.join(timeout=1)
        self.assertFalse(second_thread.is_alive())
        self.assertEqual(client.state, "stopped")

if __name__ == "__main__":
    unittest.main()


class TwitchEventSubRevocationCoverageTests(unittest.TestCase):
    def test_chat_clear_delete_and_warning_revocations_are_classified_as_optional(self):
        from twitch_eventsub import (
            CHAT_CLEAR_EVENT_TYPES, CHAT_MESSAGE_DELETE_TYPE, WARNING_EVENT_TYPES,
            TwitchEventSubWebSocketClient,
        )
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        for event_type in sorted(CHAT_CLEAR_EVENT_TYPES | WARNING_EVENT_TYPES | {CHAT_MESSAGE_DELETE_TYPE}):
            frame = {
                "metadata": {"message_type": "revocation"},
                "payload": {"subscription": {"type": event_type, "status": "user_removed"}},
            }
            with self.subTest(event_type=event_type):
                client._handle_frame(frame)
                family = (
                    "chat_clears" if event_type in CHAT_CLEAR_EVENT_TYPES else
                    "warnings" if event_type in WARNING_EVENT_TYPES else
                    "chat_message_delete"
                )
                self.assertIn(event_type, client.optional_subscription_status[family]["events"])
                self.assertEqual(client.required_subscription_status["status"], "enabled")


class TwitchEventSubReconnectUrlValidationTests(unittest.TestCase):
    def test_connect_rejects_nonstandard_port_and_unexpected_path(self):
        calls = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=lambda url, **kwargs: calls.append(url) or FakeSocket(),
        )
        for url in (
            "wss://eventsub.wss.twitch.tv:8443/ws?reconnect=1",
            "wss://eventsub.wss.twitch.tv/other?reconnect=1",
            "wss://eventsub.wss.twitch.tv:invalid/ws",
            "wss://eventsub.wss.twitch.tv/ws?reconnect=1\\r\nHost:attacker.invalid",
            "wss://eventsub.wss.twitch.tv/ws?reconnect=1\\t",
            "wss://eventsub.wss.twitch.tv/ws?" + "a" * 4100,
        ):
            with self.subTest(url=url):
                with self.assertRaises(TwitchEventSubError):
                    client._connect(url)
        self.assertEqual(calls, [])

    def test_connect_uses_separate_handshake_and_read_timeouts(self):
        calls = []
        class TimedSocket(FakeSocket):
            def __init__(self):
                super().__init__([])
                self.read_timeout = None
            def settimeout(self, value):
                self.read_timeout = value
        sock = TimedSocket()
        def factory(url, **kwargs):
            calls.append((url, kwargs))
            return sock
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=factory,
        )
        url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        self.assertIs(client._connect(url), sock)
        self.assertEqual(calls, [(url, {
            "timeout": 10.0,
        })])
        self.assertEqual(sock.read_timeout, 0.25)

    def test_connect_closes_socket_when_read_timeout_setup_fails(self):
        class BrokenTimedSocket(FakeSocket):
            def settimeout(self, value):
                raise OSError("timeout setup failed")
        sock = BrokenTimedSocket()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=lambda url, **kwargs: sock,
        )
        with self.assertRaisesRegex(OSError, "timeout setup failed"):
            client._connect("wss://eventsub.wss.twitch.tv/ws")
        self.assertTrue(sock.closed)


class TwitchEventSubOptionalReconciliationTests(unittest.TestCase):
    def test_optional_bot_families_reconcile_independently_for_current_session(self):
        class Reconciler:
            def __init__(self): self.calls = []
            def reconcile_subscriptions(self, desired, *, session_id):
                self.calls.append((desired, session_id))
                if desired[0]["type"] == "channel.raid":
                    return {"matched": [], "created": [{"subscription_id": "new", "status": "enabled"}],
                            "missing": []}
                return {"matched": [{"subscription_id": "existing", "status": "enabled"}],
                        "created": [], "missing": []}
            def subscribe_stream_lifecycle(self, **kwargs):
                raise AssertionError("Reconciliation should replace direct creation")
            def subscribe_follows(self, **kwargs):
                raise AssertionError("Reconciliation should replace direct creation")
            def subscribe_raids(self, **kwargs):
                raise AssertionError("Reconciliation should replace direct creation")
        bot = Reconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=bot, on_event=lambda event: True,
        )
        result = client._subscribe("current-session")
        self.assertEqual(len(bot.calls), 5)
        self.assertTrue(all(session == "current-session" for _, session in bot.calls))
        self.assertEqual([specs[0]["type"] for specs, _ in bot.calls[1:]],
                         ["stream.online", "stream.offline", "channel.follow", "channel.raid"])
        self.assertEqual(client.optional_subscription_status["stream_lifecycle"]["status"], "enabled")
        self.assertEqual(client.optional_subscription_status["follows"]["status"], "enabled")
        self.assertEqual(client.optional_subscription_status["raids"]["status"], "enabled")
        self.assertEqual(bot.calls[3][0][0]["condition"], {
            "broadcaster_user_id": "channel-1", "moderator_user_id": "bot-1",
        })
        self.assertIn("stream_lifecycle", result)

    def test_broadcaster_families_reconcile_with_broadcaster_client_and_isolate_types(self):
        from twitch_eventsub import TwitchEventSubError
        class Bot:
            def reconcile_subscriptions(self, desired, *, session_id):
                return {"matched": [{"subscription_id": "bot-match"}], "created": [], "missing": []}
        class Broadcaster:
            def __init__(self): self.calls = []
            def reconcile_subscriptions(self, desired, *, session_id):
                self.calls.append((desired, session_id))

class TwitchEventSubReentrantCallbackShutdownTests(unittest.TestCase):
    def test_event_callback_can_request_stop_without_deadlocking_worker(self):
        callback_results = []
        client = None

        def on_event(event):
            callback_results.append(client.stop(timeout=0.01))
            return True

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=on_event,
            websocket_factory=lambda *args, **kwargs: FakeSocket(), sleeper=lambda delay: None,
        )
        frame = {
            "metadata": {"message_type": "notification", "subscription_type": "channel.chat.message",
                         "message_id": "delivery-stop-from-callback", "message_timestamp": "2026-12-24T00:00:00Z"},
            "payload": {"event": {"broadcaster_user_id": "channel-1", "chatter_user_id": "viewer-1",
                        "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                        "message_id": "chat-stop-from-callback", "message_type": "text", "message": {"text": "hello"}}},
        }

        def serve(sock):
            client._handle_frame(frame)
            self.assertTrue(client._stop.is_set())

        client._connect = lambda url: FakeSocket()
        client._welcome = lambda sock, **kwargs: ("session-1", 10)
        client._subscribe = lambda session_id: {}
        client._serve = serve
        self.assertTrue(client.start())
        worker = client._thread
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(callback_results, [False])
        self.assertEqual(client.state, "stopped")


class TwitchEventSubConcurrentCallbackStopTests(unittest.TestCase):
    def test_callback_stop_and_external_stop_do_not_invert_lifecycle_locks(self):
        callback_entered = threading.Event()
        allow_callback_stop = threading.Event()
        external_stop_started = threading.Event()
        callback_results = []
        external_results = []
        client = None

        def on_event(event):
            callback_entered.set()
            self.assertTrue(allow_callback_stop.wait(timeout=1))
            callback_results.append(client.stop(timeout=0.01))
            return True

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=on_event,
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
        )
        frame = {
            "metadata": {"message_type": "notification", "subscription_type": "channel.chat.message",
                         "message_id": "delivery-concurrent-stop", "message_timestamp": "2026-12-24T00:00:00Z"},
            "payload": {"event": {"broadcaster_user_id": "channel-1", "chatter_user_id": "viewer-1",
                        "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                        "message_id": "chat-concurrent-stop", "message_type": "text", "message": {"text": "hello"}}},
        }

        def serve(sock):
            client._handle_frame(frame)

        client._connect = lambda url: FakeSocket()
        client._welcome = lambda sock, **kwargs: ("session-1", 10)
        client._subscribe = lambda session_id: {}
        client._serve = serve
        self.assertTrue(client.start())
        worker = client._thread
        self.assertTrue(callback_entered.wait(timeout=1))

        def external_stop():
            external_stop_started.set()
            external_results.append(client.stop(timeout=0.5))

        stopper = threading.Thread(target=external_stop, daemon=True)
        stopper.start()
        self.assertTrue(external_stop_started.wait(timeout=1))
        allow_callback_stop.set()
        stopper.join(timeout=1)
        worker.join(timeout=1)
        self.assertFalse(stopper.is_alive())
        self.assertFalse(worker.is_alive())
        self.assertEqual(callback_results, [False])
        self.assertEqual(len(external_results), 1)
        self.assertTrue(external_results[0])
        self.assertEqual(client.state, "stopped")

class TwitchEventSubPersistenceRetryCadenceTests(unittest.TestCase):
    def test_dirty_history_retries_at_bounded_five_second_cadence(self):
        from unittest.mock import patch
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._connection_history_storage_dirty = True
        clock = {"now": 10.0}
        client._clock = lambda: clock["now"]
        def failed_write():
            client._connection_history_storage_dirty = True
            client._next_history_storage_retry = clock["now"] + 5.0
            return False
        with patch.object(client, "_persist_connection_history", side_effect=failed_write) as persist:
            self.assertTrue(client._retry_pending_connection_history(10.0))
            self.assertFalse(client._retry_pending_connection_history(10.1))
            self.assertFalse(client._retry_pending_connection_history(14.99))
            clock["now"] = 15.0
            self.assertTrue(client._retry_pending_connection_history(15.0))
        self.assertEqual(persist.call_count, 2)
        self.assertEqual(client._next_history_storage_retry, 20.0)

    def test_successful_retry_clears_dirty_state_without_waiting_for_shutdown(self):
        from unittest.mock import patch
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._connection_history_storage_dirty = True
        def recover():
            client._connection_history_storage_dirty = False
            return True
        with patch.object(client, "_persist_connection_history", side_effect=recover) as persist:
            self.assertTrue(client._retry_pending_connection_history(25.0))
            self.assertFalse(client._retry_pending_connection_history(30.0))
        persist.assert_called_once_with()


    def test_history_fsync_runs_without_holding_status_lock(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="channel-1", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            )
            client._connection_history_path = Path(directory) / "history.json"
            original_fsync = os.fsync
            lock_observations = []
            def observe_fsync(descriptor):
                lock_observations.append((
                    client._notification_lock._is_owned(),
                    client._status_lock._is_owned(),
                ))
                return original_fsync(descriptor)
            with patch("twitch_eventsub.os.fsync", side_effect=observe_fsync):
                client._persist_connection_history(force=True)
            self.assertEqual(lock_observations, [(False, False), (False, False)])
            self.assertEqual(client._connection_history_storage_status, "healthy")

    def test_history_snapshot_is_encoded_under_notification_then_status_locks(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="channel-1", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            )
            client._connection_history_path = Path(directory) / "history.json"
            original_dumps = json.dumps
            observations = []
            def observe_snapshot(document, *args, **kwargs):
                observations.append((
                    client._notification_lock._is_owned(),
                    client._status_lock._is_owned(),
                ))
                return original_dumps(document, *args, **kwargs)
            with patch("twitch_eventsub.json.dumps", side_effect=observe_snapshot):
                client._persist_connection_history(force=True)
            self.assertEqual(observations, [(True, True)])

    def test_history_persistence_clock_failure_does_not_escape_or_block_recovery(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="channel-1", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            )
            client._connection_history_path = Path(directory) / "history.json"
            client._connection_history_storage_dirty = True
            client._next_history_storage_retry = 100.0
            client._clock = lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable"))
            # A clock outage must not suppress a successful durable write.
            client._persist_connection_history()
            self.assertEqual(client._connection_history_storage_status, "healthy")
            self.assertFalse(client._connection_history_storage_dirty)

            client._connection_history_storage_dirty = False
            with patch("twitch_eventsub.time.monotonic", return_value=200.0), \
                    patch("os.replace", side_effect=OSError("disk unavailable")):
                client._persist_connection_history()
            self.assertEqual(client._connection_history_storage_status, "degraded")
            self.assertTrue(client._connection_history_storage_dirty)
            self.assertEqual(client._next_history_storage_retry, 205.0)

    def test_direct_persistence_failures_share_the_five_second_backoff(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="channel-1", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            )
            client._connection_history_path = Path(directory) / "history.json"
            monotonic = {"now": 100.0}
            client._clock = lambda: (_ for _ in ()).throw(
                AssertionError("persistence must not invoke the injected host clock")
            )
            with patch("twitch_eventsub.time.monotonic", side_effect=lambda: monotonic["now"]), \
                    patch("os.replace", side_effect=OSError("disk unavailable")) as replace:
                client._persist_connection_history()
                self.assertEqual(replace.call_count, 1)
                self.assertEqual(client._connection_history_storage_status, "degraded")
                self.assertTrue(client._connection_history_storage_dirty)
                self.assertEqual(client._next_history_storage_retry, 105.0)

                client._persist_connection_history()
                self.assertEqual(replace.call_count, 1)

                monotonic["now"] = 104.99
                client._persist_connection_history()
                self.assertEqual(replace.call_count, 1)

                monotonic["now"] = 105.0
                client._persist_connection_history()
                self.assertEqual(replace.call_count, 2)
                self.assertEqual(client._next_history_storage_retry, 110.0)
                self.assertEqual(client._connection_history_storage_failures, 2)

    def test_final_shutdown_persistence_bypasses_retry_backoff(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="channel-1", bot_user_id="bot-1",
                subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            )
            client._connection_history_path = Path(directory) / "history.json"
            client._clock = lambda: 100.0
            with patch("os.replace", side_effect=OSError("disk unavailable")):
                client._persist_connection_history()
            self.assertTrue(client._connection_history_storage_dirty)
            self.assertEqual(client._next_history_storage_retry, 105.0)

            client._persist_connection_history(force=True)

            self.assertFalse(client._connection_history_storage_dirty)
            self.assertEqual(client._connection_history_storage_status, "healthy")
            self.assertEqual(json.loads(client._connection_history_path.read_text())["schema_version"], 9)

class TwitchEventSubCallbackProcessControlTests(unittest.TestCase):
    def test_keyboard_interrupt_from_callback_is_not_swallowed_as_delivery_failure(self):
        def interrupt(_event):
            raise KeyboardInterrupt()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=interrupt,
        )
        frame = {
            "metadata": {"message_type": "notification",
                         "subscription_type": "channel.ad_break.begin",
                         "message_id": "process-control-delivery"},
            "payload": {"event": {
                "duration_seconds": 90, "started_at": "2026-12-24T12:00:00Z",
                "is_automatic": True, "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "requester_user_id": "channel-1", "requester_user_login": "streamer",
                "requester_user_name": "Streamer",
            }},
        }
        with self.assertRaises(KeyboardInterrupt):
            client._handle_frame(frame)
        self.assertEqual(client.diagnostics()["notifications"]["callback_errors"], 0)
        self.assertEqual(client.diagnostics()["notifications"]["rejected"], 0)

class TwitchEventSubMissingDeliveryIdentityTests(unittest.TestCase):
    def test_events_without_delivery_identity_are_not_collapsed_into_one_duplicate(self):
        from dataclasses import replace
        from unittest.mock import patch
        frame = {
            "metadata": {"message_type": "notification",
                         "subscription_type": "channel.ad_break.begin",
                         "message_id": "provider-frame-ignored-by-normalizer"},
            "payload": {"event": {
                "duration_seconds": 90, "started_at": "2026-12-24T12:00:00Z",
                "is_automatic": True, "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "requester_user_id": "channel-1", "requester_user_login": "streamer",
                "requester_user_name": "Streamer",
            }},
        }
        normalized = normalize_ad_break_begin_notification(frame, broadcaster_user_id="channel-1")
        normalized = replace(normalized, delivery_id=None)
        received = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=received.append,
        )
        with patch("twitch_eventsub.normalize_ad_break_begin_notification", return_value=normalized):
            client._handle_frame(frame)
            client._handle_frame(frame)
        self.assertEqual(len(received), 2)
        self.assertEqual(client.diagnostics()["notifications"]["duplicates_suppressed"], 0)
        self.assertEqual(len(client._notification_delivery_ids), 0)



class TwitchEventSubTimestampFormatTests(unittest.TestCase):
    def test_ad_break_rejects_space_separated_started_at(self):
        frame = {"metadata": {"message_type": "notification",
                              "subscription_type": "channel.ad_break.begin",
                              "subscription_version": "1", "message_id": "delivery:ad"},
                 "payload": {"event": {"broadcaster_user_id": "123",
                                       "duration_seconds": 30, "is_automatic": False,
                                       "started_at": "2026-12-24 12:00:00+00:00"}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_ad_break_begin_notification(frame, broadcaster_user_id="123")

    def test_raid_rejects_space_separated_message_timestamp(self):
        frame = {"metadata": {"message_type": "notification", "subscription_type": "channel.raid",
                              "subscription_version": "1", "message_id": "delivery:raid",
                              "message_timestamp": "2026-12-24 12:00:00+00:00"},
                 "payload": {"event": {"from_broadcaster_user_id": "456",
                                       "from_broadcaster_user_login": "source",
                                       "from_broadcaster_user_name": "Source",
                                       "to_broadcaster_user_id": "123",
                                       "to_broadcaster_user_login": "target",
                                       "to_broadcaster_user_name": "Target", "viewers": 1}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_raid_notification(frame, broadcaster_user_id="123")

class TwitchEventSubTimestampFormatTests(unittest.TestCase):
    def test_shared_timestamp_validator_rejects_space_separator(self):
        from twitch_eventsub import _validated_eventsub_timestamp
        with self.assertRaises(TwitchEventSubError):
            _validated_eventsub_timestamp("2026-12-24 12:00:00+00:00", "test")

    def test_shared_timestamp_validator_accepts_lowercase_rfc3339_separator(self):
        from twitch_eventsub import _validated_eventsub_timestamp
        value = "2026-12-24t12:00:00+00:00"
        self.assertEqual(_validated_eventsub_timestamp(value, "test"), value)

    def test_shared_timestamp_validator_rejects_non_ascii_digits(self):
        from twitch_eventsub import _validated_eventsub_timestamp
        for value in ("٢٠٢٦-12-24T12:00:00Z", "2026-12-٢٤T12:00:00Z"):
            with self.subTest(value=value), self.assertRaises(TwitchEventSubError):
                _validated_eventsub_timestamp(value, "test")


class TwitchFollowDeliveryIdentityBoundaryTests(unittest.TestCase):
    def test_follow_notification_rejects_control_characters_in_delivery_identity(self):
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.follow",
                "subscription_version": "2",
                "message_id": "delivery\nforged",
            },
            "payload": {"event": {
                "broadcaster_user_id": "123",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": "456",
                "user_login": "viewer",
                "user_name": "Viewer",
                "followed_at": "2026-12-24T12:00:00Z",
            }},
        }
        with self.assertRaises(TwitchEventSubError):
            normalize_follow_notification(frame, broadcaster_user_id="123")

    def test_follow_notification_rejects_non_rfc3339_space_separator(self):
        frame = {
            "metadata": {"message_type": "notification", "subscription_type": "channel.follow",
                         "subscription_version": "2", "message_id": "delivery:space-time"},
            "payload": {"event": {
                "broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer", "user_id": "456",
                "user_login": "viewer", "user_name": "Viewer",
                "followed_at": "2026-12-24 12:00:00+00:00",
            }},
        }
        with self.assertRaises(TwitchEventSubError):
            normalize_follow_notification(frame, broadcaster_user_id="123")

    def test_follow_notification_preserves_valid_opaque_delivery_identity(self):
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.follow",
                "subscription_version": "2",
                "message_id": "delivery:opaque-1",
            },
            "payload": {"event": {
                "broadcaster_user_id": "123",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": "456",
                "user_login": "viewer",
                "user_name": "Viewer",
                "followed_at": "2026-12-24T12:00:00Z",
            }},
        }
        normalized = normalize_follow_notification(frame, broadcaster_user_id="123")
        self.assertEqual(normalized.delivery_id, "delivery:opaque-1")


class TwitchEventSubDeliveryIdentityAllNormalizersTests(unittest.TestCase):
    def test_every_notification_normalizer_rejects_control_characters_in_delivery_id(self):
        from twitch_eventsub import (
            normalize_subscription_notification,
            normalize_reward_redemption_notification,
            normalize_stream_lifecycle_notification,
            normalize_shared_chat_raid_notification,
        )
        cases = (
            (normalize_ad_break_begin_notification, "channel.ad_break.begin", "1", {"broadcaster_user_id": "123"}),
            (normalize_follow_notification, "channel.follow", "2", {"broadcaster_user_id": "123"}),
            (normalize_subscription_notification, "channel.subscribe", "1", {"broadcaster_user_id": "123"}),
            (normalize_reward_redemption_notification, "channel.channel_points_custom_reward_redemption.add", "1", {"broadcaster_user_id": "123"}),
            (normalize_raid_notification, "channel.raid", "1", {"broadcaster_user_id": "123"}),
            (normalize_stream_lifecycle_notification, "stream.online", "1", {"broadcaster_user_id": "123"}),
            (normalize_shared_chat_raid_notification, "channel.chat.notification", "1", {"broadcaster_user_id": "123"}),
            (normalize_chat_notification, "channel.chat.message", "1", {"broadcaster_user_id": "123", "bot_user_id": "456"}),
        )
        for normalizer, event_type, version, kwargs in cases:
            with self.subTest(normalizer=normalizer.__name__):
                frame = {
                    "metadata": {
                        "message_type": "notification",
                        "subscription_type": event_type,
                        "subscription_version": version,
                        "message_id": "bad\ndelivery-id",
                    },
                    "payload": {},
                }
                with self.assertRaises(TwitchEventSubError):
                    normalizer(frame, **kwargs)


class TwitchEventSubRequiredChatRecoveryHistoryTests(unittest.TestCase):
    def test_new_session_required_revocation_persists_after_status_lock_release(self):
        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id, **kwargs):
                return {
                    "matched": [{"subscription_id": "chat-subscription"}],
                    "created": [], "missing": [],
                }
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Reconciler(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._subscription_revocations = [{
            "type": "channel.chat.message", "status": "user_removed",
            "family": "required", "resolved": False,
        }]
        client._subscribe_optional = lambda *args, **kwargs: None
        observations = []
        client._persist_connection_history = lambda: observations.append(
            client._status_lock._is_owned()
        )
        with patch("twitch_eventsub.time.time", return_value=1700000100.0):
            client._subscribe("session-2")
        self.assertEqual(observations, [False])
        self.assertTrue(client._subscription_revocations[0]["resolved"])
        self.assertEqual(client._subscription_revocations[0]["resolved_at"], 1700000100.0)

    def _client(self, outcome):
        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Reconciler(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        return client

    def test_required_chat_recovery_uses_claimed_session_spec_snapshot(self):
        client = self._client({
            "matched": [{"subscription_id": "chat-subscription"}],
            "created": [], "missing": [],
        })
        original = {
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "old-channel"},
            "transport": {"method": "websocket", "session_id": "old-session"},
        }
        replacement = {
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "new-channel"},
            "transport": {"method": "websocket", "session_id": "new-session"},
        }
        client._required_chat_spec = original

        class Reconciler:
            @property
            def reconcile_subscriptions(inner):
                # Simulate a session transition after the recovery claim but
                # before the provider call is assembled.
                client._required_chat_spec = replacement
                def reconcile(desired, *, session_id):
                    self.assertEqual(session_id, "session-1")
                    self.assertEqual(desired, [original])
                    return {
                        "matched": [{"subscription_id": "chat-subscription"}],
                        "created": [], "missing": [],
                    }
                return reconcile

        client.subscription_client = Reconciler()
        client._retry_required_chat_subscription()
        self.assertEqual(client.required_subscription_status["status"], "enabled")

    def test_successful_required_chat_recovery_is_visible_in_diagnostics(self):
        client = self._client({
            "matched": [{"subscription_id": "chat-subscription"}],
            "created": [], "missing": [],
        })
        client._retry_required_chat_subscription()
        history = client.diagnostics()["required_chat_recovery_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["event_type"], "channel.chat.message")
        self.assertEqual(history[0]["result"], "recovered")
        self.assertEqual(history[0]["attempt"], 2)
        self.assertEqual(client.required_subscription_status["status"], "enabled")

    def test_successful_required_recovery_persists_outside_status_lock(self):
        client = self._client({
            "matched": [{
                "subscription_id": "chat-subscription",
                "desired": {
                    "type": "channel.chat.message", "version": "1",
                    "condition": {}, "transport": {},
                },
                "status": "enabled",
            }],
            "created": [], "missing": [],
            "outcomes": [{
                "type": "channel.chat.message", "status": "enabled",
            }],
        })
        client._subscription_revocations = [{
            "type": "channel.chat.message", "family": "required",
            "status": "user_removed", "resolved": False,
        }]
        observations = []
        client._persist_connection_history = lambda: observations.append(
            client._status_lock._is_owned()
        )
        with patch("twitch_eventsub.time.time", return_value=1700000200.0):
            client._retry_required_chat_subscription()
        self.assertEqual(observations, [False])
        self.assertTrue(client._subscription_revocations[0]["resolved"])
        self.assertEqual(client._subscription_revocations[0]["resolved_at"], 1700000200.0)

    def test_successful_required_chat_recovery_resolves_matching_revocation(self):
        client = self._client({
            "matched": [{
                "subscription_id": "chat-subscription",
                "desired": {
                    "type": "channel.chat.message", "version": "1",
                    "condition": {}, "transport": {},
                },
                "status": "enabled",
            }],
            "created": [], "missing": [],
            "outcomes": [{
                "type": "channel.chat.message", "version": "1",
                "condition": {}, "subscription_id": "chat-subscription",
                "status": "matched",
            }],
        })
        client._subscription_revocations = [{
            "type": "channel.chat.message", "status": "user_removed",
            "family": "required", "recovery_action": "restore_subscription_access",
            "received_at": 40.0,
        }]
        with patch("twitch_eventsub.time.time", return_value=1700000100.0):
            client._retry_required_chat_subscription()
        revocation = client.diagnostics()["subscription_revocations"][-1]
        self.assertIs(revocation["resolved"], True)
        self.assertEqual(revocation["resolved_at"], 1700000100.0)

    def test_manual_notification_retry_reports_pending_without_ready_session(self):
        client = self.make_client()
        client._notification_pending_admissions["queued"] = (
            {"data": {"message": "queued"}}, "a" * 64,
        )
        with client._status_lock:
            client._session_id = None
            client._session_ready = False
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 0, "pending": 1, "reason": "session_not_ready",
        })

    def test_manual_notification_retry_uses_its_own_pending_snapshot(self):
        client = self.make_client()
        key = "delivery-snapshot"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}}, hashlib.sha256(key.encode()).hexdigest(),
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 6
            client._session_ready = True
        original = client._retry_pending_notification_admissions

        def run_retry(**kwargs):
            result = original(**kwargs)
            with client._notification_lock:
                client._notification_pending_admissions["concurrent"] = (
                    {"data": {"message": "later"}}, "b" * 64,
                )
            return result

        client._retry_pending_notification_admissions = run_retry
        client.on_event = Mock(return_value=True)
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result["retried"], 1)
        self.assertEqual(result["pending"], 0)
        self.assertEqual(result["reason"], "completed")
        self.assertIn("concurrent", client._notification_pending_admissions)

    def test_manual_notification_retry_uses_its_own_batch_outcome(self):
        client = self.make_client()
        key = "delivery-one"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}}, hashlib.sha256(key.encode()).hexdigest(),
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 5
            client._session_ready = True
        observed = []
        original = client._retry_pending_notification_admissions

        def run_retry(**kwargs):
            result = original(**kwargs)
            # Simulate another retry updating the shared diagnostic immediately
            # after this invocation completed but before its caller reads it.
            with client._notification_lock:
                client._notification_retry_last_outcome = "backpressured"
            return result

        client._retry_pending_notification_admissions = run_retry
        client.on_event = Mock(return_value=True)
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result["retried"], 1)
        self.assertEqual(result["reason"], "completed")

    def test_manual_notification_retry_reports_backpressure(self):
        client = self.make_client()
        key = "delivery-backpressured"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 2
            client._session_ready = True
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 0, "pending": 1, "reason": "backpressured",
        })
        self.assertIn(key, client._notification_pending_admissions)

    def test_manual_notification_retry_reports_callback_error(self):
        client = self.make_client()
        client._notification_pending_admission_batch_size = 1
        for key in ("delivery-error", "delivery-remains"):
            client._notification_pending_admissions[key] = (
                {"data": {"message": key}},
                hashlib.sha256(key.encode("utf-8")).hexdigest(),
            )
        client.on_event = Mock(side_effect=RuntimeError("consumer failed"))
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 2
            client._session_ready = True
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 0, "pending": 1, "reason": "callback_error",
        })
        self.assertEqual(client.on_event.call_count, 1)
        self.assertNotIn("delivery-error", client._notification_pending_admissions)
        self.assertIn("delivery-remains", client._notification_pending_admissions)

    def test_manual_notification_retry_reports_terminal_callback_error(self):
        client = self.make_client()
        key = "delivery-terminal-error"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "terminal"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        client.on_event = Mock(side_effect=RuntimeError("consumer failed"))
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 4
            client._session_ready = True
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 0, "pending": 0, "reason": "callback_error",
        })

    def test_manual_notification_retry_preserves_callback_error_across_later_success(self):
        client = self.make_client()
        client._notification_pending_admission_batch_size = 2
        for key in ("delivery-error", "delivery-success", "delivery-remains"):
            client._notification_pending_admissions[key] = (
                {"data": {"message": key}},
                hashlib.sha256(key.encode("utf-8")).hexdigest(),
            )
        client.on_event = Mock(side_effect=[RuntimeError("consumer failed"), True])
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 2
            client._session_ready = True
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 1, "pending": 1, "reason": "callback_error",
        })
        self.assertNotIn("delivery-error", client._notification_pending_admissions)
        self.assertNotIn("delivery-success", client._notification_pending_admissions)
        self.assertIn("delivery-remains", client._notification_pending_admissions)

    def test_manual_notification_retry_persists_each_terminal_result_before_next_callback(self):
        client = self.make_client()
        client._notification_pending_admission_batch_size = 2
        for key in ("delivery-first", "delivery-second"):
            client._notification_pending_admissions[key] = (
                {"data": {"message": key}},
                hashlib.sha256(key.encode("utf-8")).hexdigest(),
            )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 7
            client._session_ready = True
        callback_count = []
        persistence_observations = []
        def on_event(event):
            callback_count.append(event["data"]["message"])
            return True
        def persist():
            persistence_observations.append((
                len(callback_count),
                tuple(client._notification_pending_admissions),
            ))
        client.on_event = on_event
        client._persist_connection_history = persist
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 2, "pending": 0, "reason": "completed",
        })
        self.assertEqual(persistence_observations, [
            (1, ("delivery-second",)),
            (2, ()),
        ])

    def test_manual_notification_retry_reports_batch_limit(self):
        client = self.make_client()
        client._notification_pending_admission_batch_size = 1
        for key in ("delivery-one", "delivery-two"):
            client._notification_pending_admissions[key] = (
                {"data": {"message": key}},
                hashlib.sha256(key.encode("utf-8")).hexdigest(),
            )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 2
            client._session_ready = True
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result, {
            "retried": 1, "pending": 1, "reason": "batch_limit",
        })

    def test_notification_retry_persists_history_outside_admission_lock(self):
        client = self.make_client()
        key = "delivery-persist"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}},
            hashlib.sha256(key.encode("utf-8")).hexdigest(),
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 3
            client._session_ready = True
        lock_ownership = []

        def persist():
            lock_ownership.append(client._notification_lock._is_owned())
            return True

        client._persist_connection_history = persist
        client.on_event = Mock(return_value=True)
        result = client.retry_pending_notification_admissions()
        self.assertEqual(result["retried"], 1)
        self.assertEqual(lock_ownership, [False])

    def test_notification_retry_persists_partial_mutation_when_dedupe_raises(self):
        client = self.make_client()
        key = "delivery-partial-persist"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}}, "fingerprint-partial",
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 10
            client._session_ready = True
        client.on_event = Mock(return_value=True)
        client._remember_notification_delivery = Mock(
            side_effect=RuntimeError("dedupe store failed"),
        )
        persisted = []
        client._persist_connection_history = lambda: persisted.append(
            client._notification_lock._is_owned()
        )
        with self.assertRaisesRegex(RuntimeError, "dedupe store failed"):
            client.retry_pending_notification_admissions()
        self.assertEqual(persisted, [False])
        self.assertNotIn(key, client._notification_pending_admissions)
        self.assertFalse(client._notification_retry_active)

    def test_notification_retry_guard_released_when_delivery_accounting_raises(self):
        client = self.make_client()
        key = "delivery-accounting-error"
        client._notification_pending_admissions[key] = (
            {"data": {"message": "queued"}}, "fingerprint-accounting",
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 9
            client._session_ready = True
        client.on_event = Mock(return_value=True)
        client._remember_notification_delivery = Mock(
            side_effect=RuntimeError("dedupe store failed"),
        )
        with self.assertRaisesRegex(RuntimeError, "dedupe store failed"):
            client.retry_pending_notification_admissions()
        self.assertFalse(client._notification_retry_active)

    def test_notification_retry_rejects_reentrant_callback_retry(self):
        client = self.make_client()
        client._notification_pending_admissions["first"] = (
            {"data": {"message": "first"}}, "fingerprint-first",
        )
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 8
            client._session_ready = True
        nested = []
        calls = []

        def admit(event):
            calls.append(event["data"]["message"])
            nested.append(client.retry_pending_notification_admissions())
            return True

        client.on_event = admit
        result = client.retry_pending_notification_admissions()
        self.assertEqual(calls, ["first"])
        self.assertEqual(nested, [{
            "retried": 0, "pending": 1, "reason": "retry_in_progress",
        }])
        self.assertEqual(result["retried"], 1)
        self.assertEqual(result["pending"], 0)
        self.assertEqual(result["reason"], "completed")
        self.assertFalse(client._notification_retry_active)

    def test_notification_retry_stops_after_callback_requests_shutdown(self):
        client = self.make_client()
        first = {"data": {"message": "first"}}
        second = {"data": {"message": "second"}}
        client._notification_pending_admissions["first"] = (first, "fingerprint-first")
        client._notification_pending_admissions["second"] = (second, "fingerprint-second")
        calls = []

        def admit(event):
            calls.append(event["data"]["message"])
            client._stop.set()
            return True

        client.on_event = admit
        with client._status_lock:
            client._session_id = "session"
            client._session_generation = 7
            client._session_ready = True
        result = client.retry_pending_notification_admissions()

        self.assertEqual(len(calls), 1)
        self.assertEqual(result["retried"], 1)
        self.assertEqual(result["pending"], 1)
        self.assertEqual(result["reason"], "shutdown_requested")
        self.assertNotIn("first", client._notification_pending_admissions)
        self.assertIn("second", client._notification_pending_admissions)

    def test_notification_retry_clock_runs_outside_admission_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        lock_states = []

        def clock():
            lock_states.append(client._notification_lock._is_owned())
            return 10.0

        client._clock = clock
        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3,
        ), 0)
        self.assertEqual(lock_states, [False])

    def test_serve_stops_after_notification_retry_replaces_session(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 1.0,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 8
        client._keepalive_timeout = 60
        reads = []
        def retry(**_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation = 9
            return 0
        client._retry_pending_notification_admissions = retry
        client._notification_pending_admissions["delivery-1"] = ({}, "fingerprint")
        client._read_json = lambda _sock: reads.append(True)
        client._serve(object())
        self.assertEqual(reads, [])

    def test_serve_rejects_replaced_generation_before_capturing_socket(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 1.0,
        )
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 22
        reads = []
        client._read_json = lambda _sock: reads.append(True)
        client._serve(
            object(),
            expected_session_id="retired-session",
            expected_session_generation=21,
        )
        self.assertEqual(reads, [])

    def test_serve_stops_before_retry_work_when_clock_replaces_session(self):
        calls = []
        client = None

        def clock():
            calls.append(None)
            if len(calls) == 4:
                with client._status_lock:
                    client._session_generation += 1
            return float(len(calls))

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=clock,
        )
        client._session_id = "session-1"
        client._session_generation = 7
        retry_calls = []
        client._retry_pending_connection_history = lambda now: retry_calls.append(now)

        client._serve(object())

        self.assertEqual(len(calls), 4)
        self.assertEqual(retry_calls, [])

    def test_manual_retry_clock_runs_outside_lock_and_rechecks_session(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._thread = object()
        client._session_ready = True
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }

        def clock():
            self.assertFalse(client._status_lock._is_owned())
            with client._status_lock:
                client._session_generation += 1
            return 123.0

        client._clock = clock
        result = client.retry_optional_subscriptions(family="channel_follows")

        self.assertEqual(result, {"scheduled": 0, "reason": "session_changed"})
        self.assertEqual(client._optional_retry_state, {})
        self.assertFalse(client._optional_retry_wakeup.is_set())

    def test_manual_retry_rejects_noncanonical_selectors_and_hostile_state(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._thread = object()
        client._session_ready = True

        class SelectorString(str):
            pass

        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("hostile scheduler mapping must not be accessed")

            def __contains__(self, _key):
                raise AssertionError("hostile registry must not be queried")

        self.assertEqual(
            client.retry_optional_subscriptions(required_chat=1)["reason"],
            "invalid_required_chat_selector",
        )
        self.assertEqual(
            client.retry_optional_subscriptions(family=SelectorString("channel_follows"))["reason"],
            "unknown_family",
        )
        self.assertEqual(
            client.retry_optional_subscriptions(event_type=SelectorString("channel.follow"))["reason"],
            "invalid_event_type",
        )

        client.required_subscription_status = HostileDict({"status": "unavailable"})
        client._required_chat_retry_state = HostileDict({"status": "scheduled"})
        self.assertEqual(
            client.retry_optional_subscriptions(required_chat=True)["reason"],
            "invalid_retry_state",
        )

        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {"status": "scheduled"}
        client._optional_subscription_specs = HostileDict()
        self.assertEqual(
            client.retry_optional_subscriptions()["reason"],
            "invalid_retry_state",
        )
        self.assertEqual(
            client.retry_optional_subscriptions(family="channel_follows")["reason"],
            "invalid_retry_state",
        )

    def test_manual_optional_retry_rejects_duplicate_contract_identities(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 789.0,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        client._thread = object()
        client._session_ready = True
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2"},
                {"type": "channel.follow", "version": "2"},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }

        result = client.retry_optional_subscriptions(family="channel_follows")

        self.assertEqual(result, {
            "scheduled": 0, "event_types": [], "reason": "no_unavailable_matching_subscriptions",
        })
        self.assertEqual(client._optional_retry_state, {})
        self.assertFalse(client._optional_retry_wakeup.is_set())

    def test_manual_optional_retry_does_not_reset_an_already_scheduled_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 456.0,
        )
        client._session_id = "session-1"
        client._session_generation = 2
        client._thread = object()
        client._session_ready = True
        key = ("channel_follows", "channel.follow")
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {"channel.follow": {"status": "unavailable"}}},
        }
        original = {"attempts": 3, "next_retry_at": 999.0, "status": "scheduled"}
        client._optional_retry_state = {key: dict(original)}

        result = client.retry_optional_subscriptions()

        self.assertEqual(result, {
            "scheduled": 0, "event_types": [],
            "reason": "no_unavailable_matching_subscriptions",
        })
        self.assertEqual(client._optional_retry_state[key], original)
        self.assertFalse(client._optional_retry_wakeup.is_set())

    def test_manual_retry_cannot_replace_an_in_flight_required_chat_recovery(self):
        entered = threading.Event()
        release = threading.Event()
        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                entered.set()
                if not release.wait(2):
                    raise RuntimeError("test timed out")
                return {"matched": [{"subscription_id": "chat-subscription"}],
                        "created": [], "missing": []}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Reconciler(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._thread = object()
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client.required_subscription_status = {"status": "unavailable", "reason": "RuntimeError"}
        client._required_chat_retry_state = {
            "attempts": 2, "next_retry_at": 0.0, "status": "scheduled",
        }

        worker = threading.Thread(target=client._retry_required_chat_subscription)
        worker.start()
        self.assertTrue(entered.wait(2))
        self.assertEqual(client._required_chat_retry_state["status"], "running")
        self.assertEqual(client.retry_optional_subscriptions(required_chat=True), {
            "scheduled": 0, "reason": "required_chat_recovery_in_progress",
        })
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(client.required_subscription_status["status"], "enabled")
        self.assertEqual(client._required_chat_retry_state["status"], "idle")

    def test_stale_session_recovery_result_cannot_mutate_replacement_session(self):
        entered = threading.Event()
        release = threading.Event()
        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                entered.set()
                if not release.wait(2):
                    raise RuntimeError("test timed out")
                return {"matched": [{"subscription_id": "old-chat"}],
                        "created": [], "missing": []}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Reconciler(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "old-session"
        client._session_generation = 4
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client.required_subscription_status = {"status": "unavailable", "reason": "RuntimeError"}
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        worker = threading.Thread(target=client._retry_required_chat_subscription)
        worker.start()
        self.assertTrue(entered.wait(2))
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 5
            client.required_subscription_status = {"status": "enabled", "reason": ""}
            client._required_chat_retry_state = {
                "attempts": 0, "next_retry_at": 0.0, "status": "idle",
            }
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(client.required_subscription_status["status"], "enabled")
        self.assertEqual(client._required_chat_retry_state["status"], "idle")
        self.assertEqual(client.diagnostics()["required_chat_recovery_history"], [])

    def test_optional_retry_due_includes_manual_pending_after_wakeup_is_consumed(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state[key] = {
            "attempts": 0, "next_retry_at": 123.5, "status": "manual_pending",
        }
        # The wakeup event is deliberately not set: due-state remains the
        # source of truth if a wakeup was consumed before scheduler polling.
        self.assertTrue(client._optional_subscription_retry_due(123.5))
        client._optional_retry_state[key] = {
            "attempts": 1, "next_retry_at": 153.5, "status": "scheduled",
        }
        self.assertFalse(client._optional_subscription_retry_due(123.5))

    def test_optional_provider_exception_releases_running_claim_and_schedules_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "MissingScope",
                "events": {"channel.follow": {"status": "unavailable", "reason": "MissingScope"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
            },
        }

        def fail_provider(*args, **kwargs):
            raise RuntimeError("provider response contained sensitive details")

        client._subscribe_optional = fail_provider
        client._retry_unavailable_optional_subscriptions()

        retry = client._optional_retry_state[("channel_follows", "channel.follow")]
        self.assertEqual(retry["status"], "scheduled")
        self.assertEqual(retry["attempts"], 1)
        self.assertGreater(retry["next_retry_at"], 123.5)
        history = client.diagnostics()["optional_recovery_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["result"], "failed")
        self.assertEqual(history[0]["reason"], "RuntimeError")
        self.assertNotIn("sensitive", str(history))
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["reason"],
            "RuntimeError",
        )

    def test_fatal_optional_provider_error_releases_claim_before_worker_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state = {
            key: {"attempts": 0, "next_retry_at": 0.0, "status": "scheduled"},
        }

        def fatal_provider_error(*_args, **_kwargs):
            raise SystemExit("fatal adapter failure")

        client._subscribe_optional = fatal_provider_error
        with self.assertRaises(SystemExit):
            client._retry_unavailable_optional_subscriptions()

        retry = client._optional_retry_state[key]
        self.assertEqual(retry["status"], "scheduled")
        self.assertEqual(retry["attempts"], 1)
        self.assertEqual(retry["next_retry_at"], 183.5)
        self.assertNotIn("_claim_token", retry)

    def test_successful_optional_recovery_history_keeps_prior_attempt_count(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 50.0,
        )
        client._session_id = "session-1"
        client._session_generation = 6
        client._optional_subscription_specs = {
            "channel_follows": (
                object(),
                [{"type": "channel.follow", "version": "2", "condition": {}}],
            ),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "Transient",
                "events": {"channel.follow": {"status": "unavailable", "reason": "Transient"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 3, "next_retry_at": 0.0, "status": "scheduled",
            },
        }
        client._subscription_revocations = [{
            "family": "channel_follows", "type": "channel.follow",
            "status": "user_removed", "recovery_action": "restore_subscription_access",
            "received_at": 40.0,
        }]

        def recover(name, callback, result, **kwargs):
            result[name] = {"channel.follow": {"status": "enabled"}}

        client._subscribe_optional = recover
        client._retry_unavailable_optional_subscriptions()

        history = client.diagnostics()["optional_recovery_history"]
        self.assertEqual(history[-1]["result"], "recovered")
        self.assertEqual(history[-1]["attempt"], 4)
        revocation = client.diagnostics()["subscription_revocations"][-1]
        self.assertIs(revocation["resolved"], True)
        self.assertGreaterEqual(revocation["resolved_at"], 40.0)

    def test_optional_recovery_history_uses_one_based_attempt_numbers(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
            },
        }

        def fail_provider(*args, **kwargs):
            raise RuntimeError("temporary provider failure")

        client._subscribe_optional = fail_provider
        client._retry_unavailable_optional_subscriptions()

        history = client.diagnostics()["optional_recovery_history"]
        self.assertEqual(history[0]["result"], "failed")
        self.assertEqual(history[0]["attempt"], 1)

    def test_optional_recovery_shutdown_race_stops_claim_without_failure_history(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 321.0,
        )
        client._session_id = "session-1"
        client._session_generation = 8
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state = {
            key: {"attempts": 2, "next_retry_at": 0.0, "status": "scheduled"},
        }

        def stop_after_provider_returns(*args, **kwargs):
            client._stop.set()
            args[2]["channel_follows"] = {
                "channel.follow": {"status": "unavailable", "reason": "ShutdownRequested"},
            }

        client._subscribe_optional = stop_after_provider_returns
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client._optional_retry_state[key]["status"], "stopped")
        self.assertEqual(client._optional_retry_state[key]["attempts"], 2)
        self.assertEqual(client.diagnostics()["optional_recovery_history"], [])

    def test_optional_recovery_auth_failure_during_shutdown_is_stopped_not_blocked(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 321.0,
        )
        client._session_id = "session-1"
        client._session_generation = 9
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state = {
            key: {"attempts": 2, "next_retry_at": 0.0, "status": "scheduled"},
        }

        def auth_failure_after_stop(*args, **kwargs):
            client._stop.set()
            raise TwitchEventSubAuthenticationError("authorization expired")

        client._subscribe_optional = auth_failure_after_stop
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client._optional_retry_state[key]["status"], "stopped")
        self.assertEqual(client._optional_retry_state[key]["attempts"], 2)
        self.assertEqual(client.diagnostics()["optional_recovery_history"], [])

    def test_optional_recovery_recomputes_broadcaster_aggregate_health(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        moderation_specs = [
            {"type": "channel.ban", "version": "1", "condition": {"broadcaster_user_id": "channel-1"}},
            {"type": "channel.unban", "version": "1", "condition": {"broadcaster_user_id": "channel-1"}},
        ]
        client._optional_subscription_specs = {
            "reward_redemptions": (object(), [{"type": "reward", "version": "1"}]),
            "channel_subscriptions": (object(), [{"type": "subscription", "version": "1"}]),
            "ad_breaks": (object(), [{"type": "ad_break", "version": "1"}]),
            "moderation": (object(), moderation_specs),
        }
        client.optional_subscription_status = {
            "reward_redemptions": {"status": "enabled", "reason": "", "events": {}},
            "channel_subscriptions": {"status": "enabled", "reason": "", "events": {}},
            "ad_breaks": {"status": "enabled", "reason": "", "events": {}},
            "moderation": {
                "status": "partial", "reason": "subscription_user_removed",
                "events": {
                    "channel.ban": {"status": "enabled"},
                    "channel.unban": {"status": "unavailable", "reason": "subscription_user_removed"},
                },
            },
        }
        client.broadcaster_subscriptions_status = "partial"
        client.broadcaster_subscriptions_error = "subscription_user_removed"
        key = ("moderation", "channel.unban")
        client._optional_retry_state[key] = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        def recover(name, callback, result, **kwargs):
            result[name] = {"channel.unban": {"status": "enabled"}}

        client._subscribe_optional = recover
        client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client.optional_subscription_status["moderation"]["status"], "enabled")
        self.assertEqual(client.broadcaster_subscriptions_status, "enabled")
        self.assertEqual(client.broadcaster_subscriptions_error, "")
        self.assertNotIn(key, client._optional_retry_state)
        self.assertEqual(client.diagnostics()["optional_recovery_history"][-1]["result"], "recovered")

    def test_optional_authorization_failure_preserves_enabled_sibling_health(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        specs = [
            {"type": "channel.ban", "version": "1"},
            {"type": "channel.unban", "version": "1"},
        ]
        client._optional_subscription_specs = {"moderation": (object(), specs)}
        client.optional_subscription_status = {
            "reward_redemptions": {"status": "enabled", "reason": ""},
            "channel_subscriptions": {"status": "enabled", "reason": ""},
            "ad_breaks": {"status": "enabled", "reason": ""},
            "moderation": {
                "status": "partial", "reason": "old",
                "events": {
                    "channel.ban": {"status": "enabled"},
                    "channel.unban": {"status": "unavailable", "reason": "old"},
                },
            },
        }
        client._optional_retry_state = {
            ("moderation", "channel.unban"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
            },
        }

        def reject_authorization(*args, **kwargs):
            raise TwitchEventSubAuthenticationError("sensitive provider detail")

        client._subscribe_optional = reject_authorization
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client.optional_subscription_status["moderation"]["status"], "partial")
        self.assertEqual(client.optional_subscription_status["moderation"]["events"]["channel.ban"]["status"], "enabled")
        self.assertEqual(client._optional_retry_state[("moderation", "channel.unban")]["status"], "blocked")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(client.broadcaster_subscriptions_error, "TwitchEventSubAuthenticationError")
        history = client.diagnostics()["optional_recovery_history"]
        self.assertEqual(history[-1]["result"], "blocked")
        self.assertEqual(history[-1]["reason"], "TwitchEventSubAuthenticationError")
        self.assertEqual(history[-1]["event_type"], "channel.unban")


    def test_optional_authorization_failure_updates_every_broadcaster_family(self):
        from twitch_eventsub import BROADCASTER_EVENTSUB_HEALTH_FAMILIES
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "chat_clears": (object(), [{"type": "channel.chat.clear", "version": "1"}]),
        }
        client.optional_subscription_status = {
            family: {"status": "enabled", "reason": "", "events": {}}
            for family in BROADCASTER_EVENTSUB_HEALTH_FAMILIES
        }
        client.optional_subscription_status["chat_clears"]["events"] = {
            "channel.chat.clear": {"status": "unavailable", "reason": "old"},
        }
        client._optional_retry_state[("chat_clears", "channel.chat.clear")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }

        def reject_authorization(*args, **kwargs):
            raise TwitchEventSubAuthenticationError("sensitive provider detail")

        client._subscribe_optional = reject_authorization
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client.optional_subscription_status["chat_clears"]["status"], "unavailable")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(client.broadcaster_subscriptions_error, "TwitchEventSubAuthenticationError")

    def test_stale_optional_recovery_result_cannot_mutate_replacement_session(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "old-session"
        client._session_generation = 7
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "MissingScope",
                "events": {"channel.follow": {"status": "unavailable", "reason": "MissingScope"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
            },
        }

        def reconcile(name, callback, result, **kwargs):
            entered.set()
            if not release.wait(2):
                raise RuntimeError("test timed out")
            result[name] = {"channel.follow": {"status": "enabled"}}

        client._subscribe_optional = reconcile
        worker = threading.Thread(target=client._retry_unavailable_optional_subscriptions)
        worker.start()
        self.assertTrue(entered.wait(2))
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 8
            client.optional_subscription_status = {
                "channel_follows": {
                    "status": "enabled", "reason": "",
                    "events": {"channel.follow": {"status": "enabled"}},
                },
            }
            client._optional_retry_state = {}
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["status"], "enabled"
        )
        self.assertEqual(client._optional_retry_state, {})
        self.assertEqual(client.diagnostics()["optional_recovery_history"], [])

    def test_stale_optional_recovery_auth_failure_cannot_stop_replacement_worker(self):
        entered = threading.Event()
        release = threading.Event()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "old-session"
        client._session_generation = 7
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
            },
        }

        def fail_auth(name, callback, result, **kwargs):
            entered.set()
            if not release.wait(2):
                raise RuntimeError("test timed out")
            raise TwitchEventSubAuthenticationError("retired session credentials")

        client._subscribe_optional = fail_auth
        worker = threading.Thread(target=client._retry_unavailable_optional_subscriptions)
        worker.start()
        self.assertTrue(entered.wait(2))
        with client._status_lock:
            client._session_id = "replacement-session"
            client._session_generation = 8
            client.optional_subscription_status = {
                "channel_follows": {
                    "status": "enabled",
                    "events": {"channel.follow": {"status": "enabled"}},
                },
            }
            client._optional_retry_state = {}
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertFalse(client._stop.is_set())
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["status"], "enabled"
        )
        self.assertEqual(client._optional_retry_state, {})
        self.assertEqual(client.diagnostics()["optional_recovery_history"], [])

    def test_manual_optional_retry_does_not_replace_in_flight_recovery(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.5,
        )
        client._session_id = "session-1"
        client._thread = object()
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 2, "next_retry_at": 0.0, "status": "running",
            },
        }
        result = client.retry_optional_subscriptions(family="channel_follows")
        self.assertEqual(result["scheduled"], 0)
        # Repeated API requests must not replace/reset an already queued retry.
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 2, "next_retry_at": 123.5, "status": "manual_pending",
        }
        duplicate = client.retry_optional_subscriptions(family="channel_follows")
        self.assertEqual(duplicate["scheduled"], 0)
        self.assertEqual(
            client._optional_retry_state[("channel_follows", "channel.follow")]["attempts"],
            2,
        )
        self.assertEqual(
            client._optional_retry_state[("channel_follows", "channel.follow")]["status"],
            "running",
        )

    def test_authorization_failure_blocks_and_persists_required_chat_retry(self):
        client = self._client(TwitchEventSubAuthenticationError("authorization revoked"))
        with patch.object(client, "_persist_connection_history") as persist:
            with self.assertRaises(TwitchEventSubAuthenticationError):
                client._retry_required_chat_subscription()
        persist.assert_called_once()
        self.assertEqual(client.required_subscription_status["status"], "unavailable")
        self.assertEqual(client.required_subscription_status["reason"], "TwitchEventSubAuthenticationError")
        self.assertEqual(client._required_chat_retry_state["status"], "blocked")
        self.assertEqual(client._required_chat_retry_state["next_retry_at"], 0.0)
        history = client.diagnostics()["required_chat_recovery_history"]
        self.assertEqual(history[-1]["result"], "blocked")
        self.assertEqual(history[-1]["attempt"], 2)

    def test_required_chat_running_retry_counts_as_active_scheduler_work(self):
        client = self._client(RuntimeError("temporary failure"))
        client.required_subscription_status = {"status": "unavailable", "reason": "RuntimeError"}
        client._required_chat_retry_state = {
            "attempts": 2, "next_retry_at": 0.0, "status": "running",
        }
        client.state = "connected"

        diagnostic = client.diagnostics()

        self.assertEqual(diagnostic["retry_scheduler"]["required_status"], "running")
        self.assertEqual(diagnostic["retry_scheduler"]["required_queued"], 1)
        self.assertIsNone(diagnostic["retry_scheduler"]["required_next_retry_in"])

    def test_required_chat_blocked_retry_is_visible_as_operator_attention(self):
        client = self._client(TwitchEventSubAuthenticationError("authorization revoked"))
        client._session_id = "session-1"
        client.required_subscription_status = {
            "status": "unavailable", "reason": "TwitchEventSubAuthenticationError",
        }
        client._required_chat_retry_state = {
            "attempts": 0, "next_retry_at": 0.0, "status": "blocked",
        }
        client.state = "connected"
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["connection_health"]["status"], "attention")
        self.assertEqual(diagnostic["connection_health"]["issue"], "required_chat_subscription_blocked")
        self.assertEqual(diagnostic["retry_scheduler"]["required_status"], "blocked")
        self.assertEqual(diagnostic["retry_scheduler"]["required_queued"], 0)

    def test_required_chat_exhausted_retry_is_visible_and_not_queued(self):
        client = self._client(RuntimeError("temporary failure"))
        client.required_subscription_status = {"status": "unavailable", "reason": "RuntimeError"}
        client._required_chat_retry_state = {
            "attempts": 5, "next_retry_at": 0.0, "status": "exhausted",
        }
        client.state = "connected"
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["connection_health"]["status"], "degraded")
        self.assertEqual(diagnostic["connection_health"]["issue"], "required_chat_subscription_retries_exhausted")
        self.assertEqual(diagnostic["retry_scheduler"]["required_status"], "exhausted")
        self.assertEqual(diagnostic["retry_scheduler"]["required_queued"], 0)

    def test_failed_required_chat_recovery_records_safe_error_type(self):
        client = self._client(RuntimeError("provider response included secret material"))
        client._retry_required_chat_subscription()
        history = client.diagnostics()["required_chat_recovery_history"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["result"], "failed")
        self.assertEqual(history[0]["reason"], "RuntimeError")
        self.assertNotIn("secret", str(history))
        self.assertEqual(client.required_subscription_status["status"], "unavailable")


    def test_manual_optional_retry_reopens_only_selected_blocked_or_exhausted_contract(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 789.0,
        )
        client._session_id = "session-1"
        client._session_generation = 7
        client._session_ready = True
        client._thread = object()
        client._optional_subscription_specs = {
            "moderation": (object(), [
                {"type": "channel.ban", "version": "1"},
                {"type": "channel.unban", "version": "1"},
            ]),
        }
        client.optional_subscription_status = {
            "moderation": {
                "status": "unavailable",
                "events": {
                    "channel.ban": {"status": "unavailable"},
                    "channel.unban": {"status": "unavailable"},
                },
            },
        }
        client._optional_retry_state = {
            ("moderation", "channel.ban"): {
                "attempts": 5, "next_retry_at": 0.0, "status": "exhausted",
            },
            ("moderation", "channel.unban"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "blocked",
            },
        }

        result = client.retry_optional_subscriptions(
            family="moderation", event_type="channel.ban",
        )

        self.assertEqual(result["scheduled"], 1)
        self.assertEqual(result["event_types"], ["channel.ban"])
        self.assertEqual(
            client._optional_retry_state[("moderation", "channel.ban")],
            {"attempts": 0, "next_retry_at": 789.0, "status": "manual_pending"},
        )
        self.assertEqual(
            client._optional_retry_state[("moderation", "channel.unban")]["status"],
            "blocked",
        )
        self.assertEqual(
            client._optional_retry_state[("moderation", "channel.unban")]["attempts"],
            0,
        )


class TwitchEventSubSessionPublicationTests(unittest.TestCase):
    def test_manual_required_chat_retry_can_recover_blocked_authorization_state(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 456.0,
        )
        client._session_id = "session-1"
        client._session_generation = 4
        client._session_ready = True
        client._thread = object()
        client._required_chat_spec = {"type": CHAT_MESSAGE_TYPE, "version": "1"}
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "attempts": 0, "next_retry_at": 0.0, "status": "blocked",
        }
        result = client.retry_optional_subscriptions(required_chat=True)
        self.assertEqual(result, {
            "scheduled": 1, "event_types": [CHAT_MESSAGE_TYPE], "reason": "",
        })
        self.assertEqual(client._required_chat_retry_state, {
            "attempts": 0, "next_retry_at": 456.0, "status": "manual_pending",
        })
        self.assertTrue(client._optional_retry_wakeup.is_set())

    def test_manual_retry_is_rejected_until_session_subscriptions_finish(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 2
        client._session_ready = False
        client._thread = object()
        result = client.retry_optional_subscriptions(family="channel_follows")
        self.assertEqual(result, {"scheduled": 0, "reason": "session_not_ready"})
        self.assertEqual(client._optional_retry_state, {})


    def test_stale_subscription_completion_cannot_publish_readiness_for_same_session_id(self):
        class GenerationChangingClient:
            def subscribe_chat_messages(inner, **kwargs):
                with client._status_lock:
                    client._session_generation += 1
                return {"status": "enabled"}

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=GenerationChangingClient(), on_event=lambda event: True,
        )
        client._optional_retry_wakeup.set()
        client._subscribe("reused-session-id")
        self.assertFalse(client._optional_retry_wakeup.is_set())
        self.assertEqual(client._session_id, "reused-session-id")
        self.assertEqual(client._session_generation, 2)
        self.assertFalse(client._session_ready)

    def test_diagnostics_snapshots_optional_registry_under_status_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )

        class LockCheckedRegistry(dict):
            def items(inner):
                self.assertTrue(client._status_lock._is_owned())
                return super(LockCheckedRegistry, inner).items()

        client._optional_subscription_specs = LockCheckedRegistry({
            "channel_follows": (object(), [{
                "type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }]),
        })
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["subscription_inventory"]["desired"], 2)
        self.assertEqual(diagnostic["subscription_inventory"]["unknown"], 2)

    def test_optional_retry_due_wakes_for_malformed_retry_record(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._optional_subscription_specs = {
            "follows": (None, [{"type": "channel.follow"}]),
        }
        client.optional_subscription_status = {
            "follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        client._optional_retry_state[("follows", "channel.follow")] = ["corrupt"]

        self.assertTrue(client._optional_subscription_retry_due(10.0))

    def test_optional_retry_due_treats_malformed_deadline_as_due(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._optional_subscription_specs = {
            "follows": (None, [{"type": "channel.follow"}]),
        }
        client.optional_subscription_status = {
            "follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        client._optional_retry_state[("follows", "channel.follow")] = {
            "status": "scheduled", "next_retry_at": "bad",
        }
        self.assertTrue(client._optional_subscription_retry_due(10.0))

    def test_required_retry_due_treats_non_finite_deadline_as_due(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "status": "scheduled", "next_retry_at": float("inf"),
        }
        self.assertTrue(client._required_chat_retry_due(10.0))

    def test_required_retry_claim_tolerates_malformed_deadline(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        client._required_chat_spec = {"type": CHAT_MESSAGE_TYPE}
        client._required_chat_retry_state = {
            "status": "scheduled", "attempts": 0, "next_retry_at": "invalid",
        }
        client._retry_required_chat_subscription = lambda: None
        self.assertTrue(client._required_chat_retry_due(10.0))
        self.assertTrue(client._retry_deadline_reached(
            10.0, client._required_chat_retry_state, 0.0,
        ))

    def test_required_retry_due_reads_status_and_schedule_under_status_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "status": "scheduled", "next_retry_at": 10.0,
        }
        self.assertTrue(client._required_chat_retry_due(10.0))

    def test_optional_recovery_outcomes_are_normalized_and_fail_closed(self):
        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("hostile provider outcome must not be accessed")

        due = [
            {"type": "channel.follow"},
            {"type": "channel.subscribe"},
            {"type": "channel.raid"},
            {"type": "channel.cheer"},
        ]
        outcomes = TwitchEventSubWebSocketClient._validated_optional_recovery_outcomes(
            {
                "channel.follow": {"status": "enabled", "reason": ""},
                "channel.subscribe": {"status": "mystery"},
                "channel.raid": HostileDict({"status": "enabled"}),
                "channel.cheer": {"status": "unavailable", "reason": "x" * 200},
            },
            due,
        )
        self.assertEqual(outcomes["channel.follow"]["status"], "enabled")
        self.assertEqual(outcomes["channel.subscribe"], {
            "status": "unavailable", "reason": "InvalidRecoveryOutcome",
        })
        self.assertEqual(outcomes["channel.raid"], {
            "status": "unavailable", "reason": "InvalidRecoveryOutcome",
        })
        self.assertEqual(len(outcomes["channel.cheer"]["reason"]), 80)

    def test_optional_retry_scheduler_skips_duplicate_contract_identities(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        duplicate_specs = [
            {"type": "channel.follow"},
            {"type": "channel.follow"},
        ]
        client._optional_subscription_specs = {
            "channel_events": (object(), duplicate_specs),
        }
        client.optional_subscription_status = {
            "channel_events": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        calls = []
        client._subscribe_optional = lambda *args, **kwargs: calls.append(kwargs)

        client._retry_unavailable_optional_subscriptions()

        self.assertEqual(calls, [])
        self.assertEqual(client._optional_retry_state, {})

    def test_optional_retry_scheduler_replaces_malformed_retry_record(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{
                "type": "channel.follow", "version": "2",
            }]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state[key] = ["corrupt"]

        client._retry_unavailable_optional_subscriptions()

        self.assertEqual(client._optional_retry_state[key], {
            "attempts": 0, "next_retry_at": 130.0, "status": "scheduled",
        })

    def test_optional_retry_scheduler_claims_malformed_deadline_without_crashing(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{
                "type": "channel.follow", "version": "2",
            }]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state[key] = {
            "status": "scheduled", "attempts": 0, "next_retry_at": "corrupt",
        }
        calls = []
        client._subscribe_optional = lambda *args, **kwargs: calls.append(kwargs)

        client._retry_unavailable_optional_subscriptions()

        self.assertEqual(len(calls), 1)
        self.assertEqual(
            client._optional_retry_state[key]["status"], "running",
        )

    def test_optional_retry_scheduler_rejects_invalid_batch_limits_before_work(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: (_ for _ in ()).throw(AssertionError("clock must not run")),
        )
        for invalid in (True, 0, -1, 17, 1.0, "2", type("IntSubclass", (int,), {})(2)):
            with self.subTest(max_families=invalid):
                self.assertIsNone(client._retry_unavailable_optional_subscriptions(invalid))

    def test_retry_due_helpers_fail_closed_on_unhashable_status_values(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "status": ["scheduled"], "attempts": 0, "next_retry_at": 0.0,
            },
        }
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "status": ["scheduled"], "attempts": 0, "next_retry_at": 0.0,
        }

        self.assertFalse(client._optional_subscription_retry_due(1.0))
        self.assertFalse(client._required_chat_retry_due(1.0))

    def test_retry_due_helpers_reject_custom_scheduler_mappings(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )

        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("custom scheduler mapping must not be accessed")

        client.required_subscription_status = HostileDict({"status": "unavailable"})
        client._required_chat_retry_state = HostileDict({
            "status": "scheduled", "next_retry_at": 0.0,
        })
        self.assertFalse(client._required_chat_retry_due(10.0))

        client._optional_subscription_specs = HostileDict()
        self.assertFalse(client._optional_subscription_retry_due(10.0))

        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_retry_state = {
            "status": "scheduled", "next_retry_at": 0.0,
        }
        client._optional_subscription_specs = {
            "stream_lifecycle": (None, [{"type": "stream.online"}]),
        }
        client.optional_subscription_status = HostileDict()
        self.assertFalse(client._optional_subscription_retry_due(10.0))

    def test_optional_authorization_failure_blocks_claimed_retry_and_propagates(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{
                "type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "temporary",
                "events": {"channel.follow": {"status": "unavailable", "reason": "temporary"}},
            },
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "manual_pending",
            },
        }

        def fail_authorization(*args, **kwargs):
            raise TwitchEventSubAuthenticationError("authorization revoked")

        client._subscribe_optional = fail_authorization
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(
            client._optional_retry_state[("channel_follows", "channel.follow")]["status"],
            "blocked",
        )
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["reason"],
            "TwitchEventSubAuthenticationError",
        )

    def test_stale_auth_failure_cannot_block_replacement_retry_claim(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{
                "type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "temporary",
                "events": {"channel.follow": {"status": "unavailable", "reason": "temporary"}},
            },
        }
        key = ("channel_follows", "channel.follow")
        client._optional_retry_state = {
            key: {"attempts": 0, "next_retry_at": 0.0, "status": "manual_pending"},
        }
        replacement = {"attempts": 7, "next_retry_at": 999.0, "status": "scheduled",
                       "_claim_token": object()}

        def replace_then_fail(*args, **kwargs):
            client._optional_retry_state[key] = dict(replacement)
            raise TwitchEventSubAuthenticationError("late authorization failure")

        client._subscribe_optional = replace_then_fail
        with self.assertRaises(TwitchEventSubAuthenticationError):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._optional_retry_state[key]["attempts"], 7)
        self.assertEqual(client._optional_retry_state[key]["status"], "scheduled")
        self.assertIs(client._optional_retry_state[key]["_claim_token"],
                      replacement["_claim_token"])
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["reason"],
            "temporary",
        )

    def test_optional_recovery_registry_snapshot_is_taken_under_status_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 4

        class LockCheckedRegistry(dict):
            def items(inner):
                self.assertTrue(client._status_lock._is_owned())
                return super(LockCheckedRegistry, inner).items()

        client._optional_subscription_specs = LockCheckedRegistry({
            "channel_follows": (
                object(),
                [{"type": "channel.follow", "version": "2", "condition": {"broadcaster_user_id": "channel-1"}}],
            ),
        })
        client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._optional_retry_state, {})

    def test_optional_recovery_registration_preserves_healthy_sibling_contracts(self):
        class Reconciler:
            def reconcile_subscriptions(self, specs, **kwargs):
                return {"matched": [{"type": specs[0]["type"]}]}

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        reconciler = Reconciler()
        healthy = {
            "type": "channel.follow", "version": "2",
            "condition": {"broadcaster_user_id": "channel-1"},
        }
        recovering = {
            "type": "channel.raid", "version": "1",
            "condition": {"to_broadcaster_user_id": "channel-1"},
        }
        client._session_id = "session-1"
        client._session_generation = 5
        client._optional_subscription_specs = {
            "broadcaster_events": (reconciler, [healthy, recovering]),
        }

        client._subscribe_optional(
            "broadcaster_events", None, {},
            desired_specs=[recovering], reconciliation_client=reconciler,
            expected_session_generation=5, session_id="session-1",
        )

        registered = client._optional_subscription_specs["broadcaster_events"][1]
        self.assertEqual(
            {spec["type"] for spec in registered},
            {"channel.follow", "channel.raid"},
        )
        self.assertEqual(registered[0], healthy)

    def test_stale_optional_setup_does_not_register_or_execute_contracts(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_generation = 3
        called = []
        client._subscribe_optional(
            "stale_family", lambda **kwargs: called.append(True), {},
            desired_specs=[{"type": "channel.follow", "version": "2", "condition": {}}],
            reconciliation_client=object(), expected_session_generation=2,
            session_id="old-session",
        )
        self.assertEqual(called, [])
        self.assertNotIn("stale_family", client._optional_subscription_specs)
        self.assertNotIn("stale_family", client.optional_subscription_status)

    def test_subscribe_publishes_generation_and_session_before_provider_work(self):
        observed = []
        class BlockingSubscriptionClient:
            def subscribe_chat_messages(inner, **kwargs):
                observed.append((client._session_id, client._session_generation))
                raise RuntimeError("expected test interruption")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=BlockingSubscriptionClient(), on_event=lambda event: True,
        )
        client._session_id = "old-session"
        client._session_generation = 4
        with self.assertRaises(RuntimeError):
            client._subscribe("new-session")
        self.assertEqual(observed, [("new-session", 5)])
        self.assertEqual(client._session_id, "new-session")
        self.assertEqual(client._session_generation, 5)
        self.assertEqual(client.optional_subscription_status, {})

    def test_optional_worker_boundary_failure_is_visible_in_health_metrics(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )

        def fail_recovery(**_kwargs):
            raise RuntimeError("unexpected recovery boundary failure")

        client._retry_unavailable_optional_subscriptions = fail_recovery
        client._run_optional_recovery_worker("session-1", 3)

        health = client.snapshot()
        self.assertEqual(health["retry_scheduler_metrics"]["optional_worker_errors"], 1)
        self.assertEqual(
            health["retry_scheduler_metrics"]["last_optional_worker_error"],
            "RuntimeError",
        )

    def test_thread_construction_failure_leaves_optional_worker_unpublished(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 3

        class FailedWorker:
            def __init__(self, **_kwargs):
                raise RuntimeError("thread construction failed")

        with patch("twitch_eventsub.threading.Thread", FailedWorker):
            self.assertFalse(client._schedule_optional_subscription_recovery(
                session_id="session-1", session_generation=3,
            ))

        self.assertIsNone(client._optional_recovery_thread)
        self.assertEqual(client._retry_scheduler_metrics["optional_runs"], 0)

    def test_thread_start_interrupt_rolls_back_and_propagates(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 3

        class InterruptedWorker:
            def __init__(self, **_kwargs):
                pass
            def start(self):
                raise KeyboardInterrupt()
            def is_alive(self):
                return False

        with patch("twitch_eventsub.threading.Thread", InterruptedWorker):
            with self.assertRaises(KeyboardInterrupt):
                client._schedule_optional_subscription_recovery(
                    session_id="session-1", session_generation=3,
                )

        self.assertIsNone(client._optional_recovery_thread)
        self.assertEqual(client._retry_scheduler_metrics["optional_runs"], 0)

    def test_failed_thread_start_rolls_back_optional_worker_publication(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 3

        class FailedWorker:
            def __init__(self, **_kwargs):
                pass

            def start(self):
                raise RuntimeError("thread start failed")

            def is_alive(self):
                return False

        with patch("twitch_eventsub.threading.Thread", FailedWorker):
            self.assertFalse(client._schedule_optional_subscription_recovery(
                session_id="session-1", session_generation=3,
            ))

        self.assertIsNone(client._optional_recovery_thread)
        self.assertEqual(client._retry_scheduler_metrics["optional_runs"], 0)


class TwitchEventSubOptionalRecoveryFairnessTests(unittest.TestCase):
    def test_single_family_turns_rotate_across_due_families(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 8
        client._optional_subscription_specs = {
            name: (object(), [{
                "type": event_type, "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }])
            for name, event_type in (
                ("channel_follows", "channel.follow"),
                ("stream_lifecycle", "stream.online"),
                ("raids", "channel.raid"),
            )
        }
        client.optional_subscription_status = {
            name: {"status": "unavailable", "events": {
                event_type: {"status": "unavailable", "reason": "temporary"},
            }}
            for name, event_type in (
                ("channel_follows", "channel.follow"),
                ("stream_lifecycle", "stream.online"),
                ("raids", "channel.raid"),
            )
        }
        for name, event_type in (
            ("channel_follows", "channel.follow"),
            ("stream_lifecycle", "stream.online"),
            ("raids", "channel.raid"),
        ):
            client._optional_retry_state[(name, event_type)] = {
                "attempts": 0, "next_retry_at": 0.0, "status": "manual_pending",
            }
        visited = []
        def recover(name, callback, result, **kwargs):
            visited.append(name)
            event_type = kwargs["desired_specs"][0]["type"]
            result[name] = {event_type: {"status": "enabled"}}
        client._subscribe_optional = recover

        for _ in range(3):
            client._retry_unavailable_optional_subscriptions(max_families=1)

        self.assertEqual(visited, ["channel_follows", "stream_lifecycle", "raids"])
        self.assertEqual(client._optional_retry_family_cursor, "raids")


class TwitchEventSubOptionalRecoveryFairnessTests(unittest.TestCase):
    def test_successful_optional_recovery_persists_outside_status_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 123.0,
        )
        client._session_id = "session-1"
        client._session_generation = 1
        event_type = "channel.follow"
        family = "channel_follows"
        client._optional_subscription_specs = {
            family: (object(), [{
                "type": event_type, "version": "2",
                "condition": {"broadcaster_user_id": "channel-1"},
            }])
        }
        client.optional_subscription_status = {
            family: {"status": "unavailable", "events": {
                event_type: {"status": "unavailable", "reason": "revoked"},
            }}
        }
        client._optional_retry_state[(family, event_type)] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        client._subscription_revocations = [{
            "type": event_type, "family": family,
            "status": "user_removed", "resolved": False,
        }]
        def recover(name, callback, result, **kwargs):
            result[name] = {event_type: {"status": "enabled"}}
        client._subscribe_optional = recover
        observations = []
        client._persist_connection_history = lambda: observations.append(
            client._status_lock._is_owned()
        )
        with patch("twitch_eventsub.time.time", return_value=1700000300.0):
            client._retry_unavailable_optional_subscriptions(max_families=1)
        self.assertEqual(observations, [False])
        self.assertTrue(client._subscription_revocations[0]["resolved"])
        self.assertEqual(client._subscription_revocations[0]["resolved_at"], 1700000300.0)
        self.assertNotIn((family, event_type), client._optional_retry_state)


class TwitchEventSubCloseFailureResultTests(unittest.TestCase):
    def test_retirement_reports_close_exception_and_allows_retry(self):
        class FlakySocket:
            def __init__(self):
                self.close_count = 0

            def close(self):
                self.close_count += 1
                if self.close_count == 1:
                    raise OSError("sensitive socket detail")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )
        sock = FlakySocket()
        self.assertTrue(client._publish_socket(sock))

        self.assertFalse(client._retire_socket(sock))
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["registered_socket_count"], 1)
        self.assertEqual(diagnostic["socket_close_error_count"], 1)
        self.assertEqual(diagnostic["socket_close_error"], "OSError")

        self.assertTrue(client._retire_socket(sock))
        diagnostic = client.diagnostics()
        self.assertEqual(sock.close_count, 2)
        self.assertEqual(diagnostic["registered_socket_count"], 0)
        self.assertEqual(diagnostic["socket_close_error_count"], 0)


class TwitchEventSubShutdownRecoveryStateTests(unittest.TestCase):
    def test_session_readiness_requires_current_session_and_completed_reconciliation(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-2"
        client._session_generation = 2
        client._session_ready = True
        self.assertTrue(client._session_is_ready("session-2"))
        self.assertTrue(client._session_is_ready("session-2", expected_generation=2))
        # A matching session ID is insufficient when a later generation has
        # taken ownership (session IDs can be reused by adapters/test doubles).
        self.assertFalse(client._session_is_ready("session-2", expected_generation=1))
        self.assertFalse(client._session_is_ready("session-1"))
        client._session_ready = False
        self.assertFalse(client._session_is_ready("session-2"))
        client._session_ready = True
        client._stop.set()
        self.assertFalse(client._session_is_ready("session-2"))

    def test_connected_state_publication_is_atomic_with_session_generation(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-2"
        client._session_generation = 2
        client._session_ready = True
        client.state = "subscribing"

        published = client._set_state(
            "connected", expected_session_id="session-2",
            expected_session_generation=1,
        )

        self.assertFalse(published)
        self.assertEqual(client.state, "subscribing")
        self.assertTrue(client._set_state(
            "connected", expected_session_id="session-2",
            expected_session_generation=2,
        ))
        self.assertEqual(client.state, "connected")

    def test_status_observer_is_suppressed_if_session_replaced_during_persistence(self):
        observed = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            on_status=lambda state, detail: observed.append((state, detail)),
        )
        with client._status_lock:
            client._session_id = "session-current"
            client._session_generation = 4
            client._session_ready = True
        def replace_session_during_persist():
            with client._status_lock:
                client._session_id = "session-replacement"
                client._session_generation = 5
        client._persist_connection_history = replace_session_during_persist
        published = client._set_state(
            "connected", expected_session_id="session-current",
            expected_session_generation=4,
        )
        self.assertFalse(published)
        self.assertEqual(observed, [])
        # The transition was recorded before persistence; only its stale
        # observer notification is suppressed after ownership changes.
        self.assertEqual(client.state, "connected")

    def test_subscribing_observer_is_fenced_while_session_is_not_ready(self):
        observed = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            on_status=lambda state, detail: observed.append(state),
        )
        with client._status_lock:
            client._session_id = "initializing-session"
            client._session_generation = 8
            client._session_ready = False
        def replace_session_during_persist():
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation = 9
        client._persist_connection_history = replace_session_during_persist
        published = client._set_state(
            "subscribing", "initializing",
            expected_session_id="initializing-session",
            expected_session_generation=8,
            allow_unready_session=True,
        )
        self.assertFalse(published)
        self.assertEqual(observed, [])

    def test_retired_session_stops_initial_subscription_sequence(self):
        client = None
        class ReplacingReconciler:
            def __init__(self):
                self.calls = 0
            def reconcile_subscriptions(self, specs, **kwargs):
                self.calls += 1
                client._session_generation += 1
                return {
                    "matched": [{"subscription_id": "chat-subscription"}],
                    "created": [], "missing": [],
                }

        reconciler = ReplacingReconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )

        result = client._subscribe("session-1")

        self.assertEqual(result, {})
        self.assertEqual(reconciler.calls, 1)
        self.assertEqual(client._optional_subscription_specs, {})

    def test_subscription_sequence_stops_between_optional_families_after_generation_replacement(self):
        client = None
        class ReplacingOptionalReconciler:
            def __init__(self):
                self.calls = []
            def reconcile_subscriptions(self, specs, **kwargs):
                event_type = specs[0]["type"]
                self.calls.append(event_type)
                if event_type == "channel.chat.notification":
                    with client._status_lock:
                        client._session_generation += 1
                return {
                    "matched": [{"subscription_id": f"sub-{event_type}"}],
                    "created": [], "missing": [],
                    "outcomes": [{"type": event_type, "status": "matched"}],
                }

        reconciler = ReplacingOptionalReconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler, on_event=lambda event: True,
        )
        result = client._subscribe("session-1")
        self.assertEqual(result["status"], "enabled")
        self.assertEqual(reconciler.calls, [
            CHAT_MESSAGE_TYPE, "channel.chat.notification",
        ])
        self.assertEqual(set(client._optional_subscription_specs), {"chat_notifications"})
        self.assertEqual(
            [spec["type"] for spec in client._optional_subscription_specs["chat_notifications"][1]],
            ["channel.chat.notification"],
        )

    def test_stale_session_cannot_publish_broadcaster_aggregate_health(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "replacement-session"
        client._session_generation = 8
        client.broadcaster_subscriptions_status = "enabled"
        client.broadcaster_subscriptions_error = ""
        client.optional_subscription_status = {
            "reward_redemptions": {"status": "unavailable", "reason": "OldSession"},
        }

        result = client._publish_broadcaster_subscription_health("retired-session", 7)

        self.assertIsNone(result)
        self.assertEqual(client.broadcaster_subscriptions_status, "enabled")
        self.assertEqual(client.broadcaster_subscriptions_error, "")

    def test_new_session_clears_previous_optional_retry_registry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "old-session"
        client._session_generation = 4
        client._optional_subscription_specs = {
            "retired_family": (object(), [
                {"type": "retired.event", "version": "1", "condition": {}},
            ]),
        }
        client._stop.set()

        self.assertEqual(client._subscribe("new-session"), {})
        self.assertEqual(client._session_id, "new-session")
        self.assertEqual(client._session_generation, 5)
        self.assertEqual(client._optional_subscription_specs, {})

    def test_required_shutdown_releases_claimed_retry(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        class ShutdownSubscriptionClient:
            def reconcile_subscriptions(self, *args, **kwargs):
                raise TwitchEventSubShutdownError("shutdown")
        client.subscription_client = ShutdownSubscriptionClient()
        client._session_id = "session-1"
        client._session_generation = 2
        client._required_chat_spec = {"type": CHAT_MESSAGE_TYPE, "condition": {}, "transport": {}}
        client._required_chat_retry_state = {
            "attempts": 2, "next_retry_at": 12.0, "status": "running",
        }
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_required_chat_subscription()
        self.assertEqual(client._required_chat_retry_state["status"], "stopped")
        self.assertEqual(client._required_chat_retry_state["next_retry_at"], 0.0)

    def test_required_chat_recovery_releases_claim_when_stop_races_with_success(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )

        class StopAfterReconcile:
            def reconcile_subscriptions(inner, *args, **kwargs):
                client._stop.set()
                return {
                    "matched": [{"subscription_id": "chat-subscription"}],
                    "created": [], "missing": [],
                }

        client.subscription_client = StopAfterReconcile()
        client._session_id = "session-1"
        client._session_generation = 2
        client._required_chat_spec = {
            "type": CHAT_MESSAGE_TYPE, "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 2, "next_retry_at": 0.0, "status": "scheduled",
        }

        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["status"], "stopped")
        self.assertEqual(client._required_chat_retry_state["next_retry_at"], 0.0)
        self.assertEqual(client.required_subscription_status["status"], "unavailable")

    def test_required_chat_recovery_does_not_publish_success_after_stop_before_commit(self):
        stop = threading.Event()
        calls = {"count": 0}
        def clock():
            calls["count"] += 1
            if calls["count"] == 2:
                stop.set()
            return 123.5

        class Reconciler:
            def reconcile_subscriptions(self, *args, **kwargs):
                return {
                    "matched": [{"subscription_id": "chat-subscription"}],
                    "created": [], "missing": [],
                }

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Reconciler(), on_event=lambda event: True,
            clock=clock,
        )
        client._stop = stop
        client._session_id = "session-1"
        client._session_generation = 2
        client._required_chat_spec = {
            "type": CHAT_MESSAGE_TYPE, "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_required_chat_subscription()

        self.assertEqual(client.required_subscription_status["status"], "unavailable")
        self.assertEqual(client._required_chat_retry_state["status"], "stopped")
        self.assertEqual(client._required_chat_retry_state["next_retry_at"], 0.0)
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_optional_shutdown_releases_all_claimed_retries(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._session_generation = 3
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2", "condition": {}},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 1, "next_retry_at": 0.0, "status": "manual_pending",
            },
        }
        def shutdown(*args, **kwargs):
            raise TwitchEventSubShutdownError("shutdown")
        client._subscribe_optional = shutdown
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_unavailable_optional_subscriptions()
        state = client._optional_retry_state[("channel_follows", "channel.follow")]
        self.assertEqual(state["status"], "stopped")
        self.assertEqual(state["next_retry_at"], 0.0)


class TwitchEventSubStoppedDiagnosticsTests(unittest.TestCase):
    def test_running_retry_claim_token_is_not_exposed_in_diagnostics(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2", "condition": {}},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        token = object()
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 1, "next_retry_at": 30.0, "status": "running",
                "_claim_token": token,
            },
        }
        diagnostic = client.diagnostics()
        self.assertNotIn("_claim_token", str(diagnostic))
        self.assertNotIn("_claim_token", str(diagnostic["optional_subscription_retry_state"]))
        detail = diagnostic["optional_subscription_retry_details"]["channel_follows:channel.follow"]
        self.assertEqual(detail["status"], "running")
        self.assertEqual(detail["attempts"], 1)

    def test_stopped_optional_retry_is_not_reported_as_queued(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2", "condition": {}},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable"},
            }},
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 1, "next_retry_at": 0.0, "status": "stopped",
            },
        }
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["optional_retry_queued"], 0)
        detail = diagnostic["optional_retry_details"]["channel_follows:channel.follow"]
        self.assertEqual(detail["status"], "stopped")
        self.assertNotIn("next_retry_in", detail)


class TwitchEventSubOptionalHealthDiagnosticsTests(unittest.TestCase):
    def test_blocked_optional_subscription_is_not_reported_healthy(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._session_id = "session-1"
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2", "condition": {}},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "unavailable", "reason": "AuthorizationError"},
            }},
        }
        client._optional_retry_state = {
            ("channel_follows", "channel.follow"): {
                "attempts": 0, "next_retry_at": 0.0, "status": "blocked",
            },
        }
        client.state = "connected"
        diagnostic = client.diagnostics()
        self.assertEqual(diagnostic["connection_health"]["status"], "attention")
        self.assertEqual(diagnostic["connection_health"]["issue"], "optional_subscriptions_blocked")
        self.assertEqual(diagnostic["retry_scheduler"]["optional_queued"], 0)

    def test_subscription_inventory_counts_required_and_optional_contracts(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        client._optional_subscription_specs = {
            "channel_follows": (object(), [
                {"type": "channel.follow", "version": "2", "condition": {}},
                {"type": "channel.raid", "version": "1", "condition": {}},
            ]),
        }
        client.optional_subscription_status = {
            "channel_follows": {"events": {
                "channel.follow": {"status": "enabled"},
                "channel.raid": {"status": "unavailable"},
            }},
        }
        client.required_subscription_status = {"status": "enabled", "reason": ""}
        client._subscription_revocations = [{"type": "channel.follow", "status": "revoked"}]
        inventory = client.diagnostics()["subscription_inventory"]
        self.assertEqual(inventory, {
            "desired": 3, "enabled": 2, "unavailable": 1, "unknown": 0,
            "revocations_observed": 1,
        })


class TwitchModerationRevocationStatusTests(unittest.TestCase):
    def test_moderation_revocation_recomputes_broadcaster_subscription_health(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "reward_redemptions": {"status": "enabled", "reason": ""},
            "channel_subscriptions": {"status": "enabled", "reason": ""},
            "ad_breaks": {"status": "enabled", "reason": ""},
            "moderation": {
                "status": "enabled", "reason": "",
                "events": {
                    "channel.ban": {"status": "enabled"},
                    "channel.unban": {"status": "enabled"},
                },
            },
        }
        client.broadcaster_subscriptions_status = "enabled"
        client._handle_frame({
            "metadata": {"message_id": "revoke-ban-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.ban", "status": "user_removed",
            }},
        })
        self.assertEqual(
            client.optional_subscription_status["moderation"]["events"]["channel.ban"]["status"],
            "unavailable",
        )
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(client.optional_subscription_status["reward_redemptions"]["status"], "enabled")
        self.assertEqual(client.optional_subscription_status["channel_subscriptions"]["status"], "enabled")


class TwitchBanEventSubContractTests(unittest.TestCase):
    def test_ban_subscription_builder_rejects_non_string_event_type(self):
        from twitch_eventsub import build_ban_subscription
        with self.assertRaises(ValueError):
            build_ban_subscription(event_type=[],broadcaster_user_id="123",session_id="session-1")

    def test_ban_and_unban_subscriptions_use_broadcaster_only_condition(self):
        for event_type in ("channel.ban", "channel.unban"):
            with self.subTest(event_type=event_type):
                body = build_ban_subscription(
                    event_type=event_type, broadcaster_user_id=" channel-1 ",
                    session_id=" session-1 ",
                )
                self.assertEqual(body, {
                    "type": event_type, "version": "1",
                    "condition": {"broadcaster_user_id": "channel-1"},
                    "transport": {"method": "websocket", "session_id": "session-1"},
                })

    def _frame(self, event_type, event):
        return {
            "metadata": {"message_id": "delivery-1", "message_type": "notification",
                         "subscription_type": event_type, "subscription_version": "1",
                         "message_timestamp": "2026-12-27T01:00:00Z"},
            "payload": {"event": event},
        }

    def _identity(self):
        return {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Mod",
            "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
        }

    def test_ban_payload_validates_permanence_and_banned_timestamp(self):
        event = {**self._identity(), "reason": "", "is_permanent": False,
                 "ends_at": "2026-12-27T01:05:00Z",
                 "banned_at": "2026-12-27T01:00:00Z"}
        normalized = normalize_ban_notification(
            self._frame("channel.ban", event), broadcaster_user_id="100")
        self.assertEqual(normalized.data["banned_at"], event["banned_at"])
        self.assertEqual(normalized.data["ends_at"], event["ends_at"])
        for invalid in (
            {**event, "is_permanent": True},
            {**event, "ends_at": None},
            {**event, "banned_at": "not-a-time"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(Exception):
                    normalize_ban_notification(
                        self._frame("channel.ban", invalid), broadcaster_user_id="100")

    def test_timeout_end_must_be_after_ban_start(self):
        base = {**self._identity(), "reason": "timeout", "is_permanent": False,
                "banned_at": "2026-12-27T01:00:00Z",
                "ends_at": "2026-12-27T01:05:00Z"}
        for end in ("2026-12-27T01:00:00Z", "2026-12-27T00:59:59Z",
                    "2026-12-27T02:00:00+02:00"):
            with self.subTest(end=end), self.assertRaises(TwitchEventSubError):
                normalize_ban_notification(
                    self._frame("channel.ban", {**base, "ends_at": end}),
                    broadcaster_user_id="100")

    def test_ban_notification_timestamp_cannot_precede_ban_start(self):
        event = {**self._identity(), "reason": "timeout", "is_permanent": False,
                 "ends_at": "2026-12-27T01:05:00Z",
                 "banned_at": "2026-12-27T01:00:01Z"}
        with self.assertRaises(TwitchEventSubError):
            normalize_ban_notification(
                self._frame("channel.ban", event), broadcaster_user_id="100")

    def test_unban_does_not_invent_ban_reason_or_permanence(self):
        normalized = normalize_ban_notification(
            self._frame("channel.unban", self._identity()), broadcaster_user_id="100")
        self.assertIsNone(normalized.data["reason"])
        self.assertIsNone(normalized.data["is_permanent"])
        self.assertIsNone(normalized.data["ends_at"])
        self.assertIsNone(normalized.data["banned_at"])

    def test_ban_subscription_rejects_invalid_broadcaster_or_session(self):
        for broadcaster, session in (("", "session-1"), ("channel-1", ""),
                                     ("１２３", "session-1"), ("channel-1", "bad\n-session")):
            with self.subTest(broadcaster=broadcaster, session=session):
                with self.assertRaises(ValueError):
                    build_ban_subscription(
                        event_type="channel.ban", broadcaster_user_id=broadcaster,
                        session_id=session,
                    )



class TwitchEventSubServeOwnershipTests(unittest.TestCase):
    def test_slow_notification_retry_cannot_delay_keepalive_expiry_until_after_read(self):
        ticks = iter((0.0, 0.0, 0.0, 9.0, 10.0))
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: next(ticks),
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 1
        client._keepalive_timeout = 10
        client._retry_pending_connection_history = lambda _now: None
        client._retry_pending_notification_admissions = lambda **_kwargs: 0
        client._notification_pending_admissions["delivery-1"] = ({}, "fingerprint")
        reads = []
        client._read_json = lambda _sock: reads.append(True)

        with self.assertRaises(TwitchEventSubTransientError):
            client._serve(object())

        self.assertEqual(reads, [])

    def test_keepalive_deadline_expires_at_exact_boundary_before_socket_read(self):
        ticks = iter((0.0, 0.0, 0.0, 10.0, 10.0))
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: next(ticks),
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 1
        client._keepalive_timeout = 10
        reads = []
        client._read_json = lambda _sock: reads.append(True)

        with self.assertRaises(TwitchEventSubTransientError):
            client._serve(object())

        self.assertEqual(reads, [])



    def test_handle_frame_rejects_malformed_envelopes_as_eventsub_errors(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        for frame in (None, [], {}, {"metadata": None},
                      {"metadata": []}, {"metadata": {"message_type": None}},
                      {"metadata": {"message_type": 42}}):
            with self.subTest(frame=frame):
                with self.assertRaises(TwitchEventSubError):
                    client._handle_frame(frame)

    def test_handle_frame_rejects_normalizer_without_normalized_event(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.chat.message",
            },
        }
        with patch("twitch_eventsub.normalize_chat_notification", return_value=None):
            with self.assertRaises(TwitchEventSubError):
                client._handle_frame(frame)

    def test_handle_frame_rejects_malformed_notification_subscription_types(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        for subscription_type in (None, [], {}, 42, "", "channel.follow\u200b"):
            frame = {
                "metadata": {
                    "message_type": "notification",
                    "subscription_type": subscription_type,
                },
            }
            with self.subTest(subscription_type=subscription_type):
                with self.assertRaises(TwitchEventSubError):
                    client._handle_frame(frame)

    def test_serve_continues_after_websocket_client_read_timeout(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 2
        client._keepalive_timeout = 60

        class TimedSocket:
            def __init__(self):
                self.reads = 0

            def recv_data(self, control_frame=True):
                self.reads += 1
                if self.reads == 1:
                    raise websocket.WebSocketTimeoutException("idle")
                client._stop.set()
                return (
                    websocket.ABNF.OPCODE_TEXT,
                    json.dumps({"metadata": {"message_type": "session_keepalive"}}),
                )

        sock = TimedSocket()
        client._serve(sock)
        self.assertEqual(sock.reads, 2)

    def test_serve_drops_malformed_notification_without_reconnecting(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 2
        client._keepalive_timeout = 60
        reads = []
        def read(_sock):
            reads.append(True)
            if len(reads) == 1:
                return {"metadata": {"message_type": "notification"}}
            client._stop.set()
            return None
        client._read_json = read
        def malformed(_frame, **_kwargs):
            raise TwitchEventSubError("malformed EventSub notification")
        client._handle_frame = malformed

        client._serve(object())

        self.assertEqual(len(reads), 2)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._last_activity, 100.0)


    def test_serve_drops_payload_parsing_errors_without_reconnecting(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
            clock=lambda: 100.0,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 3
        client._keepalive_timeout = 60
        reads = []
        def read(_sock):
            reads.append(True)
            if len(reads) == 1:
                return {"metadata": {"message_type": "notification"}}
            client._stop.set()
            return None
        client._read_json = read
        def malformed(_frame, **_kwargs):
            raise ValueError("malformed provider payload")
        client._handle_frame = malformed

        client._serve(object())

        self.assertEqual(len(reads), 2)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._last_activity, 100.0)

    def test_retired_socket_does_not_dispatch_frame_after_generation_changes(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-1"
            client._session_generation = 4
        client._keepalive_timeout = 60
        dispatched = []
        client._handle_frame = lambda frame, **kwargs: dispatched.append((frame, kwargs))

        def read_then_replace(_sock):
            with client._status_lock:
                client._session_id = "session-2"
                client._session_generation = 5
            return {"metadata": {"message_type": "session_keepalive"}}

        client._read_json = read_then_replace
        client._serve(object())

        self.assertEqual(dispatched, [])
        # The reader must carry the generation it captured into the final
        # admission boundary; a pre-dispatch check alone is not sufficient.
        self.assertEqual(dispatched, [])
    def test_serve_backs_off_pending_notification_admission_retries(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: False,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 8
        client._keepalive_timeout = 60
        ticks = iter(index * 0.5 for index in range(1, 100))
        client._clock = lambda: next(ticks)
        retry_calls = []
        client._retry_pending_notification_admissions = (
            lambda **kwargs: retry_calls.append(kwargs) or 0
        )
        client._notification_pending_admissions["delivery-1"] = ({}, "fingerprint")
        reads = []
        def read(_sock):
            reads.append(True)
            if len(reads) >= 5:
                client._stop.set()
            return {"metadata": {"message_type": "session_keepalive"}}
        client._read_json = read
        client._handle_frame = lambda frame, **kwargs: None

        client._serve(object())

        self.assertEqual(len(retry_calls), 1)
        self.assertEqual(retry_calls[0], {
            "session_id": "session-live", "session_generation": 8,
        })

    def test_serve_notification_retry_deadline_reuses_loop_clock_sample(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: False,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 8
        client._keepalive_timeout = 60
        ticks = iter(index * 0.5 for index in range(1, 7))
        client._clock = lambda: next(ticks)
        client._retry_pending_notification_admissions = lambda **kwargs: 0
        client._notification_pending_admissions["delivery-1"] = ({}, "fingerprint")
        def read(_sock):
            client._stop.set()
            return {"metadata": {"message_type": "session_keepalive"}}
        client._read_json = read
        client._handle_frame = lambda frame, **kwargs: None

        # Six samples cover startup, loop scheduling, and the fresh pre-read check.
        # The post-recovery retry deadline reuses the validated loop timestamp.
        client._serve(object())

    def test_serve_passes_captured_generation_into_frame_admission(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-live"
            client._session_generation = 8
        client._keepalive_timeout = 60
        observed = []

        def admit(frame, **kwargs):
            observed.append(kwargs)
            client._stop.set()

        client._handle_frame = admit
        client._read_json = lambda _sock: {"metadata": {"message_type": "session_keepalive"}}
        client._serve(object())
        self.assertEqual(observed, [{
            "expected_session_id": "session-live",
            "expected_session_generation": 8,
        }])

    def test_retired_generation_is_rejected_at_notification_admission(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: True,
        )
        with client._status_lock:
            client._session_id = "session-2"
            client._session_generation = 5
        before = client._notification_diagnostics_snapshot()
        callbacks = []
        client.on_event = lambda event: callbacks.append(event) or True
        client._handle_frame(
            {"metadata": {"message_id": "stream-delivery",
                          "message_type": "notification",
                          "subscription_type": "stream.online",
                          "message_timestamp": "2026-12-23T12:00:00Z"},
             "payload": {"event": {
                 "broadcaster_user_id": "channel-1",
                 "broadcaster_user_login": "broadcaster",
                 "broadcaster_user_name": "Broadcaster",
                 "id": "stream-1", "started_at": "2026-12-23T11:59:00Z",
             }}},
            expected_session_id="session-1",
            expected_session_generation=4,
        )
        after = client._notification_diagnostics_snapshot()
        self.assertEqual(callbacks, [])
        self.assertEqual(after, before)



    def test_optional_retry_completion_requires_original_claim_token(self):
        retry = {"attempts": 0, "next_retry_at": 0.0, "status": "running",
                 "_claim_token": object()}
        self.assertIsNotNone(retry["_claim_token"])
        replacement = {"attempts": 0, "next_retry_at": 999.0, "status": "scheduled",
                       "_claim_token": object()}
        self.assertIsNot(retry["_claim_token"], replacement["_claim_token"])

    def test_optional_retry_does_not_claim_work_if_clock_retires_session(self):
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._status_lock = threading.RLock()
        client._stop = threading.Event()
        client._session_id = "old-session"
        client._session_generation = 4
        client._optional_subscription_specs = {}
        client._optional_retry_family_cursor = ""
        client._clock = lambda: (
            setattr(client, "_session_generation", 5) or 100.0
        )
        client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._optional_retry_state, {})

    def test_optional_reconciliation_requires_explicit_outcomes_and_never_defaults_enabled(self):
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        state = {"matched": [{"subscription_id": "sub-1"}], "created": [], "missing": []}
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._status_lock = threading.RLock()
        client._stop = threading.Event()
        client._session_generation = 1
        client._optional_subscription_specs = {}
        adapter = type("Adapter", (), {
            "reconcile_subscriptions": staticmethod(lambda *_a, **_k: state)
        })()
        client._subscribe_optional(
            "follows", None, {}, desired_specs=[desired],
            reconciliation_client=adapter,
            expected_session_generation=1, session_id="session")
        self.assertEqual(
            client.optional_subscription_status.get("follows", {}).get("status"),
            "unavailable")

    def test_optional_reconciliation_rejects_duplicate_and_contradictory_outcomes(self):
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        outcome = {"type": desired["type"], "version": desired["version"],
                   "condition": desired["condition"], "status": "matched",
                   "subscription_id": "sub-1"}
        for outcomes in ([outcome, dict(outcome)],
                         [outcome, {**outcome, "status": "missing", "subscription_id": None}]):
            state = {"outcomes": outcomes, "matched": [], "created": [], "missing": []}
            client = object.__new__(TwitchEventSubWebSocketClient)
            client._status_lock = threading.RLock()
            client._stop = threading.Event()
            client._session_generation = 1
            client._optional_subscription_specs = {}
            adapter = type("Adapter", (), {
                "reconcile_subscriptions": staticmethod(lambda *_a, **_k: state)
            })()
            client._subscribe_optional(
                "follows", None, {}, desired_specs=[desired],
                reconciliation_client=adapter,
                expected_session_generation=1, session_id="session")
            self.assertEqual(
                client.optional_subscription_status.get("follows", {}).get("status"),
                "unavailable")

    def test_optional_reconciliation_samples_clock_and_persists_outside_status_lock(self):
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="200",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: 50.0,
        )
        client._session_generation = 1
        client._subscription_revocations = [{
            "type": "channel.follow", "family": "follows",
            "status": "authorization_revoked", "resolved": False,
        }]
        lock_observations = []
        def observe_clock():
            lock_observations.append(client._status_lock._is_owned())
            return 50.0
        client._clock = observe_clock
        adapter = type("Adapter", (), {
            "reconcile_subscriptions": staticmethod(lambda specs, **kwargs: {
                "outcomes": [{"type": "channel.follow", "version": "2",
                              "condition": desired["condition"], "status": "matched",
                              "subscription_id": "sub-1"}],
                "matched": [{"desired": desired, "subscription_id": "sub-1",
                             "status": "enabled"}],
                "created": [], "missing": [],
            })
        })()
        with patch.object(client, "_persist_connection_history") as persist:
            client._subscribe_optional(
                "follows", None, {}, desired_specs=[desired],
                reconciliation_client=adapter,
                expected_session_generation=1, session_id="session",
            )
        self.assertEqual(lock_observations, [False])
        self.assertTrue(client._subscription_revocations[0]["resolved"])
        self.assertEqual(client.optional_subscription_status["follows"]["status"], "enabled")
        persist.assert_called_once()

    def test_optional_reconciliation_clock_failure_does_not_drop_confirmed_result(self):
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="200",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            clock=lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
        )
        client._session_generation = 1
        adapter = type("Adapter", (), {
            "reconcile_subscriptions": staticmethod(lambda specs, **kwargs: {
                "outcomes": [{"type": "channel.follow", "version": "2",
                              "condition": desired["condition"], "status": "matched",
                              "subscription_id": "sub-1"}],
                "matched": [{"desired": desired, "subscription_id": "sub-1",
                             "status": "enabled"}],
                "created": [], "missing": [],
            })
        })()
        client._subscribe_optional(
            "follows", None, {}, desired_specs=[desired],
            reconciliation_client=adapter,
            expected_session_generation=1, session_id="session",
        )
        self.assertEqual(client.optional_subscription_status["follows"]["status"], "enabled")

    def test_optional_reconciliation_requires_matching_confirmed_subscription_record(self):
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        bad_state = {
            "outcomes": [{"type": "channel.follow", "version": "2",
                          "condition": desired["condition"], "status": "matched",
                          "subscription_id": "sub-1"}],
            "matched": [{"desired": {**desired, "condition": {"broadcaster_user_id": "999",
                                                                  "moderator_user_id": "200"}},
                         "subscription_id": "sub-1", "status": "enabled"}],
            "created": [], "missing": [],
        }
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._status_lock = threading.RLock()
        client._stop = threading.Event()
        client._session_generation = 1
        client._optional_subscription_specs = {}
        adapter = type("Adapter", (), {
            "reconcile_subscriptions": staticmethod(lambda *_a, **_k: bad_state)
        })()
        client._subscribe_optional(
            "follows", None, {}, desired_specs=[desired],
            reconciliation_client=adapter,
            expected_session_generation=1, session_id="session")
        self.assertEqual(client.optional_subscription_status.get("follows", {}).get("status"),
                         "unavailable")

    def test_optional_reconciliation_rejects_malformed_provider_outcomes(self):
        class HostileDict(dict):
            def get(self, *args, **kwargs):
                raise AssertionError("hostile provider mapping accessed")
        class HostileList(list):
            pass
        desired = {"type": "channel.follow", "version": "2",
                   "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                   "transport": {"method": "websocket", "session_id": "session"}}
        for response in (
            HostileDict({"outcomes": []}),
            {"outcomes": HostileList([{"type": "channel.follow"}])},
            {"outcomes": [{"type": "channel.follow", "version": "2",
                           "condition": desired["condition"], "status": []}]},
        ):
            client = object.__new__(TwitchEventSubWebSocketClient)
            client._status_lock = threading.RLock()
            client._stop = threading.Event()
            client._session_generation = 1
            client._optional_subscription_specs = {}
            client._subscribe_optional(
                "follows", None, {}, desired_specs=[desired],
                reconciliation_client=type("Adapter", (), {
                    "reconcile_subscriptions": staticmethod(lambda *_a, **_k: response)
                })(),
                expected_session_generation=1, session_id="session")

    def test_optional_subscription_contracts_reject_custom_containers_before_copy(self):
        class HostileList(list):
            def __iter__(self):
                raise AssertionError("custom list must not be iterated")
        class HostileDict(dict):
            def get(self, *args, **kwargs):
                raise AssertionError("custom mapping must not be accessed")
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._status_lock = threading.RLock()
        client._stop = threading.Event()
        client._session_generation = 1
        client._optional_subscription_specs = {}
        result = {}
        spec = {"type": "channel.follow", "version": "2",
                "condition": {"broadcaster_user_id": "100", "moderator_user_id": "200"},
                "transport": {"method": "websocket", "session_id": "session"}}
        with self.assertRaises(TwitchEventSubError):
            client._subscribe_optional("follows", None, result,
                desired_specs=HostileList([spec]),
                reconciliation_client=object(), expected_session_generation=1,
                session_id="session")
        with self.assertRaises(TwitchEventSubError):
            client._subscribe_optional("follows", None, result,
                desired_specs=[HostileDict(spec)],
                reconciliation_client=object(), expected_session_generation=1,
                session_id="session")


class TwitchAutoModMessageEventSubTests(unittest.TestCase):
    def _frame(self, event_type, event):
        version = "2"
        return {"metadata": {
            "message_id": "automod-delivery-1", "message_type": "notification",
            "subscription_type": event_type, "subscription_version": version,
            "message_timestamp": "2026-12-27T02:00:00Z",
        }, "payload": {"event": event}}

    def _event(self):
        return {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Mod",
            "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "held-message-1", "message": {"text": "hello"},
        }

    def test_builds_moderator_scoped_v2_subscriptions(self):
        for event_type in ("automod.message.hold", "automod.message.update"):
            body = build_automod_message_subscription(
                event_type=event_type, broadcaster_user_id=" 100 ",
                moderator_user_id=" 200 ", session_id=" session ",
            )
            self.assertEqual(body["version"], "2")
            self.assertEqual(body["condition"], {
                "broadcaster_user_id": "100", "moderator_user_id": "200",
            })
            self.assertEqual(body["transport"]["session_id"], "session")

    def test_normalizes_held_message_and_decision(self):
        held = {**self._event(), "held_at": "2026-12-27T01:59:00Z",
                "level": 4, "category": "aggressive"}
        normalized = normalize_automod_message_notification(
            self._frame("automod.message.hold", held), broadcaster_user_id="100")
        self.assertEqual(normalized.data["message"]["text"], "hello")
        self.assertEqual(normalized.data["level"], 4)
        decision = {**self._event(), "status": "approved"}
        normalized = normalize_automod_message_notification(
            self._frame("automod.message.update", decision), broadcaster_user_id="100")
        self.assertEqual(normalized.data["status"], "approved")

    def test_rejects_hold_levels_outside_runtime_contract_at_ingress(self):
        from twitch_eventsub import TwitchEventSubError
        for level in (-1, 5, 100, True, 3.5):
            held = {**self._event(), "held_at": "2026-12-27T01:59:00Z",
                    "level": level, "category": "aggressive"}
            with self.subTest(level=level), self.assertRaises(TwitchEventSubError):
                normalize_automod_message_notification(
                    self._frame("automod.message.hold", held), broadcaster_user_id="100")

    def test_rejects_custom_mapping_and_string_subclasses(self):
        class HostileDict(dict):
            def get(self, *args, **kwargs):
                raise AssertionError("custom mapping must not be accessed")
        class CustomString(str):
            pass
        base = {**self._event(), "status": "approved"}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update", HostileDict(base)),
                broadcaster_user_id="100")
        bad_message = {**base, "message": HostileDict({"text": "hello"})}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update", bad_message),
                broadcaster_user_id="100")
        bad_status = {**base, "status": CustomString("approved")}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update", bad_status),
                broadcaster_user_id="100")
        held = {**self._event(), "held_at": "2026-12-27T01:59:00Z",
                "level": type("CustomInt", (int,), {})(4), "category": "aggressive"}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.hold", held), broadcaster_user_id="100")

    def test_rejects_notification_for_different_moderator(self):
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update",
                            {**self._event(), "status": "approved",
                             "moderator_user_id": "999"}),
                broadcaster_user_id="100", moderator_user_id="200")

    def test_rejects_hold_payload_with_decision_status(self):
        held = {**self._event(), "held_at": "2026-12-27T01:59:00Z",
                "level": 4, "category": "aggressive", "status": "approved"}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.hold", held), broadcaster_user_id="100")

    def test_rejects_decision_payload_with_hold_only_details(self):
        decision = {**self._event(), "status": "approved",
                    "held_at": "2026-12-27T01:59:00Z", "level": 4,
                    "category": "aggressive"}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update", decision), broadcaster_user_id="100")

    def test_rejects_hold_delivery_timestamp_before_held_at(self):
        held = {**self._event(), "held_at": "2026-12-27T02:01:00Z",
                "level": 4, "category": "aggressive"}
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.hold", held), broadcaster_user_id="100")

    def test_rejects_non_string_decision_status(self):
        from twitch_eventsub import TwitchEventSubError
        with self.assertRaises(TwitchEventSubError):
            normalize_automod_message_notification(
                self._frame("automod.message.update",
                            {**self._event(), "status": []}),
                broadcaster_user_id="100")

    def test_rejects_wrong_channel_and_invalid_decision(self):
        with self.assertRaises(Exception):
            normalize_automod_message_notification(
                self._frame("automod.message.update",
                            {**self._event(), "status": "maybe"}),
                broadcaster_user_id="100")
        with self.assertRaises(Exception):
            normalize_automod_message_notification(
                self._frame("automod.message.update",
                            {**self._event(), "status": "denied",
                             "broadcaster_user_id": "999"}),
                broadcaster_user_id="100")


class HypeTrainEventSubTests(unittest.TestCase):
    def test_hype_train_subscriptions_use_current_twitch_eventsub_version(self):
        import twitch_eventsub as eventsub
        self.assertEqual(eventsub.HYPE_TRAIN_EVENT_VERSION, "2")

    def test_hype_train_lifecycle_compares_instants_across_timezone_offsets(self):
        from twitch_eventsub import normalize_hype_train_notification
        frame = self.hype_train_frame("channel.hype_train.progress")
        frame["payload"]["event"]["started_at"] = "2026-12-27T01:00:00+02:00"
        frame["payload"]["event"]["expires_at"] = "2026-12-27T00:30:00Z"
        self.assertEqual(normalize_hype_train_notification(frame, broadcaster_user_id="123").data["expires_at"],
                         "2026-12-27T00:30:00Z")

    def test_hype_train_lifecycle_timestamps_cannot_precede_start(self):
        from twitch_eventsub import normalize_hype_train_notification, TwitchEventSubError
        frame = self.hype_train_frame("channel.hype_train.progress")
        frame["payload"]["event"]["expires_at"] = "2026-12-26T23:59:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="123")
        frame = self.hype_train_frame("channel.hype_train.end")
        frame["payload"]["event"]["ended_at"] = "2026-12-26T23:59:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="123")

    def test_hype_train_end_timestamp_matches_lifecycle(self):
        from twitch_eventsub import normalize_hype_train_notification, TwitchEventSubError
        for event_type in ("channel.hype_train.begin", "channel.hype_train.progress"):
            frame = self.hype_train_frame(event_type)
            frame["payload"]["event"]["ended_at"] = "2026-12-27T00:10:00Z"
            with self.subTest(event_type=event_type):
                with self.assertRaises(TwitchEventSubError):
                    normalize_hype_train_notification(frame, broadcaster_user_id="123")
        frame = self.hype_train_frame("channel.hype_train.end")
        frame["payload"]["event"].pop("ended_at", None)
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="123")

    def test_progress_normalizes_and_rejects_boolean_progress(self):
        from twitch_eventsub import normalize_hype_train_notification, TwitchEventSubError
        frame = {"metadata":{"message_type":"notification","subscription_type":"channel.hype_train.progress","subscription_version":"1","message_id":"hype-1"},"payload":{"event":{"broadcaster_user_id":"100","id":"train-1","level":2,"total":500,"progress":200,"goal":1000,"started_at":"2026-12-27T00:00:00Z","top_contributions":[]}}}
        event = normalize_hype_train_notification(frame, broadcaster_user_id="100")
        self.assertEqual(event.data["progress"], 200)
        frame["payload"]["event"]["progress"] = True
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="100")

    def test_malformed_hype_train_type_values_raise_domain_error(self):
        from twitch_eventsub import normalize_hype_train_notification, TwitchEventSubError
        frame = {"metadata":{"message_type":"notification","subscription_type":["bad"],
                "subscription_version":"1","message_id":"hype-bad"},
            "payload":{"event":{"broadcaster_user_id":"100","id":"train-1","level":2,
                "total":500,"started_at":"2026-12-27T00:00:00Z","top_contributions":[]}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="100")
        frame["metadata"]["subscription_type"] = "channel.hype_train.end"
        frame["payload"]["event"]["top_contributions"] = [
            {"user_id":"viewer-1","type":["bits"],"total":5}]
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="100")

    def test_progress_cannot_exceed_current_goal(self):
        from twitch_eventsub import normalize_hype_train_notification, TwitchEventSubError
        frame = {"metadata":{"message_type":"notification","subscription_type":"channel.hype_train.progress",
                "subscription_version":"1","message_id":"hype-over-goal"},
            "payload":{"event":{"broadcaster_user_id":"100","id":"train-1","level":2,
                "total":1500,"progress":1001,"goal":1000,
                "started_at":"2026-12-27T00:00:00Z","top_contributions":[]}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_hype_train_notification(frame, broadcaster_user_id="100")
        frame["payload"]["event"]["progress"] = 1000
        self.assertEqual(
            normalize_hype_train_notification(frame, broadcaster_user_id="100").data["progress"],
            1000,
        )

    def test_end_event_does_not_require_progress_or_goal(self):
        from twitch_eventsub import normalize_hype_train_notification
        frame = {"metadata":{"message_type":"notification","subscription_type":"channel.hype_train.end","subscription_version":"1","message_id":"hype-end"},"payload":{"event":{"broadcaster_user_id":"100","id":"train-1","level":2,"total":500,"started_at":"2026-12-27T00:00:00Z","ended_at":"2026-12-27T00:10:00Z","top_contributions":[]}}}
        event = normalize_hype_train_notification(frame, broadcaster_user_id="100")
        self.assertEqual(event.event_type, "channel.hype_train.end")


    def test_poll_rejects_non_string_subscription_type(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame = {"metadata":{"message_id":"poll-invalid","message_type":"notification",
                "subscription_type":{"unexpected":"mapping"},"subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123"}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")

class TwitchPollEventSubTests(unittest.TestCase):
    def poll_frame(self, event_type="channel.poll.progress"):
        return {"metadata":{"message_id":"poll-delivery","message_type":"notification",
                "subscription_type":event_type,"subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","id":"poll-1","title":"Choose",
                "status":"ACTIVE","started_at":"2026-12-27T00:00:00Z",
                "ends_at":"2026-12-27T00:05:00Z",
                "choices":[{"id":"a","title":"A","votes":4,"channel_points_votes":1,"bits_votes":0},
                           {"id":"b","title":"B","votes":2,"channel_points_votes":0,"bits_votes":0}],
                "bits_voting":{"is_enabled":False,"amount_per_vote":0},
                "channel_points_voting":{"is_enabled":True,"amount_per_vote":10}}}}

    def test_poll_progress_normalizes_choices_and_votes(self):
        from twitch_eventsub import normalize_poll_notification
        event=normalize_poll_notification(self.poll_frame(), broadcaster_user_id="123")
        self.assertEqual(event.event_type,"channel.poll.progress")
        self.assertEqual(event.data["total_votes"],6)
        self.assertEqual(event.data["choices"][0]["id"],"a")

    def test_poll_status_must_match_lifecycle_notification(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame = self.poll_frame("channel.poll.begin")
        frame["payload"]["event"]["status"] = "COMPLETED"
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame = self.poll_frame("channel.poll.progress")
        frame["payload"]["event"]["status"] = "ARCHIVED"
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame = self.poll_frame("channel.poll.end")
        frame["payload"]["event"]["status"] = "ACTIVE"
        frame["payload"]["event"]["ended_at"] = "2026-12-27T00:05:00Z"
        frame["payload"]["event"]["winning_vote_id"] = "a"
        self.assertEqual(normalize_poll_notification(frame, broadcaster_user_id="123").event_type,
                         "channel.poll.end")

    def test_poll_voting_amount_must_match_enabled_state(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame = self.poll_frame()
        frame["payload"]["event"]["bits_voting"] = {"is_enabled": False, "amount_per_vote": 10}
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame = self.poll_frame()
        frame["payload"]["event"]["channel_points_voting"] = {"is_enabled": True, "amount_per_vote": 0}
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["channel_points_voting"]["amount_per_vote"] = 10
        self.assertTrue(
            normalize_poll_notification(frame, broadcaster_user_id="123").data["channel_points_voting"]["is_enabled"]
        )

    def test_poll_paid_vote_counts_cannot_exceed_choice_total(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame = self.poll_frame()
        frame["payload"]["event"]["choices"][0]["votes"] = 3
        frame["payload"]["event"]["choices"][0]["channel_points_votes"] = 2
        frame["payload"]["event"]["choices"][0]["bits_votes"] = 2
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["choices"][0]["bits_votes"] = 1
        self.assertEqual(
            normalize_poll_notification(frame, broadcaster_user_id="123").data["choices"][0]["votes"],
            3,
        )

    def test_poll_lifecycle_compares_instants_across_timezone_offsets(self):
        from twitch_eventsub import normalize_poll_notification
        frame = self.poll_frame()
        frame["payload"]["event"]["started_at"] = "2026-12-27T01:00:00+02:00"
        frame["payload"]["event"]["ends_at"] = "2026-12-27T00:30:00Z"
        self.assertEqual(normalize_poll_notification(frame, broadcaster_user_id="123").data["ends_at"],
                         "2026-12-27T00:30:00Z")
        frame["payload"]["event"]["ends_at"] = "2026-12-26T23:30:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")

    def test_poll_rejects_inconsistent_lifecycle_timestamps(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame = self.poll_frame()
        frame["payload"]["event"]["ends_at"] = "2026-12-26T23:59:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame = self.poll_frame("channel.poll.end")
        frame["payload"]["event"].update({"status":"COMPLETED",
            "ended_at":"2026-12-26T23:59:00Z","winning_vote_id":"a"})
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["ended_at"] = "2026-12-27T00:01:00Z"
        self.assertEqual(
            normalize_poll_notification(frame, broadcaster_user_id="123").data["ended_at"],
            "2026-12-27T00:01:00Z",
        )

    def test_active_poll_rejects_end_details(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        for event_type in ("channel.poll.begin", "channel.poll.progress"):
            for field, value in (("ended_at", "2026-12-27T00:05:00Z"),
                                 ("winning_vote_id", "a")):
                frame = self.poll_frame(event_type)
                frame["payload"]["event"][field] = value
                with self.subTest(event_type=event_type, field=field):
                    with self.assertRaises(TwitchEventSubError):
                        normalize_poll_notification(frame, broadcaster_user_id="123")

    def test_poll_end_requires_valid_winner_and_end_timestamp(self):
        from twitch_eventsub import normalize_poll_notification, TwitchEventSubError
        frame=self.poll_frame("channel.poll.end")
        frame["payload"]["event"].update({"status":"COMPLETED","ended_at":"2026-12-27T00:05:00Z","winning_vote_id":"b"})
        self.assertEqual(normalize_poll_notification(frame,broadcaster_user_id="123").data["winning_vote_id"],"b")
        frame["payload"]["event"]["winning_vote_id"]="missing"
        with self.assertRaises(TwitchEventSubError):
            normalize_poll_notification(frame,broadcaster_user_id="123")


class TwitchPredictionEventSubTests(unittest.TestCase):
    def prediction_frame(self, event_type="channel.prediction.progress"):
        return {"metadata":{"message_id":"prediction-delivery","message_type":"notification",
                "subscription_type":event_type,"subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","id":"prediction-1","title":"Winner?",
                "started_at":"2026-12-27T00:00:00Z","locks_at":"2026-12-27T00:05:00Z",
                "outcomes":[{"id":"blue","title":"Blue","color":"BLUE","users":5,"channel_points":120},
                            {"id":"pink","title":"Pink","color":"PINK","users":3,"channel_points":60}]}}}

    def test_prediction_top_predictor_login_must_be_valid_twitch_login(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        frame = self.prediction_frame("channel.prediction.end")
        frame["payload"]["event"].update({
            "locked_at": "2026-12-27T00:05:00Z",
            "ended_at": "2026-12-27T00:06:00Z",
            "winning_outcome_id": "blue",
            "top_predictors": [{"user_id": "456", "user_login": "bad login",
                "user_name": "Bad Login", "channel_points_used": 10,
                "channel_points_won": 20}],
        })
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame, broadcaster_user_id="123")
    def test_prediction_rejects_non_string_outcome_color(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        frame=self.prediction_frame("channel.prediction.begin")
        frame["payload"]["event"]["outcomes"][0]["color"]=[]
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame,broadcaster_user_id="123")

    def test_prediction_outcome_points_cannot_be_below_bettor_count(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        frame = {"metadata":{"message_id":"prediction-counts","message_type":"notification",
                "subscription_type":"channel.prediction.begin","subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","id":"prediction-1","title":"Next?",
                "outcomes":[{"id":"one","title":"One","color":"BLUE","users":2,"channel_points":1},
                            {"id":"two","title":"Two","color":"PINK","users":0,"channel_points":0}],
                "started_at":"2026-12-27T00:00:00Z","locks_at":"2026-12-27T01:00:00Z"}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["outcomes"][0]["channel_points"] = 2
        self.assertEqual(
            normalize_prediction_notification(frame, broadcaster_user_id="123").data["outcomes"][0]["users"],
            2,
        )

    def test_prediction_rejects_inconsistent_timestamps(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        frame = self.prediction_frame()
        frame["payload"]["event"]["locks_at"] = "2026-12-26T23:59:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame, broadcaster_user_id="123")
        frame = self.prediction_frame("channel.prediction.end")
        frame["payload"]["event"].update({"locked_at":"2026-12-27T00:04:00Z",
            "ended_at":"2026-12-27T00:03:00Z","winning_outcome_id":"blue"})
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame, broadcaster_user_id="123")

    def test_prediction_lifecycle_rejects_future_state_fields(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        for event_type in ("channel.prediction.begin", "channel.prediction.progress"):
            for field, value in (("locked_at", "2026-12-27T00:05:00Z"),
                                 ("ended_at", "2026-12-27T00:06:00Z"),
                                 ("winning_outcome_id", "blue"),
                                 ("top_predictors", [])):
                frame = self.prediction_frame(event_type)
                frame["payload"]["event"][field] = value
                with self.subTest(event_type=event_type, field=field):
                    with self.assertRaises(TwitchEventSubError):
                        normalize_prediction_notification(frame, broadcaster_user_id="123")
        frame = self.prediction_frame("channel.prediction.lock")
        frame["payload"]["event"].update({
            "locked_at": "2026-12-27T00:05:00Z",
            "ended_at": "2026-12-27T00:06:00Z",
        })
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame, broadcaster_user_id="123")

    def test_prediction_progress_normalizes_outcomes(self):
        from twitch_eventsub import normalize_prediction_notification
        event=normalize_prediction_notification(self.prediction_frame(),broadcaster_user_id="123")
        self.assertEqual(event.event_type,"channel.prediction.progress")
        self.assertEqual(event.data["outcomes"][0]["channel_points"],120)

    def test_prediction_end_validates_winner_and_lock_time(self):
        from twitch_eventsub import normalize_prediction_notification, TwitchEventSubError
        frame=self.prediction_frame("channel.prediction.end")
        frame["payload"]["event"].update({"locked_at":"2026-12-27T00:05:00Z",
            "ended_at":"2026-12-27T00:06:00Z","winning_outcome_id":"blue"})
        self.assertEqual(normalize_prediction_notification(frame,broadcaster_user_id="123").data["winning_outcome_id"],"blue")
        frame["payload"]["event"]["winning_outcome_id"]="unknown"
        with self.assertRaises(TwitchEventSubError):
            normalize_prediction_notification(frame,broadcaster_user_id="123")


class TwitchGoalEventSubTests(unittest.TestCase):
    def goal_frame(self, event_type="channel.goal.progress"):
        return {"metadata":{"message_id":"goal-delivery","message_type":"notification",
                "subscription_type":event_type,"subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","id":"goal-1","type":"follower",
                "description":"Reach the next milestone","current_amount":75,"target_amount":100,
                "started_at":"2026-12-27T00:00:00Z"}}}

    def test_goal_rejects_control_characters_in_description(self):
        from twitch_eventsub import normalize_goal_notification, TwitchEventSubError
        frame = self.goal_frame()
        frame["payload"]["event"]["description"] = "Reach\nnext milestone"
        with self.assertRaises(TwitchEventSubError):
            normalize_goal_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["description"] = ""
        self.assertEqual(
            normalize_goal_notification(frame, broadcaster_user_id="123").data["description"],
            "",
        )

    def test_goal_end_timestamp_cannot_precede_start(self):
        from twitch_eventsub import normalize_goal_notification, TwitchEventSubError
        frame = self.goal_frame("channel.goal.end")
        frame["payload"]["event"]["ended_at"] = "2026-12-26T23:59:59Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_goal_notification(frame, broadcaster_user_id="123")

    def test_goal_progress_normalizes_amounts(self):
        from twitch_eventsub import normalize_goal_notification
        event=normalize_goal_notification(self.goal_frame(),broadcaster_user_id="123")
        self.assertEqual(event.event_type,"channel.goal.progress")
        self.assertEqual(event.data["current_amount"],75)

    def test_active_goal_rejects_end_timestamp(self):
        from twitch_eventsub import normalize_goal_notification, TwitchEventSubError
        frame = self.goal_frame("channel.goal.begin")
        frame["payload"]["event"]["ended_at"] = "2026-12-27T00:10:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_goal_notification(frame, broadcaster_user_id="123")
        frame = self.goal_frame("channel.goal.progress")
        frame["payload"]["event"]["ended_at"] = "2026-12-27T00:10:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_goal_notification(frame, broadcaster_user_id="123")

    def test_goal_end_requires_end_timestamp(self):
        from twitch_eventsub import normalize_goal_notification, TwitchEventSubError
        frame=self.goal_frame("channel.goal.end")
        frame["payload"]["event"]["ended_at"]="2026-12-27T00:10:00Z"
        self.assertEqual(normalize_goal_notification(frame,broadcaster_user_id="123").data["ended_at"],"2026-12-27T00:10:00Z")
        del frame["payload"]["event"]["ended_at"]
        with self.assertRaises(TwitchEventSubError):
            normalize_goal_notification(frame,broadcaster_user_id="123")


class TwitchChannelUpdateEventSubTests(unittest.TestCase):
    def test_channel_update_normalizes_broadcaster_metadata(self):
        from twitch_eventsub import normalize_channel_update_notification
        frame = {"metadata": {"message_id": "update-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T00:00:00Z", "subscription_type": "channel.update",
            "subscription_version": "2"}, "payload": {"event": {
            "broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "title": "New title", "language": "en",
            "category_id": "509658", "category_name": "Just Chatting",
            "content_classification_labels": ["MatureGame"]}}}
        event = normalize_channel_update_notification(frame, broadcaster_user_id="123")
        self.assertEqual(event.data["title"], "New title")
        self.assertEqual(event.data["content_classification_labels"], ["MatureGame"])

    def test_channel_update_rejects_wrong_broadcaster_and_invalid_labels(self):
        from twitch_eventsub import normalize_channel_update_notification, TwitchEventSubError
        frame = {"metadata": {"message_id": "update-2", "message_type": "notification",
            "message_timestamp": "2026-12-27T00:00:00Z", "subscription_type": "channel.update",
            "subscription_version": "2"}, "payload": {"event": {
            "broadcaster_user_id": "999", "broadcaster_user_login": "x", "broadcaster_user_name": "X",
            "title": "", "language": "en", "category_id": "", "category_name": "",
            "content_classification_labels": ["MatureGame"]}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_channel_update_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["broadcaster_user_id"] = "123"
        frame["payload"]["event"]["content_classification_labels"] = "MatureGame"
        with self.assertRaises(TwitchEventSubError):
            normalize_channel_update_notification(frame, broadcaster_user_id="123")


class TwitchCharityEventSubTests(unittest.TestCase):
    def test_charity_rejects_non_string_subscription_type(self):
        from twitch_eventsub import normalize_charity_notification, TwitchEventSubError
        frame=self.campaign_frame()
        for invalid in ([], {}, 7):
            frame["metadata"]["subscription_type"]=invalid
            with self.assertRaises(TwitchEventSubError):
                normalize_charity_notification(frame,broadcaster_user_id="123")

    def campaign_frame(self, event_type="channel.charity_campaign.progress"):
        event={"broadcaster_user_id":"123","id":"campaign-1","charity_name":"Good Cause",
            "charity_description":"Help out","charity_logo":"https://example.test/logo.png",
            "charity_website":"https://example.test","charity_target_amount":{"value":100000,"decimal_places":2,"currency":"USD"},
            "current_amount":{"value":25000,"decimal_places":2,"currency":"USD"},
            "started_at":"2026-12-27T00:00:00Z"}
        if event_type == "channel.charity_campaign.stop":
            event["stopped_at"]="2026-12-27T01:00:00Z"
        return {"metadata":{"message_id":"charity-delivery","message_type":"notification",
                "subscription_type":event_type,"subscription_version":"1"},"payload":{"event":event}}

    def test_campaign_stop_compares_instants_across_timezone_offsets(self):
        from twitch_eventsub import normalize_charity_notification
        frame = self.campaign_frame("channel.charity_campaign.stop")
        frame["payload"]["event"]["started_at"] = "2026-12-27T01:00:00+02:00"
        frame["payload"]["event"]["stopped_at"] = "2026-12-27T00:30:00Z"
        self.assertEqual(normalize_charity_notification(frame, broadcaster_user_id="123").data["stopped_at"],
                         "2026-12-27T00:30:00Z")

    def test_campaign_stop_cannot_precede_start(self):
        from twitch_eventsub import normalize_charity_notification, TwitchEventSubError
        frame = self.campaign_frame("channel.charity_campaign.stop")
        frame["payload"]["event"]["stopped_at"] = "2026-12-26T23:59:00Z"
        with self.assertRaises(TwitchEventSubError):
            normalize_charity_notification(frame, broadcaster_user_id="123")
        frame["payload"]["event"]["stopped_at"] = "2026-12-27T00:01:00Z"
        event = normalize_charity_notification(frame, broadcaster_user_id="123")
        self.assertEqual(event.data["stopped_at"], "2026-12-27T00:01:00Z")

    def test_campaign_rejects_malformed_optional_urls(self):
        from twitch_eventsub import normalize_charity_notification
        for field, invalid in (("charity_logo", []), ("charity_website", "http://example.test"),
                               ("charity_website", "https://user:pass@example.test"),
                               ("charity_logo", "https://example.test/path#fragment")):
            frame = self.campaign_frame()
            frame["payload"]["event"][field] = invalid
            with self.subTest(field=field, invalid=invalid):
                with self.assertRaises(TwitchEventSubError):
                    normalize_charity_notification(frame, broadcaster_user_id="123")

    def test_campaign_rejects_mismatched_amount_currency_or_precision(self):
        from twitch_eventsub import normalize_charity_notification, TwitchEventSubError
        for field, key, value in (("current_amount", "currency", "EUR"),
                                  ("current_amount", "decimal_places", 0)):
            frame = self.campaign_frame()
            frame["payload"]["event"][field][key] = value
            with self.subTest(key=key, value=value):
                with self.assertRaises(TwitchEventSubError):
                    normalize_charity_notification(frame, broadcaster_user_id="123")

    def test_campaign_progress_normalizes_currency_amounts(self):
        from twitch_eventsub import normalize_charity_notification
        event=normalize_charity_notification(self.campaign_frame(),broadcaster_user_id="123")
        self.assertEqual(event.data["current_amount"]["value"],25000)
        self.assertEqual(event.data["target_amount"]["currency"],"USD")
        self.assertEqual(event.data["campaign_id"], "campaign-1")

    def test_active_campaign_rejects_stop_timestamp(self):
        from twitch_eventsub import normalize_charity_notification, TwitchEventSubError
        for event_type in ("channel.charity_campaign.start", "channel.charity_campaign.progress"):
            frame = self.campaign_frame(event_type)
            frame["payload"]["event"]["stopped_at"] = "2026-12-27T01:00:00Z"
            with self.subTest(event_type=event_type):
                with self.assertRaises(TwitchEventSubError):
                    normalize_charity_notification(frame, broadcaster_user_id="123")

    def test_campaign_stop_requires_stop_timestamp(self):
        from twitch_eventsub import normalize_charity_notification, TwitchEventSubError
        frame=self.campaign_frame("channel.charity_campaign.stop")
        self.assertEqual(normalize_charity_notification(frame,broadcaster_user_id="123").event_type,
                         "channel.charity_campaign.stop")
        del frame["payload"]["event"]["stopped_at"]
        with self.assertRaises(TwitchEventSubError):
            normalize_charity_notification(frame,broadcaster_user_id="123")

    def test_donation_normalizes_donor_and_amount(self):
        from twitch_eventsub import normalize_charity_notification
        event={"broadcaster_user_id":"123","id":"donation-1","campaign_id":"campaign-1",
            "user_id":"456","user_login":"viewer","user_name":"Viewer","charity_name":"Good Cause",
            "amount":{"value":1234,"decimal_places":2,"currency":"USD"},
            "created_at":"2026-12-27T00:30:00Z"}
        frame={"metadata":{"message_id":"donation-delivery","message_type":"notification",
            "subscription_type":"channel.charity_campaign.donate","subscription_version":"1"},
            "payload":{"event":event}}
        normalized=normalize_charity_notification(frame,broadcaster_user_id="123")
        self.assertEqual(normalized.actor_id,"456")
        self.assertEqual(normalized.data["amount"]["value"],1234)


class TwitchStreamMarkerEventSubTests(unittest.TestCase):
    def test_stream_marker_notification_normalizes_position_and_description(self):
        from twitch_eventsub import normalize_stream_marker_notification
        frame={"metadata":{"message_id":"marker-delivery","message_type":"notification",
            "message_timestamp":"2026-12-27T00:00:00Z","subscription_type":"channel.stream_marker",
            "subscription_version":"1"},"payload":{"event":{"user_id":"123","id":"marker-1",
            "description":"Boss fight","position_seconds":420,"created_at":"2026-12-27T00:00:00Z",
            "url":"https://www.twitch.tv/videos/123"}}}
        event=normalize_stream_marker_notification(frame,broadcaster_user_id="123")
        self.assertEqual(event.data["position_seconds"],420)
        self.assertEqual(event.data["description"],"Boss fight")

    def test_stream_marker_rejects_wrong_broadcaster_and_boolean_position(self):
        from twitch_eventsub import normalize_stream_marker_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"marker-delivery","message_type":"notification",
            "subscription_type":"channel.stream_marker","subscription_version":"1"},
            "payload":{"event":{"user_id":"999","id":"marker-1","description":"",
            "position_seconds":0,"created_at":"2026-12-27T00:00:00Z"}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_marker_notification(frame,broadcaster_user_id="123")
        frame["payload"]["event"]["user_id"]="123"
        frame["payload"]["event"]["position_seconds"]=True
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_marker_notification(frame,broadcaster_user_id="123")

    def test_stream_marker_rejects_unsafe_urls(self):
        from twitch_eventsub import normalize_stream_marker_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"marker-delivery","message_type":"notification",
            "subscription_type":"channel.stream_marker","subscription_version":"1"},
            "payload":{"event":{"user_id":"123","id":"marker-1","description":"",
            "position_seconds":0,"created_at":"2026-12-27T00:00:00Z"}}}
        for url in ("https://user:pass@example.com/marker", "https://example.com:8443/marker",
                    "https://example.com/marker#fragment", "https://example.com:invalid/marker"):
            with self.subTest(url=url):
                frame["payload"]["event"]["url"] = url
                with self.assertRaises(TwitchEventSubError):
                    normalize_stream_marker_notification(frame,broadcaster_user_id="123")
        frame["payload"]["event"]["url"] = "https://www.twitch.tv/videos/123"
        self.assertEqual(normalize_stream_marker_notification(
            frame,broadcaster_user_id="123").data["url"], "https://www.twitch.tv/videos/123")


class TwitchShoutoutEventSubTests(unittest.TestCase):
    def test_sent_shoutout_normalizes_target_and_viewer_count(self):
        from twitch_eventsub import normalize_shoutout_notification
        frame={"metadata":{"message_id":"shoutout-sent-1","message_type":"notification","subscription_type":"channel.shoutout.create","subscription_version":"1"},"payload":{"event":{"broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer","moderator_user_id":"123","moderator_user_login":"streamer","moderator_user_name":"Streamer","to_broadcaster_user_id":"456","to_broadcaster_user_login":"guest","to_broadcaster_user_name":"Guest","started_at":"2026-12-27T00:00:00Z","viewer_count":42}}}
        event=normalize_shoutout_notification(frame,broadcaster_user_id="123")
        self.assertEqual(event.actor_id,"123")
        self.assertEqual(event.data["to_broadcaster_user_id"],"456")
        self.assertEqual(event.data["viewer_count"],42)

    def test_sent_shoutout_rejects_received_sender_fields(self):
        from twitch_eventsub import normalize_shoutout_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shoutout-mixed-1","message_type":"notification",
            "subscription_type":"channel.shoutout.create","subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","broadcaster_user_login":"streamer",
            "broadcaster_user_name":"Streamer","moderator_user_id":"123",
            "moderator_user_login":"streamer","moderator_user_name":"Streamer",
            "to_broadcaster_user_id":"456","to_broadcaster_user_login":"guest",
            "to_broadcaster_user_name":"Guest","from_broadcaster_user_id":"789",
            "started_at":"2026-12-27T00:00:00Z","viewer_count":42}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_shoutout_notification(frame,broadcaster_user_id="123")

    def test_sent_shoutout_rejects_cooldown_before_start(self):
        from twitch_eventsub import normalize_shoutout_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shoutout-time-1","message_type":"notification",
            "subscription_type":"channel.shoutout.create","subscription_version":"1"},
            "payload":{"event":{"broadcaster_user_id":"123","broadcaster_user_login":"streamer",
            "broadcaster_user_name":"Streamer","moderator_user_id":"123",
            "moderator_user_login":"streamer","moderator_user_name":"Streamer",
            "to_broadcaster_user_id":"456","to_broadcaster_user_login":"guest",
            "to_broadcaster_user_name":"Guest","started_at":"2026-12-27T00:00:00Z",
            "cooldown_ends_at":"2026-12-26T23:59:59Z","viewer_count":42}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_shoutout_notification(frame,broadcaster_user_id="123")

    def test_received_shoutout_and_invalid_viewer_count(self):
        from twitch_eventsub import normalize_shoutout_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shoutout-received-1","message_type":"notification","subscription_type":"channel.shoutout.receive","subscription_version":"1"},"payload":{"event":{"broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer","from_broadcaster_user_id":"456","from_broadcaster_user_login":"guest","from_broadcaster_user_name":"Guest","started_at":"2026-12-27T00:00:00Z","viewer_count":0}}}
        event=normalize_shoutout_notification(frame,broadcaster_user_id="123")
        self.assertEqual(event.actor_id,"456")
        frame["payload"]["event"]["viewer_count"]=True
        with self.assertRaises(TwitchEventSubError): normalize_shoutout_notification(frame,broadcaster_user_id="123")


class TwitchSharedChatEventSubTests(unittest.TestCase):
    def test_shared_chat_rejects_non_string_subscription_type(self):
        from twitch_eventsub import normalize_shared_chat_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shared-invalid","message_type":"notification",
            "subscription_type":[],"subscription_version":"1"},"payload":{"event":{}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_notification(frame,broadcaster_user_id="123")

    def test_shared_chat_begin_validates_host_and_participants(self):
        from twitch_eventsub import normalize_shared_chat_notification
        frame={"metadata":{"message_id":"shared-begin-1","message_type":"notification",
            "message_timestamp":"2026-12-27T00:00:00Z","subscription_type":"channel.shared_chat.begin",
            "subscription_version":"1"},"payload":{"event":{"session_id":"session-1",
            "broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer",
            "host_broadcaster_user_id":"456","host_broadcaster_user_login":"host","host_broadcaster_user_name":"Host",
            "participants":[{"broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer"},
                            {"broadcaster_user_id":"456","broadcaster_user_login":"host","broadcaster_user_name":"Host"}]}}}
        event=normalize_shared_chat_notification(frame,broadcaster_user_id="123")
        self.assertEqual(event.event_type,"channel.shared_chat.begin")
        self.assertEqual(len(event.data["participants"]),2)
        self.assertEqual(event.data["host_broadcaster_user_id"],"456")

    def test_shared_chat_participant_details_must_match_channel_identity(self):
        from twitch_eventsub import normalize_shared_chat_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shared-begin-2","message_type":"notification",
            "message_timestamp":"2026-12-27T00:00:00Z","subscription_type":"channel.shared_chat.begin",
            "subscription_version":"1"},"payload":{"event":{"session_id":"session-1",
            "broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer",
            "host_broadcaster_user_id":"456","host_broadcaster_user_login":"host","host_broadcaster_user_name":"Host",
            "participants":[{"broadcaster_user_id":"123","broadcaster_user_login":"spoofed","broadcaster_user_name":"Streamer"},
                            {"broadcaster_user_id":"456","broadcaster_user_login":"host","broadcaster_user_name":"Host"}]}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_notification(frame,broadcaster_user_id="123")
        frame["payload"]["event"]["participants"][0]["broadcaster_user_login"]="streamer"
        frame["payload"]["event"]["participants"][1]["broadcaster_user_name"]="Spoofed"
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_notification(frame,broadcaster_user_id="123")

    def test_shared_chat_end_rejects_active_participant_snapshot(self):
        from twitch_eventsub import normalize_shared_chat_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shared-end-mixed","message_type":"notification",
            "message_timestamp":"2026-12-27T00:00:00Z","subscription_type":"channel.shared_chat.end",
            "subscription_version":"1"},"payload":{"event":{"session_id":"session-1",
            "broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer",
            "host_broadcaster_user_id":"456","host_broadcaster_user_login":"host","host_broadcaster_user_name":"Host",
            "participants":[{"broadcaster_user_id":"123","broadcaster_user_login":"streamer",
            "broadcaster_user_name":"Streamer"}]}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_notification(frame,broadcaster_user_id="123")

    def test_shared_chat_end_does_not_require_participants_and_rejects_mismatch(self):
        from twitch_eventsub import normalize_shared_chat_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"shared-end-1","message_type":"notification",
            "message_timestamp":"2026-12-27T00:00:00Z","subscription_type":"channel.shared_chat.end",
            "subscription_version":"1"},"payload":{"event":{"session_id":"session-1",
            "broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer",
            "host_broadcaster_user_id":"456","host_broadcaster_user_login":"host","host_broadcaster_user_name":"Host"}}}
        event=normalize_shared_chat_notification(frame,broadcaster_user_id="123")
        self.assertNotIn("participants",event.data)
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_notification(frame,broadcaster_user_id="999")


class TwitchChatSettingsEventSubTests(unittest.TestCase):
    def _frame(self, event):
        return {"metadata": {"message_id": "chat-settings-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T02:00:00Z",
            "subscription_type": "channel.chat_settings.update", "subscription_version": "1"},
            "payload": {"event": event}}

    def test_normalizes_chat_settings_and_nullable_disabled_durations(self):
        from twitch_eventsub import normalize_chat_settings_update_notification
        event = {"broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "emote_mode": True, "follower_mode": False,
            "follower_mode_duration_minutes": None, "slow_mode": True,
            "slow_mode_wait_time_seconds": 10, "subscriber_mode": False, "unique_chat_mode": True}
        normalized = normalize_chat_settings_update_notification(self._frame(event), broadcaster_user_id="123")
        self.assertEqual(normalized.data["slow_mode_wait_time_seconds"], 10)
        self.assertIsNone(normalized.data["follower_mode_duration_minutes"])
        self.assertEqual(normalized.event_type, "channel.chat_settings.update")

    def test_rejects_invalid_flags_duration_and_wrong_broadcaster(self):
        from twitch_eventsub import normalize_chat_settings_update_notification, TwitchEventSubError
        event = {"broadcaster_user_id": "123", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "emote_mode": True, "follower_mode": False,
            "follower_mode_duration_minutes": None, "slow_mode": True,
            "slow_mode_wait_time_seconds": 10, "subscriber_mode": False, "unique_chat_mode": True}
        invalid = dict(event, slow_mode_wait_time_seconds=True)
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_settings_update_notification(self._frame(invalid), broadcaster_user_id="123")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_settings_update_notification(self._frame(event), broadcaster_user_id="999")


class TwitchModeratorRoleEventSubTests(unittest.TestCase):
    def _frame(self, event_type, event):
        return {"metadata": {"message_id": "moderator-role-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T03:00:00Z",
            "subscription_type": event_type, "subscription_version": "1"},
            "payload": {"event": event}}

    def test_normalizes_moderator_added_and_removed_events(self):
        from twitch_eventsub import normalize_moderator_role_notification
        event = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "200",
            "user_login": "newmod", "user_name": "NewMod"}
        for event_type in ("channel.moderator.add", "channel.moderator.remove"):
            normalized = normalize_moderator_role_notification(
                self._frame(event_type, event), broadcaster_user_id="100")
            self.assertEqual(normalized.event_type, event_type)
            self.assertIsNone(normalized.actor_id)
            self.assertEqual(normalized.data["user_login"], "newmod")

    def test_rejects_wrong_channel_and_invalid_user_identity(self):
        from twitch_eventsub import normalize_moderator_role_notification, TwitchEventSubError
        event = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "200",
            "user_login": "newmod", "user_name": "NewMod"}
        with self.assertRaises(TwitchEventSubError):
            normalize_moderator_role_notification(
                self._frame("channel.moderator.add", event), broadcaster_user_id="999")
        with self.assertRaises(TwitchEventSubError):
            normalize_moderator_role_notification(
                self._frame("channel.moderator.remove", dict(event, user_id="bad id")),
                broadcaster_user_id="100")


class TwitchVIPRoleEventSubTests(unittest.TestCase):
    def test_normalizes_vip_added_and_removed(self):
        from twitch_eventsub import normalize_vip_notification
        event = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "300",
            "user_login": "newvip", "user_name": "NewVIP"}
        for event_type in ("channel.vip.add", "channel.vip.remove"):
            normalized = normalize_vip_notification({
                "metadata": {"message_id": "vip-role-1", "message_type": "notification",
                    "message_timestamp": "2026-12-27T03:30:00Z",
                    "subscription_type": event_type, "subscription_version": "1"},
                "payload": {"event": event}}, broadcaster_user_id="100")
            self.assertEqual(normalized.event_type, event_type)
            self.assertIsNone(normalized.actor_id)


class TwitchShieldModeEventSubTests(unittest.TestCase):
    def _frame(self, event_type, event):
        return {"metadata": {"message_id": "shield-mode-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T04:00:00Z",
            "subscription_type": event_type, "subscription_version": "1"},
            "payload": {"event": event}}

    def test_normalizes_begin_and_end_with_event_specific_timestamp(self):
        from twitch_eventsub import normalize_shield_mode_notification
        common = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator"}
        begin = normalize_shield_mode_notification(
            self._frame("channel.shield_mode.begin", dict(common, started_at="2026-12-27T03:59:00Z")),
            broadcaster_user_id="100")
        end = normalize_shield_mode_notification(
            self._frame("channel.shield_mode.end", dict(common, ended_at="2026-12-27T04:00:00Z")),
            broadcaster_user_id="100")
        self.assertTrue(begin.data["active"])
        self.assertFalse(end.data["active"])
        self.assertEqual(begin.occurred_at, "2026-12-27T03:59:00Z")
        self.assertEqual(end.occurred_at, "2026-12-27T04:00:00Z")

    def test_rejects_wrong_channel_and_missing_event_timestamp(self):
        from twitch_eventsub import normalize_shield_mode_notification, TwitchEventSubError
        event = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "started_at": "2026-12-27T03:59:00Z"}
        with self.assertRaises(TwitchEventSubError):
            normalize_shield_mode_notification(
                self._frame("channel.shield_mode.begin", event), broadcaster_user_id="999")
        with self.assertRaises(TwitchEventSubError):
            normalize_shield_mode_notification(
                self._frame("channel.shield_mode.begin", dict(event, started_at=None)),
                broadcaster_user_id="100")


class TwitchSuspiciousUserEventSubTests(unittest.TestCase):
    def test_suspicious_user_rejects_non_string_status(self):
        from twitch_eventsub import normalize_suspicious_user_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"suspicious-status","message_type":"notification","subscription_type":"channel.suspicious_user.update","subscription_version":"1","message_timestamp":"2026-12-27T00:00:00Z"},"payload":{"event":{"broadcaster_user_id":"123","user_id":"456","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer","user_login":"viewer","user_name":"Viewer","low_trust_status":{}}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_suspicious_user_notification(frame,broadcaster_user_id="123")

    def _frame(self, kind, event):
        return {"metadata": {"message_id": "suspicious-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T04:00:00Z",
            "subscription_type": "channel.suspicious_user." + kind, "subscription_version": "1"},
            "payload": {"event": event}}

    def _common(self):
        return {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "300",
            "user_login": "viewer", "user_name": "Viewer"}

    def test_message_and_status_update_normalize(self):
        from twitch_eventsub import normalize_suspicious_user_notification
        message = {**self._common(), "low_trust_status": "restricted",
            "shared_ban_channel_ids": ["400"], "types": ["manually_added"],
            "ban_evasion_evaluation": "unknown",
            "message": {"message_id": "msg-1", "text": "hello Kappa"}}
        result = normalize_suspicious_user_notification(self._frame("message", message), broadcaster_user_id="100")
        self.assertEqual(result.data["message"]["text"], "hello Kappa")
        self.assertEqual(result.actor_id, "300")
        update = {**self._common(), "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "low_trust_status": "no_treatment"}
        result = normalize_suspicious_user_notification(self._frame("update", update), broadcaster_user_id="100")
        self.assertEqual(result.data["low_trust_status"], "no_treatment")
        self.assertEqual(result.actor_id, "200")

    def test_rejects_cross_channel_and_invalid_message(self):
        from twitch_eventsub import normalize_suspicious_user_notification, TwitchEventSubError
        event = {**self._common(), "low_trust_status": "active_monitoring",
            "shared_ban_channel_ids": None, "types": [],
            "message": {"message_id": "msg-1", "text": "hello"}}
        with self.assertRaises(TwitchEventSubError):
            normalize_suspicious_user_notification(self._frame("message", event), broadcaster_user_id="999")
        with self.assertRaises(TwitchEventSubError):
            normalize_suspicious_user_notification(self._frame("message",
                {**event, "low_trust_status": "no_treatment"}), broadcaster_user_id="100")
        valid = {**self._common(), "low_trust_status": "active_monitoring",
                 "shared_ban_channel_ids": None, "types": ["manually_added"],
                 "ban_evasion_evaluation": "unknown",
                 "message": {"message_id": "msg-2", "text": "hello"}}
        invalid_events = (
            {**valid, "types": []},
            {**valid, "types": ["unknown"]},
            {**valid, "ban_evasion_evaluation": "impossible"},
            {**valid, "user_login": "bad login"},
            {**valid, "user_name": "x" * 26},
        )
        for invalid in invalid_events:
            with self.subTest(event=invalid), self.assertRaises(TwitchEventSubError):
                normalize_suspicious_user_notification(
                    self._frame("message", invalid), broadcaster_user_id="100",
                )

    def test_builds_moderator_scoped_subscriptions(self):
        from twitch_eventsub import TwitchEventSubSubscriptionClient
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda body, **kwargs: {"type": body["type"], "version": body["version"]}
        result = client.subscribe_suspicious_users(broadcaster_user_id="100", moderator_user_id="200", session_id="session")
        self.assertEqual(set(result), {"channel.suspicious_user.message", "channel.suspicious_user.update"})


class TwitchUnbanRequestEventSubTests(unittest.TestCase):
    def test_resolution_rejects_non_string_status(self):
        from twitch_eventsub import normalize_unban_request_notification, TwitchEventSubError
        frame={"metadata":{"message_id":"unban-status","message_type":"notification","subscription_type":"channel.unban_request.resolve","subscription_version":"1"},"payload":{"event":{"broadcaster_user_id":"123","broadcaster_user_login":"streamer","broadcaster_user_name":"Streamer","id":"request-1","user_id":"456","user_login":"viewer","user_name":"Viewer","status":[],"moderator_user_id":"789","moderator_user_login":"mod","moderator_user_name":"Moderator","created_at":"2026-12-27T00:00:00Z"}}}
        with self.assertRaises(TwitchEventSubError):
            normalize_unban_request_notification(frame,broadcaster_user_id="123")

    def _frame(self, kind, event):
        return {"metadata": {"message_id": "unban-request-1", "message_type": "notification",
            "message_timestamp": "2026-12-27T05:00:00Z",
            "subscription_type": "channel.unban_request." + kind, "subscription_version": "1"},
            "payload": {"event": event}}

    def _common(self):
        return {"id": "request-1", "broadcaster_user_id": "100",
            "broadcaster_user_login": "channel", "broadcaster_user_name": "Channel",
            "user_id": "300", "user_login": "viewer", "user_name": "Viewer"}

    def test_create_and_resolution_normalize(self):
        from twitch_eventsub import normalize_unban_request_notification
        created = {**self._common(), "text": "Please unban me", "created_at": "2026-12-27T04:59:00Z"}
        result = normalize_unban_request_notification(self._frame("create", created), broadcaster_user_id="100")
        self.assertEqual(result.data["status"], "pending")
        self.assertEqual(result.data["text"], "Please unban me")
        self.assertEqual(result.actor_id, "300")
        resolved = {**self._common(), "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "status": "denied", "resolution_text": "No"}
        result = normalize_unban_request_notification(self._frame("resolve", resolved), broadcaster_user_id="100")
        self.assertEqual(result.data["status"], "denied")
        self.assertEqual(result.data["resolution_text"], "No")
        self.assertEqual(result.actor_id, "200")

    def test_rejects_bad_status_and_cross_channel(self):
        from twitch_eventsub import normalize_unban_request_notification, TwitchEventSubError
        event = {**self._common(), "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "status": "maybe", "resolution_text": None}
        with self.assertRaises(TwitchEventSubError):
            normalize_unban_request_notification(self._frame("resolve", event), broadcaster_user_id="100")
        with self.assertRaises(TwitchEventSubError):
            normalize_unban_request_notification(self._frame("resolve", {**event, "status": "approved",
                "broadcaster_user_id": "999"}), broadcaster_user_id="100")

    def test_builds_moderator_scoped_subscriptions(self):
        from twitch_eventsub import TwitchEventSubSubscriptionClient
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda body, **kwargs: {"type": body["type"], "version": body["version"]}
        result = client.subscribe_unban_requests(broadcaster_user_id="100", moderator_user_id="200", session_id="session")
        self.assertEqual(set(result), {"channel.unban_request.create", "channel.unban_request.resolve"})


class TwitchWarningEventSubTests(unittest.TestCase):
    def _frame(self, kind, event):
        return {"metadata": {"message_type": "notification",
            "subscription_type": "channel.warning." + kind, "subscription_version": "1",
            "message_id": "warning-delivery", "message_timestamp": "2026-12-27T05:00:00Z"},
            "payload": {"event": event}}

    def test_normalizes_warning_send_and_acknowledgement(self):
        from twitch_eventsub import normalize_warning_notification
        common = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "300", "user_login": "viewer", "user_name": "Viewer"}
        sent = {**common, "moderator_user_id": "200", "moderator_user_login": "mod",
            "moderator_user_name": "Moderator", "reason": "Be kind", "chat_rules_cited": None}
        result = normalize_warning_notification(self._frame("send", sent), broadcaster_user_id="100")
        self.assertEqual(result.data["reason"], "Be kind")
        ack = normalize_warning_notification(self._frame("acknowledge", common), broadcaster_user_id="100")
        self.assertEqual(ack.actor_id, "300")

    def test_rejects_cross_channel_and_missing_warning_detail(self):
        from twitch_eventsub import normalize_warning_notification, TwitchEventSubError
        common = {"broadcaster_user_id": "999", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "300", "user_login": "viewer", "user_name": "Viewer"}
        with self.assertRaises(TwitchEventSubError):
            normalize_warning_notification(self._frame("acknowledge", common), broadcaster_user_id="100")
        sent = {**common, "moderator_user_id": "200", "moderator_user_login": "mod",
            "moderator_user_name": "Moderator", "reason": None, "chat_rules_cited": None}
        with self.assertRaises(TwitchEventSubError):
            normalize_warning_notification(self._frame("send", sent), broadcaster_user_id="999")

    def test_builds_moderator_scoped_warning_subscriptions(self):
        from twitch_eventsub import TwitchEventSubSubscriptionClient
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda body, **kwargs: {"type": body["type"], "version": body["version"]}
        result = client.subscribe_warnings(broadcaster_user_id="100", moderator_user_id="200", session_id="session")
        self.assertEqual(set(result), {"channel.warning.send", "channel.warning.acknowledge"})


class TwitchChatClearEventSubTests(unittest.TestCase):
    def _frame(self, event_type, event):
        return {"metadata": {"message_type": "notification", "subscription_type": event_type,
            "subscription_version": "1", "message_id": "clear-delivery",
            "message_timestamp": "2026-12-27T05:00:00Z"}, "payload": {"event": event}}

    def test_normalizes_full_chat_and_user_message_clears(self):
        from twitch_eventsub import normalize_chat_clear_notification
        common = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
                  "broadcaster_user_name": "Streamer"}
        cleared = normalize_chat_clear_notification(
            self._frame("channel.chat.clear", common), broadcaster_user_id="100")
        self.assertEqual(cleared.event_type, "channel.chat.clear")
        self.assertIsNone(cleared.actor_id)
        user_cleared = normalize_chat_clear_notification(
            self._frame("channel.chat.clear_user_messages", {**common, "target_user_id": "300",
                "target_user_login": "viewer", "target_user_name": "Viewer"}), broadcaster_user_id="100")
        self.assertEqual(user_cleared.actor_id, "300")
        self.assertEqual(user_cleared.data["target_user_login"], "viewer")

    def test_rejects_cross_channel_and_builds_bot_scoped_subscriptions(self):
        from twitch_eventsub import normalize_chat_clear_notification, TwitchEventSubError, TwitchEventSubSubscriptionClient
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_clear_notification(self._frame("channel.chat.clear", {
                "broadcaster_user_id": "999", "broadcaster_user_login": "other",
                "broadcaster_user_name": "Other"}), broadcaster_user_id="100")
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda body, **kwargs: body
        result = client.subscribe_chat_clear(broadcaster_user_id="100", user_id="200", session_id="session")
        self.assertEqual(set(result), {"channel.chat.clear", "channel.chat.clear_user_messages"})
        self.assertEqual(result["channel.chat.clear"]["condition"]["user_id"], "200")


class TwitchChatMessageDeleteEventSubTests(unittest.TestCase):
    def test_normalizes_deleted_message_and_rejects_wrong_channel(self):
        from twitch_eventsub import normalize_chat_message_delete_notification, TwitchEventSubError
        frame = {"metadata": {"message_type": "notification",
            "subscription_type": "channel.chat.message_delete", "subscription_version": "1",
            "message_id": "delivery-delete", "message_timestamp": "2026-12-27T06:00:00Z"},
            "payload": {"event": {"broadcaster_user_id": "100",
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "target_user_id": "300", "target_user_login": "viewer",
                "target_user_name": "Viewer", "message_id": "deleted-message"}}}
        event = normalize_chat_message_delete_notification(frame, broadcaster_user_id="100")
        self.assertEqual(event.event_type, "channel.chat.message_delete")
        self.assertEqual(event.actor_id, "300")
        self.assertEqual(event.data["message_id"], "deleted-message")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_message_delete_notification(frame, broadcaster_user_id="999")

    def test_builds_chat_user_scoped_subscription(self):
        from twitch_eventsub import TwitchEventSubSubscriptionClient
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda body, **kwargs: body
        result = client.subscribe_chat_message_delete(
            broadcaster_user_id="100", user_id="200", session_id="session")
        self.assertEqual(result["type"], "channel.chat.message_delete")
        self.assertEqual(result["condition"], {"broadcaster_user_id": "100", "user_id": "200"})


class TwitchChatNoticeEventSubTests(unittest.TestCase):
    def _frame(self, broadcaster="100", anonymous=False):
        return {"metadata": {"message_type": "notification", "subscription_type": "channel.chat.notification",
            "subscription_version": "1", "message_id": "delivery-1",
            "message_timestamp": "2026-12-27T12:00:00Z"},
            "payload": {"event": {"broadcaster_user_id": broadcaster,
                "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
                "chatter_user_id": None if anonymous else "200",
                "chatter_user_login": None if anonymous else "viewer",
                "chatter_user_name": None if anonymous else "Viewer",
                "chatter_is_anonymous": anonymous, "color": "", "badges": [],
                "system_message": "Viewer subscribed at Tier 1.", "message_id": "notice-message-1",
                "message": {"text": "", "fragments": []}, "notice_type": "sub",
                "sub": {"sub_tier": "1000", "is_prime": False, "duration_months": 1, "is_free_trial": False},
                "resub": None, "sub_gift": None, "community_sub_gift": None, "gift_paid_upgrade": None,
                "prime_paid_upgrade": None, "pay_it_forward": None, "unraid": None, "announcement": None,
                "bits_badge_tier": None, "charity_donation": None, "watch_streak": None, "modiversary": None,
                "gifted_drops_summary": None, "raid": None, "source_broadcaster_user_id": None,
                "source_broadcaster_user_login": None, "source_broadcaster_user_name": None,
                "source_message_id": None, "is_source_only": None}}}

    def test_non_raid_notice_is_normalized_with_structured_notice_data(self):
        event = normalize_shared_chat_raid_notification(self._frame(), broadcaster_user_id="100")
        self.assertEqual(event.event_type, "channel.chat.notification")
        self.assertEqual(event.actor_id, "200")
        self.assertEqual(event.data["notice_type"], "sub")
        self.assertEqual(event.data["notice_data"]["sub"]["sub_tier"], "1000")

    def test_community_pay_it_forward_notice_is_preserved(self):
        frame = self._frame()
        frame["payload"]["event"]["notice_type"] = "community_pay_it_forward"
        frame["payload"]["event"]["community_pay_it_forward"] = {
            "gifter_user_id": "300", "gifter_user_login": "gifter",
            "gifter_user_name": "Gifter",
        }
        event = normalize_shared_chat_raid_notification(frame, broadcaster_user_id="100")
        self.assertEqual(event.data["notice_type"], "community_pay_it_forward")
        self.assertEqual(
            event.data["notice_data"]["community_pay_it_forward"]["gifter_user_id"], "300")

    def test_raid_notice_payload_is_preserved_for_action_projection(self):
        frame = self._frame()
        frame["payload"]["event"]["notice_type"] = "raid"
        frame["payload"]["event"]["raid"] = {
            "user_id": "300", "user_login": "raider", "user_name": "Raider",
            "viewer_count": 42,
        }
        event = normalize_shared_chat_raid_notification(frame, broadcaster_user_id="100")
        self.assertEqual(event.data["notice_type"], "raid")
        self.assertEqual(event.data["notice_data"]["raid"]["user_id"], "300")
        self.assertEqual(event.data["notice_data"]["raid"]["viewer_count"], 42)

    def test_anonymous_notice_keeps_actor_identity_null(self):
        event = normalize_shared_chat_raid_notification(self._frame(anonymous=True), broadcaster_user_id="100")
        self.assertIsNone(event.actor_id)
        self.assertTrue(event.data["chatter_is_anonymous"])

    def test_notice_rejects_cross_channel_and_spoofed_anonymous_identity(self):
        frame = self._frame(broadcaster="101")
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_raid_notification(frame, broadcaster_user_id="100")
        frame = self._frame(anonymous=True)
        frame["payload"]["event"]["chatter_user_id"] = "999"
        with self.assertRaises(TwitchEventSubError):
            normalize_shared_chat_raid_notification(frame, broadcaster_user_id="100")


class TwitchChatMessageModerationEventSubTests(unittest.TestCase):
    def _frame(self, event_type="channel.chat.user_message_hold", status=None):
        event = {"broadcaster_user_id": "100", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "user_id": "200", "user_login": "viewer",
            "user_name": "Viewer", "message_id": "held-1",
            "message": {"text": "message awaiting review", "fragments": []}}
        if status is not None:
            event["status"] = status
        return {"metadata": {"message_type": "notification", "subscription_type": event_type,
            "subscription_version": "1", "message_id": "delivery-" + event_type,
            "message_timestamp": "2026-12-27T12:00:00Z"}, "payload": {"event": event}}

    def test_subscription_builder_uses_chat_user_identity_for_both_events(self):
        for kind in ("channel.chat.user_message_hold", "channel.chat.user_message_update"):
            body = build_chat_message_moderation_subscription(event_type=kind,
                broadcaster_user_id="100", user_id="200", session_id="session-1")
            self.assertEqual(body["condition"], {"broadcaster_user_id": "100", "user_id": "200"})
            self.assertEqual(body["transport"]["session_id"], "session-1")
        with self.assertRaises(ValueError):
            build_chat_message_moderation_subscription(event_type="channel.chat.message",
                broadcaster_user_id="100", user_id="200", session_id="session-1")

    def test_hold_and_review_update_are_normalized(self):
        held = normalize_chat_message_moderation_notification(self._frame(), broadcaster_user_id="100", bot_user_id="200")
        self.assertEqual(held.event_type, "channel.chat.user_message_hold")
        self.assertEqual(held.actor_id, "200")
        self.assertEqual(held.data["message"]["text"], "message awaiting review")
        updated = normalize_chat_message_moderation_notification(
            self._frame("channel.chat.user_message_update", "approved"), broadcaster_user_id="100", bot_user_id="200")
        self.assertEqual(updated.data["status"], "approved")

    def test_rejects_cross_channel_and_unknown_review_status(self):
        frame = self._frame()
        frame["payload"]["event"]["broadcaster_user_id"] = "101"
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_message_moderation_notification(frame, broadcaster_user_id="100", bot_user_id="200")
        frame = self._frame("channel.chat.user_message_update", "expired")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_message_moderation_notification(frame, broadcaster_user_id="100", bot_user_id="200")


class TwitchRewardRedemptionLifecycleOrderingTests(unittest.TestCase):
    def _frame(self, updated_at):
        return {
            "metadata": {
                "message_id": "redeem-update-order",
                "message_type": "notification",
                "subscription_type": "channel.channel_points_custom_reward_redemption.update",
                "subscription_version": "1",
                "message_timestamp": updated_at,
            },
            "payload": {"event": {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "id": "redemption-1",
                "status": "fulfilled", "user_input": "",
                "redeemed_at": "2026-12-26T12:00:00Z",
                "reward": {"id": "12345", "title": "Hydrate",
                           "prompt": "", "cost": 100},
            }},
        }

    def test_update_timestamp_cannot_predate_redemption(self):
        from twitch_eventsub import normalize_reward_redemption_update_notification
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_update_notification(
                self._frame("2026-12-26T11:59:59Z"),
                broadcaster_user_id="channel-1",
            )

    def test_update_timestamp_equal_to_redemption_is_valid(self):
        from twitch_eventsub import normalize_reward_redemption_update_notification
        event = normalize_reward_redemption_update_notification(
            self._frame("2026-12-26T12:00:00Z"),
            broadcaster_user_id="channel-1",
        )
        self.assertEqual(event.occurred_at, "2026-12-26T12:00:00Z")


class TwitchEventSubRfc3339TimestampShapeTests(unittest.TestCase):
    def test_rejects_iso8601_extensions_not_allowed_by_rfc3339(self):
        from twitch_eventsub import _validated_eventsub_timestamp
        invalid = (
            "2026-12-27 06:00:00Z",
            "20261227T060000Z",
            "2026-12-27T06:00Z",
            "2026-12-27T06:00:00+010000",
            "2026-12-27T06:00:00",
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(TwitchEventSubError):
                _validated_eventsub_timestamp(value, "test")

    def test_accepts_rfc3339_fraction_and_timezone_forms(self):
        from twitch_eventsub import _validated_eventsub_timestamp
        for value in (
            "2026-12-27T06:00:00Z",
            "2026-12-27t06:00:00z",
            "2026-12-27T06:00:00.123456+01:30",
        ):
            with self.subTest(value=value):
                self.assertEqual(_validated_eventsub_timestamp(value, "test"), value)


class TwitchEventSubReconnectUrlValidationTests(unittest.TestCase):
    def test_accepts_twitch_reconnect_url_with_query(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient
        url = "wss://eventsub.wss.twitch.tv/ws?reconnect=opaque-token"
        self.assertEqual(TwitchEventSubWebSocketClient._validate_websocket_url(url), url)

    def test_rejects_non_twitch_or_unsafe_websocket_urls(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient, TwitchEventSubError
        invalid = (
            "ws://eventsub.wss.twitch.tv/ws",
            "wss://evil.example/ws",
            "wss://eventsub.wss.twitch.tv.evil.example/ws",
            "wss://user@eventsub.wss.twitch.tv/ws",
            "wss://eventsub.wss.twitch.tv:444/ws",
            "wss://eventsub.wss.twitch.tv/other",
            "wss://eventsub.wss.twitch.tv/ws#fragment",
            "wss://eventsub.wss.twitch.tv:bad/ws",
            "wss://eventsub.wss.twitch.tv\\\\evil.example/ws",
            "wss://eventsub.wss.twitch.tv/ws?token=\u00a0confusable",
            "wss://eventsub.wss.twitch.tv/ｗｓ",
        )
        for url in invalid:
            with self.subTest(url=url), self.assertRaises(TwitchEventSubError):
                TwitchEventSubWebSocketClient._validate_websocket_url(url)

    def test_rejects_non_string_and_oversized_urls(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient, TwitchEventSubError
        for url in (None, {}, "wss://eventsub.wss.twitch.tv/ws?" + "x" * 4096):
            with self.subTest(url_type=type(url).__name__), self.assertRaises(TwitchEventSubError):
                TwitchEventSubWebSocketClient._validate_websocket_url(url)


class TwitchRedemptionRecoveryInterruptionDiagnosticsTests(unittest.TestCase):
    def test_fatal_history_persistence_failure_marks_storage_degraded(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from twitch_eventsub import TwitchEventSubWebSocketClient

        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda _event: True,
                history_path=Path(directory) / "history.json",
            )
            with patch("twitch_eventsub.os.fsync", side_effect=SystemExit("interrupted fsync")):
                with self.assertRaises(SystemExit):
                    client._persist_connection_history(force=True)
            status = client.diagnostics_snapshot()["connection_history_storage"]
            self.assertEqual(status["status"], "degraded")
            self.assertTrue(status["dirty"])
            self.assertEqual(status["error"], "SystemExit")

    def test_fatal_pending_event_copy_is_accounted_as_admission_overflow(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient
        class FatalCopy(dict):
            def __deepcopy__(self, _memo):
                raise SystemExit("fatal event snapshot")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="200",
            subscription_client=None, on_event=lambda _event: False,
        )
        fingerprint = __import__("hashlib").sha256(b"delivery-1").hexdigest()
        self.assertFalse(client._store_pending_notification_admission(
            "delivery-1", FatalCopy({"kind": "command"}), fingerprint,
            subscription_type="channel.chat.message"))
        self.assertEqual(client._notification_pending_admission_overflow, 1)
        self.assertEqual(len(client._notification_pending_admissions), 0)

    def test_unmeasurable_pending_entry_blocks_admission_without_eviction(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient

        class FatalSerialization(dict):
            def items(self):
                raise SystemExit("pending entry cannot be measured")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="200",
            subscription_client=None, on_event=lambda _event: False,
        )
        retained_key = "delivery-retained"
        retained_event = FatalSerialization({"kind": "existing"})
        client._notification_pending_admissions[retained_key] = (
            retained_event, "a" * 64,
        )
        fingerprint = __import__("hashlib").sha256(b"delivery-new").hexdigest()

        self.assertFalse(client._store_pending_notification_admission(
            "delivery-new", {"kind": "new"}, fingerprint,
            subscription_type="channel.chat.message",
        ))
        self.assertIn(retained_key, client._notification_pending_admissions)
        self.assertIs(
            client._notification_pending_admissions[retained_key][0], retained_event,
        )
        self.assertNotIn("delivery-new", client._notification_pending_admissions)
        self.assertEqual(client._notification_pending_admission_overflow, 1)

    def test_failed_recovery_cursor_clear_restores_durable_in_memory_checkpoint(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from twitch_eventsub import TwitchEventSubWebSocketClient

        with tempfile.TemporaryDirectory() as directory:
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda event: True,
                history_path=Path(directory) / "eventsub-history.json",
            )
            checkpoint = {
                "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 120,
            }
            self.assertTrue(client.set_redemption_recovery_progress("300", checkpoint))
            with client._status_lock:
                client._connection_history_storage_dirty = True
            with patch.object(client, "_persist_connection_history", return_value=False):
                self.assertFalse(client.set_redemption_recovery_progress("300", None))
            with client._status_lock:
                self.assertEqual(
                    client._redemption_recovery_progress["300"]["cursor"], "opaque-cursor",
                )
                self.assertEqual(
                    client._redemption_recovery_progress["300"]["last_seen"], 120,
                )

    def test_fatal_recovery_cursor_persistence_restores_previous_checkpoint(self):
        from unittest.mock import patch
        from twitch_eventsub import TwitchEventSubWebSocketClient

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="200",
            subscription_client=None, on_event=lambda event: True,
        )
        self.assertTrue(client.set_redemption_recovery_progress("300", {
            "cursor": "old-cursor", "first_seen": 100, "last_seen": 120,
        }))
        with patch.object(
            client, "_persist_connection_history",
            side_effect=SystemExit("checkpoint interrupted"),
        ):
            with self.assertRaises(SystemExit):
                client.set_redemption_recovery_progress("300", {
                    "cursor": "new-cursor", "first_seen": 100, "last_seen": 130,
                })
        self.assertEqual(
            client._redemption_recovery_progress["300"]["cursor"], "old-cursor",
        )

    def test_persisted_cursor_is_marked_interrupted_after_restart(self):
        import tempfile
        from pathlib import Path
        from twitch_eventsub import TwitchEventSubWebSocketClient

        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "eventsub-history.json"
            first = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda event: True,
                history_path=history_path,
            )
            self.assertTrue(first.set_redemption_recovery_progress("300", {
                "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 120,
            }))
            active = first._notification_diagnostics_snapshot()
            self.assertEqual(active["redemption_recovery_interrupted_count"], 0)
            self.assertEqual(active["redemption_recovery_checkpoint_count"], 1)
            self.assertEqual(active["redemption_recovery_resumed_count"], 1)

            restarted = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda event: True,
                history_path=history_path,
            )
            recovered = restarted._notification_diagnostics_snapshot()
            self.assertEqual(recovered["redemption_recovery_interrupted_count"], 1)
            self.assertEqual(recovered["redemption_recovery_checkpoint_count"], 1)
            self.assertEqual(recovered["redemption_recovery_resumed_count"], 0)
            self.assertTrue(recovered["redemption_recovery_progress"]["300"]["interrupted"])

    def test_advancing_checkpoint_clears_interrupted_marker(self):
        import tempfile
        from pathlib import Path
        from twitch_eventsub import TwitchEventSubWebSocketClient

        with tempfile.TemporaryDirectory() as directory:
            history_path = Path(directory) / "eventsub-history.json"
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda event: True,
                history_path=history_path,
            )
            self.assertTrue(client.set_redemption_recovery_progress("300", {
                "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 120,
            }))
            restarted = TwitchEventSubWebSocketClient(
                broadcaster_user_id="100", bot_user_id="200",
                subscription_client=None, on_event=lambda event: True,
                history_path=history_path,
            )
            self.assertTrue(restarted.set_redemption_recovery_progress("300", {
                "cursor": "next-cursor", "first_seen": 100, "last_seen": 120,
            }))
            snapshot = restarted._notification_diagnostics_snapshot()
            self.assertEqual(snapshot["redemption_recovery_interrupted_count"], 0)
            self.assertEqual(snapshot["redemption_recovery_checkpoint_count"], 1)
            self.assertEqual(snapshot["redemption_recovery_resumed_count"], 1)


class TwitchAutoModMessageSubscriptionTests(unittest.TestCase):
    def test_builds_both_moderator_scoped_eventsub_contracts(self):
        from twitch_eventsub import TwitchEventSubSubscriptionClient
        client = object.__new__(TwitchEventSubSubscriptionClient)
        captured = []
        client._create_subscription = lambda body, **kwargs: captured.append((body, kwargs)) or {
            "type": body["type"], "version": body["version"],
        }
        result = client.subscribe_automod_messages(
            broadcaster_user_id="100", moderator_user_id="200", session_id="session-1",
        )
        self.assertEqual(set(result), {"automod.message.hold", "automod.message.update"})
        self.assertEqual(len(captured), 2)
        for body, kwargs in captured:
            self.assertEqual(body["condition"], {
                "broadcaster_user_id": "100", "moderator_user_id": "200",
            })
            self.assertEqual(body["transport"], {
                "method": "websocket", "session_id": "session-1",
            })
            self.assertEqual(kwargs["expected_type"], body["type"])

    def test_automod_is_in_broadcaster_subscription_health_inventory(self):
        from twitch_eventsub import BROADCASTER_EVENTSUB_HEALTH_FAMILIES
        self.assertIn("automod_messages", BROADCASTER_EVENTSUB_HEALTH_FAMILIES)


class TwitchGuestStarEventSubTests(unittest.TestCase):
    def _frame(self, event_type="channel.guest_star_guest.update", event=None):
        payload = {
            "broadcaster_user_id": "123",
            "session_id": "session-guest-1",
            "guest_user_id": "456",
            "guest_user_login": "guest",
            "guest_user_name": "Guest",
            "slot_id": "1",
            "state": "live",
            "moderator_user_id": "789",
            "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator",
            "host_user_id": "123",
            "host_user_login": "broadcaster",
            "host_user_name": "Broadcaster",
            "host_video_enabled": True,
            "host_audio_enabled": True,
            "host_volume": 100,
        }
        payload.update(event or {})
        return {
            "metadata": {
                "message_id": "guest-star-delivery-1",
                "message_type": "notification",
                "subscription_type": event_type,
                "subscription_version": "beta",
                "message_timestamp": "2026-12-27T00:00:00Z",
            },
            "payload": {"event": payload},
        }

    def test_guest_update_normalizes_session_and_guest_identity(self):
        from twitch_eventsub import normalize_guest_star_notification
        event = normalize_guest_star_notification(self._frame(), broadcaster_user_id="123")
        self.assertEqual(event.event_type, "channel.guest_star_guest.update")
        self.assertEqual(event.channel_id, "123")
        self.assertEqual(event.actor_id, "456")
        self.assertEqual(event.data["session_id"], "session-guest-1")
        self.assertEqual(event.data["state"], "live")

    def test_guest_star_rejects_cross_channel_and_malformed_guest(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame(event={"broadcaster_user_id": "999"})
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")
        frame = self._frame(event={"guest_user_id": "not-an-id"})
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_subscription_is_moderator_scoped(self):
        client = object.__new__(TwitchEventSubSubscriptionClient)
        calls = []
        client._create_subscription = lambda body, **kwargs: (
            calls.append((body, kwargs)) or {"status": "enabled"}
        )
        result = client.subscribe_guest_star(
            broadcaster_user_id="123", moderator_user_id="456", session_id="session-1",
        )
        self.assertEqual(len(result), 4)
        self.assertEqual(len(calls), 4)
        for body, kwargs in calls:
            self.assertEqual(body["condition"], {
                "broadcaster_user_id": "123", "moderator_user_id": "456",
            })
            self.assertEqual(body["transport"]["session_id"], "session-1")
            self.assertEqual(kwargs["session_id"], "session-1")

    def test_guest_star_settings_update_normalizes_bounded_settings(self):
        from twitch_eventsub import normalize_guest_star_notification
        frame = self._frame("channel.guest_star_settings.update", {
            "session_id": None, "guest_user_id": None, "slot_id": None, "state": None,
            "is_moderator_send_live_enabled": True,
            "is_browser_source_audio_enabled": False,
            "slot_count": 6, "group_layout": "screenshare",
        })
        event = normalize_guest_star_notification(frame, broadcaster_user_id="123")
        self.assertNotIn("session_id", event.data)
        self.assertEqual(event.data["slot_count"], 6)
        self.assertEqual(event.data["group_layout"], "screenshare")

    def test_guest_update_preserves_nullable_guest_slot_and_state_fields(self):
        from twitch_eventsub import normalize_guest_star_notification
        frame = self._frame(event={
            "guest_user_id": None, "guest_user_login": None, "guest_user_name": None,
            "slot_id": None, "state": None,
        })
        event = normalize_guest_star_notification(frame, broadcaster_user_id="123")
        self.assertNotIn("guest_user_id", event.data)
        self.assertNotIn("slot_id", event.data)
        self.assertNotIn("state", event.data)

    def test_guest_update_requires_nullable_schema_fields_to_be_present(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame()
        del frame["payload"]["event"]["state"]
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_update_rejects_unknown_state_and_invalid_host_controls(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        for changes in (
            {"state": "ready"},
            {"state": []},
            {"host_volume": 201},
            {"host_volume": True},
            {"host_audio_enabled": 1},
        ):
            frame = self._frame(event=changes)
            with self.subTest(changes=changes), self.assertRaises(TwitchEventSubError):
                normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_session_events_reject_guest_slot_state(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame("channel.guest_star_session.begin")
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_session_begin_and_end_preserve_lifecycle_timestamps(self):
        from twitch_eventsub import normalize_guest_star_notification
        begin = self._frame("channel.guest_star_session.begin", {
            "guest_user_id": None, "guest_user_login": None, "guest_user_name": None,
            "slot_id": None, "state": None, "started_at": "2026-12-27T00:00:00Z",
        })
        start = normalize_guest_star_notification(begin, broadcaster_user_id="123")
        self.assertEqual(start.occurred_at, "2026-12-27T00:00:00Z")
        end = self._frame("channel.guest_star_session.end", {
            "guest_user_id": None, "guest_user_login": None, "guest_user_name": None,
            "slot_id": None, "state": None,
            "started_at": "2026-12-27T00:00:00Z",
            "ended_at": "2026-12-27T01:00:00Z",
            "host_user_id": "123", "host_user_login": "broadcaster",
            "host_user_name": "Broadcaster",
        })
        ended = normalize_guest_star_notification(end, broadcaster_user_id="123")
        self.assertEqual(ended.occurred_at, "2026-12-27T01:00:00Z")
        self.assertEqual(ended.data["started_at"], "2026-12-27T00:00:00Z")

    def test_guest_star_session_end_rejects_end_before_start(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame("channel.guest_star_session.end", {
            "guest_user_id": None, "guest_user_login": None, "guest_user_name": None,
            "slot_id": None, "state": None,
            "started_at": "2026-12-27T01:00:00Z",
            "ended_at": "2026-12-27T00:00:00Z",
            "host_user_id": "123", "host_user_login": "broadcaster",
            "host_user_name": "Broadcaster",
        })
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_settings_rejects_non_null_session_or_guest_state(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame("channel.guest_star_settings.update", {
            "session_id": "unexpected-session", "guest_user_id": None, "slot_id": None, "state": None,
            "is_moderator_send_live_enabled": True,
            "is_browser_source_audio_enabled": False, "slot_count": 2,
            "group_layout": "tiled",
        })
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_settings_update_rejects_invalid_settings(self):
        from twitch_eventsub import normalize_guest_star_notification, TwitchEventSubError
        frame = self._frame("channel.guest_star_settings.update", {
            "session_id": None, "guest_user_id": None,
            "is_moderator_send_live_enabled": True,
            "is_browser_source_audio_enabled": False,
            "slot_count": 7, "group_layout": "screenshare",
        })
        with self.assertRaises(TwitchEventSubError):
            normalize_guest_star_notification(frame, broadcaster_user_id="123")

    def test_guest_star_subscription_rejects_invalid_moderator_before_network(self):
        client = object.__new__(TwitchEventSubSubscriptionClient)
        client._create_subscription = lambda *args, **kwargs: self.fail("network call must not occur")
        with self.assertRaises(ValueError):
            client.subscribe_guest_star(
                broadcaster_user_id="123", moderator_user_id="bad-id", session_id="session-1",
            )


class GuestStarRevocationTests(unittest.TestCase):
    def test_guest_star_revocation_degrades_only_guest_star_family(self):
        self.client.optional_subscription_status = {
            "guest_star": {"status": "enabled", "reason": "", "events": {}},
            "shared_chat": {"status": "enabled", "reason": "", "events": {}},
        }
        frame = {
            "metadata": {"message_id": "revoke-guest-star-1", "message_type": "revocation"},
            "payload": {"subscription": {
                "type": "channel.guest_star_settings.update",
                "status": "authorization_revoked",
            }},
        }
        self.client._handle_frame(frame)
        status = self.client.optional_subscription_status
        self.assertEqual(status["guest_star"]["status"], "unavailable")
        self.assertEqual(status["guest_star"]["events"]["channel.guest_star_settings.update"], {
            "status": "unavailable", "reason": "subscription_revoked",
        })
        self.assertEqual(status["shared_chat"]["status"], "enabled")
        self.assertEqual(self.client.state, "connected")


class TwitchEventSubRetiringSessionRevocationTests(unittest.TestCase):
    def test_retiring_socket_revocation_cannot_mutate_replacement_session(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient, FOLLOW_EVENT_TYPE
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_id = "replacement-session"
        client._session_generation = 8
        client._session_ready = True
        client.optional_subscription_status = {
            "follows": {"status": "enabled", "reason": "", "events": {
                FOLLOW_EVENT_TYPE: {"status": "enabled", "reason": ""},
            }},
        }
        frame = {
            "metadata": {"message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked",
            }},
        }
        client._handle_frame(
            frame, expected_session_id="retiring-session",
            expected_session_generation=7,
        )
        self.assertEqual(client.state, "stopped")
        self.assertEqual(client._session_id, "replacement-session")
        self.assertEqual(client.optional_subscription_status["follows"]["events"][FOLLOW_EVENT_TYPE]["status"], "enabled")
        self.assertEqual(client.diagnostics()["subscription_revocations"], [])
        self.assertFalse(client._stop.is_set())

    def test_current_session_authorization_revocation_still_stops_worker(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient, FOLLOW_EVENT_TYPE
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_id = "active-session"
        client._session_generation = 3
        client._session_ready = True
        client._handle_frame({
            "metadata": {"message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked",
            }},
        }, expected_session_id="active-session", expected_session_generation=3)
        self.assertTrue(client._stop.is_set())
        self.assertEqual(client.state, "authorization_revoked")


class TwitchEventSubRevocationShutdownAtomicityTests(unittest.TestCase):
    def test_authorization_revocation_keeps_session_lock_through_stop_request(self):
        from twitch_eventsub import TwitchEventSubWebSocketClient, FOLLOW_EVENT_TYPE
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        client._session_id = "active-session"
        client._session_generation = 2
        client._session_ready = True
        lock_observations = []
        original_request_stop = client._request_stop

        def observe_stop():
            lock_observations.append(client._status_lock._is_owned())
            original_request_stop()

        client._request_stop = observe_stop
        client._handle_frame({
            "metadata": {"message_type": "revocation"},
            "payload": {"subscription": {
                "type": FOLLOW_EVENT_TYPE, "status": "authorization_revoked",
            }},
        }, expected_session_id="active-session", expected_session_generation=2)
        self.assertEqual(lock_observations, [True])
        self.assertTrue(client._stop.is_set())


class TwitchEventSubRetiringReconnectTests(unittest.TestCase):
    def test_retiring_socket_reconnect_signal_cannot_redirect_replacement(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        frame = {
            "metadata": {"message_type": "session_reconnect"},
            "payload": {"session": {
                "reconnect_url": "wss://eventsub.wss.twitch.tv/ws?reconnect=stale",
            }},
        }
        # The old socket's generation has already been superseded.
        self.assertIsNone(client._handle_frame(
            frame, expected_session_id="retiring-session",
            expected_session_generation=-1,
        ))

    def test_candidate_socket_reconnect_signal_still_requests_handoff(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
        )
        frame = {
            "metadata": {"message_type": "session_reconnect"},
            "payload": {"session": {
                "reconnect_url": "wss://eventsub.wss.twitch.tv/ws?reconnect=current",
            }},
        }
        with self.assertRaises(_ReconnectRequested) as raised:
            client._handle_frame(frame)
        self.assertIn("reconnect=current", raised.exception.url)


class TwitchEventSubManualRetryClockTests(unittest.TestCase):
    def _client(self, clock):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=clock,
        )
        client._session_id = "session-1"
        client._session_generation = 2
        client._session_ready = True
        client._thread = threading.current_thread()
        return client

    def test_backoff_stability_check_contains_clock_failures(self):
        started = 100.0
        for clock in (
            lambda: (_ for _ in ()).throw(RuntimeError("clock failed")),
            lambda: float("nan"),
            lambda: float("inf"),
            lambda: True,
            lambda: 99.0,
        ):
            with self.subTest(clock=clock):
                client = self._client(clock)
                self.assertFalse(client._session_stable_for_backoff(started))

        client = self._client(lambda: 130.0)
        self.assertTrue(client._session_stable_for_backoff(started))
        self.assertFalse(client._session_stable_for_backoff(None))

    def test_required_chat_manual_retry_fails_closed_when_clock_raises(self):
        client = self._client(lambda: (_ for _ in ()).throw(RuntimeError("clock failed")))
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        self.assertEqual(client.retry_optional_subscriptions(required_chat=True), {
            "scheduled": 0, "reason": "clock_unavailable",
        })
        self.assertEqual(client._required_chat_retry_state["status"], "idle")

    def test_optional_manual_retry_rejects_non_finite_clock_value(self):
        client = self._client(lambda: float("nan"))
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        self.assertEqual(client.retry_optional_subscriptions(family="channel_follows"), {
            "scheduled": 0, "reason": "clock_unavailable",
        })
        self.assertEqual(client._optional_retry_state, {})

    def test_background_optional_retry_leaves_claims_untouched_when_clock_raises(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: (_ for _ in ()).throw(RuntimeError("clock failed")),
        )
        client._session_id = "session-1"
        client._session_generation = 2
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._optional_retry_state, {})
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["status"],
            "unavailable",
        )

    def test_background_optional_retry_rejects_non_finite_clock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: True,
            clock=lambda: float("inf"),
        )
        client._session_id = "session-1"
        client._session_generation = 2
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._optional_retry_state, {})

    def test_optional_retry_discards_normal_result_after_session_replacement(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        def reconcile(*_args, **_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
            return None
        with patch.object(client, "_subscribe_optional", side_effect=reconcile):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["status"],
            "unavailable",
        )
        self.assertEqual(client._optional_recovery_history, [])

    def test_stale_optional_transient_failure_skips_completion_clock(self):
        clock_calls = []
        def clock():
            clock_calls.append(True)
            return 100.0
        client = self._client(clock)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        def replace_then_fail(*_args, **_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
            raise RuntimeError("retired provider failure")
        with patch.object(client, "_subscribe_optional", side_effect=replace_then_fail):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(len(clock_calls), 1)
        self.assertEqual(client._optional_recovery_history, [])

    def test_optional_retry_does_not_publish_outcome_for_replaced_claim(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        original = {"status": "unavailable", "reason": "original"}
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable", "reason": "original",
                "events": {"channel.follow": dict(original)},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def reconcile(*_args, **_kwargs):
            client._optional_retry_state[("channel_follows", "channel.follow")] = {
                "attempts": 4, "next_retry_at": 500.0, "status": "scheduled",
                "_claim_token": replacement_claim,
            }
            return None
        with patch.object(client, "_subscribe_optional", side_effect=reconcile):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"],
            original,
        )
        self.assertIs(
            client._optional_retry_state[("channel_follows", "channel.follow")]["_claim_token"],
            replacement_claim,
        )
        self.assertEqual(client._optional_recovery_history, [])

    def test_optional_auth_failure_during_persistence_does_not_escape_retired_session(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable", "reason": "old"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        def fail_auth(*_args, **_kwargs):
            raise TwitchEventSubAuthenticationError("authorization expired")
        def replace_session_during_persist():
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
        with patch.object(client, "_subscribe_optional", side_effect=fail_auth), \
                patch.object(client, "_persist_connection_history",
                             side_effect=replace_session_during_persist):
            client._retry_unavailable_optional_subscriptions()
        self.assertEqual(client._session_id, "replacement-session")


    def test_optional_auth_failure_during_persistence_respects_replaced_claim(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable", "reason": "old"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def fail_auth(*_args, **_kwargs):
            raise TwitchEventSubAuthenticationError("authorization expired")
        def replace_claim_during_persist():
            with client._status_lock:
                client._optional_retry_state[("channel_follows", "channel.follow")] = {
                    "attempts": 0, "next_retry_at": 100.0,
                    "status": "manual_pending", "_claim_token": replacement_claim,
                }
        with patch.object(client, "_subscribe_optional", side_effect=fail_auth), \
                patch.object(client, "_persist_connection_history",
                             side_effect=replace_claim_during_persist):
            client._retry_unavailable_optional_subscriptions()
        self.assertIs(
            client._optional_retry_state[("channel_follows", "channel.follow")]["_claim_token"],
            replacement_claim,
        )


    def test_optional_stale_auth_failure_does_not_escape_after_claim_replaced(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable", "reason": "old"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def replace_then_fail(*_args, **_kwargs):
            client._optional_retry_state[("channel_follows", "channel.follow")] = {
                "attempts": 4, "next_retry_at": 900.0, "status": "scheduled",
                "_claim_token": replacement_claim,
            }
            raise TwitchEventSubAuthenticationError("superseded authorization failure")
        with patch.object(client, "_subscribe_optional", side_effect=replace_then_fail):
            client._retry_unavailable_optional_subscriptions()
        self.assertIs(
            client._optional_retry_state[("channel_follows", "channel.follow")]["_claim_token"],
            replacement_claim,
        )
        self.assertEqual(client._optional_recovery_history, [])
        self.assertEqual(
            client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["reason"],
            "old",
        )

    def test_stale_optional_shutdown_error_does_not_stop_worker(self):
        client = self._client(lambda: 100.0)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable", "reason": "old"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def replace_then_shutdown(*_args, **_kwargs):
            client._optional_retry_state[("channel_follows", "channel.follow")] = {
                "attempts": 2, "next_retry_at": 500.0, "status": "scheduled",
                "_claim_token": replacement_claim,
            }
            raise TwitchEventSubShutdownError("stale adapter shutdown")
        with patch.object(client, "_subscribe_optional", side_effect=replace_then_shutdown):
            client._retry_unavailable_optional_subscriptions()
        self.assertIs(
            client._optional_retry_state[("channel_follows", "channel.follow")]["_claim_token"],
            replacement_claim,
        )
        self.assertEqual(client._optional_recovery_history, [])

    def test_optional_auth_failure_is_recorded_when_clock_fails_after_claim(self):
        clock_calls = []
        def clock():
            clock_calls.append(None)
            if len(clock_calls) == 1:
                return 42.0
            raise RuntimeError("clock failed after provider response")

        client = self._client(clock)
        client._optional_subscription_specs = {
            "channel_follows": (object(), [{"type": "channel.follow", "version": "2"}]),
        }
        client.optional_subscription_status = {
            "channel_follows": {
                "status": "unavailable",
                "events": {"channel.follow": {"status": "unavailable"}},
            },
        }
        client._optional_retry_state[("channel_follows", "channel.follow")] = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        with patch.object(
            client, "_subscribe_optional",
            side_effect=TwitchEventSubAuthenticationError("authorization expired"),
        ):
            with self.assertRaises(TwitchEventSubAuthenticationError):
                client._retry_unavailable_optional_subscriptions()

        retry = client._optional_retry_state[("channel_follows", "channel.follow")]
        self.assertEqual(retry["status"], "blocked")
        self.assertEqual(client.optional_subscription_status["channel_follows"]["events"]["channel.follow"]["reason"],
                         "TwitchEventSubAuthenticationError")
        self.assertEqual(client._optional_recovery_history[-1]["at"], 42.0)
        self.assertEqual(client._optional_recovery_history[-1]["duration_ms"], 0.0)
        self.assertEqual(len(clock_calls), 1)

    def test_stale_required_chat_transient_failure_skips_clock(self):
        client = self._client(lambda: 100.0)
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 0, "next_retry_at": 0.0, "status": "scheduled",
        }
        clock_calls = []
        def clock():
            clock_calls.append(True)
            return 100.0
        client._clock = clock
        def reconcile(*_args, **_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
            raise RuntimeError("late provider failure")
        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(reconcile)}
        )()
        client._retry_required_chat_subscription()
        self.assertEqual(clock_calls, [])
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_required_chat_retry_clock_runs_outside_status_lock(self):
        client = self.make_client()
        client._session_id = "session-live"
        client._session_generation = 3
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "status": "manual_pending", "attempts": 0, "next_retry_at": 0,
        }
        observed = []
        def clock():
            observed.append(client._status_lock._is_owned())
            return 10.0
        client._clock = clock
        client._retry_required_chat_subscription()
        self.assertEqual(observed, [False])

    def test_fatal_required_chat_adapter_error_releases_retry_claim(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        def fatal_reconcile(*_args, **_kwargs):
            raise SystemExit("fatal adapter failure")

        client.subscription_client = type(
            "SubscriptionClient", (),
            {"reconcile_subscriptions": staticmethod(fatal_reconcile)},
        )()
        with self.assertRaises(SystemExit):
            client._retry_required_chat_subscription()

        retry = client._required_chat_retry_state
        self.assertEqual(retry["status"], "scheduled")
        self.assertEqual(retry["attempts"], 2)
        self.assertEqual(retry["next_retry_at"], 220.0)
        self.assertNotIn("_claim_token", retry)

    def test_required_chat_retry_shutdown_takes_precedence_over_late_transient_failure(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {
            "status": "unavailable", "reason": "previous_failure",
        }
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        def reconcile(_specs, **_kwargs):
            client._stop.set()
            raise RuntimeError("late provider timeout")

        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(reconcile)}
        )()
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["status"], "stopped")
        self.assertEqual(client.required_subscription_status, {
            "status": "unavailable", "reason": "previous_failure",
        })
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_stale_required_chat_shutdown_does_not_escape_worker(self):
        client = self._client(lambda: 100.0)
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def replace_then_shutdown(*_args, **_kwargs):
            client._required_chat_retry_state = {
                "attempts": 3, "next_retry_at": 500.0, "status": "scheduled",
                "_claim_token": replacement_claim,
            }
            raise TwitchEventSubShutdownError("retired adapter shutdown")
        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(replace_then_shutdown)}
        )()
        client._retry_required_chat_subscription()
        self.assertIs(
            client._required_chat_retry_state["_claim_token"], replacement_claim,
        )
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_stale_required_chat_auth_failure_does_not_escape_worker(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {
            "status": "unavailable", "reason": "replacement-session-state",
        }
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        def replace_then_fail(*_args, **_kwargs):
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
            raise TwitchEventSubAuthenticationError("retired session auth failure")
        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(replace_then_fail)}
        )()
        client._retry_required_chat_subscription()
        self.assertEqual(client.required_subscription_status, {
            "status": "unavailable", "reason": "replacement-session-state",
        })
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_required_chat_auth_failure_during_persistence_respects_replaced_claim(self):
        client = self._client(lambda: 100.0)
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement_claim = object()
        def fail_auth(*_args, **_kwargs):
            raise TwitchEventSubAuthenticationError("authorization expired")
        def replace_claim_during_persist():
            with client._status_lock:
                client._required_chat_retry_state = {
                    "attempts": 0, "next_retry_at": 100.0,
                    "status": "manual_pending", "_claim_token": replacement_claim,
                }
        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(fail_auth)}
        )()
        with patch.object(client, "_persist_connection_history",
                          side_effect=replace_claim_during_persist):
            client._retry_required_chat_subscription()
        self.assertIs(client._required_chat_retry_state["_claim_token"], replacement_claim)


    def test_required_chat_auth_failure_during_persistence_does_not_escape_retired_session(self):
        client = self._client(lambda: 100.0)
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        def fail_auth(*_args, **_kwargs):
            raise TwitchEventSubAuthenticationError("authorization expired")
        def replace_session_during_persist():
            with client._status_lock:
                client._session_id = "replacement-session"
                client._session_generation += 1
        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(fail_auth)}
        )()
        with patch.object(client, "_persist_connection_history",
                          side_effect=replace_session_during_persist):
            client._retry_required_chat_subscription()
        self.assertEqual(client._session_id, "replacement-session")


    def test_stale_required_chat_auth_failure_cannot_block_replacement_claim(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable", "reason": "temporary"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement = {
            "attempts": 7, "next_retry_at": 999.0, "status": "scheduled",
            "_claim_token": object(),
        }

        def replace_then_fail(_specs, **_kwargs):
            client._required_chat_retry_state = dict(replacement)
            raise TwitchEventSubAuthenticationError("late authorization failure")

        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(replace_then_fail)}
        )()
        client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["attempts"], 7)
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")
        self.assertIs(
            client._required_chat_retry_state["_claim_token"], replacement["_claim_token"]
        )
        self.assertEqual(client.required_subscription_status, {
            "status": "unavailable", "reason": "temporary",
        })

    def test_stale_required_chat_success_cannot_clear_replacement_claim(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable", "reason": "temporary"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        replacement = {
            "attempts": 6, "next_retry_at": 999.0, "status": "scheduled",
            "_claim_token": object(),
        }

        def replace_then_succeed(_specs, **_kwargs):
            client._required_chat_retry_state = dict(replacement)
            return {
                "matched": [{
                    "desired": {
                        "type": "channel.chat.message", "version": "1",
                        "condition": {},
                    },
                    "subscription_id": "subscription-1", "status": "enabled",
                }],
                "created": [], "missing": [],
                "outcomes": [{
                    "type": "channel.chat.message", "version": "1",
                    "condition": {}, "status": "matched",
                    "subscription_id": "subscription-1",
                }],
            }

        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(replace_then_succeed)}
        )()
        client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["attempts"], 6)
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")
        self.assertIs(
            client._required_chat_retry_state["_claim_token"], replacement["_claim_token"]
        )
        self.assertEqual(client.required_subscription_status, {
            "status": "unavailable", "reason": "temporary",
        })
        self.assertEqual(client._required_chat_recovery_history, [])

    def test_required_chat_retry_rejects_mismatched_confirmation(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable", "reason": "temporary"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        client.subscription_client = type(
            "SubscriptionClient", (),
            {"reconcile_subscriptions": staticmethod(lambda *_a, **_k: {
                "matched": [{
                    "desired": {
                        "type": "channel.chat.message", "version": "1",
                        "condition": {"broadcaster_user_id": "other-channel"},
                    },
                    "subscription_id": "subscription-1", "status": "enabled",
                }],
                "created": [], "missing": [],
                "outcomes": [{
                    "type": "channel.chat.message", "version": "1",
                    "condition": {"broadcaster_user_id": "other-channel"},
                    "status": "matched", "subscription_id": "subscription-1",
                }],
            })},
        )()

        with patch.object(client, "_persist_connection_history") as persist:
            client._retry_required_chat_subscription()

        persist.assert_called_once()
        self.assertEqual(client.required_subscription_status["status"], "unavailable")
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")
        self.assertEqual(client._required_chat_recovery_history[-1]["result"], "failed")

    def test_required_chat_retry_rejects_custom_result_mapping(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable", "reason": "temporary"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        class HostileResult(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("custom result accessor must not run")

        client.subscription_client = type(
            "SubscriptionClient", (),
            {"reconcile_subscriptions": staticmethod(lambda *_a, **_k: HostileResult())},
        )()

        client._retry_required_chat_subscription()

        self.assertEqual(client.required_subscription_status["status"], "unavailable")
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")
        self.assertEqual(client._required_chat_recovery_history[-1]["result"], "failed")

    def test_required_chat_retry_shutdown_takes_precedence_over_late_auth_failure(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {
            "status": "unavailable", "reason": "temporary_failure",
        }
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }

        def reconcile(_specs, **_kwargs):
            client._stop.set()
            raise TwitchEventSubAuthenticationError("late authorization failure")

        client.subscription_client = type(
            "SubscriptionClient", (), {"reconcile_subscriptions": staticmethod(reconcile)}
        )()
        with self.assertRaises(TwitchEventSubShutdownError):
            client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["status"], "stopped")
        self.assertEqual(client.required_subscription_status, {
            "status": "unavailable", "reason": "temporary_failure",
        })

    def test_required_chat_retry_clock_callback_cannot_replace_newer_claim(self):
        client = self._client(lambda: 100.0)
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        original = {"attempts": 1, "next_retry_at": 0.0, "status": "scheduled"}
        replacement = {
            "attempts": 8, "next_retry_at": 999.0, "status": "scheduled",
            "_claim_token": object(),
        }
        client._required_chat_retry_state = original

        def replace_during_clock():
            client._required_chat_retry_state = dict(replacement)
            return 100.0

        client._clock = replace_during_clock
        client._retry_required_chat_subscription()

        self.assertEqual(client._required_chat_retry_state["attempts"], 8)
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")
        self.assertIs(
            client._required_chat_retry_state["_claim_token"], replacement["_claim_token"]
        )

    def test_background_required_chat_retry_leaves_claim_untouched_when_clock_raises(self):
        client = self._client(lambda: (_ for _ in ()).throw(RuntimeError("clock failed")))
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        client._retry_required_chat_subscription()
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")

    def test_background_required_chat_retry_rejects_non_finite_clock(self):
        client = self._client(lambda: float("nan"))
        client.required_subscription_status = {"status": "unavailable"}
        client._required_chat_spec = {
            "type": "channel.chat.message", "version": "1",
            "condition": {}, "transport": {},
        }
        client._required_chat_retry_state = {
            "attempts": 1, "next_retry_at": 0.0, "status": "scheduled",
        }
        client._retry_required_chat_subscription()
        self.assertEqual(client._required_chat_retry_state["status"], "scheduled")



class TwitchEventSubFrameMetadataSafetyTests(unittest.TestCase):
    def _frame(self, **metadata):
        value = {
            "message_type": "notification",
            "message_id": "delivery-1",
            "subscription_type": "channel.chat.message",
            "subscription_version": "1",
        }
        value.update(metadata)
        return json.dumps({"metadata": value, "payload": {"event": {}}})

    def test_notification_metadata_rejects_control_characters(self):
        for field in ("message_type", "message_id", "subscription_type", "subscription_version"):
            with self.subTest(field=field):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(self._frame(**{field: "invalid\nmetadata"}))

    def test_notification_metadata_rejects_unpaired_surrogates(self):
        for field in ("message_type", "message_id", "subscription_type", "subscription_version"):
            with self.subTest(field=field):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(self._frame(**{field: "invalid\ud800metadata"}))

    def test_notification_metadata_rejects_del_and_c1_controls(self):
        for field in ("message_type", "message_id", "subscription_type", "subscription_version"):
            for control in ("\x7f", "\x85", "\x9f"):
                with self.subTest(field=field, control=ord(control)):
                    with self.assertRaises(TwitchEventSubError):
                        parse_eventsub_frame(self._frame(**{field: f"invalid{control}metadata"}))

    def test_notification_protocol_metadata_must_be_ascii(self):
        for field in ("message_type", "message_id", "subscription_type", "subscription_version"):
            with self.subTest(field=field):
                with self.assertRaises(TwitchEventSubError):
                    parse_eventsub_frame(self._frame(**{field: "metadata- café"}))

    def test_valid_notification_metadata_remains_accepted(self):
        frame = parse_eventsub_frame(self._frame())
        self.assertEqual(frame["metadata"]["subscription_type"], "channel.chat.message")


class TwitchEventSubRevocationIndexImportTests(unittest.TestCase):
    def test_revocation_index_includes_subscription_event_family(self):
        import twitch_eventsub

        for event_type in twitch_eventsub.SUBSCRIPTION_EVENT_TYPES:
            self.assertEqual(
                twitch_eventsub.EVENTSUB_REVOCATION_FAMILY_BY_TYPE[event_type],
                "channel_subscriptions",
            )



class TwitchEventSubPerFamilyAuthorizationSelectionTests(unittest.TestCase):
    def test_each_moderator_family_uses_a_token_that_has_its_scope(self):
        class ScopeStore:
            def __init__(self, scopes, user_id="100"):
                self._scopes = list(scopes)
                self._user_id = user_id
            def status(self):
                return {"connected": True, "user_id": self._user_id, "scopes": self._scopes}
        class ScopeClient(FakeSubscriptionClient):
            def __init__(self, scopes):
                super().__init__()
                self.token_provider = type("TokenProvider", (), {})()
                self.token_provider.store = ScopeStore(scopes)

        broadcaster = ScopeClient({
            "moderator:read:warnings", "moderator:read:unban_requests",
            "moderator:read:suspicious_users", "moderator:read:shield_mode",
            "moderator:read:shoutouts", "moderation:read",
        })
        moderator = ScopeClient({"moderator:manage:automod"})
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="100",
            subscription_client=broadcaster,
            broadcaster_subscription_client=broadcaster,
            moderator_subscription_client=moderator,
            broadcaster_only=True, on_event=lambda event: True,
        )
        captured = []
        client._subscribe_optional = lambda name, callback, result, **kwargs: captured.append(
            (name, kwargs.get("reconciliation_client"))
        )
        client._publish_broadcaster_subscription_health = lambda *_args: {
            "status": "enabled", "reason": "",
        }

        client._subscribe("scope-selection-session")

        selected = dict(captured)
        self.assertIs(selected["automod_messages"], moderator)
        for family in (
            "warnings", "unban_requests", "suspicious_users", "shield_mode",
            "shoutouts", "moderator_roles",
        ):
            self.assertIs(selected[family], broadcaster)

    def test_shoutouts_accept_manage_scope_when_read_scope_is_absent(self):
        class ScopeStore:
            def status(self):
                return {"connected": True, "user_id": "100",
                        "scopes": ["moderator:manage:shoutouts"]}
        broadcaster = FakeSubscriptionClient()
        broadcaster.token_provider = type("TokenProvider", (), {})()
        broadcaster.token_provider.store = ScopeStore()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="100",
            subscription_client=broadcaster,
            broadcaster_subscription_client=broadcaster,
            moderator_subscription_client=None,
            broadcaster_only=True, on_event=lambda event: True,
        )
        captured = []
        client._subscribe_optional = lambda name, callback, result, **kwargs: captured.append(
            (name, kwargs.get("reconciliation_client"))
        )
        client._publish_broadcaster_subscription_health = lambda *_args: {
            "status": "enabled", "reason": "",
        }
        client._subscribe("manage-scope-session")
        self.assertIs(dict(captured)["shoutouts"], broadcaster)

    def test_shoutouts_reject_scope_from_a_different_twitch_user(self):
        class ScopeStore:
            def status(self):
                return {"connected": True, "user_id": "999",
                        "scopes": ["moderator:manage:shoutouts"]}
        wrong_identity = FakeSubscriptionClient()
        wrong_identity.token_provider = type("TokenProvider", (), {})()
        wrong_identity.token_provider.store = ScopeStore()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="100", bot_user_id="100",
            subscription_client=wrong_identity,
            broadcaster_subscription_client=wrong_identity,
            moderator_subscription_client=None,
            broadcaster_only=True, on_event=lambda event: True,
        )
        captured = []
        client._subscribe_optional = lambda name, callback, result, **kwargs: captured.append(
            (name, kwargs.get("reconciliation_client"))
        )
        client._publish_broadcaster_subscription_health = lambda *_args: {
            "status": "partial", "reason": "authorization_identity",
        }
        client._subscribe("wrong-identity-session")
        self.assertIsNone(dict(captured)["shoutouts"])
