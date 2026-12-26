import unittest
from unittest.mock import Mock
import threading

from streamerbot_provider_adapter import StreamerBotProviderAdapter
from provider_contracts import OutboundMessage, ProviderLifecycleState


class StreamerBotProviderAdapterTests(unittest.TestCase):
    def setUp(self):
        self.connection = Mock()
        self.events = []
        self.logs = []
        self.adapter = StreamerBotProviderAdapter(
            self.connection, instance_id="instance-1",
            on_event=self.events.append, on_log=self.logs.append,
        )

    def test_diagnostics_sanitizes_and_bounds_connection_shutdown_snapshot(self):
        self.connection.diagnostics.return_value = {
            "worker_alive": False,
            "socket_close_error_count": 2,
            "socket_close_error_types": ["RuntimeError", "OSError", "bad type"],
            "shutdown_detail": "socket_close_failed",
        }
        snapshot = self.adapter.diagnostics()
        self.assertEqual(snapshot["transport"], "streamerbot")
        self.assertEqual(snapshot["socket_close_error_count"], 2)
        self.assertEqual(snapshot["socket_close_error_types"], ["OSError", "RuntimeError"])
        self.assertEqual(snapshot["shutdown_detail"], "socket_close_failed")

    def test_identity_and_lifecycle_delegate_to_existing_connection(self):
        self.assertEqual(self.adapter.identity.provider, "streamerbot")
        self.assertEqual(self.adapter.identity.account_id, "instance-1")
        self.adapter.connect()
        self.adapter.disconnect()
        self.connection.start.assert_called_once()
        self.assertTrue(callable(self.connection.start.call_args.kwargs["on_status"]))
        self.connection.stop.assert_called_once_with()

    def test_worker_status_uses_reporter_captured_for_connect_operation(self):
        reporter = Mock(return_value=True)
        self.adapter.set_lifecycle_reporter(reporter)

        self.adapter.connect()

        worker_status = self.connection.start.call_args.kwargs["on_status"]
        worker_status("Connected")
        worker_status("Reconnecting in 2s")

        self.assertEqual(
            [call.args[0] for call in reporter.call_args_list],
            [ProviderLifecycleState.CONNECTED, ProviderLifecycleState.CONNECTING],
        )

    def test_disconnect_reports_registered_only_after_transport_stop(self):
        reporter = Mock(return_value=True)
        self.adapter.set_lifecycle_reporter(reporter)

        self.adapter.disconnect()

        self.connection.stop.assert_called_once_with()
        reporter.assert_called_once_with(ProviderLifecycleState.REGISTERED)

    def test_compatibility_sender_rejects_threaded_reply_instead_of_dropping_target(self):
        self.connection.is_connected = True
        result = self.adapter.send_chat(OutboundMessage(
            "twitch", "reply", reply_parent_message_id="parent-1",
        ))
        self.assertEqual(result.status, "rejected")
        self.connection.request.assert_not_called()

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
        self.assertEqual(event.account_id, self.adapter.identity.account_id)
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

    def test_chat_reply_capability_is_explicitly_unsupported(self):
        capabilities = self.adapter.capabilities()
        reply = next(item for item in capabilities if item.name == "chat.reply")
        self.assertEqual(reply.state, "unsupported")

    def test_capability_is_unknown_until_catalog_is_available(self):
        self.assertEqual(self.adapter.capabilities()[0].state, "unknown")
        self.connection.discovered = {"GetEvents": {"status": "ok", "events": []}}
        self.assertEqual(self.adapter.capabilities()[0].state, "supported")


    def test_discovery_and_command_subscription_reconciliation_stay_inside_adapter(self):
        self.connection.discover_capabilities.return_value = {
            "GetEvents": {"status": "ok", "events": [{"name": "Command.Triggered"}]}
        }
        self.connection.discovered = {
            "GetEvents": {"status": "ok", "events": [{"name": "Command.Triggered"}]}
        }
        self.connection.subscriptions = {"Twitch": ["ChatMessage"]}
        with patch("streamerbot_provider_adapter.StreamerBotProtocol.parse_subscriptions",
                   return_value={"Twitch": ["ChatMessage"]}), \
             patch("streamerbot_provider_adapter.plan_native_command_subscriptions",
                   return_value={"Twitch": ["ChatMessage", "Command.Triggered"]}):
            discovered = self.adapter.discover_capabilities()
            changed = self.adapter.reconcile_command_subscriptions("{}", [{"id": "profile-1"}])
        self.assertIn("GetEvents", discovered)
        self.assertTrue(changed)
        self.connection.update_subscriptions.assert_called_once_with(
            {"Twitch": ["ChatMessage", "Command.Triggered"]}
        )

    def test_subscription_reconciliation_does_not_send_redundant_update(self):
        active = {"Twitch": ["ChatMessage"]}
        self.connection.subscriptions = active
        with patch("streamerbot_provider_adapter.StreamerBotProtocol.parse_subscriptions",
                   return_value=active), \
             patch("streamerbot_provider_adapter.plan_native_command_subscriptions",
                   return_value=active):
            self.assertFalse(self.adapter.reconcile_command_subscriptions("{}", []))
        self.connection.update_subscriptions.assert_not_called()


    def test_chat_delivery_uses_validated_provider_neutral_message(self):
        result = self.adapter.send_chat(OutboundMessage(
            platform="twitch", message="Hello chat",
        ))
        self.assertEqual(result.status, "sent")
        self.assertEqual(result.provider, "streamerbot")
        self.connection.request.assert_called_once_with(
            "SendMessage", timeout=10, platform="twitch",
            bot=True, internal=False, message="Hello chat",
        )

    def test_chat_delivery_reports_disconnected_provider_as_retryable(self):
        self.connection.connected = threading.Event()
        result = self.adapter.send_chat(OutboundMessage(
            platform="twitch", message="Hello chat",
        ))
        self.assertEqual(result.status, "retryable_failure")
        self.connection.request.assert_not_called()

    def test_chat_delivery_does_not_expose_transport_exception_text(self):
        self.connection.request.side_effect = RuntimeError("sensitive transport detail")
        result = self.adapter.send_chat(OutboundMessage(
            platform="twitch", message="Hello chat",
        ))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("sensitive", result.detail)

    def test_chat_delivery_treats_transport_timeout_and_disconnect_as_ambiguous(self):
        for error in (TimeoutError("late response"), ConnectionError("connection lost")):
            with self.subTest(error=type(error).__name__):
                self.connection.request.reset_mock()
                self.connection.request.side_effect = error
                result = self.adapter.send_chat(OutboundMessage(
                    platform="twitch", message="Hello chat",
                ))
                self.assertEqual(result.status, "unknown")
                self.assertIn("outcome is unknown", result.detail)
                self.connection.request.assert_called_once()


    def test_viewer_lookup_returns_normalized_identity_and_prefers_login(self):
        self.connection.connected = threading.Event()
        self.connection.connected.set()
        self.connection.request.return_value = {"viewers": [
            {"id": "123456", "type": "twitch", "login": "ExampleUser", "display": "ExampleUser"},
            {"id": "777", "type": "kick", "login": "exampleuser", "display": "ExampleUser"},
        ]}
        identity = self.adapter.resolve_viewer("EXAMPLEUSER", "twitch")
        self.assertEqual(identity.provider, "streamerbot")
        self.assertEqual(identity.platform, "twitch")
        self.assertEqual(identity.account_id, self.adapter.identity.account_id)
        self.assertEqual(identity.user_id, "123456")
        self.assertEqual(identity.login, "ExampleUser")
        self.assertEqual(
            identity.key,
            '["streamerbot","twitch","instance-1","123456"]',
        )

    def test_viewer_lookup_rejects_ambiguous_display_and_invalid_catalog(self):
        self.connection.connected = threading.Event()
        self.connection.connected.set()
        self.connection.request.return_value = {"viewers": [
            {"id": "123", "type": "twitch", "login": "first", "display": "Shared"},
            {"id": "456", "type": "twitch", "login": "second", "display": "Shared"},
        ]}
        with self.assertRaises(LookupError):
            self.adapter.resolve_viewer("Shared", "twitch")
        self.connection.request.return_value = {"viewers": "invalid"}
        with self.assertRaises(RuntimeError):
            self.adapter.resolve_viewer("Shared", "twitch")

    def test_viewer_lookup_fails_closed_for_unsupported_platform(self):
        with self.assertRaises(NotImplementedError):
            self.adapter.resolve_viewer("ExampleUser", "kick")


    def test_worker_status_ignores_malformed_values_without_reporting_lifecycle(self):
        reporter = Mock(return_value=True)
        self.adapter.set_lifecycle_reporter(reporter)
        self.adapter.connect()
        worker_status = self.connection.start.call_args.kwargs["on_status"]

        for invalid in (None, 1, [], {}, "", "x" * 129, type("Status", (str,), {})("Connected")):
            with self.subTest(invalid=repr(invalid)):
                worker_status(invalid)

        reporter.assert_not_called()
        self.assertEqual(self.logs, [])

    def test_worker_status_keeps_valid_reconnect_transition(self):
        reporter = Mock(return_value=True)
        self.adapter.set_lifecycle_reporter(reporter)
        self.adapter.connect()
        worker_status = self.connection.start.call_args.kwargs["on_status"]
        worker_status("Reconnecting in 2s")
        reporter.assert_called_once_with(ProviderLifecycleState.CONNECTING)


class StreamerBotRegistryLifecycleIntegrationTests(unittest.TestCase):
    def test_failed_socket_cleanup_retains_registry_then_retry_unregisters(self):
        from provider_registry import ProviderRegistry

        connection = Mock()
        connection.connected = threading.Event()
        connection.stop.side_effect = [
            RuntimeError("socket cleanup failed"),
            lambda: connection.start.call_args.kwargs["on_status"]("Connected"),
        ]
        adapter = StreamerBotProviderAdapter(
            connection, instance_id="cleanup-retry",
            on_event=lambda _event: None,
        )
        registry = ProviderRegistry()
        identity = registry.register(adapter)

        registry.connect(identity)
        old_worker_status = connection.start.call_args.kwargs["on_status"]

        with self.assertRaisesRegex(RuntimeError, "socket cleanup failed"):
            registry.unregister(identity)

        self.assertIs(registry.get(identity), adapter)
        failed = registry.health_snapshot()[0]
        self.assertEqual(failed["state"], "error")
        self.assertEqual(failed["last_error"], "RuntimeError")

        # The old connect-generation callback fires while retrying Stop.
        # Registry must reject it; only the retry's operation-bound reporter
        # can publish the terminal REGISTERED state.
        registry.disconnect(identity)
        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")
        old_worker_status("Connected")
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")
        self.assertTrue(registry.unregister(identity, disconnect=False))
        self.assertIsNone(registry.get(identity))
        self.assertEqual(registry.snapshot(), ())
        self.assertEqual(connection.stop.call_count, 2)


if __name__ == "__main__":
    unittest.main()


class StreamerBotExplicitChatRejectionAdapterTests(unittest.TestCase):
    def test_correlated_provider_rejection_is_reported_as_confirmed_rejection(self):
        from streamerbot_connection import StreamerBotRequestRejected
        connection = Mock()
        connection.connected.is_set.return_value = True
        connection.request.side_effect = StreamerBotRequestRejected("safe")
        adapter = StreamerBotProviderAdapter(
            connection, instance_id="instance-1", on_event=lambda event: None,
        )
        result = adapter.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.detail, "Streamer.bot rejected the chat message.")
