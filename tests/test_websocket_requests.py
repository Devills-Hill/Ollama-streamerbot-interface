"""Unit tests for WebSocket request correlation and disconnect handling."""

import threading
import unittest
from unittest.mock import Mock

from streamerbot_ai import Chatbot, Settings


class WebSocketRequestTests(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.bot = Chatbot(Settings(), self.logs.append, Mock())

    def test_dispatch_resolves_only_matching_request_id(self):
        waiter = {"event": threading.Event(), "response": None}
        with self.bot.request_lock:
            self.bot.pending_requests["request-1"] = waiter

        self.bot._dispatch_packet({"id": "unrelated", "request": "GetInfo", "status": "ok"})
        self.assertFalse(waiter["event"].is_set())

        response = {"id": "request-1", "request": "GetInfo", "status": "ok"}
        self.bot._dispatch_packet(response)
        self.assertTrue(waiter["event"].is_set())
        self.assertIs(waiter["response"], response)

    def test_disconnect_fails_all_pending_requests(self):
        waiters = [
            {"event": threading.Event(), "response": None},
            {"event": threading.Event(), "response": None},
        ]
        with self.bot.request_lock:
            self.bot.pending_requests.update({"one": waiters[0], "two": waiters[1]})

        self.bot._fail_pending_requests("socket closed")

        self.assertEqual(self.bot.pending_requests, {})
        for waiter in waiters:
            self.assertTrue(waiter["event"].is_set())
            self.assertEqual(waiter["response"]["status"], "error")
            self.assertEqual(waiter["response"]["error"], "socket closed")

    def test_request_includes_unique_id_and_returns_correlated_response(self):
        self.bot.connected.set()
        sent = []

        def fake_send(packet):
            sent.append(packet)
            self.bot._dispatch_packet({
                "id": packet["id"],
                "request": packet["request"],
                "status": "ok",
                "value": 7,
            })

        self.bot._send = fake_send
        result = self.bot.request("GetInfo", timeout=0.1)

        self.assertEqual(result["value"], 7)
        self.assertEqual(sent[0]["request"], "GetInfo")
        self.assertTrue(sent[0]["id"].startswith("nr5-"))
        self.assertEqual(self.bot.pending_requests, {})

    def test_request_raises_on_remote_error_and_cleans_pending_entry(self):
        self.bot.connected.set()

        def fake_send(packet):
            self.bot._dispatch_packet({
                "id": packet["id"],
                "request": packet["request"],
                "status": "error",
                "error": "not permitted",
            })

        self.bot._send = fake_send
        with self.assertRaisesRegex(RuntimeError, "not permitted"):
            self.bot.request("DoAction", timeout=0.1)
        self.assertEqual(self.bot.pending_requests, {})
        self.assertIn("DoAction", self.bot.last_request_error)

    def test_stale_discovery_does_not_issue_requests(self):
        self.bot.connected.set()
        self.bot.connection_generation = 3
        requested = []
        self.bot.request = lambda name, **kwargs: requested.append(name) or {"status": "ok"}
        self.bot._discover_capabilities(connection_generation=2)
        self.assertEqual(requested, [])
        self.assertEqual(self.bot.discovered, {})

    def test_discovery_result_is_discarded_if_connection_changes_mid_request(self):
        self.bot.connected.set()
        self.bot.connection_generation = 4

        def reconnect_during_request(name, **kwargs):
            self.bot.connection_generation = 5
            return {"status": "ok", "info": {"version": "old"}}

        self.bot.request = reconnect_during_request
        self.bot._discover_capabilities(connection_generation=4)
        self.assertNotIn("GetInfo", self.bot.discovered)
        self.assertEqual(self.bot.instance_info, {})

    def test_send_failure_cleans_pending_entry(self):
        self.bot.connected.set()

        def broken_send(_packet):
            raise ConnectionError("broken socket")

        self.bot._send = broken_send
        with self.assertRaisesRegex(ConnectionError, "broken socket"):
            self.bot.request("GetInfo", timeout=0.1)
        self.assertEqual(self.bot.pending_requests, {})


if __name__ == "__main__":
    unittest.main()
