"""Tests for bounded anonymous chat-rhythm aggregation."""
import unittest
from collections import deque

from chat_rhythm import append_activity_timestamp, build_chat_rhythm_snapshot


class ChatRhythmTests(unittest.TestCase):
    def test_append_prunes_stale_entries_after_out_of_order_event(self):
        timestamps = deque([100.0, 200.0, 290.0])
        append_activity_timestamp(timestamps, 150.0, window_seconds=60)
        self.assertEqual(list(timestamps), [290.0, 150.0])

    def test_append_rejects_non_finite_and_boolean_inputs(self):
        for stamp in (float("nan"), float("inf"), float("-inf"), True, "bad"):
            with self.subTest(stamp=stamp):
                with self.assertRaises(ValueError):
                    append_activity_timestamp(deque(), stamp)

    def test_append_rejects_invalid_window(self):
        for window in (-1, float("nan"), float("inf"), True):
            with self.subTest(window=window):
                with self.assertRaises(ValueError):
                    append_activity_timestamp(deque(), 10, window)

    def test_snapshot_rejects_invalid_now_and_timestamps(self):
        for now in (float("nan"), float("inf"), True):
            with self.subTest(now=now):
                with self.assertRaises(ValueError):
                    build_chat_rhythm_snapshot([], [], now)
        for values in ([float("nan")], [float("inf")], [True], ["bad"]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    build_chat_rhythm_snapshot(values, [], 100)

    def test_snapshot_counts_only_finite_events_in_past_five_minutes(self):
        result = build_chat_rhythm_snapshot([40, 50, 70, 99, 101], [80, 90, 101], 100)
        self.assertEqual(result["messages_last_5_minutes"], 4)
        self.assertEqual(result["messages_last_minute"], 3)
        self.assertEqual(result["messages_last_20_seconds"], 1)
        self.assertEqual(result["viewer_replies_last_30_seconds"], 2)
        self.assertTrue(result["conversation_active"])
        self.assertTrue(result["viewer_conversation_active"])


if __name__ == "__main__":
    unittest.main()
