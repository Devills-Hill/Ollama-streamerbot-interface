"""Contract tests for the composed native Twitch provider adapter."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from provider_contracts import NormalizedEvent, OutboundMessage, ProviderIdentity
from twitch_provider_adapter import NativeTwitchProviderAdapter


class FakeOAuth:
    def __init__(self, bot_id="bot-1"):
        self.store = Mock()
        self.store.status.return_value = {
            "connected": True, "user_id": bot_id,
            "scopes": ["user:read:chat", "user:write:chat"],
        }

    def get_valid_access_token(self):
        return "fixture-token"


class FakeSocket:
    def __init__(self, bot_user_id="bot-1"):
        self.bot_user_id = bot_user_id
        self.state = "stopped"
        self.started = 0
        self.stopped = 0

    def start(self):
        self.started += 1
        self.state = "connected"

    def stop(self):
        self.stopped += 1
        self.state = "stopped"


class NativeTwitchProviderAdapterTests(unittest.TestCase):
    def make_adapter(self, root, socket=None, oauth=None, sender=None, callback=None):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=callback or (lambda event: None),
            oauth_client=oauth or FakeOAuth(), websocket_client=socket,
            chat_sender=sender or Mock(),
        )

    def test_identity_is_broadcaster_scoped_and_platform_neutral(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            self.assertEqual(adapter.identity, ProviderIdentity("twitch", "twitch", "channel-1"))

    def test_connect_starts_eventsub_only_after_bot_scope_validation(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            adapter.connect()
            self.assertEqual(socket.started, 1)
            self.assertTrue(adapter.is_connected)
            adapter.disconnect()
            self.assertEqual(socket.stopped, 1)

    def test_missing_chat_scope_prevents_socket_start(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value["scopes"] = ["user:read:chat"]
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket, oauth=oauth)
            with self.assertRaises(RuntimeError):
                adapter.connect()
            self.assertEqual(socket.started, 0)

    def test_changed_bot_identity_requires_adapter_recreation(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket("old-bot")
            adapter = self.make_adapter(root, socket=socket)
            with self.assertRaises(RuntimeError):
                adapter.connect()
            self.assertEqual(socket.started, 0)

    def test_send_chat_delegates_to_native_sender(self):
        with tempfile.TemporaryDirectory() as root:
            sender = Mock()
            expected = Mock(status="sent")
            sender.send_chat.return_value = expected
            adapter = self.make_adapter(root, sender=sender)
            message = OutboundMessage("twitch", "hello")
            self.assertIs(adapter.send_chat(message), expected)
            sender.send_chat.assert_called_once_with(message)


if __name__ == "__main__":
    unittest.main()
