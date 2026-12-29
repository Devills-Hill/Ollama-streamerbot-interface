import threading
import unittest
from unittest.mock import Mock

from provider_contracts import ProviderIdentity
from provider_registry import ProviderRegistry


class ProviderRegistryTests(unittest.TestCase):
    def make_adapter(self, provider="native", platform="twitch", account="channel-1"):
        adapter = Mock()
        adapter.identity = ProviderIdentity(provider, platform, account)
        adapter.is_connected = False
        def connect():
            adapter.is_connected = True
        def disconnect():
            adapter.is_connected = False
        adapter.connect.side_effect = connect
        adapter.disconnect.side_effect = disconnect
        adapter.capabilities.return_value = []
        return adapter


    def test_capability_snapshot_does_not_hold_lifecycle_lock_during_adapter_code(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()
        adapter.capabilities.side_effect = lambda: (
            entered.set(), release.wait(2), []
        )[2]
        result = []
        capability_thread = threading.Thread(
            target=lambda: result.extend(registry.capability_snapshot())
        )
        capability_thread.start()
        self.assertTrue(entered.wait(2))

        disconnect_finished = threading.Event()
        disconnect_thread = threading.Thread(
            target=lambda: (registry.disconnect(identity), disconnect_finished.set())
        )
        disconnect_thread.start()
        self.assertTrue(disconnect_finished.wait(1))
        release.set()
        capability_thread.join(2)
        disconnect_thread.join(2)
        self.assertFalse(capability_thread.is_alive())
        self.assertFalse(disconnect_thread.is_alive())
        self.assertEqual(result, [{
            "provider": "native", "platform": "twitch", "account_id": "channel-1",
            "status": "available", "capabilities": [], "error": "",
        }])

    def test_health_snapshot_discards_diagnostics_from_prior_lifecycle_generation(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()
        adapter.diagnostics.side_effect = lambda: (
            entered.set(), release.wait(2), {
                "transport": "eventsub", "state": "connected",
                "worker_alive": True, "registered_socket_count": 1,
                "pending_socket_close_count": 0, "shutdown_detail": "none",
            }
        )[2]
        result = []
        health_thread = threading.Thread(
            target=lambda: result.extend(registry.health_snapshot())
        )
        health_thread.start()
        self.assertTrue(entered.wait(2))

        registry.disconnect(identity)
        release.set()
        health_thread.join(2)
        self.assertFalse(health_thread.is_alive())
        self.assertEqual(result[0]["state"], "registered")
        self.assertNotIn("adapter_diagnostics", result[0])

    def test_health_snapshot_includes_only_validated_adapter_diagnostics(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.diagnostics.return_value = {
            "transport": "eventsub", "state": "stopping",
            "worker_alive": False, "registered_socket_count": 0,
            "pending_socket_close_count": 1,
            "shutdown_detail": "socket_close_pending",
            "secret": "must-not-escape",
        }
        registry.register(adapter)
        row = registry.health_snapshot()[0]
        self.assertTrue(row["ownership_retained"])
        self.assertEqual(row["adapter_diagnostics"], {
            "transport": "eventsub", "state": "stopping",
            "worker_alive": False, "registered_socket_count": 0,
            "pending_socket_close_count": 1,
            "shutdown_detail": "socket_close_pending",
        })
        adapter.diagnostics.return_value["pending_socket_close_count"] = -1
        self.assertNotIn("adapter_diagnostics", registry.health_snapshot()[0])

    def test_health_snapshot_projects_only_valid_chat_delivery_cooldown(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.diagnostics.return_value = self.make_diagnostics()
        adapter.diagnostics.return_value["chat_delivery_cooldown"] = {
            "active": True, "remaining_seconds": 12.34,
        }
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["chat_delivery_cooldown"], {
            "active": True, "remaining_seconds": 12.3,
        })
        for malformed in (
            {"active": "true", "remaining_seconds": 12},
            {"active": True, "remaining_seconds": float("nan")},
            {"active": True, "remaining_seconds": 10 ** 1000},
            {"active": True, "remaining_seconds": 86401},
            {"active": False, "remaining_seconds": -1},
        ):
            with self.subTest(malformed=malformed):
                adapter.diagnostics.return_value["chat_delivery_cooldown"] = malformed
                detail = registry.health_snapshot()[0]["adapter_diagnostics"]
                self.assertNotIn("chat_delivery_cooldown", detail)

    def test_health_snapshot_projects_only_valid_required_chat_retry_diagnostics(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.diagnostics.return_value = {
            "transport": "eventsub", "state": "connected",
            "worker_alive": True, "registered_socket_count": 1,
            "pending_socket_close_count": 0, "socket_close_error_count": 0,
            "socket_close_error": "", "socket_close_error_types": [],
            "shutdown_detail": "none",
            "required_chat_retry_state": {"status": "scheduled", "attempts": 3},
            "required_chat_next_retry_in": 12.34,
            "required_chat_recovery_history": [],
        }
        registry.register(adapter)

        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["required_chat_retry"], {
            "status": "scheduled", "attempts": 3, "next_retry_in": 12.3,
        })
        self.assertNotIn("required_chat_retry_state", detail)
        self.assertNotIn("required_chat_next_retry_in", detail)

        adapter.diagnostics.return_value["required_chat_retry_state"] = {
            "status": "retrying", "attempts": 3,
        }
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertNotIn("required_chat_retry", detail)

        adapter.diagnostics.return_value["required_chat_retry_state"] = {
            "status": "exhausted", "attempts": 6,
        }
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertNotIn("required_chat_retry", detail)

        adapter.diagnostics.return_value["required_chat_retry_state"] = {
            "status": "exhausted", "attempts": 5,
        }
        adapter.diagnostics.return_value["required_chat_next_retry_in"] = 3601
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["required_chat_retry"], {
            "status": "exhausted", "attempts": 5,
        })

    def test_health_snapshot_discards_diagnostics_after_concurrent_unregister(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()
        def blocked_diagnostics():
            entered.set()
            self.assertTrue(release.wait(2))
            return {
                "transport": "eventsub", "state": "stopped",
                "worker_alive": False, "registered_socket_count": 0,
                "pending_socket_close_count": 0, "shutdown_detail": "stopped",
            }
        adapter.diagnostics.side_effect = blocked_diagnostics
        result = []
        snapshot_thread = threading.Thread(target=lambda: result.extend(registry.health_snapshot()))
        snapshot_thread.start()
        self.assertTrue(entered.wait(2))
        self.assertTrue(registry.unregister(identity))
        release.set()
        snapshot_thread.join(timeout=2)
        self.assertFalse(snapshot_thread.is_alive())
        self.assertEqual(result, [])

    def test_health_snapshot_exposes_sanitized_redemption_reconciliation(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.redemption_reconciliation_health = lambda: {
            "state": "degraded",
            "last_run": "2026-12-26T14:30:00+01:00",
            "last_successful_run": "2026-12-26T14:25:00+01:00",
            "next_run_at": "2026-12-26T14:35:00+01:00",
            "runs_completed": 4,
            "consecutive_failures": 2,
            "last_result": {"error": "PermissionError"},
            "secret": "must-not-escape",
        }
        registry.register(adapter)
        row = registry.health_snapshot()[0]
        self.assertEqual(row["redemption_reconciliation"], {
            "state": "degraded",
            "last_run": "2026-12-26T14:30:00+01:00",
            "last_successful_run": "2026-12-26T14:25:00+01:00",
            "next_run_at": "2026-12-26T14:35:00+01:00",
            "runs_completed": 4,
            "consecutive_failures": 2,
            "last_result": {"error": "authorization_required"},
        })
        adapter.redemption_reconciliation_health = lambda: {
            "state": "healthy", "last_run": "not-a-date",
            "last_result": {"checked": 5000},
        }
        self.assertNotIn("redemption_reconciliation", registry.health_snapshot()[0])

    def test_health_snapshot_preserves_stale_redemption_reconciliation_count(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.redemption_reconciliation_health = lambda: {
            "state": "healthy",
            "last_run": "2026-12-26T14:30:00+01:00",
            "last_successful_run": "2026-12-26T14:30:00+01:00",
            "next_run_at": "2026-12-26T14:35:00+01:00",
            "runs_completed": 1,
            "consecutive_failures": 0,
            "last_result": {
                "checked": 2, "reconciled": 1, "unchanged": 0,
                "stale_ignored": 1, "not_in_status_filter": 1, "missing": 1,
            },
        }
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["redemption_reconciliation"]
        self.assertEqual(detail["last_result"], {
            "checked": 2, "reconciled": 1, "unchanged": 0,
            "stale_ignored": 1, "not_in_status_filter": 1, "missing": 1,
        })

    def test_capability_snapshot_exposes_valid_provider_neutral_inventory(self):
        from provider_contracts import Capability

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.capabilities.return_value = [
            Capability("chat.receive", "supported", "Events are configured."),
            Capability("chat.reply", "unsupported", "No verified reply target."),
        ]
        identity = registry.register(adapter)

        snapshot = registry.capability_snapshot()[0]

        self.assertEqual(snapshot["provider"], identity.provider)
        self.assertEqual(snapshot["account_id"], identity.account_id)
        self.assertEqual(snapshot["status"], "available")
        self.assertEqual(snapshot["capabilities"], [
            {"name": "chat.receive", "state": "supported", "reason": "Events are configured."},
            {"name": "chat.reply", "state": "unsupported", "reason": "No verified reply target."},
        ])

    def test_capability_snapshot_sanitizes_adapter_failure_and_continues(self):
        from provider_contracts import Capability

        registry = ProviderRegistry()
        broken = self.make_adapter(account="broken")
        healthy = self.make_adapter(account="healthy")
        broken.capabilities.side_effect = SystemExit("credential secret")
        healthy.capabilities.return_value = [Capability("events", "unknown")]
        broken_identity = registry.register(broken)
        healthy_identity = registry.register(healthy)

        snapshots = registry.capability_snapshot()

        self.assertEqual(snapshots[0]["account_id"], broken_identity.account_id)
        self.assertEqual(snapshots[0]["status"], "failed")
        self.assertEqual(snapshots[0]["error"], "SystemExit")
        self.assertNotIn("credential secret", repr(snapshots))
        self.assertEqual(snapshots[1]["account_id"], healthy_identity.account_id)
        self.assertEqual(snapshots[1]["status"], "available")

    def test_capability_snapshot_rejects_duplicate_and_untyped_entries(self):
        from provider_contracts import Capability

        for values in (
            [Capability("chat.send", "supported"), Capability("chat.send", "unknown")],
            [{"name": "chat.send", "state": "supported"}],
        ):
            with self.subTest(values=values):
                registry = ProviderRegistry()
                adapter = self.make_adapter()
                adapter.capabilities.return_value = values
                registry.register(adapter)
                snapshot = registry.capability_snapshot()[0]
                self.assertEqual(snapshot["status"], "failed")
                self.assertEqual(snapshot["capabilities"], [])
                self.assertEqual(snapshot["error"], "ValueError")

    def test_capability_snapshot_rejects_container_and_contract_subclasses(self):
        from provider_contracts import Capability

        class CapabilityList(list):
            pass

        class OverriddenCapability(Capability):
            def __getattribute__(self, name):
                if name == "name":
                    raise RuntimeError("untrusted capability accessor")
                return super().__getattribute__(name)

        invalid_inventories = (
            CapabilityList([Capability("chat.send", "supported")]),
            [OverriddenCapability("chat.send", "supported")],
        )
        for values in invalid_inventories:
            with self.subTest(inventory_type=type(values).__name__):
                registry = ProviderRegistry()
                adapter = self.make_adapter()
                adapter.capabilities.return_value = values
                registry.register(adapter)

                snapshot = registry.capability_snapshot()[0]

                self.assertEqual(snapshot["status"], "failed")
                self.assertEqual(snapshot["capabilities"], [])
                self.assertEqual(snapshot["error"], "ValueError")

    def test_capability_snapshot_serializes_with_unregister(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        capability_entered = threading.Event()
        release_capability = threading.Event()
        unregister_finished = threading.Event()
        unregister_result = []

        def blocked_capabilities():
            capability_entered.set()
            self.assertTrue(release_capability.wait(2))
            return []

        adapter.capabilities.side_effect = blocked_capabilities
        snapshot_thread = threading.Thread(target=registry.capability_snapshot)
        snapshot_thread.start()
        self.assertTrue(capability_entered.wait(2))

        def unregister():
            unregister_result.append(registry.unregister(identity))
            unregister_finished.set()

        unregister_thread = threading.Thread(target=unregister)
        unregister_thread.start()
        self.assertFalse(unregister_finished.wait(0.05))

        release_capability.set()
        snapshot_thread.join(2)
        unregister_thread.join(2)
        self.assertFalse(snapshot_thread.is_alive())
        self.assertFalse(unregister_thread.is_alive())
        self.assertEqual(unregister_result, [True])
        self.assertIsNone(registry.get(identity))
        adapter.capabilities.assert_called_once_with()

    def test_registry_rejects_provider_identity_subclasses(self):
        class OverriddenIdentity(ProviderIdentity):
            def __getattribute__(self, name):
                if name == "provider":
                    raise RuntimeError("untrusted identity accessor")
                return super().__getattribute__(name)

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        adapter.identity = OverriddenIdentity("native", "twitch", "channel-1")

        with self.assertRaisesRegex(TypeError, "exact ProviderIdentity"):
            registry.register(adapter)

        self.assertEqual(registry.snapshot(), ())


    def test_register_is_blocked_during_registry_wide_shutdown(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()

        def slow_disconnect():
            entered.set()
            release.wait(2)
            adapter.is_connected = False

        adapter.disconnect.side_effect = slow_disconnect
        shutdown_results = []
        shutdown_thread = threading.Thread(
            target=lambda: shutdown_results.append(registry.disconnect_all())
        )
        shutdown_thread.start()
        self.assertTrue(entered.wait(2))

        late_adapter = self.make_adapter(account="channel-2")
        try:
            with self.assertRaisesRegex(RuntimeError, "shutdown is in progress"):
                registry.register(late_adapter)
        finally:
            release.set()
        shutdown_thread.join(2)
        self.assertFalse(shutdown_thread.is_alive())
        self.assertEqual(len(shutdown_results), 1)
        self.assertEqual(len(registry.snapshot()), 1)

        # Once the shutdown fence is released, ordinary registration resumes.
        self.assertEqual(registry.register(late_adapter), late_adapter.identity)
        self.assertEqual(len(registry.snapshot()), 2)

    def test_register_lookup_and_snapshot(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.snapshot(), (identity,))

    def test_snapshot_preserves_identity_captured_at_registration(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        registered_identity = registry.register(adapter)

        adapter.identity = ProviderIdentity("changed", "youtube", "other-account")

        self.assertEqual(registry.snapshot(), (registered_identity,))
        self.assertIs(registry.get(registered_identity), adapter)
        self.assertIsNone(registry.get(adapter.identity))

    def test_duplicate_account_registration_is_rejected(self):
        registry = ProviderRegistry()
        registry.register(self.make_adapter())
        with self.assertRaises(ValueError):
            registry.register(self.make_adapter())

    def test_distinct_provider_accounts_can_coexist(self):
        registry = ProviderRegistry()
        first = self.make_adapter()
        second = self.make_adapter(provider="streamerbot", platform="unknown", account="instance-1")
        registry.register(first)
        registry.register(second)
        self.assertEqual(len(registry.snapshot()), 2)

    def test_unregister_waiting_behind_bulk_shutdown_does_not_disconnect_twice(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        shutdown_entered = threading.Event()
        shutdown_release = threading.Event()
        unregister_waiting = threading.Event()
        original_guard = registry._lifecycle_guard

        def blocked_disconnect():
            shutdown_entered.set()
            self.assertTrue(shutdown_release.wait(2))
            adapter.is_connected = False

        adapter.disconnect.side_effect = blocked_disconnect

        from contextlib import contextmanager

        @contextmanager
        def observed_guard(key, lifecycle_lock):
            if threading.current_thread().name == "queued-unregister":
                unregister_waiting.set()
            with original_guard(key, lifecycle_lock):
                yield

        registry._lifecycle_guard = observed_guard
        shutdown_results = []
        unregister_results = []
        shutdown_thread = threading.Thread(
            target=lambda: shutdown_results.append(registry.disconnect_all()),
            name="bulk-shutdown",
        )
        unregister_thread = threading.Thread(
            target=lambda: unregister_results.append(registry.unregister(identity)),
            name="queued-unregister",
        )

        shutdown_thread.start()
        self.assertTrue(shutdown_entered.wait(2))
        unregister_thread.start()
        self.assertTrue(unregister_waiting.wait(2))
        shutdown_release.set()
        shutdown_thread.join(2)
        unregister_thread.join(2)

        self.assertFalse(shutdown_thread.is_alive())
        self.assertFalse(unregister_thread.is_alive())
        self.assertEqual(shutdown_results, [{identity: "stopped"}])
        self.assertEqual(unregister_results, [True])
        adapter.disconnect.assert_called_once_with()
        self.assertIsNone(registry.get(identity))

    def test_queued_unregister_cannot_remove_replacement_registration(self):
        from contextlib import contextmanager

        registry = ProviderRegistry()
        original = self.make_adapter()
        identity = registry.register(original)
        second_guard_acquired = threading.Event()
        release_second_guard = threading.Event()
        original_guard = registry._lifecycle_guard

        @contextmanager
        def delayed_second_guard(key, lifecycle_lock):
            with original_guard(key, lifecycle_lock):
                if threading.current_thread().name == "second-unregister":
                    second_guard_acquired.set()
                    self.assertTrue(release_second_guard.wait(2))
                yield

        registry._lifecycle_guard = delayed_second_guard
        first_results = []
        second_results = []
        first = threading.Thread(
            target=lambda: first_results.append(registry.unregister(identity)),
            name="first-unregister",
        )
        second = threading.Thread(
            target=lambda: second_results.append(registry.unregister(identity)),
            name="second-unregister",
        )

        first.start()
        first.join(2)
        self.assertFalse(first.is_alive())
        self.assertEqual(first_results, [True])

        second.start()
        self.assertTrue(second_guard_acquired.wait(2))
        replacement = self.make_adapter()
        replacement.identity = identity
        self.assertEqual(registry.register(replacement), identity)
        release_second_guard.set()
        second.join(2)

        self.assertFalse(second.is_alive())
        self.assertEqual(second_results, [False])
        self.assertIs(registry.get(identity), replacement)
        replacement.disconnect.assert_not_called()

    def test_unregister_disconnects_and_is_idempotent(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        self.assertTrue(registry.unregister(identity))
        adapter.disconnect.assert_called_once_with()
        self.assertFalse(registry.unregister(identity))

    def test_connect_is_blocked_while_failed_unregister_retains_provider(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.disconnect.side_effect = [
            RuntimeError("close pending"),
            None,
        ]

        with self.assertRaises(RuntimeError):
            registry.unregister(identity)

        self.assertEqual(registry.health_snapshot()[0]["state"], "error")
        with self.assertRaisesRegex(RuntimeError, "teardown is incomplete"):
            registry.connect(identity)
        adapter.connect.assert_not_called()

        self.assertTrue(registry.unregister(identity))
        self.assertIsNone(registry.get(identity))
        self.assertEqual(adapter.disconnect.call_count, 2)

    def test_connect_is_blocked_while_async_unregister_is_unconfirmed(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = None
        adapter.disconnect.side_effect = lambda: None

        self.assertFalse(registry.unregister(identity))
        self.assertEqual(registry.health_snapshot()[0]["state"], "disconnecting")
        with self.assertRaisesRegex(RuntimeError, "teardown is incomplete"):
            registry.connect(identity)
        adapter.connect.assert_not_called()

    def test_reentrant_lifecycle_operation_is_rejected_without_nested_adapter_call(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        nested_errors = []

        def reentrant_connect():
            try:
                registry.unregister(identity)
            except RuntimeError as exc:
                nested_errors.append(str(exc))
            adapter.is_connected = True

        adapter.connect.side_effect = reentrant_connect
        registry.connect(identity)

        self.assertEqual(len(nested_errors), 1)
        self.assertIn("Reentrant provider lifecycle", nested_errors[0])
        adapter.disconnect.assert_not_called()
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

    def test_removed_adapter_lifecycle_reporter_cannot_mutate_replacement(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        original = self.make_adapter()
        identity = registry.register(original)
        original.is_connected = True
        registry.connect(identity)
        original_generation = registry.lifecycle_generation(identity, adapter=original)
        stale_reporter = registry.lifecycle_reporter(
            identity, adapter=original, operation_generation=original_generation,
        )

        self.assertTrue(registry.unregister(identity))
        self.assertIsNone(registry.get(identity))

        replacement = self.make_adapter()
        replacement.identity = identity
        replacement.is_connected = True
        registry.register(replacement)
        registry.connect(identity)
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

        self.assertFalse(stale_reporter(ProviderLifecycleState.REGISTERED))
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")
        self.assertIs(registry.get(identity), replacement)
        replacement.disconnect.assert_not_called()

    def test_terminal_lifecycle_callbacks_reject_delayed_progress_in_same_generation(self):
        from provider_contracts import ProviderLifecycleState

        # A completed connect cannot be moved back to its initial phase by a
        # delayed callback from the same worker generation.
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = True
        registry.connect(identity)
        generation = registry.lifecycle_generation(identity, adapter=adapter)
        self.assertTrue(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.CONNECTED, adapter=adapter,
            operation_generation=generation,
        ))
        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.CONNECTING, adapter=adapter,
            operation_generation=generation,
        ))
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

        # REGISTERED is the terminal confirmation for a shutdown generation.
        # Delayed DISCONNECTING/HANDOFF/RECONNECTING progress must not reopen it.
        for stale_state in (
            ProviderLifecycleState.DISCONNECTING,
            ProviderLifecycleState.HANDOFF,
        ):
            with self.subTest(stale_state=stale_state):
                shutdown_registry = ProviderRegistry()
                shutdown_adapter = self.make_adapter()
                shutdown_identity = shutdown_registry.register(shutdown_adapter)
                shutdown_registry.disconnect(shutdown_identity)
                shutdown_generation = shutdown_registry.lifecycle_generation(
                    shutdown_identity, adapter=shutdown_adapter,
                )
                self.assertTrue(shutdown_registry.report_lifecycle_state(
                    shutdown_identity, ProviderLifecycleState.REGISTERED,
                    adapter=shutdown_adapter,
                    operation_generation=shutdown_generation,
                ))
                self.assertFalse(shutdown_registry.report_lifecycle_state(
                    shutdown_identity, stale_state, adapter=shutdown_adapter,
                    operation_generation=shutdown_generation,
                ))
                self.assertEqual(
                    shutdown_registry.health_snapshot()[0]["state"], "registered",
                )

    def test_unregister_retains_registration_when_disconnect_fails(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.disconnect.side_effect = RuntimeError("temporary provider failure")

        with self.assertRaises(RuntimeError):
            registry.unregister(identity)

        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.snapshot(), (identity,))
        self.assertEqual(len(registry._lifecycle_locks), 1)

        adapter.disconnect.side_effect = None
        self.assertTrue(registry.unregister(identity))
        self.assertIsNone(registry.get(identity))
        self.assertEqual(registry.snapshot(), ())

    def test_callback_from_failed_disconnect_is_rejected_after_connect_retry(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.disconnect.side_effect = RuntimeError("close pending")
        with self.assertRaises(RuntimeError):
            registry.disconnect(identity)
        stale_generation = registry.lifecycle_generation(identity, adapter=adapter)

        adapter.connect.side_effect = None
        adapter.is_connected = True
        registry.connect(identity)
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.REGISTERED, adapter=adapter,
            operation_generation=stale_generation,
        ))
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

    def test_operation_bound_reporter_rejects_callback_after_retry(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.disconnect.side_effect = RuntimeError("close pending")
        with self.assertRaises(RuntimeError):
            registry.disconnect(identity)

        failed_generation = registry.lifecycle_generation(identity, adapter=adapter)
        stale_reporter = registry.lifecycle_reporter(
            identity, adapter=adapter, operation_generation=failed_generation,
        )

        adapter.connect.side_effect = None
        adapter.is_connected = True
        registry.connect(identity)

        self.assertFalse(stale_reporter(ProviderLifecycleState.REGISTERED))
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")
        with self.assertRaisesRegex(ValueError, "generation is not current"):
            registry.lifecycle_reporter(
                identity, adapter=adapter, operation_generation=failed_generation,
            )

    def test_late_connected_callback_cannot_clear_failed_disconnect(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.disconnect.side_effect = RuntimeError("close pending")
        with self.assertRaises(RuntimeError):
            registry.disconnect(identity)
        failed = registry.health_snapshot()[0]
        self.assertEqual(failed["state"], "error")
        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.CONNECTED, adapter=adapter,
            operation_generation=registry.lifecycle_generation(identity, adapter=adapter) - 1,
        ))
        current = registry.health_snapshot()[0]
        self.assertEqual(current["state"], "error")
        self.assertEqual(current["last_error"], "RuntimeError")
        self.assertTrue(current["ownership_retained"])

    def test_nonterminal_callbacks_cannot_clear_failed_lifecycle_error(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.connect.side_effect = RuntimeError("connect failed after worker start")
        with self.assertRaises(RuntimeError):
            registry.connect(identity)

        generation = registry.lifecycle_generation(identity, adapter=adapter)
        for state in (
            ProviderLifecycleState.CONNECTING,
            ProviderLifecycleState.RECONNECTING,
        ):
            with self.subTest(state=state):
                self.assertFalse(registry.report_lifecycle_state(
                    identity, state, adapter=adapter,
                    operation_generation=generation,
                ))
                health = registry.health_snapshot()[0]
                self.assertEqual(health["state"], "error")
                self.assertEqual(health["last_error"], "RuntimeError")

        # A fresh operation generation is the only way to clear the failure.
        adapter.connect.side_effect = None
        adapter.is_connected = True
        registry.connect(identity)
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

    def test_late_registered_callback_cannot_clear_failed_connect(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.connect.side_effect = RuntimeError("connect failed")
        with self.assertRaises(RuntimeError):
            registry.connect(identity)
        failed = registry.health_snapshot()[0]
        self.assertEqual(failed["state"], "error")
        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.REGISTERED, adapter=adapter,
            operation_generation=registry.lifecycle_generation(identity, adapter=adapter) - 1,
        ))
        current = registry.health_snapshot()[0]
        self.assertEqual(current["state"], "error")
        self.assertEqual(current["last_error"], "RuntimeError")

    def test_shutdown_generation_rejects_non_shutdown_progress_callbacks(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = None
        adapter.disconnect.side_effect = lambda: None

        self.assertFalse(registry.unregister(identity))
        generation = registry.lifecycle_generation(identity, adapter=adapter)
        for state in (
            ProviderLifecycleState.CONNECTING,
            ProviderLifecycleState.CONNECTED,
            ProviderLifecycleState.RECONNECTING,
        ):
            with self.subTest(state=state):
                self.assertFalse(registry.report_lifecycle_state(
                    identity, state, adapter=adapter,
                    operation_generation=generation,
                ))
                self.assertEqual(registry.health_snapshot()[0]["state"], "disconnecting")

        self.assertTrue(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.REGISTERED, adapter=adapter,
            operation_generation=generation,
        ))
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")

    def test_connect_generation_rejects_shutdown_progress_callbacks(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = None
        adapter.connect.side_effect = lambda: None

        registry.connect(identity)
        generation = registry.lifecycle_generation(identity, adapter=adapter)
        for state in (
            ProviderLifecycleState.DISCONNECTING,
            ProviderLifecycleState.REGISTERED,
        ):
            with self.subTest(state=state):
                self.assertFalse(registry.report_lifecycle_state(
                    identity, state, adapter=adapter,
                    operation_generation=generation,
                ))
                self.assertEqual(registry.health_snapshot()[0]["state"], "connecting")

    def test_terminal_callback_cannot_reverse_completed_lifecycle_operation(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)

        registry.connect(identity)
        connect_generation = registry.lifecycle_generation(identity, adapter=adapter)
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")
        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.REGISTERED, adapter=adapter,
            operation_generation=connect_generation,
        ))
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

        registry.disconnect(identity)
        disconnect_generation = registry.lifecycle_generation(identity, adapter=adapter)
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")
        self.assertFalse(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.CONNECTED, adapter=adapter,
            operation_generation=disconnect_generation,
        ))
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")

    def test_unregister_retains_async_adapter_until_shutdown_confirmation(self):
        from provider_contracts import ProviderLifecycleState

        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = None
        adapter.disconnect.side_effect = lambda: None

        self.assertFalse(registry.unregister(identity))
        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.health_snapshot()[0]["state"], "disconnecting")

        self.assertTrue(registry.report_lifecycle_state(
            identity, ProviderLifecycleState.REGISTERED, adapter=adapter,
            operation_generation=registry.lifecycle_generation(identity, adapter=adapter),
        ))
        adapter.is_connected = False
        self.assertTrue(registry.unregister(identity))
        self.assertIsNone(registry.get(identity))

    def test_unregister_retains_adapter_for_malformed_connection_status(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.is_connected = "disconnected"
        adapter.disconnect.side_effect = lambda: None

        self.assertFalse(registry.unregister(identity))
        self.assertIs(registry.get(identity), adapter)
        self.assertEqual(registry.health_snapshot()[0]["state"], "disconnecting")

    def test_unregister_without_disconnect_removes_confirmed_stopped_registration(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)

        self.assertTrue(registry.unregister(identity, disconnect=False))
        adapter.disconnect.assert_not_called()
        self.assertIsNone(registry.get(identity))
        self.assertEqual(registry.snapshot(), ())

    def test_unregister_without_disconnect_retains_live_or_uncertain_adapter(self):
        for connected in (True, None, "disconnected"):
            with self.subTest(connected=connected):
                registry = ProviderRegistry()
                adapter = self.make_adapter()
                adapter.is_connected = connected
                identity = registry.register(adapter)

                self.assertFalse(registry.unregister(identity, disconnect=False))
                adapter.disconnect.assert_not_called()
                self.assertIs(registry.get(identity), adapter)
                self.assertEqual(registry.snapshot(), (identity,))

    def test_health_snapshot_tracks_lifecycle_and_sanitizes_errors(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        initial = registry.health_snapshot()[0]
        self.assertEqual(initial["state"], "registered")
        self.assertEqual(initial["last_operation"], "register")
        registry.connect(identity)
        connected = registry.health_snapshot()[0]
        self.assertEqual(connected["state"], "connected")
        self.assertEqual(connected["last_operation"], "connect")
        adapter.disconnect.side_effect = RuntimeError("credential secret")
        with self.assertRaises(RuntimeError):
            registry.unregister(identity)
        failed = registry.health_snapshot()[0]
        self.assertEqual(failed["state"], "error")
        self.assertTrue(failed["ownership_retained"])
        self.assertEqual(failed["last_error"], "RuntimeError")
        self.assertNotIn("credential secret", repr(failed))
        self.assertEqual(failed["last_error_detail"]["category"], "internal")
        self.assertEqual(failed["last_error_detail"]["code"], "RuntimeError")
        self.assertFalse(failed["last_error_detail"]["retryable"])
        self.assertEqual(failed["last_error_detail"]["message"], "Provider lifecycle operation failed.")
        self.assertEqual(failed["last_operation"], "unregister")
        adapter.disconnect.side_effect = None
        adapter.is_connected = False
        self.assertTrue(registry.unregister(identity))
        self.assertEqual(registry.health_snapshot(), ())

    def test_lifecycle_operation_failure_is_visible_and_retryable(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        adapter.connect.side_effect = OSError("private transport detail")
        with self.assertRaises(OSError):
            registry.connect(identity)
        health = registry.health_snapshot()[0]
        self.assertEqual(health["state"], "error")
        self.assertEqual(health["last_error"], "OSError")
        self.assertNotIn("private transport detail", repr(health))
        self.assertEqual(health["last_error_detail"]["category"], "unavailable")
        self.assertTrue(health["last_error_detail"]["retryable"])
        self.assertEqual(health["last_error_detail"]["message"], "Provider transport is temporarily unavailable.")
        adapter.connect.side_effect = None
        registry.connect(identity)
        self.assertEqual(registry.health_snapshot()[0]["state"], "connected")

    def test_bulk_lifecycle_reports_failures_without_aborting(self):
        registry = ProviderRegistry()
        good = self.make_adapter(account="good")
        bad = self.make_adapter(account="bad")
        bad.connect.side_effect = RuntimeError("secret details")
        registry.register(good)
        registry.register(bad)
        results = registry.connect_all()
        self.assertEqual(results[good.identity], "started")
        self.assertEqual(results[bad.identity], "failed:RuntimeError")
        self.assertNotIn("secret details", repr(results))


    def test_overlapping_shutdown_requests_keep_fence_raised_and_retry_failures(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        first_entered = threading.Event()
        first_release = threading.Event()
        retry_entered = threading.Event()
        retry_release = threading.Event()
        calls = []

        def disconnect_with_retry():
            calls.append(len(calls) + 1)
            if len(calls) == 1:
                first_entered.set()
                self.assertTrue(first_release.wait(2))
                raise RuntimeError("first shutdown attempt failed")
            retry_entered.set()
            self.assertTrue(retry_release.wait(2))
            adapter.is_connected = False

        adapter.disconnect.side_effect = disconnect_with_retry
        first_results = []
        retry_results = []
        first_thread = threading.Thread(
            target=lambda: first_results.append(registry.disconnect_all())
        )
        retry_thread = threading.Thread(
            target=lambda: retry_results.append(registry.disconnect_all())
        )

        first_thread.start()
        self.assertTrue(first_entered.wait(2))
        retry_thread.start()

        # The queued retry publishes its shutdown generation before it can
        # acquire the serializer held by the first invocation.
        for _ in range(2000):
            with registry._lock:
                if registry._shutdown_generation == 2:
                    break
            threading.Event().wait(0.001)
        with registry._lock:
            self.assertEqual(registry._shutdown_requests, 2)
            self.assertTrue(registry._shutdown_active)
        with self.assertRaisesRegex(RuntimeError, "shutdown"):
            registry.connect(identity)

        first_release.set()
        self.assertTrue(retry_entered.wait(2))
        # Completion of the first invocation must not clear the queued
        # invocation's fence while its retry is still performing cleanup.
        with registry._lock:
            self.assertEqual(registry._shutdown_requests, 1)
            self.assertTrue(registry._shutdown_active)
        with self.assertRaisesRegex(RuntimeError, "shutdown"):
            registry.connect(identity)

        retry_release.set()
        first_thread.join(2)
        retry_thread.join(2)
        self.assertFalse(first_thread.is_alive())
        self.assertFalse(retry_thread.is_alive())
        self.assertEqual(first_results, [{identity: "failed:RuntimeError"}])
        self.assertEqual(retry_results, [{identity: "stopped"}])
        self.assertEqual(len(calls), 2)
        with registry._lock:
            self.assertEqual(registry._shutdown_requests, 0)
            self.assertFalse(registry._shutdown_active)
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")

    def test_connect_all_reports_each_provider_when_shutdown_is_already_active(self):
        registry = ProviderRegistry()
        first = self.make_adapter(account="first")
        second = self.make_adapter(account="second")
        first_identity = registry.register(first)
        second_identity = registry.register(second)

        with registry._lock:
            registry._shutdown_active = True

        results = registry.connect_all()

        self.assertEqual(results, {
            first_identity: "failed:RegistryShuttingDown",
            second_identity: "failed:RegistryShuttingDown",
        })
        first.connect.assert_not_called()
        second.connect.assert_not_called()
        self.assertEqual(
            [row["state"] for row in registry.health_snapshot()],
            ["registered", "registered"],
        )

    def test_connect_all_started_before_shutdown_cannot_reconnect_after_it(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()
        original_operation = registry._lifecycle_operation

        def delayed_operation(*args, **kwargs):
            if len(args) > 1 and args[1] == "connect":
                entered.set()
                release.wait(2)
            return original_operation(*args, **kwargs)

        registry._lifecycle_operation = delayed_operation
        startup_results = []
        startup_thread = threading.Thread(
            target=lambda: startup_results.append(registry.connect_all())
        )
        startup_thread.start()
        self.assertTrue(entered.wait(2))

        shutdown_results = registry.disconnect_all()
        self.assertEqual(shutdown_results, {identity: "stopped"})
        self.assertFalse(adapter.is_connected)

        release.set()
        startup_thread.join(2)
        self.assertFalse(startup_thread.is_alive())
        self.assertEqual(startup_results[0][identity], "failed:RuntimeError")
        self.assertFalse(adapter.is_connected)
        self.assertEqual(registry.health_snapshot()[0]["state"], "registered")

    def test_connect_all_contains_fatal_adapter_failure_and_continues(self):
        registry = ProviderRegistry()
        fatal = self.make_adapter(account="fatal")
        healthy = self.make_adapter(account="healthy")
        fatal.connect.side_effect = SystemExit("sensitive provider detail")
        fatal_identity = registry.register(fatal)
        healthy_identity = registry.register(healthy)

        results = registry.connect_all()

        self.assertEqual(results[fatal_identity], "failed:SystemExit")
        self.assertEqual(results[healthy_identity], "started")
        health = registry.health_snapshot()
        self.assertEqual(health[0]["state"], "error")
        self.assertEqual(health[0]["last_error"], "SystemExit")
        self.assertNotIn("sensitive provider detail", repr(results))
        self.assertEqual(health[1]["state"], "connected")

    def test_disconnect_all_contains_fatal_adapter_failure_and_continues(self):
        registry = ProviderRegistry()
        fatal = self.make_adapter(account="fatal")
        healthy = self.make_adapter(account="healthy")
        fatal.disconnect.side_effect = SystemExit("sensitive provider detail")
        fatal_identity = registry.register(fatal)
        healthy_identity = registry.register(healthy)

        results = registry.disconnect_all()

        self.assertEqual(results[fatal_identity], "failed:SystemExit")
        self.assertEqual(results[healthy_identity], "stopped")
        health = registry.health_snapshot()
        self.assertEqual(health[0]["state"], "error")
        self.assertEqual(health[0]["last_error"], "SystemExit")
        self.assertNotIn("sensitive provider detail", repr(results))
        self.assertEqual(health[1]["state"], "registered")

    def test_unregister_waits_for_inflight_connect(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()

        def blocked_connect():
            entered.set()
            self.assertTrue(release.wait(2))

        adapter.connect.side_effect = blocked_connect
        connect_thread = threading.Thread(target=registry.connect, args=(identity,))
        unregister_result = []
        unregister_started = threading.Event()
        unregister_finished = threading.Event()

        def unregister():
            unregister_started.set()
            unregister_result.append(registry.unregister(identity))
            unregister_finished.set()

        unregister_thread = threading.Thread(target=unregister)
        connect_thread.start()
        self.assertTrue(entered.wait(2))
        unregister_thread.start()
        self.assertTrue(unregister_started.wait(2))
        self.assertFalse(unregister_finished.wait(0.05))
        release.set()
        connect_thread.join(2)
        unregister_thread.join(2)
        self.assertFalse(connect_thread.is_alive())
        self.assertFalse(unregister_thread.is_alive())
        self.assertEqual(unregister_result, [True])
        adapter.disconnect.assert_called_once_with()
        self.assertIsNone(registry.get(identity))

    def test_connect_after_unregister_wait_race_fails_cleanly(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        entered = threading.Event()
        release = threading.Event()
        lifecycle_lock = registry._lifecycle_locks[registry._key(identity)]

        def hold_lifecycle():
            with lifecycle_lock:
                entered.set()
                self.assertTrue(release.wait(2))

        holder = threading.Thread(target=hold_lifecycle)
        holder.start()
        self.assertTrue(entered.wait(2))
        unregister_result = []
        unregister_thread = threading.Thread(
            target=lambda: unregister_result.append(registry.unregister(identity))
        )
        unregister_thread.start()
        self.assertTrue(unregister_thread.is_alive())
        release.set()
        holder.join(2)
        unregister_thread.join(2)
        self.assertEqual(unregister_result, [True])
        with self.assertRaises(KeyError):
            registry.connect(identity)
        adapter.connect.assert_not_called()


    def test_identity_for_adapter_uses_registration_identity_after_adapter_mutation(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter(account="original-account")
        registered_identity = registry.register(adapter)

        adapter.identity = ProviderIdentity("native", "twitch", "mutated-account")

        self.assertEqual(registry.identity_for_adapter(adapter), registered_identity)
        self.assertIs(registry.get(registered_identity), adapter)
        self.assertIsNone(registry.identity_for_adapter(self.make_adapter()))


if __name__ == "__main__":
    unittest.main()


    def test_registry_rejects_non_contract_identity_without_adapter_access(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        registry.register(adapter)
        for operation in (registry.get, registry.connect, registry.disconnect, registry.unregister):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(TypeError):
                    operation(object())
        adapter.connect.assert_not_called()
        adapter.disconnect.assert_not_called()

    def test_unregister_requires_boolean_disconnect_policy_before_side_effects(self):
        registry = ProviderRegistry()
        adapter = self.make_adapter()
        identity = registry.register(adapter)
        for invalid in (None, 0, 1, "false", [], {}):
            with self.subTest(disconnect=invalid):
                with self.assertRaises(TypeError):
                    registry.unregister(identity, disconnect=invalid)
                self.assertIs(registry.get(identity), adapter)
        adapter.disconnect.assert_not_called()
        self.assertTrue(registry.unregister(identity, disconnect=False))
        adapter.disconnect.assert_not_called()


class ProviderRegistryCloseDiagnosticSchemaTests(unittest.TestCase):
    def make_diagnostics(self, **overrides):
        result = {
            "transport": "eventsub", "state": "stopping",
            "shutdown_detail": "socket_close_failed", "worker_alive": False,
            "registered_socket_count": 1, "pending_socket_close_count": 0,
            "socket_close_error_count": 2, "socket_close_error": "OSError",
            "socket_close_error_types": ["OSError", "RuntimeError"],
        }
        result.update(overrides)
        return result

    def test_health_snapshot_accepts_consistent_sorted_close_error_summary(self):
        registry = ProviderRegistry()
        adapter = ProviderRegistryTests().make_adapter()
        adapter.diagnostics.return_value = self.make_diagnostics()
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["socket_close_error_types"], ["OSError", "RuntimeError"])
        self.assertEqual(detail["socket_close_error_count"], 2)

    def test_health_snapshot_rejects_malformed_or_inconsistent_close_error_summaries(self):
        invalid = (
            {"socket_close_error_types": ["OSError", 7]},
            {"socket_close_error_types": ["RuntimeError", "OSError"]},
            {"socket_close_error_types": ["OSError", "OSError"]},
            {"socket_close_error_count": 0, "socket_close_error": "OSError",
             "socket_close_error_types": ["OSError"]},
            {"socket_close_error_count": 1, "socket_close_error": "OSError",
             "socket_close_error_types": []},
            {"socket_close_error_count": 1, "socket_close_error": "RuntimeError",
             "socket_close_error_types": ["OSError"]},
        )
        for overrides in invalid:
            with self.subTest(overrides=overrides):
                registry = ProviderRegistry()
                adapter = ProviderRegistryTests().make_adapter()
                adapter.diagnostics.return_value = self.make_diagnostics(**overrides)
                registry.register(adapter)
                self.assertNotIn("adapter_diagnostics", registry.health_snapshot()[0])

    def test_diagnostics_reader_base_exception_does_not_break_health_snapshot(self):
        registry = ProviderRegistry()
        adapter = ProviderRegistryTests().make_adapter()
        adapter.diagnostics.side_effect = SystemExit()
        registry.register(adapter)
        row = registry.health_snapshot()[0]
        self.assertEqual(row["state"], "registered")
        self.assertNotIn("adapter_diagnostics", row)

    def test_health_snapshot_exposes_only_consistent_chat_delivery_metrics(self):
        registry = ProviderRegistry()
        adapter = ProviderRegistryTests().make_adapter()
        adapter.diagnostics.return_value = self.make_diagnostics()
        valid = {
            "attempts": 4, "sent": 1, "rejected": 1,
            "retryable_failure": 1, "permanent_failure": 0, "unknown": 1,
        }
        adapter.diagnostics.return_value["chat_delivery_metrics"] = valid
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["chat_delivery_metrics"], valid)
        for malformed in (
            {**valid, "attempts": 5},
            {**valid, "unknown": -1},
            {**valid, "sent": True},
            {**valid, "attempts": 10 ** 1000},
        ):
            with self.subTest(malformed=malformed):
                adapter.diagnostics.return_value["chat_delivery_metrics"] = malformed
                detail = registry.health_snapshot()[0]["adapter_diagnostics"]
                self.assertNotIn("chat_delivery_metrics", detail)

    def test_health_snapshot_exposes_validated_eventsub_connection_history(self):
        history = [{
            "at": "2026-12-29T00:15:00+00:00", "from": "reconnecting",
            "to": "connected", "category": "recovered",
        }]
        registry = ProviderRegistry()
        adapter = ProviderRegistryTests().make_adapter()
        adapter.diagnostics.return_value = self.make_diagnostics(
            connection_history=history,
            connection_transition_count=42,
            connection_duration={
                "state": "connected", "state_since": "2026-12-29T00:15:00+00:00",
                "state_duration_seconds": 20.0, "session_uptime_seconds": 20.0,
                "outage_duration_seconds": None,
            },
            connection_reliability={
                "sample_sessions": 2, "sample_outages": 2, "history_window": 6,
                "average_session_uptime_seconds": 10.0,
                "average_outage_seconds": 15.0, "longest_outage_seconds": 20.0,
            },
            connection_history_storage={"status": "healthy", "failures": 0, "dirty": False},
        )
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["connection_history"], history)
        self.assertEqual(detail["connection_transition_count"], 42)
        self.assertEqual(detail["connection_duration"]["session_uptime_seconds"], 20.0)
        self.assertIsNone(detail["connection_duration"]["outage_duration_seconds"])
        self.assertEqual(detail["connection_reliability"]["sample_sessions"], 2)
        self.assertEqual(detail["connection_reliability"]["average_outage_seconds"], 15.0)
        adapter.diagnostics.return_value = self.make_diagnostics(
            connection_duration={"state": [], "session_uptime_seconds": 10**100},
        )
        self.assertNotIn("connection_duration", registry.health_snapshot()[0]["adapter_diagnostics"])
        adapter.diagnostics.return_value = self.make_diagnostics(
            connection_reliability={"sample_sessions": -1, "sample_outages": 0, "history_window": 1},
        )
        self.assertNotIn("connection_reliability", registry.health_snapshot()[0]["adapter_diagnostics"])
        self.assertEqual(detail["connection_history_storage"], {
            "status": "healthy", "failures": 0, "dirty": False,
        })

        for invalid in (
            {**history[0], "from": "provider-secret"},
            {**history[0], "category": "secret text"},
            {**history[0], "at": "x" * 100},
        ):
            with self.subTest(invalid=invalid):
                adapter.diagnostics.return_value = self.make_diagnostics(connection_history=[invalid])
                detail = registry.health_snapshot()[0]["adapter_diagnostics"]
                self.assertNotIn("connection_history", detail)

    def test_health_snapshot_exposes_only_validated_required_chat_recovery_history(self):
        history = [{
            "session_generation": 3, "event_type": "channel.chat.message",
            "result": "failed", "attempt": 2, "reason": "TimeoutError", "at": 123.5,
        }]
        registry = ProviderRegistry()
        adapter = ProviderRegistryTests().make_adapter()
        adapter.diagnostics.return_value = self.make_diagnostics(
            required_chat_recovery_history=history,
        )
        registry.register(adapter)
        detail = registry.health_snapshot()[0]["adapter_diagnostics"]
        self.assertEqual(detail["required_chat_recovery_history"], history)

        invalid_history = [
            {**history[0], "reason": "provider secret text"},
            {**history[0], "attempt": 0},
            {**history[0], "event_type": "channel.follow"},
            {**history[0], "result": "pending"},
            {**history[0], "at": float("inf")},
        ]
        for invalid in invalid_history:
            with self.subTest(invalid=invalid):
                registry = ProviderRegistry()
                adapter = ProviderRegistryTests().make_adapter()
                adapter.diagnostics.return_value = self.make_diagnostics(
                    required_chat_recovery_history=[invalid],
                )
                registry.register(adapter)
                row = registry.health_snapshot()[0]
                self.assertNotIn(
                    "required_chat_recovery_history",
                    row["adapter_diagnostics"],
                )

