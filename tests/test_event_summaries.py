"""Privacy-safe Streamer.bot event awareness tests."""

import math
import unittest
from datetime import datetime, timezone

from stream_context import classify_stream_event, event_context_summary
from streamerbot_protocol import NormalizedEvent


def event(source, event_type, data=None):
    return NormalizedEvent(
        timestamp=None,
        parsed_timestamp=datetime(2026, 12, 3, tzinfo=timezone.utc),
        source=source,
        event_type=event_type,
        data=data or {},
        raw={"private": "raw payload must never appear"},
    )


class StreamEventClassificationTests(unittest.TestCase):
    def test_classifies_common_streamerbot_event_families(self):
        cases = (
            ("Twitch", "Follow", "community"),
            ("Twitch", "GiftSub", "community"),
            ("Twitch", "ChatMessageDeleted", "community"),
            ("Twitch", "RewardRedemption", "community"),
            ("Twitch", "StreamOnline", "stream"),
            ("Twitch", "ViewerCountUpdate", "stream"),
            ("OBS", "SceneChanged", "obs"),
            ("OBS", "RecordingStarted", "obs"),
            ("Twitch", "HypeTrainLevelUp", "milestone"),
            ("Twitch", "PollUpdated", "milestone"),
            ("Custom", "UnknownSignal", "other"),
        )
        for source, event_type, expected in cases:
            with self.subTest(source=source, event_type=event_type):
                self.assertEqual(classify_stream_event(event(source, event_type)), expected)


    def test_classifies_platform_prefixed_youtube_and_kick_events(self):
        cases = (
            ("YouTube", "YouTubeSuperChat", "community"),
            ("YouTube", "YouTubeNewSponsor", "community"),
            ("YouTube", "YouTubeMemberMilestone", "milestone"),
            ("Kick", "KickFollow", "community"),
            ("Kick", "KickStreamStart", "stream"),
            ("Twitch", "TwitchPresentViewers", "community"),
        )
        for source, event_type, expected in cases:
            with self.subTest(source=source, event_type=event_type):
                self.assertEqual(Chatbot.classify_stream_event(event(source, event_type)), expected)


    def test_classifies_streamerbot_application_events(self):
        cases = (
            ("Streamer.bot", "ActionAdded", "application"),
            ("Streamer.bot", "ActionUpdated", "application"),
            ("Streamer.bot", "ActionDeleted", "application"),
            ("Streamer.bot", "CommandUpdated", "application"),
            ("Streamer.bot", "Custom", "application"),
            ("Streamer.bot", "RawAction", "application"),
            ("Streamer.bot", "RawSubAction", "application"),
            ("Streamer.bot", "ApplicationStarted", "application"),
            ("Streamer.bot", "ApplicationStopped", "application"),
        )
        for source, event_type, expected in cases:
            with self.subTest(source=source, event_type=event_type):
                self.assertEqual(Chatbot.classify_stream_event(event(source, event_type)), expected)

    def test_application_event_summary_excludes_names_and_payload_content(self):
        summary = event_context_summary(event("Streamer.bot", "ActionUpdated", {
            "actionName": "Private automation",
            "commandName": "!secret",
            "userName": "private-viewer",
            "arguments": {"token": "do-not-leak"},
            "count": 3,
        }))
        self.assertIn("[application]", summary)
        self.assertIn("count=3", summary)
        for private_value in ("Private automation", "!secret", "private-viewer", "do-not-leak"):
            self.assertNotIn(private_value, summary)

    def test_summary_includes_only_allowlisted_numeric_metrics(self):
        summary = Chatbot._event_context_summary(event("Twitch", "Cheer", {
            "amount": 250,
            "bits": 250,
            "viewerCount": 42,
            "message": "private chat text",
            "userName": "private-viewer",
            "userId": "123456",
            "sceneName": "private-scene",
            "enabled": True,
            "invalidMetric": math.nan,
        }))
        self.assertIn("[community]", summary)
        self.assertIn("amount=250", summary)
        self.assertIn("bits=250", summary)
        self.assertIn("viewerCount=42", summary)
        for private_value in ("private chat text", "private-viewer", "123456",
                              "private-scene", "raw payload", "invalidMetric", "enabled=True"):
            self.assertNotIn(private_value, summary)

    def test_summary_is_bounded_to_four_numeric_metrics(self):
        summary = Chatbot._event_context_summary(event("Twitch", "Sub", {
            "amount": 1, "count": 2, "viewers": 3, "tier": 4,
            "progress": 5, "duration": 6,
        }))
        self.assertIn("amount=1", summary)
        self.assertIn("tier=4", summary)
        self.assertNotIn("progress=5", summary)
        self.assertNotIn("duration=6", summary)

    def test_chat_message_body_is_never_summarized_as_an_event(self):
        self.assertEqual(
            Chatbot._event_context_summary(event("Twitch", "ChatMessage", {
                "message": "never include this",
            })),
            "",
        )


if __name__ == "__main__":
    unittest.main()
