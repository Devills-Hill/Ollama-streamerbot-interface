"""Regression tests for privacy-safe Streamer.bot response validation."""

import unittest

from streamerbot_ai import Chatbot


class StreamerbotResponseValidationTests(unittest.TestCase):
    def test_active_viewer_summary_counts_without_returning_identities(self):
        response = {
            "status": "ok",
            "viewers": [
                {"id": "123", "login": "alice", "role": "moderator", "subscribed": True},
                {"id": "456", "login": "bob", "role": "viewer", "subscribed": False},
                {"id": "789", "login": "host", "role": "broadcaster", "subscribed": True},
            ],
        }
        summary = Chatbot.summarize_active_viewers(response)
        self.assertEqual(summary, {
            "total": 3, "subscribed": 2, "moderators": 1, "broadcasters": 1,
        })
        self.assertNotIn("alice", repr(summary))
        self.assertNotIn("123", repr(summary))

    def test_active_viewer_summary_rejects_malformed_records(self):
        invalid_responses = [
            {"status": "error", "viewers": []},
            {"status": "ok", "viewers": "not-a-list"},
            {"status": "ok", "viewers": [None]},
            {"status": "ok", "viewers": [{"role": 42}]},
            {"status": "ok", "viewers": [{"subscribed": "yes"}]},
        ]
        for response in invalid_responses:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.summarize_active_viewers(response)

    def test_active_viewer_summary_rejects_unbounded_response(self):
        with self.assertRaises(ValueError):
            Chatbot.summarize_active_viewers({"status": "ok", "viewers": [{}] * 100001})

    def test_global_response_requires_matching_name_and_safe_scalar(self):
        self.assertEqual(
            Chatbot.validate_global_response(
                {"status": "ok", "variable": "stream_title", "value": "Live now"},
                "stream_title",
            ),
            "Live now",
        )
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": "other", "value": "leak"}, "stream_title"
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "error", "variable": "stream_title", "value": "ignored"}, "stream_title"
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": "stream_title", "value": {"nested": "data"}},
            "stream_title",
        ))


    def test_credits_summary_helper_uses_only_aggregate_result(self):
        chatbot = object.__new__(Chatbot)
        chatbot.get_credits = lambda: {"status": "ok", "events": {
            "follows": [{"userName": "alice", "userId": "123"}],
            "cheers": [{"userName": "bob"}],
        }}
        summary = chatbot.get_credits_summary()
        self.assertEqual(summary, {"follows": 1, "cheers": 1})
        self.assertNotIn("alice", repr(summary))
        self.assertNotIn("123", repr(summary))

    def test_credits_summary_reduces_valid_records_to_counts(self):
        response = {"status": "ok", "events": {
            "follows": [{"userName": "alice", "userId": "123"}],
            "subs": [{"userName": "bob"}],
            "unknownCategory": [{"secret": "ignored"}],
        }}
        summary = Chatbot.summarize_credits(response)
        self.assertEqual(summary, {"follows": 1, "subs": 1})
        self.assertNotIn("alice", repr(summary))
        self.assertNotIn("123", repr(summary))

    def test_credits_summary_rejects_malformed_or_oversized_records(self):
        invalid = [
            {"status": "error", "events": {}},
            {"status": "ok", "events": []},
            {"status": "ok", "events": {"follows": "bad"}},
            {"status": "ok", "events": {"follows": [None]}},
            {"status": "ok", "events": {"follows": [{}] * 100001}},
        ]
        for response in invalid:
            with self.subTest(response=str(response)[:80]):
                with self.assertRaises(ValueError):
                    Chatbot.summarize_credits(response)


    def test_safe_global_value_helper_returns_only_validated_scalar(self):
        chatbot = object.__new__(Chatbot)
        chatbot.get_global_variable = lambda name, persisted=False: {
            "status": "ok", "variable": name, "value": "streaming"
        }
        self.assertEqual(chatbot.get_global_value("stream_title"), "streaming")
        chatbot.get_global_variable = lambda name, persisted=False: {
            "status": "ok", "variable": "different", "value": "must not leak"
        }
        self.assertIsNone(chatbot.get_global_value("stream_title"))

    def test_global_response_does_not_accept_non_string_echo(self):
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": 123, "value": "wrong"}, "stream_title"
        ))


if __name__ == "__main__":
    unittest.main()
