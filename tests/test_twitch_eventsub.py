"""Fixture-driven tests for the Twitch EventSub protocol boundary."""
import json
import unittest
import threading
import websocket
import requests
from twitch_user_oauth import TwitchUserOAuthTransientError

from twitch_eventsub import (
    EVENTSUB_URL, SUBSCRIPTIONS_URL, TwitchEventSubError, TwitchEventSubTransientError,
    TwitchEventSubShutdownError,
    TwitchEventSubDeadlineError,
    TwitchEventSubSubscriptionClient, build_chat_message_subscription,
    build_chat_notification_subscription, normalize_shared_chat_raid_notification,
    normalize_chat_notification, normalize_stream_lifecycle_notification,
    normalize_follow_notification, build_follow_subscription,
    build_ad_break_begin_subscription, normalize_ad_break_begin_notification,
    normalize_raid_notification, build_raid_subscription,
    build_stream_lifecycle_subscription, parse_eventsub_frame,
    TwitchEventSubWebSocketClient, _ReconnectRequested,
)


class TwitchAdBreakEventSubTests(unittest.TestCase):
    def frame(self, **overrides):
        event = {
            "duration_seconds": 90, "started_at": "2026-12-24T12:00:00Z",
            "is_automatic": True, "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer",
            "requester_user_id": "channel-1", "requester_user_login": "streamer",
            "requester_user_name": "Streamer",
        }
        event.update(overrides)
        return {
            "metadata": {"message_type": "notification",
                         "subscription_type": "channel.ad_break.begin",
                         "message_id": "ad-delivery-1"},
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
    def frame(self, message_type="notification"):
        return {
            "metadata": {
                "message_id": "delivery-1", "message_type": message_type,
                "subscription_type": "channel.chat.message",
                "message_timestamp": "2026-12-23T12:00:00Z",
            },
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "chatter_user_id": "viewer-1",
                "chatter_user_login": "viewer", "chatter_user_name": "Viewer",
                "message_id": "chat-message-1", "message": {"text": "hello"},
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
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(),
            on_event=lambda event: (_ for _ in ()).throw(SystemExit("callback failure")),
        )
        client._handle_frame(self.frame())
        self.assertEqual(client._notification_admitted, 0)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_callback_errors, 1)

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

    def test_old_session_notification_does_not_refresh_replacement_keepalive(self):
        clock = {"now": 250.0}
        received = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: received.append(event) or True,
            clock=lambda: clock["now"],
        )
        client._last_activity = 100.0
        client._handle_frame(self.frame(), update_activity=False)
        self.assertEqual(len(received), 1)
        self.assertEqual(client._last_activity, 100.0)
        client._handle_frame(
            {"metadata": {"message_type": "session_keepalive"}}, update_activity=True,
        )
        self.assertEqual(client._last_activity, 250.0)

    def test_notification_decoded_before_stop_is_not_admitted_after_shutdown(self):
        admitted = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda event: admitted.append(event) or True,
        )
        client._stop.set()
        client._handle_frame(self.frame())
        self.assertEqual(admitted, [])
        self.assertEqual(client._notification_admitted, 0)

    def test_rejected_event_is_counted_without_transport_failure(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=object(), on_event=lambda _event: False,
        )
        client._handle_frame(self.frame())
        self.assertEqual(client._notification_admitted, 0)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_callback_errors, 0)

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
    def test_reward_redemption_subscription_and_notification_validation(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE, normalize_reward_redemption_notification
        frame = {
            "metadata": {"message_id": "redeem-delivery-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "id": "redemption-1", "status": "unfulfilled",
                "user_input": "hello", "redeemed_at": "2026-12-23T12:15:00Z",
                "reward": {"id": "reward-1", "title": "Say hello", "prompt": "Type a greeting", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_notification(frame, broadcaster_user_id="channel-1")
        self.assertEqual(event.event_type, "channel.reward_redemption")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.delivery_id, "redeem-delivery-1")
        self.assertEqual(event.data["reward"]["title"], "Say hello")
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_notification(frame, broadcaster_user_id="other")
        broken = dict(frame)
        broken["payload"] = {"event": dict(frame["payload"]["event"], reward={
            "id": "reward-1", "title": "Say hello", "prompt": "Type a greeting", "cost": True,
        })}
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_notification(broken, broadcaster_user_id="channel-1")

    def test_reward_redemption_update_notification_is_normalized(self):
        from twitch_eventsub import (
            REWARD_REDEMPTION_UPDATE_TYPE,
            normalize_reward_redemption_update_notification,
        )
        frame = {
            "metadata": {"message_id": "update-delivery-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_UPDATE_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "id": "redemption-1", "status": "fulfilled",
                "user_input": "hello", "redeemed_at": "2026-12-24T12:15:00Z",
                "reward": {"id": "reward-1", "title": "Say hello", "prompt": "", "cost": 100},
            }},
        }
        event = normalize_reward_redemption_update_notification(
            frame, broadcaster_user_id="channel-1",
        )
        self.assertEqual(event.event_type, "channel.reward_redemption_update")
        self.assertEqual(event.data["status"], "fulfilled")
        self.assertEqual(event.delivery_id, "update-delivery-1")
        with self.assertRaises(TwitchEventSubError):
            normalize_reward_redemption_update_notification(
                frame, broadcaster_user_id="other",
            )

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

    def test_parse_validates_json_envelope_and_frame_size(self):
        parsed = parse_eventsub_frame(json.dumps(self.frame()))
        self.assertEqual(parsed["metadata"]["message_id"], "delivery-1")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame("not json")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame(" " * (256 * 1024 + 1))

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


    def test_chat_notification_subscription_is_bot_and_broadcaster_scoped(self):
        body = build_chat_notification_subscription(broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1")
        self.assertEqual(body["type"], "channel.chat.notification")
        self.assertEqual(body["version"], "1")
        self.assertEqual(body["condition"], {"broadcaster_user_id": "channel-1", "user_id": "bot-1"})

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
            self.frame(), broadcaster_user_id="channel-1", bot_user_id="bot-1"
        )
        self.assertEqual(event.delivery_id, "delivery-1")
        self.assertEqual(event.deduplication_key, "twitch:twitch:delivery-1")
        self.assertEqual(event.channel_id, "channel-1")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.data["message"], "hello")
        self.assertEqual(event.data["message_id"], "chat-message-1")
        self.assertEqual(event.data["user"], "viewer")

    def test_chat_notification_normalizes_only_documented_role_badges(self):
        frame = self.frame()
        frame["payload"]["event"]["badges"] = [
            {"set_id": "subscriber", "id": "12", "info": ""},
            {"set_id": "moderator", "id": "1", "info": ""},
            {"set_id": "unknown-custom", "id": "1", "info": ""},
        ]
        event = normalize_chat_notification(
            frame, broadcaster_user_id="channel-1", bot_user_id="bot-1"
        )
        self.assertEqual(event.data["roles"], ["moderator", "subscriber"])

    def test_chat_notification_derives_broadcaster_role_from_verified_identity(self):
        frame = self.frame()
        frame["payload"]["event"]["chatter_user_id"] = "channel-1"
        event = normalize_chat_notification(
            frame, broadcaster_user_id="channel-1", bot_user_id="bot-1"
        )
        self.assertEqual(event.data["roles"], ["broadcaster"])

    def test_chat_notification_rejects_malformed_role_badges(self):
        frame = self.frame()
        frame["payload"]["event"]["badges"] = [{"set_id": ["moderator"]}]
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(
                frame, broadcaster_user_id="channel-1", bot_user_id="bot-1"
            )

    def test_chat_notification_requires_real_message_id_separate_from_delivery_id(self):
        frame = self.frame()
        frame["payload"]["event"].pop("message_id")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")
        frame = self.frame()
        frame["payload"]["event"]["message_id"] = ["not-an-id"]
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")

    def test_notification_rejects_wrong_channel_or_missing_delivery_id(self):
        frame = self.frame()
        frame["payload"]["event"]["broadcaster_user_id"] = "other"
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")
        frame = self.frame()
        frame["metadata"].pop("message_id")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")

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

    def test_stream_lifecycle_notification_normalizes_delivery_and_channel(self):
        for event_type in ("stream.online", "stream.offline"):
            frame = {
                "metadata": {"message_id": "stream-delivery", "message_type": "notification",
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
            event = normalize_stream_lifecycle_notification(
                frame, broadcaster_user_id="channel-1",
            )
            self.assertEqual(event.event_type, event_type)
            self.assertEqual(event.delivery_id, "stream-delivery")
            self.assertEqual(event.channel_id, "channel-1")
        frame["payload"]["event"]["broadcaster_user_id"] = "other"
        with self.assertRaises(TwitchEventSubError):
            normalize_stream_lifecycle_notification(frame, broadcaster_user_id="channel-1")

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
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=self.subscriptions,
            on_event=self.events.append,
            on_status=lambda state, detail="": self.statuses.append((state, detail)),
            websocket_factory=lambda *args, **kwargs: FakeSocket(),
            clock=lambda: 100.0, sleeper=lambda delay: None,
        )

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
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=subscriptions, on_event=lambda event: True,
        )
        result = client._subscribe("fresh-session")
        self.assertEqual(len(calls), 1)
        desired, reconciled_session = calls[0]
        self.assertEqual(reconciled_session, "fresh-session")
        self.assertEqual(desired, [{
            "type": "channel.chat.message", "version": "1",
            "condition": {"broadcaster_user_id": "channel-1", "user_id": "bot-1"},
            "transport": {"method": "websocket", "session_id": "fresh-session"},
        }])
        self.assertEqual(result["subscription_id"], "already-enabled")
        self.assertEqual(result["session_id"], "fresh-session")
        self.assertEqual(subscriptions.lifecycle["session_id"], "fresh-session")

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

    def test_broadcaster_subscription_events_use_separate_authorized_client(self):
        class BroadcasterSubscriptions:
            def __init__(self): self.calls = []
            def subscribe_channel_subscriptions(self, **kwargs):
                self.calls.append(kwargs)
                return {"channel.subscribe": {"status": "enabled"}}
            def subscribe_reward_redemptions(self, **kwargs):
                self.calls.append(kwargs)
                return {"status": "enabled"}
        broadcaster = BroadcasterSubscriptions()
        self.client.broadcaster_subscription_client = broadcaster
        result = self.client._subscribe("session-1")
        self.assertEqual(broadcaster.calls, [
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
            {"broadcaster_user_id": "channel-1", "session_id": "session-1"},
        ])
        self.assertIn("channel_subscriptions", result)

    def test_subscription_notification_is_broadcaster_bound_and_normalized(self):
        from twitch_eventsub import normalize_subscription_notification
        frame = {
            "metadata": {"message_id": "sub-event-1", "message_type": "notification",
                         "subscription_type": "channel.subscription.message",
                         "message_timestamp": "2026-12-23T12:10:00Z"},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "cumulative_months": 4, "message": {"text": "Thanks!"},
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
                "cumulative_months": 4, "message": {"text": "Thanks!"},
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

        invalid_timestamp = json.loads(json.dumps(base))
        invalid_timestamp["metadata"]["message_timestamp"] = "x" * 81
        with self.assertRaises(TwitchEventSubError):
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

    def test_initial_welcome_subscribes_chat_and_stream_lifecycle(self):
        result = self.client._subscribe("session-1")
        self.assertEqual(self.subscriptions.sessions[0], {
            "broadcaster_user_id": "channel-1", "bot_user_id": "bot-1",
            "session_id": "session-1",
        })
        self.assertEqual(self.subscriptions.lifecycle, {
            "broadcaster_user_id": "channel-1", "session_id": "session-1",
        })
        self.assertEqual([item["type"] for item in result["stream_lifecycle"]],
                         ["stream.online", "stream.offline"])
        self.assertEqual(self.subscriptions.follow, {
            "broadcaster_user_id": "channel-1", "moderator_user_id": "bot-1",
            "session_id": "session-1",
        })
        self.assertEqual(result["follows"]["type"], "channel.follow")
        self.assertEqual(self.subscriptions.raid, {"broadcaster_user_id": "channel-1", "session_id": "session-1"})
        self.assertEqual(result["raids"]["type"], "channel.raid")

    def test_welcome_extracts_session_and_timeout(self):
        sock = FakeSocket([(websocket.ABNF.OPCODE_TEXT, json.dumps(self.welcome()))])
        self.assertEqual(self.client._welcome(sock), ("session-1", 10))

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

    def test_closed_socket_exception_is_normalized_as_transient(self):
        class ClosedSocket:
            def recv_data(self, control_frame=True):
                raise websocket.WebSocketConnectionClosedException("closed")

        with self.assertRaises(TwitchEventSubTransientError):
            self.client._read_json(ClosedSocket())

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

    def test_raid_notification_is_normalized_and_delivered(self):
        frame = {"metadata": {"message_id": "raid-1", "message_type": "notification", "subscription_type": "channel.raid"},
                 "payload": {"event": {"from_broadcaster_user_id": "raider-1", "from_broadcaster_user_login": "raider",
                                       "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "channel-1",
                                       "to_broadcaster_user_login": "channel", "to_broadcaster_user_name": "Channel", "viewers": 12}}}
        self.client._handle_frame(frame)
        self.assertEqual(self.events[-1].event_type, "channel.raid")
        self.assertEqual(self.events[-1].actor_id, "raider-1")
        self.assertEqual(self.events[-1].data["viewers"], 12)
    def test_reward_redemption_notification_is_dispatched(self):
        from twitch_eventsub import REWARD_REDEMPTION_TYPE
        frame = {
            "metadata": {"message_id": "redeem-1", "message_type": "notification",
                         "subscription_type": REWARD_REDEMPTION_TYPE},
            "payload": {"event": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "id": "redemption-1",
                "status": "unfulfilled", "user_input": "", "redeemed_at": "2026-12-23T12:15:00Z",
                "reward": {"id": "reward-1", "title": "Hello", "prompt": "", "cost": 100},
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

    def test_reconnect_message_preserves_exact_url(self):
        url = "wss://eventsub.wss.twitch.tv/ws?keepalive_timeout_seconds=30&opaque=1"
        frame = {
            "metadata": {"message_id": "reconnect-1", "message_type": "session_reconnect"},
            "payload": {"session": {"reconnect_url": url}},
        }
        with self.assertRaises(_ReconnectRequested) as raised:
            self.client._handle_frame(frame)
        self.assertEqual(raised.exception.url, url)



class TwitchEventSubBroadcasterAggregateStateTests(unittest.TestCase):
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

    def test_worker_exit_preserves_authorization_revoked_state(self):
        class RevokedWorker(TwitchEventSubWebSocketClient):
            def _connect(self, url):
                return FakeSocket()
            def _welcome(self, sock):
                return "session-1", 30
            def _subscribe(self, session_id):
                return {}
            def _serve(self, sock):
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

            def _serve(self, sock):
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
                            "message_id": "chat-1",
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
            def _serve(self, sock):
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
            def _serve(self, sock):
                self.serve_count += 1
                if self.serve_count == 1:
                    raise _ReconnectRequested(reconnect_url)
                self._stop.set()

        client = Worker()
        client._run()
        self.assertEqual(client.serve_count, 2)
        self.assertEqual({session for _, session in bot_calls}, {"initial-session"})
        self.assertEqual({session for _, session in broadcaster_calls}, {"initial-session"})
        self.assertEqual(len(bot_calls), 5)
        self.assertEqual(len(broadcaster_calls), 5)
        self.assertEqual(client._session_id, "handoff-session")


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

            def _serve(self, sock):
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

            def _serve(self, sock):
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
        self.assertFalse(client.start())
        release.set()
        first_thread = client._thread
        first_thread.join(timeout=1)
        self.assertFalse(first_thread.is_alive())
        self.assertEqual(client.state, "stopped")
        self.assertEqual(lifecycle_calls, [])

        client._connect = lambda url: FakeSocket()
        client._welcome = lambda sock, **kwargs: ("session-restarted", 10)
        client._subscribe = lambda session_id: {}
        client._serve = lambda sock: client._stop.set()
        self.assertTrue(client.start())
        second_thread = client._thread
        second_thread.join(timeout=1)
        self.assertFalse(second_thread.is_alive())
        self.assertEqual(client.state, "stopped")

if __name__ == "__main__":
    unittest.main()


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
            "wss://eventsub.wss.twitch.tv/ws?reconnect=1\\r\\nHost:attacker.invalid",
            "wss://eventsub.wss.twitch.tv/ws?reconnect=1\\t",
            "wss://eventsub.wss.twitch.tv/ws?" + "a" * 4100,
        ):
            with self.subTest(url=url):
                with self.assertRaises(TwitchEventSubError):
                    client._connect(url)
        self.assertEqual(calls, [])

    def test_connect_accepts_documented_eventsub_endpoint(self):
        calls = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            on_status=lambda state, detail="": None,
            websocket_factory=lambda url, **kwargs: calls.append(url) or FakeSocket(),
        )
        url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        client._connect(url)
        self.assertEqual(calls, [url])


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
                if desired[0]["type"] in {
                        "channel.channel_points_custom_reward_redemption.add",
                        "channel.subscription.gift"}:
                    raise TwitchEventSubError("per-type permanent failure")
                return {"matched": [{"subscription_id": "broadcaster-match"}],
                        "created": [], "missing": []}
            def subscribe_reward_redemptions(self, **kwargs):
                raise AssertionError("Broadcaster reconciliation should be used")
            def subscribe_channel_subscriptions(self, **kwargs):
                raise AssertionError("Broadcaster reconciliation should be used")
        broadcaster = Broadcaster()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=Bot(), broadcaster_subscription_client=broadcaster,
            on_event=lambda event: True,
        )
        result = client._subscribe("current-session")
        self.assertEqual(len(broadcaster.calls), 7)
        self.assertTrue(all(session == "current-session" for _, session in broadcaster.calls))
        self.assertEqual(broadcaster.calls[0][0][0]["type"],
                         "channel.channel_points_custom_reward_redemption.add")
        self.assertEqual(broadcaster.calls[0][0][0]["condition"],
                         {"broadcaster_user_id": "channel-1"})
        self.assertIn("channel.ad_break.begin", [specs[0]["type"] for specs, _ in broadcaster.calls])
        self.assertEqual(client.optional_subscription_status["ad_breaks"]["status"], "enabled")
        self.assertEqual(client.optional_subscription_status["reward_redemptions"]["status"], "unavailable")
        self.assertEqual(client.optional_subscription_status["channel_subscriptions"]["status"], "partial")
        self.assertEqual(result["channel_subscriptions"]["channel.subscription.gift"]["status"],
                         "unavailable")
        self.assertEqual(result["broadcaster_subscriptions"]["status"], "partial")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")


class TwitchEventSubOptionalSubscriptionIsolationTests(unittest.TestCase):
    def test_one_optional_subscription_failure_does_not_skip_siblings(self):
        calls = []
        class BotSubscriptions:
            def subscribe_chat_messages(self, **kwargs):
                calls.append("chat")
                return {"chat": {"status": "enabled"}}
            def subscribe_stream_lifecycle(self, **kwargs):
                calls.append("lifecycle")
                raise PermissionError("scope missing")
            def subscribe_follows(self, **kwargs):
                calls.append("follows")
                return {"status": "enabled"}
            def subscribe_raids(self, **kwargs):
                calls.append("raids")
                return {"status": "enabled"}
        class BroadcasterSubscriptions:
            def subscribe_reward_redemptions(self, **kwargs):
                calls.append("rewards")
                raise RuntimeError("not authorized")
            def subscribe_channel_subscriptions(self, **kwargs):
                calls.append("subscriptions")
                return {"status": "enabled"}
            def subscribe_ad_break_begin(self, **kwargs):
                calls.append("ad_breaks")
                return {"status": "enabled"}
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=BotSubscriptions(),
            broadcaster_subscription_client=BroadcasterSubscriptions(),
            on_event=lambda event: True,
        )
        result = client._subscribe("session-1")
        self.assertEqual(calls, ["chat", "lifecycle", "follows", "raids", "rewards", "subscriptions", "ad_breaks"])
        self.assertEqual(result["stream_lifecycle"]["status"], "unavailable")
        self.assertEqual(result["follows"]["status"], "enabled")
        self.assertEqual(result["raids"]["status"], "enabled")
        self.assertEqual(result["broadcaster_subscriptions"]["status"], "partial")
        self.assertEqual(client.broadcaster_subscriptions_status, "partial")
        self.assertEqual(client.optional_subscription_status["channel_subscriptions"]["status"], "enabled")

    def test_required_chat_subscription_failure_still_propagates(self):
        class BrokenChat:
            def subscribe_chat_messages(self, **kwargs):
                raise PermissionError("chat grant missing")
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=BrokenChat(), on_event=lambda event: True,
        )
        client.optional_subscription_status = {
            "follows": {"status": "enabled", "reason": ""},
            "raids": {"status": "enabled", "reason": ""},
        }
        client.broadcaster_subscriptions_status = "enabled"
        with self.assertRaises(PermissionError):
            client._subscribe("session-2")
        self.assertEqual(client.optional_subscription_status, {})
        self.assertEqual(client.broadcaster_subscriptions_status, "unavailable")
        self.assertEqual(client.broadcaster_subscriptions_error, "")


class TwitchEventSubReconnectStopOwnershipTests(unittest.TestCase):
    def test_stop_closes_replacement_socket_while_welcome_is_pending(self):
        welcome_entered = threading.Event()
        release_welcome = threading.Event()
        reconnect_url = "wss://eventsub.wss.twitch.tv/ws?reconnect=1"
        sockets = []

        class Socket:
            def __init__(self):
                self.closed = threading.Event()
            def close(self):
                self.closed.set()

        def connect(url):
            sock = Socket()
            sockets.append(sock)
            return sock

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            websocket_factory=connect,
        )
        welcome_count = []
        def welcome(sock, **kwargs):
            welcome_count.append(sock)
            if len(welcome_count) == 1:
                return "initial-session", 10
            welcome_entered.set()
            release_welcome.wait(timeout=2)
            return "replacement-session", 10
        def serve(sock):
            raise _ReconnectRequested(reconnect_url)
        client._welcome = welcome
        client._serve = serve
        client.start()
        self.assertTrue(welcome_entered.wait(timeout=1))
        self.assertEqual(len(sockets), 2)
        replacement = sockets[1]
        client.stop(timeout=0.01)
        self.assertTrue(replacement.closed.is_set())
        release_welcome.set()
        thread = client._thread
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())
        self.assertIsNone(client._socket)


class TwitchEventSubSocketPublicationTests(unittest.TestCase):
    def test_socket_cannot_be_published_after_stop_has_captured_socket(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        original = FakeSocket()
        late = FakeSocket()
        self.assertTrue(client._publish_socket(original))
        with client._socket_lock:
            client._stop.set()
            captured = client._socket
        self.assertIs(captured, original)
        self.assertFalse(client._publish_socket(late))
        self.assertIs(client._socket, original)


class TwitchEventSubShutdownStateReportingTests(unittest.TestCase):
    def test_internal_shutdown_request_waits_for_state_publication_lock(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        entered = threading.Event()
        with client._state_lock:
            thread = threading.Thread(
                target=lambda: (entered.set(), client._request_stop())
            )
            thread.start()
            self.assertTrue(entered.wait(timeout=1))
            self.assertFalse(client._stop.is_set())
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())
        self.assertTrue(client._stop.is_set())

    def test_status_notifications_remain_ordered_when_shutdown_overlaps_callback(self):
        callback_entered = threading.Event()
        release_callback = threading.Event()
        reported = []

        def on_status(state, detail=""):
            reported.append(state)
            if state == "connected":
                callback_entered.set()
                release_callback.wait(timeout=2)

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            on_status=on_status,
        )
        update_thread = threading.Thread(target=lambda: client._set_state("connected"))
        update_thread.start()
        self.assertTrue(callback_entered.wait(timeout=1))

        stop_thread = threading.Thread(target=lambda: client.stop(timeout=0.1))
        stop_thread.start()
        self.assertTrue(client._stop.wait(timeout=1))
        release_callback.set()
        update_thread.join(timeout=1)
        stop_thread.join(timeout=1)

        self.assertFalse(update_thread.is_alive())
        self.assertFalse(stop_thread.is_alive())
        self.assertEqual(reported, ["connected", "stopped"])
        self.assertEqual(client.state, "stopped")

    def test_late_active_state_is_ignored_after_shutdown_request(self):
        reported = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            on_status=lambda state, detail="": reported.append(state),
        )
        client._set_state("stopping")
        client._stop.set()
        client._set_state("connected")
        self.assertEqual(client.state, "stopping")
        self.assertEqual(reported, ["stopping"])

    def test_terminal_authorization_state_remains_reportable_during_shutdown(self):
        reported = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            on_status=lambda state, detail="": reported.append(state),
        )
        client._stop.set()
        client._set_state("authorization_revoked", "revoked")
        self.assertEqual(client.state, "authorization_revoked")
        self.assertEqual(reported, ["authorization_revoked"])


class TwitchEventSubInterruptibleWaitTests(unittest.TestCase):
    def test_shutdown_interrupts_default_retry_wait(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        entered = threading.Event()
        result = []

        def wait_for_retry():
            entered.set()
            result.append(client._wait(30.0))

        worker = threading.Thread(target=wait_for_retry, daemon=True)
        worker.start()
        self.assertTrue(entered.wait(timeout=1))
        client._request_stop()
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result, [True])

    def test_injected_sleeper_remains_available_for_deterministic_tests(self):
        delays = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            sleeper=delays.append,
        )
        self.assertFalse(client._wait(0.125))
        self.assertEqual(delays, [0.125])


class TwitchEventSubReconnectShutdownTests(unittest.TestCase):
    def test_reconnect_signal_after_shutdown_does_not_open_replacement_socket(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        connected_urls = []
        sockets = []

        def connect(url):
            connected_urls.append(url)
            sock = FakeSocket()
            sockets.append(sock)
            return sock

        def serve(_sock):
            client._request_stop()
            raise _ReconnectRequested("wss://eventsub.wss.twitch.tv/ws?session=reconnect")

        client._connect = connect
        client._welcome = lambda _sock, **_kwargs: ("session-1", 10)
        client._subscribe = lambda _session_id: None
        client._serve = serve
        self.assertTrue(client.start())
        client._thread.join(timeout=1)

        self.assertFalse(client._thread.is_alive())
        self.assertEqual(connected_urls, [EVENTSUB_URL])
        self.assertEqual(len(sockets), 1)
        self.assertTrue(sockets[0].closed)
        self.assertEqual(client.state, "stopped")


class TwitchEventSubChainedReconnectTests(unittest.TestCase):
    def test_reconnect_from_replacement_session_is_honoured(self):
        reconnect_one = "wss://eventsub.wss.twitch.tv/ws?session=reconnect-one"
        reconnect_two = "wss://eventsub.wss.twitch.tv/ws?session=reconnect-two"
        connected_urls = []
        sockets = []
        serve_count = []

        class Socket:
            def __init__(self):
                self.closed = False
            def close(self):
                self.closed = True

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
            sleeper=lambda delay: None,
        )

        def connect(url):
            connected_urls.append(url)
            sock = Socket()
            sockets.append(sock)
            return sock

        def serve(_sock):
            serve_count.append(len(serve_count) + 1)
            if len(serve_count) == 1:
                raise _ReconnectRequested(reconnect_one)
            if len(serve_count) == 2:
                raise _ReconnectRequested(reconnect_two)
            client._request_stop()

        client._connect = connect
        client._welcome = lambda _sock, **_kwargs: ("session", 10)
        client._subscribe = lambda _session_id: None
        client._serve = serve

        self.assertTrue(client.start())
        client._thread.join(timeout=2)

        self.assertFalse(client._thread.is_alive())
        self.assertEqual(connected_urls, [EVENTSUB_URL, reconnect_one, reconnect_two])
        self.assertEqual(len(sockets), 3)
        self.assertTrue(all(sock.closed for sock in sockets))
        self.assertEqual(client.state, "stopped")


class TwitchEventSubSubscriptionShutdownTests(unittest.TestCase):
    def test_shutdown_during_optional_reconciliation_skips_remaining_families(self):
        calls = []
        client = None

        class Reconciler:
            def reconcile_subscriptions(self, desired, *, session_id):
                event_type = desired[0]["type"]
                calls.append(event_type)
                if event_type == "stream.online":
                    client._request_stop()
                return {
                    "matched": [{"subscription_id": event_type, "status": "enabled"}],
                    "created": [], "missing": [],
                }

        reconciler = Reconciler()
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=reconciler,
            broadcaster_subscription_client=reconciler,
            on_event=lambda event: True,
        )

        result = client._subscribe("session-1")

        self.assertEqual(calls, [CHAT_MESSAGE_TYPE, "stream.online"])
        self.assertNotIn("follows", result)
        self.assertNotIn("raids", result)
        self.assertNotIn("reward_redemptions", result)
        self.assertNotIn("channel_subscriptions", result)


class TwitchEventSubWorkerSubscriptionShutdownTests(unittest.TestCase):
    def test_worker_does_not_serve_or_report_connected_after_subscription_shutdown(self):
        served = []
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(),
            on_event=lambda event: True,
        )

        class Socket(FakeSocket):
            pass

        client._connect = lambda _url: Socket()
        client._welcome = lambda _sock, **_kwargs: ("session-1", 10)

        def subscribe(_session_id):
            client._request_stop()

        client._subscribe = subscribe
        client._serve = lambda sock: served.append(sock)

        self.assertTrue(client.start())
        client._thread.join(timeout=1)

        self.assertFalse(client._thread.is_alive())
        self.assertEqual(served, [])
        self.assertEqual(client.state, "stopped")


class TwitchEventSubBoundedHTTPResponseTests(unittest.TestCase):
    def test_subscription_acknowledgement_rejects_oversized_streamed_body(self):
        response = FakeResponse(
            status=202, raw_body=b'{"data":[{"id":"' + b"x" * (1024 * 1024) + b'"}]}',
        )
        session = FakeSession(response)
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        with self.assertRaisesRegex(TwitchEventSubError, "invalid subscription response"):
            client.subscribe_chat_messages(
                broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1",
            )
        self.assertTrue(response.closed)
        self.assertEqual(response.requested_chunk_sizes, [4096])

    def test_streamed_acknowledgement_transport_failure_is_transient(self):
        class BrokenResponse(FakeResponse):
            def iter_content(self, chunk_size):
                raise requests.ConnectionError("simulated interrupted body")
                yield b""
        response = BrokenResponse()
        session = FakeSession(response)
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        with self.assertRaises(TwitchEventSubTransientError):
            client.subscribe_chat_messages(
                broadcaster_user_id="channel-1", bot_user_id="bot-1", session_id="session-1",
            )
        self.assertTrue(response.closed)

    def test_streamed_inventory_transport_failure_is_transient(self):
        class BrokenResponse(FakeResponse):
            def iter_content(self, chunk_size):
                raise requests.ConnectionError("simulated interrupted body")
                yield b""
        response = BrokenResponse(status=200)
        class Session:
            def get(self, url, **kwargs):
                return response
        client = TwitchEventSubSubscriptionClient(
            "client-id", FakeTokenProvider(), session=Session(),
        )
        with self.assertRaises(TwitchEventSubTransientError):
            client.list_subscriptions()
        self.assertTrue(response.closed)

    def test_inventory_rejects_oversized_streamed_body_and_closes_response(self):
        response = FakeResponse(status=200, raw_body=b" " * (4 * 1024 * 1024 + 1))
        class Session:
            def get(self, url, **kwargs):
                self.kwargs = kwargs
                return response
        session = Session()
        client = TwitchEventSubSubscriptionClient("client-id", FakeTokenProvider(), session=session)
        with self.assertRaisesRegex(TwitchEventSubError, "invalid EventSub inventory"):
            client.list_subscriptions()
        self.assertTrue(session.kwargs["stream"])
        self.assertEqual(session.kwargs["timeout"], (3, 5))
        self.assertTrue(response.closed)
        self.assertEqual(response.requested_chunk_sizes, [4096])


class TwitchEventSubIncompleteShutdownTests(unittest.TestCase):
    def test_stop_reports_worker_that_exceeds_shutdown_deadline(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        release = threading.Event()
        worker = threading.Thread(target=release.wait, name="blocked-eventsub-fixture")
        worker.start()
        client._thread = worker

        self.assertFalse(client.stop(timeout=0))
        self.assertEqual(client.state, "stopping")
        with self.assertRaisesRegex(RuntimeError, "still shutting down"):
            client.start()

        release.set()
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        self.assertTrue(client.stop(timeout=0))
        self.assertEqual(client.state, "stopped")

    def test_stop_rejects_non_finite_or_invalid_timeout(self):
        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        for timeout in (True, -1, float("inf"), float("nan"), "1"):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    client.stop(timeout=timeout)


class TwitchEventSubFatalIntegrationIsolationTests(unittest.TestCase):
    def test_fatal_socket_factory_failure_retries_without_terminating_worker(self):
        attempted = []
        served = []

        class Socket(FakeSocket):
            pass

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            sleeper=lambda delay: None,
        )

        def connect(url):
            attempted.append(url)
            if len(attempted) == 1:
                raise SystemExit("sensitive socket factory failure")
            return Socket()

        client._connect = connect
        client._welcome = lambda _sock, **_kwargs: ("session-1", 10)
        client._subscribe = lambda _session_id: None

        def serve(_sock):
            served.append(True)
            client._request_stop()

        client._serve = serve
        self.assertTrue(client.start())
        client._thread.join(timeout=2)

        self.assertFalse(client._thread.is_alive())
        self.assertEqual(attempted, [EVENTSUB_URL, EVENTSUB_URL])
        self.assertEqual(served, [True])
        self.assertEqual(client.state, "stopped")

    def test_fatal_status_observer_does_not_break_state_publication(self):
        def broken_status(_state, _detail):
            raise SystemExit("sensitive observer failure")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
            on_status=broken_status,
        )
        client._set_state("connected")
        self.assertEqual(client.state, "connected")


class TwitchEventSubFatalSocketShutdownTests(unittest.TestCase):
    def test_fatal_close_failure_does_not_skip_other_sockets_or_shutdown(self):
        close_attempts = []
        class BrokenSocket:
            def close(self):
                close_attempts.append("broken")
                raise SystemExit("sensitive socket close failure")
        class HealthySocket:
            def close(self):
                close_attempts.append("healthy")

        client = TwitchEventSubWebSocketClient(
            broadcaster_user_id="channel-1", bot_user_id="bot-1",
            subscription_client=FakeSubscriptionClient(), on_event=lambda event: True,
        )
        client._sockets = [BrokenSocket(), HealthySocket()]

        self.assertTrue(client.stop(timeout=0))
        self.assertEqual(close_attempts, ["broken", "healthy"])
        self.assertEqual(client.state, "stopped")
