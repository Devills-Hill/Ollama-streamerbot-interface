"""Replay the versioned, synthetic Streamer.bot transport fixture corpus."""

import json
from pathlib import Path
import unittest

from streamerbot_connection import StreamerBotConnection
from support.streamerbot_simulator import InMemoryStreamerBotPeer


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "streamerbot_events_v1.json"


class StreamerBotEventFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def make_peer(self):
        subscriptions = {}
        for packet in self.fixture["packets"]:
            event = packet.get("event")
            if isinstance(event, dict) and isinstance(event.get("source"), str) and isinstance(event.get("type"), str):
                subscriptions.setdefault(event["source"], set()).add(event["type"])
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/",
            {source: sorted(event_types) for source, event_types in subscriptions.items()},
            on_event=lambda event: None,
            on_log=lambda message: None,
        )
        received = []
        connection.on_event = received.append
        return InMemoryStreamerBotPeer(connection), received

    def test_fixture_corpus_is_versioned_synthetic_and_secret_free(self):
        self.assertEqual(self.fixture["schema_version"], 1)
        self.assertIn("Synthetic", self.fixture["description"])
        encoded = json.dumps(self.fixture).casefold()
        for forbidden in ("oauth:", "bearer ", "client_secret", "access_token", "refresh_token"):
            self.assertNotIn(forbidden, encoded)

    def test_supported_event_families_replay_in_original_order(self):
        peer, received = self.make_peer()
        packets = [packet for packet in self.fixture["packets"] if packet["case"] not in {
            "malformed_missing_type", "malformed_non_object_data"
        }]
        peer.replay(packets)
        self.assertEqual(len(received), len(packets))
        self.assertEqual([event["type"] for event in received[:8]], [
            "ChatMessage", "Follow", "Sub", "Cheer", "Raid",
            "StreamOnline", "StreamOffline", "SceneChanged",
        ])
        self.assertEqual(received[0]["data"]["userName"], "fixture_viewer")
        self.assertEqual(received[7]["data"]["sceneName"], "Fixture Scene")

    def test_duplicate_delivery_and_bursts_are_preserved_at_transport_boundary(self):
        peer, received = self.make_peer()
        packets = [packet for packet in self.fixture["packets"] if packet["case"].startswith("duplicate_") or packet["case"].startswith("burst_")]
        peer.replay(packets)
        self.assertEqual(len(received), 4)
        self.assertEqual([event["data"].get("sequence") for event in received[2:]], [1, 2])

    def test_malformed_envelopes_are_ignored_without_disconnect(self):
        peer, received = self.make_peer()
        malformed = [packet for packet in self.fixture["packets"] if packet["case"].startswith("malformed_")]
        for packet in malformed:
            peer.emit(packet)
        self.assertEqual(received, [])
        self.assertTrue(peer.connection.connected.is_set())


    def test_sanitized_fixtures_reach_headless_runtime_without_live_side_effects(self):
        """Exercise production routing, deduplication and lifecycle isolation offline."""
        import tempfile
        from headless_runtime import HeadlessChatbotRuntime

        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: {
                "offline_mode": True,
                "event_reactions_enabled": False,
            },
            llama_url="http://127.0.0.1:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="streamerbot-fixture-runtime-")),
        )
        packets = [
            packet for packet in self.fixture["packets"]
            if packet["case"] not in {
                "chat", "malformed_missing_type", "malformed_non_object_data",
            }
        ]
        for packet in packets:
            event = packet.get("event", {})
            runtime._handle_event({
                "source": event.get("source", ""),
                "type": event.get("type", ""),
                "data": packet.get("data"),
                "timestamp": packet.get("timeStamp"),
            }, runtime.session_generation)

        snapshot = runtime.snapshot()
        # One of the two identical provider deliveries is suppressed; the two
        # same-time burst events remain distinct because their payloads differ.
        self.assertEqual(snapshot["handled_events"], 10)
        self.assertEqual(snapshot["stream_state"], "unknown")
        self.assertFalse(snapshot["stream_live"])
        self.assertEqual(snapshot["offline_outputs"], [])
        self.assertTrue(any("Duplicate Streamer.bot event suppressed" in line
                            for line in snapshot["recent_logs"]))


if __name__ == "__main__":
    unittest.main()
