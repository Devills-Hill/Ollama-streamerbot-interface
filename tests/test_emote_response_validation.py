"""Tests for bounded, privacy-safe Streamer.bot emote metadata."""

import unittest

from streamerbot_ai import Chatbot


class EmoteResponseValidationTests(unittest.TestCase):
    def test_valid_catalog_is_reduced_to_names_and_types(self):
        response = {
            "status": "ok",
            "emotes": {
                "userEmotes": [{"name": "Kappa", "type": "subscriber", "url": "https://private/image"}],
                "bttvEmotes": [{"name": "Pog", "type": "global", "id": "secret-id"}],
            },
        }
        safe = Chatbot.validate_emote_response(response)
        self.assertEqual(safe["emotes"]["userEmotes"], [{"name": "Kappa", "type": "subscriber"}])
        self.assertNotIn("url", str(safe))
        self.assertNotIn("secret-id", str(safe))

    def test_formatter_only_includes_emotes_used_in_message(self):
        response = {"status": "ok", "emotes": {
            "userEmotes": [{"name": "Kappa", "url": "https://example.invalid"}],
            "bttvEmotes": [{"name": "Pog"}],
        }}
        context = Chatbot.format_emote_prompt_context("That was Kappa!", response)
        self.assertIn('"name":"Kappa"', context)
        self.assertNotIn("Pog", context)
        self.assertNotIn("https://", context)

    def test_rejects_bad_catalog_shapes_and_oversized_groups(self):
        bad = [
            {"status": "error", "emotes": {}},
            {"status": "ok", "emotes": []},
            {"status": "ok", "emotes": {"userEmotes": "bad"}},
            {"status": "ok", "emotes": {"userEmotes": [None]}},
            {"status": "ok", "emotes": {"userEmotes": [{"name": "Kappa"}] * 20001}},
        ]
        for response in bad:
            with self.subTest(response=str(response)[:80]):
                with self.assertRaises(ValueError):
                    Chatbot.validate_emote_response(response)

    def test_ignores_invalid_names_and_normalizes_invalid_type(self):
        response = {"status": "ok", "emotes": {
            "userEmotes": [
                {"name": "not valid"},
                {"name": "Kappa", "type": {"unexpected": "object"}},
            ],
        }}
        safe = Chatbot.validate_emote_response(response)
        self.assertEqual(safe["emotes"]["userEmotes"], [{"name": "Kappa", "type": "userEmotes"}])


if __name__ == "__main__":
    unittest.main()
