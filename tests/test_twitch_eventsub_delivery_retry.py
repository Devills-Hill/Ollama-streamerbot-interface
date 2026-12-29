"""Focused tests for EventSub retry of explicit local queue rejections."""
import threading
import unittest
from collections import OrderedDict
from unittest.mock import Mock

from twitch_eventsub import TwitchEventSubWebSocketClient


class EventSubRejectedDeliveryRetryTests(unittest.TestCase):
    def make_client(self, callback):
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._notification_lock = threading.RLock()
        client._status_lock = threading.RLock()
        client._stop = threading.Event()
        client._session_id = "session-1"
        client._session_generation = 3
        client._session_ready = True
        client.on_event = callback
        client._notification_pending_admissions = OrderedDict()
        client._notification_delivery_ids = OrderedDict()
        client._notification_persisted_fingerprints = OrderedDict()
        client._notification_deduplication_limit = 4096
        client._notification_persisted_deduplication_limit = 512
        client._notification_admitted = 0
        client._notification_rejected = 0
        client._notification_callback_errors = 0
        client._notification_duplicate_count = 0
        client._persist_connection_history = Mock()
        return client

    def test_notification_diagnostics_include_consistent_storage_health_snapshot(self):
        client = self.make_client(lambda event: True)
        client._redemption_recovery_progress = {}
        client._connection_history_storage_status = "degraded"
        client._connection_history_storage_error = "disk_unavailable"
        client._connection_history_storage_failures = 2
        client._connection_history_storage_dirty = True
        client._notification_rejected = 1
        client._notification_duplicate_count = 0
        client._notification_pending_admission_overflow = 0
        client._notification_pending_admission_overflow_by_type = {}
        client._notification_pending_admission_overflow_first_seen_by_type = {}
        client._notification_pending_admission_overflow_last_seen_by_type = {}
        client._notification_pending_admission_limit = 64
        client._notification_pending_admission_batch_size = 8
        snapshot = client._notification_diagnostics_snapshot()
        self.assertEqual(snapshot["storage_status"], "degraded")
        self.assertEqual(snapshot["storage_error"], "disk_unavailable")
        self.assertEqual(snapshot["storage_failures"], 2)
        self.assertTrue(snapshot["storage_pending"])

    def test_terminal_callback_fingerprint_is_written_and_restored(self):
        import hashlib
        import tempfile
        from pathlib import Path

        delivery_key = "twitch:channel.follow:delivery-durable-terminal"
        fingerprint = hashlib.sha256(delivery_key.encode("utf-8")).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="123", bot_user_id="456",
                subscription_client=None, on_event=lambda event: True,
                history_path=path,
            )
            client._remember_notification_delivery(delivery_key, fingerprint)
            client._notification_rejected = 1
            client._notification_callback_errors = 1
            self.assertTrue(client._persist_connection_history())

            self.assertEqual(client._connection_history_storage_status, "healthy")
            restarted = TwitchEventSubWebSocketClient(
                broadcaster_user_id="123", bot_user_id="456",
                subscription_client=None, on_event=lambda event: True,
                history_path=path,
            )
            self.assertIn(fingerprint, restarted._notification_persisted_fingerprints)
            self.assertEqual(restarted._connection_history_storage_status, "healthy")

    def test_history_checkpoint_reports_storage_failure(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory) / "not-a-directory"
            parent.write_text("block directory creation", encoding="utf-8")
            client = TwitchEventSubWebSocketClient(
                broadcaster_user_id="123", bot_user_id="456",
                subscription_client=None, on_event=lambda event: True,
                history_path=parent / "history.json",
            )
            self.assertFalse(client._persist_connection_history(force=True))
            self.assertEqual(client._connection_history_storage_status, "degraded")
            self.assertTrue(client._connection_history_storage_dirty)
            self.assertEqual(client._connection_history_storage_error, "NotADirectoryError")

    def test_pending_rejections_survive_process_restart(self):
        import hashlib
        import json
        import tempfile
        from pathlib import Path
        event = {"subscription": {"type": "channel.follow"}, "event": {"user_id": "42"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps({
                "schema_version": 5, "transition_count": 0, "records": [],
                "notification_metrics": {"admitted": 0, "rejected": 1,
                                          "callback_errors": 0, "duplicates_suppressed": 0},
                "delivery_fingerprints": [
                    hashlib.sha256(b"delivery-terminal").hexdigest(),
                ],
                "pending_notification_admissions": [{
                    "delivery_id": "delivery-restart", "event": event,
                    "fingerprint": hashlib.sha256(b"delivery-restart").hexdigest(),
                }],
                "optional_recovery_history_archive": [],
            }), encoding="utf-8")
            client = object.__new__(TwitchEventSubWebSocketClient)
            client._connection_history_path = path
            client._notification_pending_admission_limit = 64
            client._notification_pending_admission_batch_size = 8
            client._notification_pending_admission_overflow = 0
            client._notification_pending_admission_overflow_by_type = {}
            client._notification_pending_admission_overflow_first_seen_by_type = {}
            client._notification_pending_admission_overflow_last_seen_by_type = {}
            client._notification_persisted_deduplication_limit = 512
            client._load_connection_history()
            self.assertEqual(client._connection_history_storage_status, "healthy")
            self.assertEqual(client._notification_pending_admissions["delivery-restart"],
                             (event, hashlib.sha256(b"delivery-restart").hexdigest()))
            self.assertIn(
                hashlib.sha256(b"delivery-terminal").hexdigest(),
                client._notification_persisted_fingerprints,
            )

    def test_pending_recovery_rejects_oversized_or_duplicate_delivery_records(self):
        import json
        import tempfile
        from pathlib import Path
        event = {"event": {"user_id": "42"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            base = {
                "schema_version": 5, "transition_count": 0, "records": [],
                "notification_metrics": {}, "delivery_fingerprints": [],
                "optional_recovery_history_archive": [],
            }
            base["pending_notification_admissions"] = [
                {"delivery_id": "same", "event": event, "fingerprint": "e" * 64},
                {"delivery_id": "same", "event": event, "fingerprint": "f" * 64},
            ]
            path.write_text(json.dumps(base), encoding="utf-8")
            client = object.__new__(TwitchEventSubWebSocketClient)
            client._connection_history_path = path
            client._notification_pending_admission_limit = 64
            client._notification_persisted_deduplication_limit = 512
            client._load_connection_history()
            self.assertEqual(client._connection_history_storage_status, "degraded")
            self.assertEqual(client._notification_pending_admissions, OrderedDict())

    def test_pending_recovery_rejects_malformed_typed_retry_envelope(self):
        import hashlib
        import json
        import tempfile
        from pathlib import Path
        event = {
            "__eventsub_retry_record__": {
                "kind": "normalized_event",
                "payload": {"event_type": "channel.follow", "data": {}},
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text(json.dumps({
                "schema_version": 5, "transition_count": 0, "records": [],
                "notification_metrics": {}, "delivery_fingerprints": [],
                "pending_notification_admissions": [{
                    "delivery_id": "delivery-malformed", "event": event,
                    "fingerprint": hashlib.sha256(b"delivery-malformed").hexdigest(),
                }],
                "optional_recovery_history_archive": [],
            }), encoding="utf-8")
            client = object.__new__(TwitchEventSubWebSocketClient)
            client._connection_history_path = path
            client._notification_pending_admission_limit = 64
            client._notification_persisted_deduplication_limit = 512
            client._load_connection_history()
            self.assertEqual(client._connection_history_storage_status, "degraded")
            self.assertEqual(client._connection_history_storage_error, "invalid_record")
            self.assertEqual(client._notification_pending_admissions, OrderedDict())

    def test_explicit_rejection_retries_and_promotes_delivery_to_dedupe(self):
        event = Mock()
        attempts = []
        client = self.make_client(lambda item: attempts.append(item) or (False if len(attempts) == 1 else True))
        client._notification_pending_admissions["delivery-1"] = (event, "a" * 64)

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 0)
        self.assertIn("delivery-1", client._notification_pending_admissions)
        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 1)
        self.assertNotIn("delivery-1", client._notification_pending_admissions)
        self.assertIn("delivery-1", client._notification_delivery_ids)
        self.assertIn("a" * 64, client._notification_persisted_fingerprints)
        self.assertEqual(client._notification_admitted, 1)
        self.assertEqual(attempts, [event, event])
        client._persist_connection_history.assert_called_once_with(force=True)

    def test_retry_stops_after_terminal_checkpoint_failure(self):
        calls = []
        client = self.make_client(lambda event: calls.append(event) or True)
        client._notification_pending_admissions["first"] = ({"id": 1}, "a" * 64)
        client._notification_pending_admissions["second"] = ({"id": 2}, "b" * 64)
        client._persist_connection_history.side_effect = [False]

        result = client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3, include_outcome=True,
        )

        self.assertEqual(result, (1, "storage_error", 1))
        self.assertEqual(calls, [{"id": 1}])
        self.assertNotIn("first", client._notification_pending_admissions)
        self.assertIn("second", client._notification_pending_admissions)
        client._persist_connection_history.assert_called_once_with(force=True)

    def test_public_manual_retry_reports_terminal_checkpoint_failure(self):
        client = self.make_client(Mock(return_value=True))
        client._notification_pending_admissions["first"] = ({"id": 1}, "a" * 64)
        client._notification_pending_admissions["second"] = ({"id": 2}, "b" * 64)
        client._persist_connection_history.return_value = False

        result = client.retry_pending_notification_admissions()

        self.assertEqual(result, {"retried": 1, "pending": 1, "reason": "storage_error"})

    def test_redemption_recovery_cursor_is_validated_bounded_and_persisted(self):
        import threading
        client = object.__new__(TwitchEventSubWebSocketClient)
        client._status_lock = threading.RLock()
        client._redemption_recovery_progress = {}
        client._persist_connection_history = Mock()

        self.assertTrue(client.set_redemption_recovery_progress("123", {
            "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
        }))
        self.assertEqual(client._redemption_recovery_progress["123"], {
            "cursor": "opaque-cursor", "first_seen": 100, "last_seen": 200,
        })
        client._persist_connection_history.assert_called_once()

        self.assertFalse(client.set_redemption_recovery_progress("123", {
            "cursor": "bad cursor", "first_seen": 100, "last_seen": 200,
        }))
        self.assertFalse(client.set_redemption_recovery_progress("not-numeric", {
            "cursor": "cursor", "first_seen": 100, "last_seen": 200,
        }))
        for index in range(2, 22):
            client._redemption_recovery_progress[str(index)] = {
                "cursor": "cursor", "first_seen": 100, "last_seen": 200,
            }
        self.assertFalse(client.set_redemption_recovery_progress("999", {
            "cursor": "cursor", "first_seen": 100, "last_seen": 200,
        }))

    def test_overflow_is_counted_by_subscription_type(self):
        client = self.make_client(Mock(return_value=False))
        client._notification_pending_admission_limit = 0

        self.assertFalse(client._store_pending_notification_admission(
            "delivery", {"subscription": {"type": "channel.follow"}},
            "a" * 64, subscription_type="channel.follow",
        ))
        self.assertEqual(client._notification_pending_admission_overflow, 1)
        self.assertEqual(client._notification_pending_admission_overflow_by_type,
                         {"channel.follow": 1})
        self.assertIsInstance(
            client._notification_pending_admission_overflow_first_seen_by_type["channel.follow"], int)
        self.assertIsInstance(
            client._notification_pending_admission_overflow_last_seen_by_type["channel.follow"], int)

    def test_overflow_type_tracking_is_bounded(self):
        client = self.make_client(Mock(return_value=False))
        client._notification_pending_admission_limit = 0
        for index in range(40):
            client._store_pending_notification_admission(
                f"delivery-{index}", {"event": {}}, "b" * 64,
                subscription_type=f"custom.event{index}",
            )
        self.assertLessEqual(len(client._notification_pending_admission_overflow_by_type), 32)
        self.assertLessEqual(len(client._notification_pending_admission_overflow_first_seen_by_type), 32)
        self.assertEqual(client._notification_pending_admission_overflow_by_type["__other__"], 9)

    def test_full_pending_queue_never_evicts_older_delivery(self):
        client = self.make_client(Mock(return_value=False))
        client._notification_pending_admission_limit = 1
        original = ({"event": {"id": "older"}}, "a" * 64)
        client._notification_pending_admissions["older-delivery"] = original

        stored = client._store_pending_notification_admission(
            "newer-delivery", {"event": {"id": "newer"}}, "b" * 64,
        )

        self.assertFalse(stored)
        self.assertEqual(list(client._notification_pending_admissions.items()),
                         [("older-delivery", original)])
        self.assertEqual(client._notification_pending_admission_overflow, 1)

    def test_pending_queue_byte_limit_reports_overflow_without_eviction(self):
        client = self.make_client(Mock(return_value=False))
        client._notification_pending_admission_limit = 64
        original_event = {"event": {"payload": "x" * 4000}}
        client._notification_pending_admissions["older-delivery"] = (
            original_event, "c" * 64,
        )

        self.assertFalse(client._store_pending_notification_admission(
            "newer-delivery", {"event": {"payload": "y" * 100}}, "d" * 64,
        ))
        self.assertIn("older-delivery", client._notification_pending_admissions)
        self.assertNotIn("newer-delivery", client._notification_pending_admissions)
        self.assertEqual(client._notification_pending_admission_overflow, 1)

    def test_retry_work_is_bounded_per_socket_turn(self):
        attempts = []
        client = self.make_client(lambda item: attempts.append(item) or True)
        for index in range(10):
            client._notification_pending_admissions[f"delivery-{index}"] = (
                {"index": index}, f"{index:064x}",
            )

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 8)
        self.assertEqual([item["index"] for item in attempts], list(range(8)))
        self.assertEqual(list(client._notification_pending_admissions), [
            "delivery-8", "delivery-9",
        ])

    def test_shutdown_preserves_pending_delivery_without_callback(self):
        event = {"event": {"user_id": "42"}}
        callback = Mock(return_value=True)
        client = self.make_client(callback)
        client._stop.set()
        client._notification_pending_admissions["delivery-shutdown"] = (
            event, "a" * 64,
        )

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 0)
        callback.assert_not_called()
        self.assertIn("delivery-shutdown", client._notification_pending_admissions)

    def test_public_manual_retry_returns_bounded_batch_and_remaining_depth(self):
        client = self.make_client(Mock(return_value=True))
        for index in range(10):
            client._notification_pending_admissions[f"manual-{index}"] = (
                {"index": index}, f"{index:064x}",
            )

        result = client.retry_pending_notification_admissions()

        self.assertEqual(result, {"retried": 8, "pending": 2, "reason": "completed"})

    def test_public_manual_retry_refuses_unready_session(self):
        callback = Mock(return_value=True)
        client = self.make_client(callback)
        client._session_ready = False
        client._notification_pending_admissions["pending"] = (
            {"event": {}}, "a" * 64,
        )

        result = client.retry_pending_notification_admissions()

        self.assertEqual(result["reason"], "session_not_ready")
        callback.assert_not_called()
        self.assertIn("pending", client._notification_pending_admissions)

    def test_stale_session_cannot_retry_pending_delivery(self):
        event = Mock()
        callback = Mock(return_value=True)
        client = self.make_client(callback)
        client._notification_pending_admissions["delivery-1"] = (event, "b" * 64)

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="old-session", session_generation=2), 0)
        callback.assert_not_called()
        self.assertIn("delivery-1", client._notification_pending_admissions)

    def test_callback_exception_is_not_retried_as_safe_rejection(self):
        event = Mock()
        client = self.make_client(Mock(side_effect=RuntimeError("ambiguous")))
        client._notification_pending_admissions["delivery-1"] = (event, "c" * 64)

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 0)
        self.assertNotIn("delivery-1", client._notification_pending_admissions)
        self.assertEqual(client._notification_callback_errors, 1)
        # The callback may have completed side effects before raising. A later
        # provider duplicate must therefore be suppressed, not invoked again.
        self.assertIn("delivery-1", client._notification_delivery_ids)
        self.assertIn("c" * 64, client._notification_persisted_fingerprints)



    def test_fatal_retry_callback_exception_is_terminal_and_persisted(self):
        callback = Mock(side_effect=SystemExit("fatal consumer failure"))
        client = self.make_client(callback)
        client._notification_pending_admissions["delivery-fatal"] = (
            {"event": {"user_id": "42"}}, "d" * 64,
        )

        with self.assertRaises(SystemExit):
            client._retry_pending_notification_admissions(
                session_id="session-1", session_generation=3,
            )

        self.assertNotIn("delivery-fatal", client._notification_pending_admissions)
        self.assertIn("delivery-fatal", client._notification_delivery_ids)
        self.assertIn("d" * 64, client._notification_persisted_fingerprints)
        self.assertEqual(client._notification_callback_errors, 1)
        self.assertEqual(client._notification_rejected, 1)
        client._persist_connection_history.assert_called_once_with(force=True)
        self.assertFalse(client._notification_retry_active)
        callback.assert_called_once()

    def test_fatal_initial_callback_is_checkpointed_before_propagation(self):
        import hashlib
        from unittest.mock import patch
        from provider_contracts import NormalizedEvent

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="123", account_id="456", actor_id="789",
            occurred_at="2026-12-28T00:00:00Z", delivery_id="delivery-initial-fatal",
            data={"user_name": "viewer"},
        )
        callback = Mock(side_effect=SystemExit("fatal consumer failure"))
        client = self.make_client(callback)
        client.broadcaster_user_id = "123"
        client.bot_user_id = "456"
        client._last_activity = 0.0
        client._clock = lambda: 1.0
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.follow",
            },
            "payload": {},
        }
        fingerprint = hashlib.sha256(
            event.deduplication_key.encode("utf-8")
        ).hexdigest()

        with patch("twitch_eventsub.normalize_follow_notification", return_value=event):
            with self.assertRaises(SystemExit):
                client._handle_frame(frame)
            self.assertIn(event.deduplication_key, client._notification_delivery_ids)
            self.assertIn(fingerprint, client._notification_persisted_fingerprints)
            client._handle_frame(frame)

        callback.assert_called_once_with(event)
        self.assertEqual(client._notification_callback_errors, 1)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_duplicate_count, 1)
        client._persist_connection_history.assert_called_once_with(force=True)

    def test_initial_callback_exception_is_terminal_and_duplicate_is_suppressed(self):
        import hashlib
        from unittest.mock import patch
        from provider_contracts import NormalizedEvent

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="123", account_id="456", actor_id="789",
            occurred_at="2026-12-28T00:00:00Z", delivery_id="delivery-initial-error",
            data={"user_name": "viewer"},
        )
        callback = Mock(side_effect=RuntimeError("ambiguous side effect"))
        client = self.make_client(callback)
        client.broadcaster_user_id = "123"
        client.bot_user_id = "456"
        client._last_activity = 0.0
        client._clock = lambda: 1.0
        frame = {
            "metadata": {
                "message_type": "notification",
                "subscription_type": "channel.follow",
            },
            "payload": {},
        }
        fingerprint = hashlib.sha256(
            event.deduplication_key.encode("utf-8")
        ).hexdigest()

        with patch("twitch_eventsub.normalize_follow_notification", return_value=event):
            client._handle_frame(frame)
            client._handle_frame(frame)

        callback.assert_called_once_with(event)
        self.assertEqual(client._notification_callback_errors, 1)
        self.assertEqual(client._notification_rejected, 1)
        self.assertEqual(client._notification_duplicate_count, 1)
        self.assertIn(event.deduplication_key, client._notification_delivery_ids)
        self.assertIn(fingerprint, client._notification_persisted_fingerprints)
        self.assertEqual(client._notification_pending_admissions, OrderedDict())

    def test_rejected_normalized_event_is_restored_before_retry_callback(self):
        import hashlib
        import json
        from provider_contracts import NormalizedEvent
        from twitch_eventsub import _serialize_pending_event

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="123", account_id="456", actor_id="789",
            occurred_at="2026-12-28T00:00:00Z", delivery_id="delivery-typed",
            data={"user_name": "viewer"},
        )
        callback_events = []
        client = self.make_client(lambda item: callback_events.append(item) or True)
        delivery_key = event.deduplication_key
        fingerprint = hashlib.sha256(delivery_key.encode("utf-8")).hexdigest()
        durable_record = json.loads(json.dumps(_serialize_pending_event(event)))
        self.assertTrue(client._store_pending_notification_admission(
            delivery_key, durable_record, fingerprint,
            subscription_type="channel.follow",
        ))

        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 1)
        self.assertEqual(len(callback_events), 1)
        self.assertIsInstance(callback_events[0], NormalizedEvent)
        self.assertEqual(callback_events[0].event_type, event.event_type)
        self.assertEqual(callback_events[0].data, event.data)
        self.assertEqual(callback_events[0].deduplication_key, delivery_key)


    def test_retry_envelope_preserves_application_mapping_with_reserved_marker(self):
        import hashlib
        import json
        from twitch_eventsub import _serialize_pending_event

        original = {
            "__eventsub_retry_record__": {"kind": "normalized_event", "payload": {}},
            "event": {"custom": True},
        }
        envelope = json.loads(json.dumps(_serialize_pending_event(original)))
        client = self.make_client(lambda item: self.assertEqual(item, original) or True)
        fingerprint = hashlib.sha256(b"delivery-map").hexdigest()
        self.assertTrue(client._store_pending_notification_admission(
            "delivery-map", envelope, fingerprint,
            subscription_type="custom.event",
        ))
        self.assertEqual(client._retry_pending_notification_admissions(
            session_id="session-1", session_generation=3), 1)

    def test_retry_deserializer_accepts_legacy_mapping_record(self):
        from twitch_eventsub import _deserialize_pending_event

        legacy = {"event": {"user_id": "42"}}
        self.assertEqual(_deserialize_pending_event(legacy), legacy)


if __name__ == "__main__":
    unittest.main()
