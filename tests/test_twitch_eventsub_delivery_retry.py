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
        client.on_event = callback
        client._notification_pending_admissions = OrderedDict()
        client._notification_delivery_ids = OrderedDict()
        client._notification_persisted_fingerprints = OrderedDict()
        client._notification_deduplication_limit = 4096
        client._notification_persisted_deduplication_limit = 512
        client._notification_admitted = 0
        client._notification_callback_errors = 0
        client._persist_connection_history = Mock()
        return client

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


if __name__ == "__main__":
    unittest.main()
