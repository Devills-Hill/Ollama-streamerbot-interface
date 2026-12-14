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
            "total": 4, "subscribed": 2, "moderators": 1, "broadcasters": 1,
        })
        self.assertNotIn("alice", repr(summary))
        self.assertNotIn("123", repr(summary))

    def test_active_viewer_summary_rejects_malformed_records(self):
        invalid_responses = [
            {"status": "error", "viewers": []},
            {"status": "ok", "viewers": "not-a-list"},
            {"status": "ok", "viewers": [{"role": 42}]},
            {"status": "ok", "viewers": [{"subscribed": "yes"}]},
        ]
        self.assertEqual(Chatbot.summarize_active_viewers({"status": "ok", "viewers": [None]}), {
            "total": 0, "subscribed": 0, "moderators": 0, "broadcasters": 0,
        })
        for response in invalid_responses:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.summarize_active_viewers(response)

    def test_active_viewer_summary_rejects_unbounded_response(self):
        with self.assertRaises(ValueError):
            Chatbot.summarize_active_viewers({"status": "ok", "viewers": [{}] * 100001})

    def test_active_viewer_summary_checks_optional_count_consistency(self):
        valid = {"status": "ok", "viewers": [{}, {}], "count": 2}
        self.assertEqual(Chatbot.summarize_active_viewers(valid), {
            "total": 2, "subscribed": 0, "moderators": 0, "broadcasters": 0,
        })
        for count in (1, 3, True, "2", -1):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    Chatbot.summarize_active_viewers({
                        "status": "ok", "viewers": [{}, {}], "count": count,
                    })

    def test_get_broadcaster_accepts_documented_platforms_and_connected_accounts(self):
        response = {
            "status": "ok",
            "connected": ["twitch", "youtube"],
            "disconnected": [],
            "platforms": {
                "twitch": {"broadcastUser": "channel", "broadcastUserId": 123, "botUser": "bot"},
                "youtube": {"broadcastUserName": "Channel", "broadcastUserId": "UC123"},
            },
        }
        self.assertIs(
            Chatbot.validate_discovery_response("GetBroadcaster", response), response
        )

    def test_get_broadcaster_rejects_malformed_or_inconsistent_platforms(self):
        invalid = [
            {"status": "ok", "connected": "twitch", "platforms": {}},
            {"status": "ok", "connected": ["twitch"], "platforms": {"youtube": {}}},
            {"status": "ok", "connected": ["twitch"], "platforms": {"twitch": []}},
            {"status": "ok", "connected": [], "platforms": {"twitch": {"account": []}}},
            {"status": "ok", "connected": [], "platforms": []},
        ]
        for response in invalid:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_discovery_response("GetBroadcaster", response)

    def test_get_globals_validates_name_keyed_records_and_discards_extra_fields(self):
        response = {"status": "ok", "variables": {
            "stream_title": {
                "name": "stream_title", "value": "Live now",
                "lastWrite": "2026-12-03T10:00:00Z", "secretMetadata": "discard",
            },
            "viewer_count": {"name": "viewer_count", "value": 12},
        }, "count": 2, "extra": "discard"}
        self.assertEqual(Chatbot.validate_globals_response(response), {
            "status": "ok", "variables": {
                "stream_title": {
                    "name": "stream_title", "value": "Live now",
                    "lastWrite": "2026-12-03T10:00:00Z",
                },
                "viewer_count": {"name": "viewer_count", "value": 12},
            }, "count": 2,
        })

    def test_get_globals_rejects_malformed_records_counts_and_values(self):
        invalid = [
            {"status": "error", "variables": {}},
            {"status": "ok", "variables": []},
            {"status": "ok", "variables": {"x": {"name": "other", "value": 1}}},
            {"status": "ok", "variables": {"x": {"name": "x"}}},
            {"status": "ok", "variables": {"x": {"name": "x", "value": {"nested": True}}}},
            {"status": "ok", "variables": {"x": {"name": "x", "value": 1, "lastWrite": 123}}},
            {"status": "ok", "variables": {"x": {"name": "x", "value": 1}}, "count": 2},
            {"status": "ok", "variables": {"x": {"name": "x", "value": 1}}, "count": True},
        ]
        for response in invalid:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_globals_response(response)

    def test_global_response_requires_documented_nested_variable_and_safe_scalar(self):
        self.assertEqual(
            Chatbot.validate_global_response(
                {"status": "ok", "variable": {
                    "name": "stream_title", "value": "Live now",
                    "lastWrite": "2026-12-03T10:00:00Z", "unrelated": "discard",
                }},
                "stream_title",
            ),
            "Live now",
        )
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": {"name": "other", "value": "leak"}}, "stream_title"
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "error", "variable": {"name": "stream_title", "value": "ignored"}}, "stream_title"
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": {"name": "stream_title", "value": {"nested": "data"}}},
            "stream_title",
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": "stream_title", "value": "legacy flat shape"}, "stream_title"
        ))
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": {"name": 123, "value": "wrong"}}, "stream_title"
        ))


    def test_twitch_user_global_response_validates_single_variable(self):
        valid = {"status": "ok", "variable": {
            "name": "points", "value": 42, "lastWrite": "2026-12-03T10:00:00Z",
            "userName": "must be discarded",
        }}
        self.assertEqual(Chatbot.validate_twitch_user_global_response(valid, "points"), {
            "status": "ok", "variable": {
                "name": "points", "value": 42, "lastWrite": "2026-12-03T10:00:00Z",
            },
        })
        for invalid in (
            {"status": "error", "variable": {"name": "points", "value": 42}},
            {"status": "ok", "variable": {"name": "other", "value": 42}},
            {"status": "ok", "variable": {"name": "points"}},
            {"status": "ok", "variable": {"name": "points", "value": {"nested": "unsafe"}}},
            {"status": "ok", "variable": {"name": "points", "value": 42, "lastWrite": 123}},
        ):
            with self.subTest(response=invalid):
                with self.assertRaises(ValueError):
                    Chatbot.validate_twitch_user_global_response(invalid, "points")

    def test_twitch_user_global_response_validates_and_bounds_all_variables(self):
        response = {"status": "ok", "variables": [
            {"name": "points", "value": 42, "userId": "123"},
            {"name": "rank", "value": "gold"},
        ], "count": 2}
        self.assertEqual(Chatbot.validate_twitch_user_global_response(response), {
            "status": "ok", "variables": [
                {"name": "points", "value": 42},
                {"name": "rank", "value": "gold"},
            ], "count": 2,
        })
        invalid = [
            {"status": "ok", "variables": "not-list"},
            {"status": "ok", "variables": [{"name": "points", "value": 1}, {"name": "POINTS", "value": 2}]},
            {"status": "ok", "variables": [{"name": "points", "value": []}]},
        ]
        for item in invalid:
            with self.subTest(response=item):
                with self.assertRaises(ValueError):
                    Chatbot.validate_twitch_user_global_response(item)

    def test_cross_viewer_twitch_user_globals_validate_documented_identity_fields(self):
        response = {"status": "ok", "variables": [{
            "name": "points", "userId": "12345", "userLogin": "alice",
            "userName": "Alice", "platform": "twitch", "value": 42,
            "lastWrite": "2026-12-03T10:00:00Z", "unexpected": "discard me",
        }], "count": 1}
        self.assertEqual(Chatbot.validate_twitch_user_globals_response(response, "points"), {
            "status": "ok", "variables": [{
                "name": "points", "userId": "12345", "userLogin": "alice",
                "userName": "Alice", "platform": "twitch", "value": 42,
                "lastWrite": "2026-12-03T10:00:00Z",
            }], "count": 1,
        })

    def test_cross_viewer_twitch_user_globals_reject_malformed_or_wrong_scope(self):
        valid_entry = {
            "name": "points", "userId": "12345", "userLogin": "alice",
            "userName": "Alice", "platform": "twitch", "value": 42,
        }
        invalid_entries = [
            {**valid_entry, "name": "other"},
            {**valid_entry, "userId": "not-numeric"},
            {**valid_entry, "userLogin": "bad login"},
            {**valid_entry, "userName": ""},
            {**valid_entry, "platform": "youtube"},
            {**valid_entry, "value": {"nested": "unsafe"}},
            {**valid_entry, "lastWrite": 123},
        ]
        for entry in invalid_entries:
            with self.subTest(entry=entry):
                with self.assertRaises(ValueError):
                    Chatbot.validate_twitch_user_globals_response(
                        {"status": "ok", "variables": [entry]}, "points"
                    )
        for response in (
            {"status": "error", "variables": []},
            {"status": "ok", "variables": "not-list"},
            {"status": "ok", "variables": [valid_entry, valid_entry]},
        ):
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_twitch_user_globals_response(response, "points")

    def test_authentication_mode_supports_optional_and_enforced_server_auth(self):
        self.assertEqual(Chatbot.authentication_mode({}, ""), "disabled")
        self.assertEqual(
            Chatbot.authentication_mode({"salt": "s", "challenge": "c"}, ""),
            "privileged-only",
        )
        self.assertEqual(
            Chatbot.authentication_mode({"salt": "s", "challenge": "c"}, "secret"),
            "authenticated",
        )

    def test_handshake_request_rejects_unrelated_response_instead_of_discarding_it(self):
        chatbot = object.__new__(Chatbot)
        class FakeSocket:
            def settimeout(self, _timeout):
                pass
            def recv(self):
                return '{"id":"different-id","status":"ok"}'
        chatbot.ws = FakeSocket()
        chatbot._send = lambda _payload: None
        with self.assertRaisesRegex(RuntimeError, "unrelated response"):
            chatbot._handshake_request({"request": "Subscribe"}, timeout=0.1)

    def test_request_envelope_accepts_valid_api_request(self):
        self.assertIsNone(Chatbot.validate_request_envelope(
            "GetInfo", 10, {"includeMetadata": True}
        ))

    def test_request_envelope_rejects_invalid_request_names(self):
        for name in ("", " getInfo", "Get Info", "A" * 65, None, 42):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    Chatbot.validate_request_envelope(name, 10, {})

    def test_request_envelope_rejects_invalid_timeouts(self):
        for timeout in (0, -1, True, float("inf"), float("nan"), "10", 121):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    Chatbot.validate_request_envelope("GetInfo", timeout, {})

    def test_request_envelope_prevents_correlation_field_overrides(self):
        for payload in ({"id": "attacker-controlled"}, {"request": "SendMessage"}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    Chatbot.validate_request_envelope("GetInfo", 10, payload)

    def test_hello_packet_accepts_valid_instance_and_authentication_metadata(self):
        info, authentication = Chatbot.validate_hello_packet({
            "request": "Hello",
            "info": {"name": "Streamer.bot", "version": "1.0.0", "extra": "discard"},
            "authentication": {"salt": "salt-value", "challenge": "challenge-value"},
        })
        self.assertEqual(info, {"name": "Streamer.bot", "version": "1.0.0"})
        self.assertEqual(authentication, {"salt": "salt-value", "challenge": "challenge-value"})

    def test_hello_packet_accepts_authentication_disabled(self):
        self.assertEqual(Chatbot.validate_hello_packet({
            "request": "Hello", "info": {"name": "Streamer.bot"}, "authentication": None,
        }), ({"name": "Streamer.bot"}, {}))

    def test_hello_packet_rejects_malformed_or_oversized_handshake_data(self):
        invalid = [
            None,
            {"request": "Other", "info": {}},
            {"request": "Hello", "info": []},
            {"request": "Hello", "info": {"version": 42}},
            {"request": "Hello", "info": {"name": " "}},
            {"request": "Hello", "info": {}, "authentication": []},
            {"request": "Hello", "info": {}, "authentication": {"salt": "s"}},
            {"request": "Hello", "info": {}, "authentication": {"salt": "s", "challenge": "c" * 4097}},
        ]
        for packet in invalid:
            with self.subTest(packet=str(packet)[:100]):
                with self.assertRaises(RuntimeError):
                    Chatbot.validate_hello_packet(packet)

    def test_send_message_matches_broadcaster_platform_names_case_insensitively(self):
        chatbot = object.__new__(Chatbot)
        chatbot.settings = type("Settings", (), {})()
        chatbot.discovered = {"GetBroadcaster": {
            "connected": ["TWITCH"], "platforms": {"TWITCH": {"broadcastUser": "channel"}},
        }}
        sent = []
        chatbot.request = lambda name, **kwargs: (sent.append((name, kwargs)) or {"status": "ok"})
        result = chatbot.send_message("hello", platform="twitch", bot=True, internal=False)
        self.assertEqual(result, {"status": "ok"})
        self.assertEqual(sent[0][0], "SendMessage")
        self.assertEqual(sent[0][1]["platform"], "twitch")

    def test_emote_helpers_validate_and_minimize_twitch_and_youtube_catalogs(self):
        chatbot = object.__new__(Chatbot)
        raw = {"status": "ok", "emotes": {
            "userEmotes": [{"name": "WaveHi", "type": "global", "imageUrl": "https://secret/image"}],
            "bttvEmotes": [], "ffzEmotes": [], "sevenTvEmotes": [],
        }, "providerMetadata": "discard"}
        calls = []
        chatbot.request = lambda name: (calls.append(name) or raw)
        expected = {"status": "ok", "emotes": {
            "userEmotes": [{"name": "WaveHi", "type": "global"}],
            "bttvEmotes": [], "ffzEmotes": [], "sevenTvEmotes": [],
        }}
        self.assertEqual(chatbot.get_twitch_emotes(), expected)
        self.assertEqual(chatbot.get_youtube_emotes(), expected)
        self.assertEqual(calls, ["TwitchGetEmotes", "YouTubeGetEmotes"])
        self.assertNotIn("imageUrl", repr(expected))

    def test_emote_helpers_reject_malformed_catalogs(self):
        chatbot = object.__new__(Chatbot)
        chatbot.request = lambda name: {"status": "ok", "emotes": {"userEmotes": "invalid"}}
        with self.assertRaises(ValueError):
            chatbot.get_twitch_emotes()
        with self.assertRaises(ValueError):
            chatbot.get_youtube_emotes()

    def test_user_pronouns_validator_keeps_only_validated_minimal_hint(self):
        response = {
            "status": "ok", "userLogin": "Alice",
            "pronoun": {"userFound": True, "pronounsPlain": "she/her", "providerId": "discard"},
            "unrelated": "discard",
        }
        self.assertEqual(Chatbot.validate_user_pronouns_response(response, "alice"), {
            "status": "ok", "pronoun": {"userFound": True, "pronounsPlain": "she/her"},
        })
        self.assertEqual(Chatbot.validate_user_pronouns_response({
            "status": "ok", "userLogin": "alice", "pronoun": {"userFound": False},
        }, "alice"), {"status": "ok", "pronoun": {"userFound": False}})
        self.assertIn("she/her", Chatbot.format_pronoun_prompt_context(
            Chatbot.validate_user_pronouns_response(response, "alice")
        ))

    def test_user_pronouns_validator_rejects_malformed_or_wrong_user_responses(self):
        invalid = [
            {"status": "error", "pronoun": {"userFound": False}},
            {"status": "ok", "userLogin": "bob", "pronoun": {"userFound": True, "pronounsPlain": "she/her"}},
            {"status": "ok", "pronoun": {"userFound": "yes", "pronounsPlain": "she/her"}},
            {"status": "ok", "pronoun": {"userFound": True, "pronounsPlain": "https://bad.example"}},
            {"status": "ok", "pronoun": {"userFound": True, "pronounsPlain": "x" * 41}},
            {"status": "ok", "pronoun": []},
        ]
        for response in invalid:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_user_pronouns_response(response, "alice")

    def test_get_user_pronouns_validates_request_and_response(self):
        chatbot = object.__new__(Chatbot)
        chatbot.request = lambda name, **kwargs: {
            "status": "ok", "userLogin": kwargs["userLogin"],
            "pronoun": {"userFound": True, "pronounsPlain": "they/them", "private": "discard"},
        }
        self.assertEqual(chatbot.get_user_pronouns("Alice"), {
            "status": "ok", "pronoun": {"userFound": True, "pronounsPlain": "they/them"},
        })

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
        self.assertEqual(Chatbot.summarize_credits({"status": "error", "events": {}}), {})
        invalid = [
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
            "status": "ok", "variable": {"name": name, "value": "streaming"}
        }
        self.assertEqual(chatbot.get_global_value("stream_title"), "streaming")
        chatbot.get_global_variable = lambda name, persisted=False: {
            "status": "ok", "variable": {"name": "different", "value": "must not leak"}
        }
        self.assertIsNone(chatbot.get_global_value("stream_title"))

    def test_global_response_does_not_accept_non_string_echo(self):
        self.assertIsNone(Chatbot.validate_global_response(
            {"status": "ok", "variable": {"name": 123, "value": "wrong"}}, "stream_title"
        ))


if __name__ == "__main__":
    unittest.main()
