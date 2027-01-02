"""Regression tests for native Twitch adapter grant refresh across restarts."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from twitch_provider_adapter import NativeTwitchProviderAdapter


class FakeOAuth:
    def __init__(self):
        self.store = Mock()
        self.store.status.return_value = {
            "connected": True,
            "user_id": "100",
            "scopes": ["channel:read:subscriptions", "channel:read:redemptions"],
            "missing_required_scopes": [],
        }

    def get_valid_access_token(self):
        return "broadcaster-access-token"


class FakeBotOAuth:
    def __init__(self):
        self.store = Mock()
        self.store.status.return_value = {
            "connected": True,
            "user_id": "bot-1",
            "scopes": ["user:read:chat", "user:write:chat", "moderator:read:followers"],
        }

    def get_valid_access_token(self):
        return "bot-access-token"


class FakeManagedWebSocket:
    def __init__(self, *args, **kwargs):
        self.bot_user_id = kwargs.get("bot_user_id", "bot-1")
        self.subscription_client = kwargs.get("subscription_client")
        self.broadcaster_subscription_client = kwargs.get("broadcaster_subscription_client")
        self.state = "stopped"
        self.starts = 0

    def start(self, *, on_status=None):
        self.on_status = on_status
        self.starts += 1
        self.state = "connected"

    def stop(self):
        self.state = "stopped"
        return True


class BroadcasterGrantRestartTests(unittest.TestCase):
    def setUp(self):
        self.websocket_patcher = patch(
            "twitch_provider_adapter.TwitchEventSubWebSocketClient", FakeManagedWebSocket
        )
        self.websocket_patcher.start()

    def tearDown(self):
        self.websocket_patcher.stop()

    def make_adapter(self, root, broadcaster_oauth, websocket):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root,
            broadcaster_user_id="100",
            on_event=lambda event: None,
            oauth_client=FakeBotOAuth(),
            broadcaster_oauth_client=broadcaster_oauth,
            websocket_client=websocket,
        )

    def test_eventsub_subscription_clients_are_pinned_to_their_socket_users(self):
        with tempfile.TemporaryDirectory() as root:
            broadcaster = FakeOAuth()
            websocket = FakeManagedWebSocket()
            adapter = self.make_adapter(root, broadcaster, websocket)

            adapter.connect()

            self.assertEqual(adapter._subscription_client.expected_user_id, "bot-1")
            self.assertEqual(adapter._broadcaster_websocket.subscription_client.expected_user_id, "100")
            adapter.disconnect()

    def test_revoked_broadcaster_grant_is_removed_before_restarted_worker(self):
        with tempfile.TemporaryDirectory() as root:
            broadcaster = FakeOAuth()
            websocket = FakeManagedWebSocket()
            adapter = self.make_adapter(root, broadcaster, websocket)

            adapter.connect()
            first_client = adapter._broadcaster_subscription_client
            self.assertIsNotNone(first_client)
            self.assertIs(first_client.token_provider, broadcaster)

            adapter.disconnect()
            broadcaster.store.status.return_value = {
                "connected": False,
                "user_id": "100",
                "scopes": [],
                "missing_required_scopes": ["channel:read:subscriptions", "channel:read:redemptions"],
            }

            adapter.connect()

            self.assertIsNone(adapter._websocket.broadcaster_subscription_client)
            self.assertIsNone(adapter._broadcaster_subscription_client)
            self.assertEqual(websocket.starts, 2)

    def test_changed_broadcaster_grant_is_refreshed_on_restart(self):
        with tempfile.TemporaryDirectory() as root:
            broadcaster = FakeOAuth()
            websocket = FakeManagedWebSocket()
            adapter = self.make_adapter(root, broadcaster, websocket)

            adapter.connect()
            first_client = adapter._broadcaster_subscription_client
            adapter.disconnect()

            replacement_grant = FakeOAuth()
            adapter.broadcaster_oauth = replacement_grant
            adapter.connect()

            self.assertIsNot(adapter._broadcaster_subscription_client, first_client)
            self.assertIs(adapter._broadcaster_subscription_client.token_provider, replacement_grant)


if __name__ == "__main__":
    unittest.main()
