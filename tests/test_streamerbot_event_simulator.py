"""End-to-end packet-dispatch tests using an isolated in-memory Streamer.bot peer."""

import threading
import unittest

from streamerbot_connection import StreamerBotConnection
from tests.support.streamerbot_simulator import InMemoryStreamerBotPeer


class StreamerBotEventSimulatorTests(unittest.TestCase):
    def make_peer(self, **kwargs):
        events = []
        logs = []
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/",
            {"Twitch": ["ChatMessage", "Follow", "StreamOnline"], "OBS": ["SceneChanged"]},
            on_event=events.append,
            on_log=logs.append,
            **kwargs,
        )
        peer = InMemoryStreamerBotPeer(connection)
        return connection, peer, events, logs

    def test_event_replay_reaches_production_normalizer_in_order(self):
        _connection, peer, events, _logs = self.make_peer()
        peer.replay([
            {"timeStamp": "2026-01-01T12:00:00Z",
             "event": {"source": "Twitch", "type": "Follow"},
             "data": {"userName": "viewer-a"}},
            {"timeStamp": "2026-01-01T12:00:01Z",
             "event": {"source": "OBS", "type": "SceneChanged"},
             "data": {"sceneName": "Starting Soon"}},
            {"timeStamp": "2026-01-01T12:00:02Z",
             "event": {"source": "Twitch", "type": "StreamOnline"},
             "data": {"title": "Live"}},
        ])
        self.assertEqual([(event["source"], event["type"]) for event in events], [
            ("Twitch", "Follow"), ("OBS", "SceneChanged"), ("Twitch", "StreamOnline")
        ])
        self.assertEqual(events[0]["data"], {"userName": "viewer-a"})
        self.assertEqual(len(peer.received_events), 3)

    def test_event_burst_preserves_every_delivery_without_reordering(self):
        _connection, peer, events, _logs = self.make_peer()
        for index in range(100):
            peer.emit_event("Twitch", "Follow", {"sequence": index})
        self.assertEqual([item["data"]["sequence"] for item in events], list(range(100)))

    def test_malformed_event_is_ignored_without_losing_connection(self):
        connection, peer, events, logs = self.make_peer()
        peer.emit({"event": {"source": "Twitch"}, "data": {}})
        self.assertEqual(events, [])
        self.assertTrue(connection.connected.is_set())
        self.assertTrue(any("Ignored malformed" in entry for entry in logs))

    def test_request_response_is_correlated_while_events_continue_to_flow(self):
        connection, peer, events, _logs = self.make_peer()
        peer.responses["GetInfo"] = {"status": "ok", "info": {"version": "1.0"}}
        result = connection.request("GetInfo", timeout=0.1)
        self.assertEqual(result["info"]["version"], "1.0")
        self.assertEqual(peer.requests[0]["request"], "GetInfo")
        self.assertTrue(peer.requests[0]["id"].startswith("nr5-"))
        peer.emit_event("Twitch", "Follow", {"userName": "viewer-b"})
        self.assertEqual(len(events), 1)
        self.assertEqual(connection._pending_requests, {})

    def test_disconnect_fails_pending_request_and_reconnect_allows_new_work(self):
        connection, peer, _events, _logs = self.make_peer()
        waiter = {"event": threading.Event(), "response": None, "completed": False}
        with connection._request_lock:
            connection._pending_requests["pending-id"] = waiter
        peer.disconnect("simulated network loss")
        self.assertTrue(waiter["event"].is_set())
        self.assertEqual(waiter["response"]["error"], "simulated network loss")
        peer.reconnect()
        result = connection.request("GetInfo", timeout=0.1)
        self.assertEqual(result["status"], "ok")

    def test_events_cannot_complete_unrelated_pending_requests(self):
        connection, peer, events, _logs = self.make_peer()
        waiter = {"event": threading.Event(), "response": None, "completed": False}
        with connection._request_lock:
            connection._pending_requests["expected-id"] = waiter
        peer.emit({
            "id": "different-id",
            "event": {"source": "Twitch", "type": "Follow"},
            "data": {"userName": "viewer-c"},
        })
        self.assertFalse(waiter["event"].is_set())
        self.assertEqual(len(events), 1)
        with connection._request_lock:
            connection._pending_requests.pop("expected-id", None)


if __name__ == "__main__":
    unittest.main()
