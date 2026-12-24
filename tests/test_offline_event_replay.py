import json
import unittest

from offline_event_replay import parse_event_fixture, replay_event_fixture


def fixture(events):
    return json.dumps({"schema_version": 1, "events": events})


def event(delivery_id="delivery-1"):
    return {
        "provider": "twitch",
        "platform": "twitch",
        "event_type": "channel.chat.message",
        "channel_id": "channel-1",
        "actor_id": "viewer-1",
        "delivery_id": delivery_id,
        "data": {"text": "!hello"},
    }


def action():
    return {
        "id": "welcome-action",
        "enabled": True,
        "options": {"enabled": True},
        "triggers": [{
            "id": "trigger-1", "type": "chat.command", "enabled": True,
            "config": {"command": "!hello"},
        }],
        # A live side effect in a definition is data only during replay.
        "subactions": [{
            "id": "send-1", "type": "chat.send",
            "config": {"message": "Hello \u0024{actor_id}"},
        }],
    }


class OfflineEventReplayTests(unittest.TestCase):
    def test_replay_is_deterministic_and_deduplicates_verified_delivery_ids(self):
        raw = fixture([event(), event()])
        first = replay_event_fixture(raw, [action()])
        second = replay_event_fixture(raw, [action()])
        self.assertEqual(first, second)
        self.assertEqual(len(first[0]["matches"]), 1)
        self.assertEqual(first[1]["matches"], [])
        self.assertEqual(first[0]["matches"][0]["matched_trigger_types"], ["chat.command"])

    def test_missing_delivery_ids_are_not_fabricated_or_deduplicated(self):
        raw = fixture([event(None), event(None)])
        results = replay_event_fixture(raw, [action()])
        self.assertEqual([len(item["matches"]) for item in results], [1, 1])
        self.assertFalse(results[0]["delivery_id_present"])
        self.assertFalse(results[1]["delivery_id_present"])

    def test_replay_only_returns_matches_and_never_executes_subactions(self):
        results = replay_event_fixture(fixture([event()]), [action()])
        self.assertEqual(set(results[0]), {
            "event_index", "event_type", "delivery_id_present", "matches",
        })
        self.assertNotIn("delivery", results[0])

    def test_fixture_rejects_duplicate_json_keys(self):
        with self.assertRaises(ValueError):
            parse_event_fixture('{"schema_version":1,"schema_version":1,"events":[]}')

    def test_fixture_rejects_unknown_fields_and_versions(self):
        invalid = event()
        invalid["secret"] = "must-not-be-accepted"
        with self.assertRaises(ValueError):
            parse_event_fixture(fixture([invalid]))
        with self.assertRaises(ValueError):
            parse_event_fixture(json.dumps({"schema_version": 2, "events": []}))

    def test_fixture_rejects_invalid_unicode_text(self):
        with self.assertRaises(ValueError):
            parse_event_fixture("\\ud800")

    def test_fixture_rejects_oversized_and_invalid_event_payloads(self):
        with self.assertRaises(ValueError):
            parse_event_fixture(" " * (1024 * 1024 + 1))
        invalid = event()
        invalid["event_type"] = ""
        with self.assertRaises(ValueError):
            parse_event_fixture(fixture([invalid]))


if __name__ == "__main__":
    unittest.main()
