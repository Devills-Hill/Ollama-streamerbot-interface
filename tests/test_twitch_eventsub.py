"""Fixture-driven tests for the Twitch EventSub protocol boundary."""
import json
import unittest

from twitch_eventsub import (
    EVENTSUB_URL, SUBSCRIPTIONS_URL, TwitchEventSubError,
    TwitchEventSubSubscriptionClient, build_chat_message_subscription,
    normalize_chat_notification, parse_eventsub_frame,
)


class FakeTokenProvider:
    def get_valid_access_token(self):
        return "user-access-token"


class FakeResponse:
    def __init__(self, status=202, payload=None):
        self.status_code = status
        self.payload = payload if payload is not None else {"data": [{
            "id": "sub-1", "status": "enabled", "type": "channel.chat.message",
            "transport": {"session_id": "session-1"},
        }]}

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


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
                "message": {"text": "hello"},
            }},
        }

    def test_parse_validates_json_envelope_and_frame_size(self):
        parsed = parse_eventsub_frame(json.dumps(self.frame()))
        self.assertEqual(parsed["metadata"]["message_id"], "delivery-1")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame("not json")
        with self.assertRaises(TwitchEventSubError):
            parse_eventsub_frame(" " * (256 * 1024 + 1))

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

    def test_notification_maps_provider_delivery_id_and_chat_identity(self):
        event = normalize_chat_notification(
            self.frame(), broadcaster_user_id="channel-1", bot_user_id="bot-1"
        )
        self.assertEqual(event.delivery_id, "delivery-1")
        self.assertEqual(event.deduplication_key, "twitch:twitch:delivery-1")
        self.assertEqual(event.channel_id, "channel-1")
        self.assertEqual(event.actor_id, "viewer-1")
        self.assertEqual(event.data["message"], "hello")
        self.assertEqual(event.data["user"], "viewer")

    def test_notification_rejects_wrong_channel_or_missing_delivery_id(self):
        frame = self.frame()
        frame["payload"]["event"]["broadcaster_user_id"] = "other"
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")
        frame = self.frame()
        frame["metadata"].pop("message_id")
        with self.assertRaises(TwitchEventSubError):
            normalize_chat_notification(frame, broadcaster_user_id="channel-1", bot_user_id="bot-1")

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


if __name__ == "__main__":
    unittest.main()
