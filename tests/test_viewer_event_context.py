"""Tests for short-lived, stable-ID-scoped Twitch event context."""

import unittest
from unittest.mock import patch

from streamerbot_ai import Chatbot, NormalizedEvent, Settings


def twitch_event(event_type="Follow", user_id="12345", source="Twitch"):
    return NormalizedEvent(
        timestamp=None,
        parsed_timestamp=None,
        source=source,
        event_type=event_type,
        data={"user": {"id": user_id, "login": "not-retained"}},
        raw={"data": {"user": {"id": user_id, "login": "not-retained"}}},
    )


class ViewerEventContextTests(unittest.TestCase):
    def make_bot(self, **settings):
        return Chatbot(Settings(**settings), lambda _: None, lambda _: None)

    def test_event_is_available_only_to_the_same_stable_viewer_id(self):
        bot = self.make_bot(event_awareness_enabled=True)
        bot._remember_viewer_event(twitch_event("Follow", "12345"))
        self.assertEqual(bot._recent_viewer_event_context("12345"), ["community/Follow"])
        self.assertEqual(bot._recent_viewer_event_context("99999"), [])

    def test_only_eligible_twitch_events_with_numeric_ids_are_retained(self):
        bot = self.make_bot(stream_memory_enabled=True)
        bot._remember_viewer_event(twitch_event("StreamUpdate", "12345"))
        bot._remember_viewer_event(twitch_event("Follow", "viewer-login"))
        bot._remember_viewer_event(twitch_event("Follow", "12345", source="YouTube"))
        self.assertEqual(bot.viewer_event_context, {})

    def test_feature_is_disabled_unless_event_awareness_or_stream_memory_is_enabled(self):
        bot = self.make_bot()
        bot._remember_viewer_event(twitch_event())
        self.assertEqual(bot.viewer_event_context, {})
        self.assertEqual(bot._recent_viewer_event_context("12345"), [])

    def test_event_hints_expire_after_ten_minutes(self):
        bot = self.make_bot(event_awareness_enabled=True)
        with patch("streamerbot_ai.time.monotonic", side_effect=[100.0, 701.0]):
            bot._remember_viewer_event(twitch_event())
            self.assertEqual(bot._recent_viewer_event_context("12345"), [])

    def test_context_is_bounded_per_viewer_and_by_distinct_viewers(self):
        bot = self.make_bot(event_awareness_enabled=True)
        with patch("streamerbot_ai.time.monotonic", return_value=100.0):
            for _ in range(5):
                bot._remember_viewer_event(twitch_event("Follow", "12345"))
            self.assertEqual(len(bot.viewer_event_context["12345"]), 3)
            for user_id in range(20000, 20120):
                bot._remember_viewer_event(twitch_event("Cheer", str(user_id)))
        self.assertLessEqual(len(bot.viewer_event_context), 100)

    def test_manual_stream_memory_clear_removes_ephemeral_viewer_events(self):
        bot = self.make_bot(event_awareness_enabled=True)
        bot._remember_viewer_event(twitch_event())
        bot.clear_stream_memory()
        self.assertEqual(bot._recent_viewer_event_context("12345"), [])

    def test_event_context_never_contains_login_or_raw_payload(self):
        bot = self.make_bot(event_awareness_enabled=True)
        bot._remember_viewer_event(twitch_event())
        context = bot._recent_viewer_event_context("12345")
        self.assertEqual(context, ["community/Follow"])
        self.assertNotIn("not-retained", str(context))
        self.assertNotIn("12345", str(context))


if __name__ == "__main__":
    unittest.main()
