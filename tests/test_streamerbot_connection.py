"""Tests for the headless Streamer.bot WebSocket transport."""

import unittest
from unittest.mock import Mock, patch

from streamerbot_connection import StreamerBotConnection


class StreamerBotConnectionTests(unittest.TestCase):
    def make_connection(self, **kwargs):
        return StreamerBotConnection(
            "ws://127.0.0.1:8080/",
            {"Twitch": ["ChatMessage", "StreamOnline"]},
            **kwargs,
        )

    def test_handshake_send_is_also_fenced_after_shutdown_begins(self):
        connection = self.make_connection()
        connection._socket = Mock()
        connection.stop_event.set()

        with self.assertRaisesRegex(ConnectionError, "is stopping"):
            connection._send({"request": "Authenticate"})

        connection._socket.send.assert_not_called()

    def test_request_send_is_fenced_after_shutdown_begins(self):
        connection = self.make_connection()
        connection.connected.set()
        connection._socket_generation = 4
        socket = Mock()
        connection._socket = socket
        connection.stop_event.set()

        with self.assertRaisesRegex(ConnectionError, "is stopping"):
            connection._send({"request": "SendMessage"}, expected_generation=4)

        socket.send.assert_not_called()

    def test_update_subscriptions_requires_catalog_and_exact_acknowledgement(self):
        connection = self.make_connection()
        connection.connected.set()
        connection.discovered = {"GetEvents": {
            "status": "ok",
            "events": {"Twitch": ["ChatMessage", "StreamOnline"],
                       "Command": ["Triggered"]},
        }}
        requested = {"Twitch": ["ChatMessage", "StreamOnline"],
                     "Command": ["Triggered"]}
        connection.request = Mock(return_value={
            "status": "ok",
            "events": requested,
        })
        result = connection.update_subscriptions(requested)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(connection.subscriptions, requested)
        connection.request.assert_called_once_with(
            "Subscribe", timeout=10,
            _connection_generation=connection._socket_generation,
            events=requested,
        )

    def test_update_subscriptions_rejects_unadvertised_event_without_sending(self):
        connection = self.make_connection()
        connection.connected.set()
        connection.discovered = {"GetEvents": {
            "status": "ok", "events": {"Command": ["Cooldown"]},
        }}
        connection.request = Mock()
        with self.assertRaisesRegex(ValueError, "Unsupported Streamer.bot event"):
            connection.update_subscriptions({
                "Twitch": ["ChatMessage"], "Command": ["Triggered"],
            })
        connection.request.assert_not_called()
        self.assertEqual(connection.subscriptions, {"Twitch": ["ChatMessage", "StreamOnline"]})

    def test_update_subscriptions_does_not_commit_unacknowledged_request(self):
        connection = self.make_connection()
        connection.connected.set()
        connection.discovered = {"GetEvents": {
            "status": "ok", "events": {"Command": ["Triggered"]},
        }}
        connection.request = Mock(return_value={
            "status": "ok", "events": {"Command": ["Cooldown"]},
        })
        with self.assertRaisesRegex(ValueError, "acknowledgement"):
            connection.update_subscriptions({"Command": ["Triggered"]})
        self.assertEqual(connection.subscriptions, {"Twitch": ["ChatMessage", "StreamOnline"]})

    def test_inbound_packet_decoder_bounds_utf8_messages(self):
        valid = '{"status":"ok"}'
        self.assertEqual(StreamerBotConnection._decode_packet(valid), {"status": "ok"})
        self.assertEqual(StreamerBotConnection._decode_packet(valid.encode("utf-8")), {"status": "ok"})
        oversized = " " * (StreamerBotConnection.MAX_INBOUND_MESSAGE_BYTES + 1)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            StreamerBotConnection._decode_packet(oversized)
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            StreamerBotConnection._decode_packet(oversized.encode("utf-8"))

    def test_inbound_packet_decoder_rejects_invalid_utf8_and_nonstandard_numbers(self):
        with self.assertRaises(UnicodeDecodeError):
            StreamerBotConnection._decode_packet(b"\xff")
        for raw in ('{"value":NaN}', '{"value":Infinity}', '{"value":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "invalid JSON number"):
                StreamerBotConnection._decode_packet(raw)

    def test_requires_websocket_url_and_valid_configuration(self):
        with self.assertRaises(ValueError):
            StreamerBotConnection("http://127.0.0.1:8080/", {})
        with self.assertRaises(ValueError):
            StreamerBotConnection("ws://user:pass@127.0.0.1:8080/", {})
        with self.assertRaises(ValueError):
            StreamerBotConnection("ws://127.0.0.1:8080/", {"Twitch": "ChatMessage"})
        with self.assertRaises(ValueError):
            StreamerBotConnection("ws://127.0.0.1:8080/", {}, password=object())

    def test_handshake_does_not_send_after_stop(self):
        connection = self.make_connection()
        connection.stop_event.set()
        connection._send = Mock()
        with self.assertRaisesRegex(ConnectionError, "was stopped"):
            connection._handshake_request({"request": "Authenticate"})
        connection._send.assert_not_called()

    def test_authentication_uses_streamerbot_challenge_response(self):
        connection = self.make_connection(password="local-secret")
        connection._handshake_request = Mock(return_value={"status": "ok"})
        connection._authenticate({"salt": "salt", "challenge": "challenge"})
        payload = connection._handshake_request.call_args.args[0]
        self.assertEqual(payload["request"], "Authenticate")
        self.assertTrue(payload["authentication"])
        self.assertNotIn("local-secret", payload["authentication"])

    def test_authentication_failure_is_rejected(self):
        connection = self.make_connection(password="local-secret")
        connection._handshake_request = Mock(return_value={"status": "error"})
        with self.assertRaises(PermissionError):
            connection._authenticate({"salt": "salt", "challenge": "challenge"})

    def test_event_callback_receives_normalized_envelope(self):
        received = []
        connection = self.make_connection(on_event=received.append)
        packet = {
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "hello"},
            "timeStamp": "2026-12-03T10:00:00Z",
        }
        connection._emit_event(packet)
        self.assertEqual(received[0]["source"], "Twitch")
        self.assertEqual(received[0]["type"], "ChatMessage")
        self.assertEqual(received[0]["data"], {"message": "hello"})
        self.assertEqual(received[0]["raw"], packet)

    def test_malformed_event_is_dropped_without_reconnecting_transport(self):
        received = []
        logs = []
        connection = self.make_connection(on_event=received.append, on_log=logs.append)
        connection._emit_event({
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": ["invalid", "event", "payload"],
        })
        self.assertEqual(received, [])
        self.assertEqual(logs, ["Ignored malformed Streamer.bot event envelope."])

    def test_consumer_callback_failure_does_not_escape_event_dispatch(self):
        def broken_callback(_event):
            raise RuntimeError("consumer failure")

        def broken_logger(_message):
            raise RuntimeError("logger failure")

        connection = self.make_connection(on_event=broken_callback, on_log=broken_logger)
        connection._emit_event({
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "hello"},
        })

    def test_stop_contains_baseexception_from_socket_close_and_still_joins_worker(self):
        connection = self.make_connection()
        socket = Mock()
        socket.close.side_effect = KeyboardInterrupt()
        connection._socket = socket

        class FinishedWorker:
            def __init__(self):
                self.joined_with = None

            def join(self, timeout=None):
                self.joined_with = timeout

            def is_alive(self):
                return False

        worker = FinishedWorker()
        connection._thread = worker

        connection.stop(timeout=0.25)

        socket.close.assert_called_once_with()
        self.assertEqual(worker.joined_with, 0.25)
        self.assertTrue(connection.stop_event.is_set())
        self.assertFalse(connection.connected.is_set())

    def test_stop_retains_close_failure_after_worker_exit_and_retries_handle(self):
        connection = self.make_connection()
        socket = Mock()
        socket.close.side_effect = KeyboardInterrupt()
        connection._socket = socket

        class FinishedWorker:
            def join(self, timeout=None):
                pass
            def is_alive(self):
                return False

        connection._thread = FinishedWorker()
        with self.assertRaisesRegex(RuntimeError, "socket cleanup failed"):
            connection.stop(timeout=0.1)

        snapshot = connection.diagnostics()
        self.assertEqual(snapshot["worker_alive"], False)
        self.assertEqual(snapshot["socket_close_error_count"], 1)
        self.assertEqual(snapshot["socket_close_error_types"], ["KeyboardInterrupt"])
        self.assertEqual(snapshot["shutdown_detail"], "socket_close_failed")
        self.assertGreaterEqual(socket.close.call_count, 2)

        socket.close.side_effect = None
        connection.stop(timeout=0.1)
        snapshot = connection.diagnostics()
        self.assertEqual(snapshot["socket_close_error_count"], 0)
        self.assertEqual(snapshot["socket_close_error_types"], [])
        self.assertEqual(snapshot["shutdown_detail"], "stopped")

    def test_stop_reports_worker_that_exceeds_shutdown_timeout(self):
        connection = self.make_connection()

        class StuckWorker:
            def __init__(self):
                self.joined_with = None

            def join(self, timeout=None):
                self.joined_with = timeout

            def is_alive(self):
                return True

        worker = StuckWorker()
        connection._thread = worker
        with self.assertRaisesRegex(RuntimeError, "worker is still shutting down"):
            connection.stop(timeout=0.01)
        self.assertEqual(worker.joined_with, 0.01)
        self.assertTrue(connection.stop_event.is_set())
        self.assertFalse(connection.connected.is_set())

    def test_stop_notifies_configured_status_callback(self):
        statuses = []
        connection = self.make_connection(on_status=statuses.append)

        connection.stop(timeout=0)

        self.assertEqual(statuses, ["Disconnected"])

    def test_status_callback_failure_does_not_escape_stop(self):
        def broken_status(_status):
            raise RuntimeError("status callback failure")

        connection = self.make_connection(on_status=broken_status)
        connection.stop(timeout=0)

    def test_correlated_request_waits_for_matching_response(self):
        connection = self.make_connection()
        connection.connected.set()
        sent = []

        def send(payload, **kwargs):
            sent.append(payload)
            connection._dispatch_packet({
                "id": payload["id"],
                "status": "ok",
                "result": {"accepted": True},
            })

        connection._send = send
        response = connection.request("GetInfo", timeout=1)
        self.assertEqual(response["result"], {"accepted": True})
        self.assertEqual(sent[0]["request"], "GetInfo")

    def test_first_correlated_terminal_result_wins_race_with_disconnect(self):
        connection = self.make_connection()
        waiter = {"event": __import__("threading").Event(), "response": None, "completed": False}
        connection._pending_requests["race-id"] = waiter
        connection._dispatch_packet({"id": "race-id", "status": "ok"})
        connection._fail_pending_requests("disconnected")
        self.assertEqual(waiter["response"]["status"], "ok")
        self.assertTrue(waiter["completed"])

    def test_disconnect_completion_wins_race_with_late_correlated_response(self):
        connection = self.make_connection()
        waiter = {"event": __import__("threading").Event(), "response": None, "completed": False}
        connection._pending_requests["race-id"] = waiter
        connection._fail_pending_requests("disconnected")
        connection._dispatch_packet({"id": "race-id", "status": "ok"})
        self.assertEqual(waiter["response"], {"status": "error", "error": "disconnected"})
        self.assertTrue(waiter["completed"])

    def test_request_rejects_reserved_fields_and_invalid_names(self):
        connection = self.make_connection()
        with self.assertRaises(ValueError):
            connection.request("Bad Request")
        with self.assertRaises(ValueError):
            connection.request("GetInfo", id="spoofed")
        with self.assertRaises(ValueError):
            connection.request("GetInfo", timeout=float("inf"))

    def test_request_refuses_to_cross_websocket_generation(self):
        connection = self.make_connection()
        connection.connected.set()
        connection._socket_generation = 3
        connection._send = Mock()
        with self.assertRaisesRegex(ConnectionError, "connection changed"):
            connection.request("GetActions", timeout=1, _connection_generation=2)
        connection._send.assert_not_called()

    def test_discovery_stops_when_transport_reconnects_between_endpoints(self):
        connection = self.make_connection()
        connection.connected.set()
        connection._socket_generation = 5
        responses = {
            "GetInfo": {"status": "ok", "info": {"name": "Streamer.bot", "version": "1.0"}},
            "GetEvents": {"status": "ok", "events": {"Twitch": ["ChatMessage"]}},
        }

        def request(name, **kwargs):
            self.assertEqual(kwargs.get("_connection_generation"), 5)
            if name == "GetInfo":
                connection._socket_generation = 6
            return responses[name]

        connection.request = Mock(side_effect=request)
        with self.assertRaisesRegex(ConnectionError, "connection changed"):
            connection.discover_capabilities()
        self.assertEqual(connection.request.call_count, 1)
        self.assertEqual(connection.discovered, {})

    def test_capability_discovery_validates_and_returns_read_only_catalogs(self):
        connection = self.make_connection()
        connection.connected.set()
        responses = {
            "GetInfo": {"status": "ok", "info": {"name": "Streamer.bot", "version": "1.0"}},
            "GetEvents": {"status": "ok", "events": {"Twitch": ["ChatMessage"]}},
            "GetBroadcaster": {"status": "ok", "connected": ["Twitch"], "platforms": {"Twitch": {"name": "Channel"}}},
            "GetActions": {"status": "ok", "actions": [{"id": "safe-id", "name": "Safe"}]},
            "GetCommands": {"status": "ok", "commands": []},
            "GetCodeTriggers": {"status": "ok", "triggers": [{"eventName": "OnTest"}]},
        }
        connection.request = Mock(side_effect=lambda name, **kwargs: responses[name])
        result = connection.discover_capabilities()
        self.assertEqual(result["GetActions"]["actions"][0]["id"], "safe-id")
        self.assertEqual(result["GetEvents"]["events"]["Twitch"], ["ChatMessage"])
        self.assertEqual(connection.request.call_count, 6)


    def test_optional_discovery_failure_does_not_hide_other_capabilities(self):
        connection = self.make_connection()
        connection.connected.set()
        responses = {
            "GetInfo": {"status": "ok", "info": {"name": "Streamer.bot", "version": "1.0"}},
            "GetEvents": {"status": "ok", "events": {"Twitch": ["ChatMessage"]}},
            "GetBroadcaster": {"status": "ok", "connected": ["Twitch"], "platforms": {}},
            "GetActions": {"status": "ok", "actions": []},
            "GetCodeTriggers": {"status": "ok", "triggers": []},
        }

        def request(name, **kwargs):
            if name == "GetCommands":
                raise RuntimeError("Optional command discovery unavailable")
            return responses[name]

        connection.request = Mock(side_effect=request)
        result = connection.discover_capabilities()
        self.assertEqual(result["GetCommands"]["status"], "unavailable")
        self.assertEqual(result["GetEvents"]["status"], "ok")
        self.assertEqual(result["GetInfo"]["status"], "ok")
        self.assertEqual(result["GetCodeTriggers"]["status"], "ok")


    def test_capability_discovery_refuses_disconnected_transport(self):
        connection = self.make_connection()
        with self.assertRaises(ConnectionError):
            connection.discover_capabilities()

    def test_start_waits_for_a_stopping_worker_before_restarting(self):
        connection = self.make_connection()
        connection.stop_event.set()

        class PreviousWorker:
            def __init__(self):
                self.alive = True
                self.joined = False
            def is_alive(self):
                return self.alive
            def join(self, timeout=None):
                self.joined = True
                self.alive = False

        class StubThread:
            def __init__(self, target, **kwargs):
                self.target = target
                self.kwargs = kwargs
                self.started = False
            def start(self):
                self.started = True
            def is_alive(self):
                return self.started

        previous = PreviousWorker()
        connection._thread = previous
        with patch("streamerbot_connection.threading.Thread", StubThread):
            connection.start()
        self.assertTrue(previous.joined)
        self.assertFalse(connection.stop_event.is_set())
        self.assertIsInstance(connection._thread, StubThread)
        self.assertTrue(connection._thread.started)

    def test_start_is_idempotent(self):
        connection = self.make_connection()
        worker = Mock()
        worker.is_alive.return_value = True
        connection._thread = worker
        with patch("streamerbot_connection.threading.Thread") as thread:
            connection.start()
        thread.assert_not_called()


    def test_run_reconnects_and_repeats_subscription_handshake(self):
        import json

        import threading

        connection = self.make_connection(reconnect_min=0.25, reconnect_max=0.5)
        pending = {"event": threading.Event(), "response": None, "completed": False}
        connection._pending_requests["pending-request"] = pending
        received = []
        statuses = []
        connection.on_event = lambda event: (received.append(event), connection.stop_event.set())
        connection.on_status = statuses.append

        class FakeSocket:
            def __init__(self, *, disconnect_after_subscribe=False):
                self.sent = []
                self.recv_count = 0
                self.closed = False
                self.disconnect_after_subscribe = disconnect_after_subscribe

            def send(self, payload):
                self.sent.append(json.loads(payload))

            def recv(self):
                self.recv_count += 1
                if self.recv_count == 1:
                    return json.dumps({
                        "request": "Hello",
                        "info": {"name": "Streamer.bot", "version": "1.0"},
                        "authentication": {},
                    })
                if self.recv_count == 2:
                    request = self.sent[-1]
                    self.assert_subscription(request)
                    return json.dumps({
                        "id": request["id"],
                        "status": "ok",
                        "events": {"Twitch": ["ChatMessage", "StreamOnline"]},
                    })
                if self.disconnect_after_subscribe:
                    raise ConnectionError("simulated socket loss")
                return json.dumps({
                    "timeStamp": "2026-12-03T10:00:00Z",
                    "event": {"source": "Twitch", "type": "StreamOnline"},
                    "data": {"title": "Live"},
                })

            @staticmethod
            def assert_subscription(request):
                if request.get("request") != "Subscribe":
                    raise AssertionError("connection did not subscribe after Hello")
                if request.get("events") != {"Twitch": ["ChatMessage", "StreamOnline"]}:
                    raise AssertionError("connection sent a subscription different from the configured event map")

            def settimeout(self, _timeout):
                pass

            def close(self):
                self.closed = True

        first = FakeSocket(disconnect_after_subscribe=True)
        second = FakeSocket()
        with patch("streamerbot_connection.websocket.create_connection",
                   side_effect=[first, second]) as create_connection, \
             patch.object(connection.stop_event, "wait", return_value=False):
            connection._run()

        self.assertEqual(create_connection.call_count, 2)
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)
        self.assertEqual(
            [packet.get("request") for packet in first.sent],
            ["Subscribe"],
        )
        self.assertEqual(
            [packet.get("request") for packet in second.sent],
            ["Subscribe"],
        )
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["type"], "StreamOnline")
        self.assertEqual(statuses.count("Connected"), 2)
        self.assertEqual(statuses[-1], "Disconnected")
        self.assertTrue(pending["event"].is_set())
        self.assertEqual(pending["response"], {
            "status": "error", "error": "Streamer.bot disconnected",
        })
        self.assertTrue(pending["completed"])
        self.assertFalse(connection.connected.is_set())
        self.assertIsNone(connection._socket)



class StreamerBotHandshakeReadinessAndSubscriptionFenceTests(unittest.TestCase):
    def test_preconnected_generation_fence_allows_handshake_send_before_ready(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        socket = Mock()
        connection._socket = socket
        connection._socket_generation = 2
        connection.connected.clear()
        connection._send({"request": "Authenticate"}, expected_socket=socket,
                         expected_generation=2, require_connected=False)
        socket.send.assert_called_once()

    def test_subscription_update_does_not_publish_after_generation_changes(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection._socket = Mock()
        connection._socket_generation = 5
        connection.connected.set()
        connection.discovered = {"GetEvents": {"status": "ok", "events": []}}
        connection.request = Mock(return_value={"status": "ok"})

        def replace_session(_response, _requested):
            connection._socket = Mock()
            connection._socket_generation = 6
            raise ValueError("simulated reconnect before publication")

        with patch.object(StreamerBotProtocol, "validate_subscription_response",
                          side_effect=replace_session):
            with self.assertRaisesRegex(ValueError, "simulated reconnect"):
                connection.update_subscriptions({"Twitch": ["ChatMessage"]})

        self.assertEqual(connection.subscriptions, {"Twitch": ["ChatMessage"]})


class StreamerBotSubscriptionFailureRecoveryTests(unittest.TestCase):
    def make_connected(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["OldEvent"]}
        )
        socket = Mock()
        connection._socket = socket
        connection._socket_generation = 31
        connection.connected.set()
        connection._subscriptions_synchronized = True
        connection.discovered["GetEvents"] = {"status": "ok", "events": []}
        return connection, socket

    def test_ambiguous_subscription_timeout_retires_session_and_keeps_committed_config(self):
        connection, socket = self.make_connected()
        connection.request = Mock(side_effect=TimeoutError("acknowledgement timed out"))

        with self.assertRaisesRegex(TimeoutError, "timed out"):
            connection.update_subscriptions({"Twitch": ["NewEvent"]})

        self.assertEqual(connection.subscriptions, {"Twitch": ["OldEvent"]})
        self.assertFalse(connection.connected.is_set())
        self.assertFalse(connection._subscriptions_synchronized)
        self.assertIsNone(connection._socket)
        self.assertEqual(connection._socket_generation, 32)
        socket.close.assert_called_once_with()

    def test_explicit_rejection_also_retires_session_without_committing(self):
        from streamerbot_connection import StreamerBotRequestRejected

        connection, socket = self.make_connected()
        connection.request = Mock(side_effect=StreamerBotRequestRejected("rejected"))

        with self.assertRaises(StreamerBotRequestRejected):
            connection.update_subscriptions({"Twitch": ["NewEvent"]})

        self.assertEqual(connection.subscriptions, {"Twitch": ["OldEvent"]})
        self.assertFalse(connection.connected.is_set())
        self.assertFalse(connection._subscriptions_synchronized)
        socket.close.assert_called_once_with()


class StreamerBotSubscriptionRecoverySerializationTests(unittest.TestCase):
    def test_reconnect_snapshots_latest_subscriptions_after_update_lock(self):
        import threading

        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["OldEvent"]}
        )
        socket = Mock()
        connection._socket = socket
        connection._socket_generation = 14
        observed = []
        entered = threading.Event()

        def handshake(payload, **kwargs):
            observed.append(payload["events"])
            return {"status": "ok"}

        connection._handshake_request = handshake
        connection._subscription_lock.acquire()
        worker = threading.Thread(
            target=lambda: (entered.set(), connection._subscribe_session(socket, 14))
        )
        worker.start()
        self.assertTrue(entered.wait(1))
        connection.subscriptions = {"Twitch": ["NewEvent"]}
        connection._subscription_lock.release()
        worker.join(1)

        self.assertFalse(worker.is_alive())
        self.assertEqual(observed, [{"Twitch": ["NewEvent"]}])
        self.assertTrue(connection.connected.is_set())

    def test_stale_reconnect_worker_cannot_mark_replacement_ready(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        old_socket = Mock()
        connection._socket = Mock()
        connection._socket_generation = 15
        connection._handshake_request = Mock()

        with self.assertRaisesRegex(ConnectionError, "changed before subscription"):
            connection._subscribe_session(old_socket, 14)

        connection._handshake_request.assert_not_called()
        self.assertFalse(connection.connected.is_set())


if __name__ == "__main__":
    unittest.main()


class StreamerBotExplicitRequestRejectionTests(unittest.TestCase):
    def test_correlated_error_response_raises_typed_rejection_without_provider_text(self):
        connection = StreamerBotConnection("ws://localhost:8080/", {"Twitch": ["ChatMessage"]})
        connection.connected.set()
        def send(payload, **kwargs):
            connection._dispatch_packet({
                "id": payload["id"], "status": "error",
                "error": "private provider detail",
            })
        connection._send = send
        from streamerbot_connection import StreamerBotRequestRejected
        with self.assertRaises(StreamerBotRequestRejected) as caught:
            connection.request("SendMessage", timeout=1)
        self.assertNotIn("private provider detail", str(caught.exception))

    def test_disconnect_synthesized_error_is_not_classified_as_provider_rejection(self):
        connection = StreamerBotConnection("ws://localhost:8080/", {"Twitch": ["ChatMessage"]})
        connection.connected.set()
        def send(payload, **kwargs):
            connection._fail_pending_requests("disconnected")
        connection._send = send
        with self.assertRaisesRegex(RuntimeError, "connection ended"):
            connection.request("SendMessage", timeout=1)


class StreamerBotInboundGenerationFenceTests(unittest.TestCase):
    def test_stale_generation_event_is_not_delivered(self):
        received = []
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]},
            on_event=received.append,
        )
        connection._socket = Mock()
        connection._socket_generation = 8
        connection._dispatch_packet({
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "from retired socket"},
        }, expected_generation=7)
        self.assertEqual(received, [])

    def test_event_from_current_but_unsynchronized_session_is_not_delivered(self):
        received = []
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]},
            on_event=received.append,
        )
        connection._socket = Mock()
        connection._socket_generation = 8
        connection.connected.set()
        connection._subscriptions_synchronized = False
        connection._dispatch_packet({
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "before subscribe acknowledgement"},
        }, expected_generation=8)
        self.assertEqual(received, [])

    def test_event_from_acknowledged_current_session_is_delivered(self):
        received = []
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]},
            on_event=received.append,
        )
        connection._socket = Mock()
        connection._socket_generation = 8
        connection.connected.set()
        connection._subscriptions_synchronized = True
        connection._dispatch_packet({
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "current session"},
        }, expected_generation=8)
        self.assertEqual(len(received), 1)

    def test_stale_generation_response_cannot_complete_pending_request(self):
        import threading

        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection._socket = Mock()
        connection._socket_generation = 8
        waiter = {
            "event": threading.Event(), "response": None, "completed": False,
        }
        connection._pending_requests["request-id"] = waiter
        connection._dispatch_packet({
            "id": "request-id", "status": "ok",
        }, expected_generation=7)
        self.assertFalse(waiter["event"].is_set())
        self.assertFalse(waiter["completed"])
        self.assertIsNone(waiter["response"])

    def test_handshake_rejects_packet_after_socket_generation_changes(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        socket = Mock()
        connection._socket = socket
        connection._socket_generation = 3
        connection._send = Mock()

        def recv():
            connection._socket_generation = 4
            return '{"event":{"source":"Twitch","type":"ChatMessage"},"data":{}}'

        socket.recv.side_effect = recv
        with self.assertRaisesRegex(ConnectionError, "connection changed"):
            connection._handshake_request({"request": "Subscribe"}, timeout=0.1)


class StreamerBotPendingRequestGenerationTests(unittest.TestCase):
    def test_current_socket_packet_cannot_complete_old_generation_waiter(self):
        import threading

        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection._socket = Mock()
        connection._socket_generation = 12
        waiter = {
            "event": threading.Event(), "response": None, "completed": False,
            "generation": 11,
        }
        connection._pending_requests["reused-id"] = waiter

        connection._dispatch_packet(
            {"id": "reused-id", "status": "ok"},
            expected_generation=12,
        )

        self.assertFalse(waiter["event"].is_set())
        self.assertFalse(waiter["completed"])
        self.assertIsNone(waiter["response"])

    def test_current_generation_waiter_completes_from_own_socket(self):
        import threading

        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection._socket = Mock()
        connection._socket_generation = 12
        waiter = {
            "event": threading.Event(), "response": None, "completed": False,
            "generation": 12,
        }
        connection._pending_requests["request-id"] = waiter

        connection._dispatch_packet(
            {"id": "request-id", "status": "ok"},
            expected_generation=12,
        )

        self.assertTrue(waiter["event"].is_set())
        self.assertTrue(waiter["completed"])
        self.assertEqual(waiter["response"]["status"], "ok")


class StreamerBotRequestAdmissionAtomicityTests(unittest.TestCase):
    def test_request_rejects_shutdown_before_registering_waiter(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection.connected.set()
        connection._socket = Mock()
        connection.stop_event.set()

        with self.assertRaisesRegex(ConnectionError, "not connected"):
            connection.request("GetInfo", timeout=0.1)

        self.assertEqual(connection._pending_requests, {})
        connection._socket.send.assert_not_called()

    def test_request_send_failure_removes_registered_waiter(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection.connected.set()
        socket = Mock()
        socket.send.side_effect = OSError("transport closed")
        connection._socket = socket

        with self.assertRaises(OSError):
            connection.request("GetInfo", timeout=0.1)

        self.assertEqual(connection._pending_requests, {})


class StreamerBotRequestTimeoutBoundaryTests(unittest.TestCase):
    def make_connection(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        connection.connected.set()
        connection._socket = Mock()
        return connection

    def test_response_admitted_at_timeout_boundary_wins(self):
        connection = self.make_connection()

        class BoundaryEvent:
            def wait(self, _timeout):
                request_id, waiter = next(iter(connection._pending_requests.items()))
                connection._dispatch_packet(
                    {"id": request_id, "status": "ok", "result": "arrived"},
                    expected_generation=waiter["generation"],
                )
                return False

        def send(_payload, **_kwargs):
            next(iter(connection._pending_requests.values()))["event"] = BoundaryEvent()

        connection._send = send
        response = connection.request("GetInfo", timeout=0.01)

        self.assertEqual(response["result"], "arrived")
        self.assertEqual(connection._pending_requests, {})

    def test_timeout_wins_and_late_response_cannot_complete_waiter(self):
        connection = self.make_connection()
        captured = {}

        def send(payload, **_kwargs):
            captured["request_id"] = payload["id"]
            captured["waiter"] = connection._pending_requests[payload["id"]]

        connection._send = send
        with self.assertRaises(TimeoutError):
            connection.request("GetInfo", timeout=0.01)

        waiter = captured["waiter"]
        connection._dispatch_packet(
            {"id": captured["request_id"], "status": "ok"},
            expected_generation=waiter["generation"],
        )
        self.assertTrue(waiter["completed"])
        self.assertIsNone(waiter["response"])
        self.assertEqual(connection._pending_requests, {})


class StreamerBotGenerationScopedCleanupTests(unittest.TestCase):
    def make_waiter(self, generation):
        return {
            "event": threading.Event(), "response": None, "completed": False,
            "transport_failed": False, "generation": generation,
        }

    def test_retiring_generation_cleanup_preserves_new_generation_waiter(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        old_waiter = self.make_waiter(10)
        new_waiter = self.make_waiter(11)
        connection._pending_requests = {
            "old-request": old_waiter,
            "new-request": new_waiter,
        }

        connection._fail_pending_requests(
            "old socket disconnected", expected_generation=10
        )

        self.assertTrue(old_waiter["completed"])
        self.assertTrue(old_waiter["transport_failed"])
        self.assertEqual(old_waiter["response"]["status"], "error")
        self.assertFalse(new_waiter["completed"])
        self.assertFalse(new_waiter["event"].is_set())
        self.assertEqual(connection._pending_requests, {"new-request": new_waiter})

    def test_unscoped_cleanup_remains_available_for_terminal_shutdown(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        first = self.make_waiter(10)
        second = self.make_waiter(11)
        connection._pending_requests = {"first": first, "second": second}

        connection._fail_pending_requests("terminal shutdown")

        self.assertTrue(first["completed"])
        self.assertTrue(second["completed"])
        self.assertEqual(connection._pending_requests, {})


class StreamerBotSocketRetirementOwnershipTests(unittest.TestCase):
    def make_connection(self):
        connection = StreamerBotConnection(
            "ws://127.0.0.1:8080/", {"Twitch": ["ChatMessage"]}
        )
        return connection

    def test_stale_worker_cannot_clear_or_detach_replacement_session(self):
        connection = self.make_connection()
        old_socket = Mock()
        replacement_socket = Mock()
        connection._socket = replacement_socket
        connection._socket_generation = 22
        connection.connected.set()

        retired = connection._retire_socket_generation(old_socket, 21)

        self.assertIsNone(retired)
        self.assertIs(connection._socket, replacement_socket)
        self.assertEqual(connection._socket_generation, 22)
        self.assertTrue(connection.connected.is_set())

    def test_current_worker_atomically_clears_and_detaches_its_socket(self):
        connection = self.make_connection()
        owned_socket = Mock()
        connection._socket = owned_socket
        connection._socket_generation = 22
        connection.connected.set()

        retired = connection._retire_socket_generation(owned_socket, 22)

        self.assertIs(retired, owned_socket)
        self.assertIsNone(connection._socket)
        self.assertEqual(connection._socket_generation, 23)
        self.assertFalse(connection.connected.is_set())
