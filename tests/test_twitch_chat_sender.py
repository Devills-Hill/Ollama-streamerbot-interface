"""Offline tests for native Twitch Helix chat delivery."""
import unittest
import requests

from provider_contracts import OutboundMessage
from twitch_chat_sender import SEND_CHAT_URL, TwitchChatSender


class FakeStore:
    def __init__(self, connected=True, scopes=None, user_id="bot-1"):
        self.value = {"connected": connected, "user_id": user_id,
                      "scopes": scopes if scopes is not None else ["user:write:chat"]}

    def status(self):
        return self.value


class FakeTokens:
    def __init__(self, token="user-token"):
        self.store = FakeStore()
        self.token = token
        self.calls = 0

    def get_valid_access_token(self):
        self.calls += 1
        return self.token


class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self.payload = payload if payload is not None else {
            "data": [{"is_sent": True, "message_id": "msg-1"}]
        }
        self.content = b"{}"

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse()
        self.error = error
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise self.error
        return self.response


class TwitchChatSenderTests(unittest.TestCase):
    def make_sender(self, response=None, error=None, tokens=None):
        tokens = tokens or FakeTokens()
        session = FakeSession(response, error)
        return TwitchChatSender("client-1", tokens, "channel-1", session=session), session, tokens

    def test_sends_with_authorized_bot_identity_and_user_token(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "sent")
        self.assertEqual(result.delivery_id, "msg-1")
        url, call = session.calls[0]
        self.assertEqual(url, SEND_CHAT_URL)
        self.assertEqual(call["headers"], {"Authorization": "Bearer user-token", "Client-Id": "client-1"})
        self.assertEqual(call["json"], {
            "broadcaster_id": "channel-1", "sender_id": "bot-1", "message": "hello"
        })
        self.assertEqual(call["timeout"], (5, 15))

    def test_sends_reply_parent_message_id_to_twitch(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage(
            "twitch", "reply text", reply_parent_message_id="parent-message-7",
        ))
        self.assertEqual(result.status, "sent")
        self.assertEqual(session.calls[0][1]["json"], {
            "broadcaster_id": "channel-1", "sender_id": "bot-1",
            "message": "reply text", "reply_parent_message_id": "parent-message-7",
        })

    def test_rejected_acknowledgement_is_not_reported_as_sent(self):
        sender, _, _ = self.make_sender(FakeResponse(payload={"data": [{"is_sent": False}]}))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, "rejected")

    def test_missing_scope_fails_before_network(self):
        tokens = FakeTokens()
        tokens.store.value["scopes"] = ["user:read:chat"]
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(session.calls, [])

    def test_timeout_is_unknown_to_prevent_unsafe_retry(self):
        sender, _, _ = self.make_sender(error=requests.Timeout("sensitive"))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("sensitive", result.detail)

    def test_rate_limit_is_retryable(self):
        sender, _, _ = self.make_sender(FakeResponse(status=429))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status,
                         "retryable_failure")

    def test_non_twitch_platform_is_rejected(self):
        sender, _, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage("kick", "hello"))
        self.assertEqual(result.status, "permanent_failure")


    def test_authentication_and_policy_failures_are_not_retryable(self):
        for status, expected in ((401, "permanent_failure"), (403, "rejected"), (400, "rejected")):
            with self.subTest(status=status):
                sender, _, _ = self.make_sender(FakeResponse(status=status))
                self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, expected)

    def test_server_failure_is_retryable(self):
        sender, _, _ = self.make_sender(FakeResponse(status=503))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status,
                         "retryable_failure")

    def test_ambiguous_or_malformed_acknowledgement_is_unknown(self):
        for payload in ({}, {"data": []}, {"data": [{"is_sent": "true"}]}):
            with self.subTest(payload=payload):
                sender, _, _ = self.make_sender(FakeResponse(payload=payload))
                self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, "unknown")


if __name__ == "__main__":
    unittest.main()
