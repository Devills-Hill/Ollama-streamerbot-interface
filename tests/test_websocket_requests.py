"""Unit tests for WebSocket request correlation and disconnect handling."""

import threading
import unittest
from unittest.mock import Mock, patch

from streamerbot_ai import Chatbot, Settings


class WebSocketRequestTests(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.bot = Chatbot(Settings(), self.logs.append, Mock())

    def test_start_reuses_reply_worker_that_is_still_alive(self):
        existing_reply_worker = Mock()
        existing_reply_worker.is_alive.return_value = True
        self.bot.reply_thread = existing_reply_worker

        with patch("streamerbot_ai.threading.Thread") as thread_factory:
            socket_worker = Mock()
            socket_worker.is_alive.return_value = False
            thread_factory.return_value = socket_worker
            self.bot.start()

        self.assertEqual(thread_factory.call_count, 1)
        self.assertIs(self.bot.reply_thread, existing_reply_worker)
        socket_worker.start.assert_called_once_with()

    def test_start_creates_reply_worker_when_none_exists(self):
        with patch("streamerbot_ai.threading.Thread") as thread_factory:
            socket_worker = Mock()
            reply_worker = Mock()
            thread_factory.side_effect = [socket_worker, reply_worker]
            self.bot.start()

        self.assertEqual(thread_factory.call_count, 2)
        self.assertIs(self.bot.reply_thread, reply_worker)
        socket_worker.start.assert_called_once_with()
        reply_worker.start.assert_called_once_with()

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

    def test_request_rejects_missing_or_unknown_response_status(self):
        self.bot.connected.set()

        def fake_send(packet):
            self.bot._dispatch_packet({
                "id": packet["id"],
                "request": packet["request"],
                "value": 7,
            })

        self.bot._send = fake_send
        with self.assertRaisesRegex(RuntimeError, "documented response"):
            self.bot.request("GetInfo", timeout=0.1)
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
        with self.assertRaisesRegex(PermissionError, "not permitted"):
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

    def test_dispatch_does_not_resolve_request_from_old_generation(self):
        waiter = {"event": threading.Event(), "response": None, "generation": 2}
        self.bot.connection_generation = 3
        with self.bot.request_lock:
            self.bot.pending_requests["old-request"] = waiter

        self.bot._dispatch_packet({"id": "old-request", "request": "Subscribe", "status": "ok"})

        self.assertFalse(waiter["event"].is_set())
        self.assertIsNone(waiter["response"])

    def test_request_rejects_generation_changed_before_send(self):
        self.bot.connected.set()
        self.bot.connection_generation = 5
        sent = []
        self.bot._send = sent.append

        with self.assertRaisesRegex(ConnectionError, "connection changed"):
            self.bot.request("Subscribe", timeout=0.1, _connection_generation=4, events={})

        self.assertEqual(sent, [])

    def test_subscription_catalog_accepts_supported_names_case_insensitively(self):
        Chatbot.validate_subscriptions_against_catalog(
            {"Twitch": ["ChatMessage", "Follow"]},
            {"Twitch": ["chatmessage", "follow", "Raid"]},
        )

    def test_subscription_catalog_rejects_unknown_category_before_unsubscribe(self):
        self.bot.connected.set()
        self.bot.discovered["GetEvents"] = {"events": {"Twitch": ["ChatMessage"]}}
        sent = []
        self.bot.request = lambda name, **kwargs: sent.append(name) or {"status": "ok"}

        with self.assertRaisesRegex(ValueError, "Unknown Streamer.bot event category"):
            self.bot.apply_subscriptions({"YouTube": ["Message"]})

        self.assertEqual(sent, [])

    def test_subscription_catalog_rejects_unknown_event_before_unsubscribe(self):
        self.bot.connected.set()
        self.bot.discovered["GetEvents"] = {"events": {"Twitch": ["ChatMessage", "Follow"]}}
        sent = []
        self.bot.request = lambda name, **kwargs: sent.append(name) or {"status": "ok"}

        with self.assertRaisesRegex(ValueError, "Unsupported Streamer.bot event"):
            self.bot.apply_subscriptions({"Twitch": ["NotARealEvent"]})

        self.assertEqual(sent, [])

    def test_subscription_catalog_allows_server_validation_when_unavailable(self):
        Chatbot.validate_subscriptions_against_catalog(
            {"Twitch": ["FutureEvent"]}, None
        )


if __name__ == "__main__":
    unittest.main()
