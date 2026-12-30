"""Tests for native provider event subscription settings."""
import unittest

from native_event_subscriptions import parse_subscriptions, subscription_events


class NativeEventSubscriptionTests(unittest.TestCase):
    def test_parser_normalizes_provider_categories_and_deduplicates(self):
        self.assertEqual(
            parse_subscriptions('{"twitch":["ChatMessage"," ChatMessage ","StreamOnline"],"youTube":["Message"]}'),
            {"Twitch": ["ChatMessage", "StreamOnline"], "YouTube": ["Message"]},
        )

    def test_parser_merges_case_variants(self):
        parsed = parse_subscriptions('{"Twitch":["ChatMessage"],"twitch":["Follow","chatmessage"]}')
        self.assertEqual(parsed, {"Twitch": ["ChatMessage", "Follow"]})
        self.assertEqual(subscription_events(parsed, "TWITCH"), ["ChatMessage", "Follow"])

    def test_parser_allows_empty_listening_and_rejects_malformed_or_oversized_input(self):
        self.assertEqual(parse_subscriptions("{}"), {})
        self.assertEqual(parse_subscriptions('{"Twitch": []}'), {})
        for raw in ("[]", "null", "{", " " * (256 * 1024 + 1)):
            with self.subTest(raw=raw[:12]), self.assertRaises(ValueError):
                parse_subscriptions(raw)

    def test_parser_rejects_unbounded_event_names(self):
        with self.assertRaises(ValueError):
            parse_subscriptions('{"Twitch":["' + ("x" * 161) + '"]}')

    def test_parser_rejects_utf8_oversize_within_character_limit(self):
        raw = "😀" * 65_537
        self.assertLessEqual(len(raw), 256 * 1024)
        with self.assertRaises(ValueError):
            parse_subscriptions(raw)

    def test_lookup_is_safe_for_malformed_inputs(self):
        self.assertEqual(subscription_events([], "Twitch"), [])
        self.assertEqual(subscription_events({"Twitch": "not-a-list"}, "Twitch"), [])

    def test_parser_rejects_deeply_nested_json_without_leaking_recursion_error(self):
        raw = '{"Twitch":' + ('[' * 1500) + '"ChatMessage"' + (']' * 1500) + '}'
        with self.assertRaises(ValueError):
            parse_subscriptions(raw)

    def test_parser_rejects_unpaired_surrogates_in_categories_and_event_names(self):
        for raw in ('{"\\ud800":["ChatMessage"]}', '{"Twitch":["\\ud800"]}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_subscriptions(raw)


if __name__ == "__main__":
    unittest.main()
