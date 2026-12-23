import unittest
from unittest.mock import Mock

from streamerbot_provider_adapter import StreamerBotProviderAdapter


class StreamerBotProviderAdapterTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.events = []
        self.logs = []
        self.adapter = StreamerBotProviderAdapter(
            self.connection, instance_id="instance-1",
            on_event=self.events.append, on_log=self.logs.append,
        )

    def test_identity_and_lifecycle_delegate_to_existing_connection(self):
        self.assertEqual(self.adapter.identity.provider, "streamerbot")
        self.assertEqual(self.adapter.identity.account_id, "instance-1")
        self.adapter.connect()
        self.adapter.disconnect()
        self.connection.start.assert_called_once_with()
        self.connection.stop.assert_called_once_with()

    def test_event_is_normalized_without_fabricated_platform_or_delivery_id(self):
        self.adapter.handle_event({
            "source": "Twitch", "type": "Command.Triggered",
            "timestamp": "2026-12-23T12:00:00Z", "data": {"command": "!hello"},
        })
        self.assertEqual(len(self.events), 1)
        event = self.events[0]
        self.assertEqual(event.provider, "streamerbot")
        self.assertEqual(event.platform, "unknown")
        self.assertIsNone(event.channel_id)
        self.assertIsNone(event.delivery_id)
        self.assertIsNone(event.deduplication_key)
        self.assertEqual(event.data["payload"]["command"], "!hello")

    def test_malformed_and_oversized_events_are_dropped(self):
        self.adapter.handle_event({"source": "Twitch", "data": {}})
        self.adapter.handle_event({
            "source": "Twitch", "type": "Chat.Message",
            "data": {"text": "x" * 17000},
        })
        self.assertEqual(self.events, [])
        self.assertEqual(len(self.logs), 2)

    def test_capability_is_unknown_until_catalog_is_available(self):
        self.assertEqual(self.adapter.capabilities()[0].state, "unknown")
        self.connection.discovered = {"GetEvents": {"status": "ok", "events": []}}
        self.assertEqual(self.adapter.capabilities()[0].state, "supported")


if __name__ == "__main__":
    unittest.main()
