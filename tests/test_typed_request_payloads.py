"""Typed Streamer.bot WebSocket payload builder regression tests."""

import unittest

from streamerbot_ai import Chatbot


class TypedRequestPayloadBuilderTests(unittest.TestCase):
    def test_global_payloads_are_explicit_and_bounded(self):
        self.assertEqual(Chatbot.build_get_globals_payload(True), {"persisted": True})
        self.assertEqual(Chatbot.build_get_global_payload("  stream_title ", False),
                         {"variable": "stream_title", "persisted": False})
        for invalid in ("", " " * 2, "x" * 101, None):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    Chatbot.build_get_global_payload(invalid)

    def test_single_viewer_global_payload_requires_stable_numeric_id(self):
        self.assertEqual(
            Chatbot.build_twitch_user_global_payload("12345", True, "points"),
            {"userId": "12345", "persisted": True, "variable": "points"},
        )
        self.assertEqual(
            Chatbot.build_twitch_user_global_payload("12345", False),
            {"userId": "12345", "persisted": False},
        )
        for invalid in ("", "alice", "-1", "1" * 33):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    Chatbot.build_twitch_user_global_payload(invalid)

    def test_cross_viewer_lookup_requires_one_named_variable(self):
        self.assertEqual(Chatbot.build_twitch_user_globals_payload("points", True),
                         {"variable": "points", "persisted": True})
        for invalid in ("", " " * 2, "x" * 101):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    Chatbot.build_twitch_user_globals_payload(invalid)

    def test_pronoun_payload_is_twitch_scoped_and_normalized(self):
        self.assertEqual(Chatbot.build_user_pronouns_payload("  Some_User "),
                         {"platform": "twitch", "userLogin": "some_user"})
        for invalid in ("bad login", "x" * 26, ""):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    Chatbot.build_user_pronouns_payload(invalid)

    def test_send_message_payload_enforces_platform_and_length(self):
        self.assertEqual(
            Chatbot.build_send_message_payload(" Hello ", "TWITCH", False, True),
            {"platform": "twitch", "bot": False, "internal": True, "message": "Hello"},
        )
        for message, platform in (("", "twitch"), ("x" * 501, "twitch"), ("hello", "discord")):
            with self.subTest(message=message[:8], platform=platform):
                with self.assertRaises(ValueError):
                    Chatbot.build_send_message_payload(message, platform)


if __name__ == "__main__":
    unittest.main()
