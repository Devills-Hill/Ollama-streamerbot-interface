"""Tests for the UI-independent Streamer.bot protocol helpers."""

import json
import unittest

from dataclasses import fields

from streamerbot_protocol import (
    NORMALIZED_EVENT_CONTRACT_VERSION,
    NormalizedEvent,
    StreamerBotProtocol,
)


class StreamerBotProtocolTests(unittest.TestCase):
    def test_subscription_parser_normalizes_and_deduplicates(self):
        self.assertEqual(
            StreamerBotProtocol.parse_subscriptions(
                '{"Twitch": ["ChatMessage", " ChatMessage ", "StreamOnline"]}'
            ),
            {"Twitch": ["ChatMessage", "StreamOnline"]},
        )

    def test_subscription_parser_canonicalizes_lowercase_get_events_categories(self):
        parsed = StreamerBotProtocol.parse_subscriptions(
            '{"twitch":["ChatMessage"],"youTube":["Message"],"speechToText":["Command"]}'
        )
        self.assertEqual(
            parsed,
            {
                "Twitch": ["ChatMessage"],
                "YouTube": ["Message"],
                "SpeechToText": ["Command"],
            },
        )

    def test_subscription_parser_merges_case_variants_of_event_categories(self):
        parsed = StreamerBotProtocol.parse_subscriptions(
            '{"Twitch":["ChatMessage","StreamOnline"],"twitch":["Follow","chatmessage"]}'
        )
        self.assertEqual(
            parsed,
            {"Twitch": ["ChatMessage", "StreamOnline", "Follow"]},
        )
        self.assertEqual(
            StreamerBotProtocol.subscription_events(parsed, "TWITCH"),
            ["ChatMessage", "StreamOnline", "Follow"],
        )

    def test_subscription_parser_rejects_empty_or_malformed_configuration(self):
        for raw in ("[]", "null", "{}", "{"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                StreamerBotProtocol.parse_subscriptions(raw)

    def test_catalog_validation_rejects_unknown_events(self):
        with self.assertRaisesRegex(ValueError, "Unsupported Streamer.bot event"):
            StreamerBotProtocol.validate_subscriptions_against_catalog(
                {"Twitch": ["NotARealEvent"]},
                {"Twitch": ["ChatMessage", "StreamOnline"]},
            )

    def test_event_presets_only_include_catalogued_events(self):
        selected = StreamerBotProtocol.build_event_preset(
            "Chat Only",
            {"Twitch": ["ChatMessage", "StreamOnline", "StreamOffline", "Follow"]},
        )
        self.assertEqual(
            selected,
            {"Twitch": ["ChatMessage", "StreamOnline", "StreamOffline"]},
        )

    def test_obs_awareness_preset_does_not_match_unrelated_category_substrings(self):
        selected = StreamerBotProtocol.build_event_preset(
            "OBS Awareness",
            {
                "Jobs": ["JobStarted"],
                "OBSStudio": ["SceneChanged"],
                "OBS": ["RecordingStarted"],
            },
        )
        self.assertEqual(
            selected,
            {"OBSStudio": ["SceneChanged"], "OBS": ["RecordingStarted"]},
        )

    def test_event_normalizer_preserves_payload_and_parses_timestamp(self):
        packet = {
            "event": {"source": "Twitch", "type": "ChatMessage"},
            "data": {"message": "hello"},
            "timeStamp": "2026-12-03T10:00:00Z",
        }
        normalized = StreamerBotProtocol.normalize_event(packet)
        self.assertEqual(normalized.source, "Twitch")
        self.assertEqual(normalized.event_type, "ChatMessage")
        self.assertEqual(normalized.data, {"message": "hello"})
        self.assertEqual(normalized.raw, packet)
        self.assertIsNotNone(normalized.parsed_timestamp)

    def test_event_normalizer_rejects_falsey_malformed_event_metadata(self):
        for metadata in (None, [], "", 0, False):
            with self.subTest(metadata=metadata), self.assertRaises((TypeError, ValueError)):
                StreamerBotProtocol.normalize_event({"event": metadata, "data": {}})

    def test_event_normalizer_rejects_malformed_envelopes(self):
        with self.assertRaises(TypeError):
            StreamerBotProtocol.normalize_event([])
        with self.assertRaises(ValueError):
            StreamerBotProtocol.normalize_event({"event": {}, "data": []})
        with self.assertRaises(ValueError):
            StreamerBotProtocol.normalize_event({"data": {}})
        for metadata in ({"source": "Twitch"}, {"type": "ChatMessage"}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                StreamerBotProtocol.normalize_event({"event": metadata, "data": {}})
        for metadata in ({"source": 1, "type": "ChatMessage"}, {"source": "Twitch", "type": []}):
            with self.subTest(metadata=metadata), self.assertRaises(TypeError):
                StreamerBotProtocol.normalize_event({"event": metadata, "data": {}})

    def test_discovery_response_validation_accepts_documented_catalog_shapes(self):
        self.assertEqual(
            StreamerBotProtocol.validate_discovery_response(
                "GetInfo", {"status": "ok", "info": {"name": "Streamer.bot", "version": "1.0"}},
            )["info"]["name"],
            "Streamer.bot",
        )
        documented_catalog = {
            "status": "ok",
            "id": "my-get-events-id",
            "events": {
                "general": ["Custom"],
                "twitch": ["Follow", "Cheer", "Sub"],
                "patreon": ["FollowCreated", "PledgeUpdated"],
                "application": ["ActionAdded", "ActionUpdated", "ActionDeleted"],
            },
        }
        self.assertEqual(
            StreamerBotProtocol.validate_discovery_response("GetEvents", documented_catalog)["events"],
            documented_catalog["events"],
        )
        for name, field in (("GetActions", "actions"), ("GetCommands", "commands"),
                            ("GetCodeTriggers", "triggers")):
            with self.subTest(name=name):
                self.assertEqual(
                    StreamerBotProtocol.validate_discovery_response(
                        name, {"status": "ok", field: [{"id": "safe-id", "name": "Safe"}]
                               if name != "GetCodeTriggers" else [{"eventName": "OnTest"}]},
                    )["status"],
                    "ok",
                )

    def test_get_commands_requires_names_and_validates_unique_provider_ids(self):
        valid = {"status": "ok", "commands": [
            {"id": "command-1", "name": "!hello"},
            {"name": "!legacy"},
        ]}
        self.assertEqual(
            StreamerBotProtocol.validate_discovery_response("GetCommands", valid)["commands"],
            valid["commands"],
        )
        invalid = (
            {"status": "ok", "commands": [{"id": "command-1"}]},
            {"status": "ok", "commands": [{"id": "bad id", "name": "!hello"}]},
            {"status": "ok", "commands": [
                {"id": "same", "name": "!hello"}, {"id": "SAME", "name": "!other"},
            ]},
        )
        for response in invalid:
            with self.subTest(response=response), self.assertRaises(ValueError):
                StreamerBotProtocol.validate_discovery_response("GetCommands", response)

    def test_subscribe_acknowledgement_matches_documented_request_response_fixture(self):
        requested = {"Twitch": ["Follow", "Cheer"], "YouTube": ["Message"]}
        response = {
            "status": "ok",
            "id": "my-subscribe-id",
            "events": {"Twitch": ["Follow", "Cheer"], "YouTube": ["Message"]},
        }
        self.assertIs(
            StreamerBotProtocol.validate_subscription_response(response, requested),
            response,
        )

    def test_subscribe_acknowledgement_rejects_missing_malformed_or_different_events(self):
        requested = {"Twitch": ["Follow", "Cheer"]}
        invalid = (
            {"status": "ok", "id": "id"},
            {"status": "ok", "id": "id", "events": []},
            {"status": "ok", "id": "id", "events": {"Twitch": "Follow"}},
            {"status": "ok", "id": "id", "events": {"Twitch": ["Follow"]}},
            {"status": "ok", "id": "id", "events": {"YouTube": ["Follow", "Cheer"]}},
            {"status": "error", "id": "id", "events": requested},
        )
        for response in invalid:
            with self.subTest(response=response), self.assertRaises(ValueError):
                StreamerBotProtocol.validate_subscription_response(response, requested)

    def test_discovery_response_validation_rejects_malformed_and_oversized_data(self):
        with self.assertRaises(ValueError):
            StreamerBotProtocol.validate_discovery_response("GetActions", {"status": "ok", "actions": "all"})
        with self.assertRaises(ValueError):
            StreamerBotProtocol.validate_discovery_response("GetEvents", {"status": "ok", "events": {"": []}})
        with self.assertRaises(ValueError):
            StreamerBotProtocol.validate_discovery_response("GetBroadcaster", {"status": "ok", "connected": "twitch"})
        with self.assertRaises(ValueError):
            StreamerBotProtocol.validate_discovery_response("Unknown", {"status": "ok"})

    def test_broadcaster_rejects_non_finite_numeric_account_values(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, "non-finite"):
                StreamerBotProtocol.validate_discovery_response(
                    "GetBroadcaster",
                    {"status": "ok", "connected": ["Twitch"],
                     "platforms": {"Twitch": {"viewerCount": invalid}}},
                )

    def test_broadcaster_accepts_finite_numeric_account_values(self):
        response = StreamerBotProtocol.validate_discovery_response(
            "GetBroadcaster",
            {"status": "ok", "connected": ["Twitch"],
             "platforms": {"Twitch": {"viewerCount": 12, "ratio": 1.5, "enabled": True}}},
        )
        self.assertEqual(response["platforms"]["Twitch"]["viewerCount"], 12)

    def test_discovery_response_bounds_unvalidated_nested_fields(self):
        oversized_account = {f"field{i}": i for i in range(257)}
        with self.assertRaisesRegex(ValueError, "oversized object"):
            StreamerBotProtocol.validate_discovery_response(
                "GetBroadcaster",
                {"status": "ok", "platforms": {"Twitch": oversized_account}},
            )

        deeply_nested = {"value": "ok"}
        for _ in range(9):
            deeply_nested = {"nested": deeply_nested}
        with self.assertRaisesRegex(ValueError, "structure limits"):
            StreamerBotProtocol.validate_discovery_response(
                "GetInfo", {"status": "ok", "info": {}, "extension": deeply_nested},
            )

        with self.assertRaisesRegex(ValueError, "oversized text"):
            StreamerBotProtocol.validate_discovery_response(
                "GetActions", {"status": "ok", "actions": [], "extension": "x" * 4097},
            )

    def test_discovery_response_rejects_non_json_and_non_finite_extra_values(self):
        for invalid in (object(), float("nan"), float("inf")):
            with self.subTest(value=type(invalid).__name__), self.assertRaises(ValueError):
                StreamerBotProtocol.validate_discovery_response(
                    "GetInfo", {"status": "ok", "info": {}, "extension": invalid},
                )
    def test_hello_packet_validation_and_authentication_modes(self):
        info, auth = StreamerBotProtocol.validate_hello_packet({
            "request": "Hello",
            "info": {"name": "Streamer.bot", "version": "1.0"},
            "authentication": {"salt": "salt", "challenge": "challenge"},
        })
        self.assertEqual(info["name"], "Streamer.bot")
        self.assertEqual(auth["challenge"], "challenge")
        self.assertEqual(StreamerBotProtocol.authentication_mode({}, ""), "disabled")
        self.assertEqual(StreamerBotProtocol.authentication_mode(auth, ""), "privileged-only")
        self.assertEqual(StreamerBotProtocol.authentication_mode(auth, "secret"), "authenticated")

    def test_hello_packet_rejects_invalid_auth_metadata(self):
        with self.assertRaises(RuntimeError):
            StreamerBotProtocol.validate_hello_packet({
                "request": "Hello", "info": {}, "authentication": {"salt": "only-salt"},
            })


    def test_subscription_parser_bounds_payload_and_names(self):
        with self.assertRaises(ValueError):
            StreamerBotProtocol.parse_subscriptions(" " * (256 * 1024 + 1))
        with self.assertRaises(ValueError):
            StreamerBotProtocol.parse_subscriptions('{"Twitch": ["' + ("x" * 161) + '"]}')
        with self.assertRaises(ValueError):
            StreamerBotProtocol.parse_subscriptions(
                '{"Twitch": [' + ','.join('"Event%d"' % i for i in range(1001)) + ']}'
            )

    def test_subscription_parser_rejects_excessive_total_categories(self):
        payload = {f"Category{i}": [f"Event{i}"] for i in range(101)}
        with self.assertRaises(ValueError):
            StreamerBotProtocol.parse_subscriptions(json.dumps(payload))

    def test_event_metadata_and_timestamp_strings_are_bounded(self):
        with self.assertRaises(ValueError):
            StreamerBotProtocol.normalize_event({
                "event": {"source": "T" * 161, "type": "ChatMessage"}, "data": {},
            })
        with self.assertRaises(ValueError):
            StreamerBotProtocol.normalize_event({
                "event": "E" * 161, "data": {},
            })

    def test_get_events_rejects_excessive_aggregate_entries(self):
        events = {f"Category{i}": [f"Event{j}" for j in range(5000)] for i in range(5)}
        with self.assertRaises(ValueError):
            StreamerBotProtocol.validate_discovery_response(
                "GetEvents", {"status": "ok", "events": events},
            )


    def test_normalized_event_contract_is_explicitly_versioned(self):
        self.assertEqual(NORMALIZED_EVENT_CONTRACT_VERSION, 2)
        self.assertEqual(
            [item.name for item in fields(NormalizedEvent)],
            ["timestamp", "parsed_timestamp", "source", "event_type", "data", "raw"],
        )

    def test_normalized_event_contract_preserves_unknown_fields_and_valid_timestamp(self):
        packet = {
            "event": {"source": " Custom ", "type": " MysteryEvent "},
            "data": {"opaque": True},
            "timeStamp": "2026-12-03T10:00:00Z",
            "providerExtension": {"future": True},
        }
        normalized = StreamerBotProtocol.normalize_event(packet)
        self.assertEqual(normalized.source, "Custom")
        self.assertEqual(normalized.event_type, "MysteryEvent")
        self.assertEqual(normalized.data, {"opaque": True})
        self.assertEqual(normalized.timestamp, "2026-12-03T10:00:00Z")
        self.assertIsNotNone(normalized.parsed_timestamp)
        self.assertIs(normalized.raw, packet)
        self.assertIn("providerExtension", normalized.raw)

    def test_normalized_event_contract_allows_absent_optional_data_as_empty_object(self):
        normalized = StreamerBotProtocol.normalize_event({
            "event": {"source": "Custom", "type": "NoData"},
            "timeStamp": "2026-12-03T10:00:00Z",
        })
        self.assertEqual(normalized.data, {})

    def test_normalized_event_contract_rejects_malformed_envelopes(self):
        valid_time = "2026-12-03T10:00:00Z"
        invalid_packets = (
            {"event": {"type": "Follow"}, "data": {}, "timeStamp": valid_time},
            {"event": {"source": 1, "type": "Follow"}, "data": {}, "timeStamp": valid_time},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": [], "timeStamp": valid_time},
            {"event": [], "data": {}, "timeStamp": valid_time},
            {"event": "LegacyEvent", "data": {}, "timeStamp": valid_time},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": None, "timeStamp": valid_time},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": {}, "timeStamp": None},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": {}, "timeStamp": 1764756000},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": {}, "timeStamp": "not-a-date"},
            {"event": {"source": "Twitch", "type": "Follow"}, "data": {}},
        )
        for packet in invalid_packets:
            with self.subTest(packet=packet), self.assertRaises((TypeError, ValueError)):
                StreamerBotProtocol.normalize_event(packet)


if __name__ == "__main__":
    unittest.main()
