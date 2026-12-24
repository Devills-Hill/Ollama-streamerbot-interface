import json
import unittest

from offline_event_replay import (execute_event_fixture, execute_runtime_event_fixture,
                                  parse_event_fixture, replay_event_fixture)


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



def runtime_chat_event(delivery_id="runtime-delivery-1"):
    return {
        "provider": "twitch",
        "platform": "twitch",
        "event_type": "channel.chat.message",
        "channel_id": "channel-1",
        "actor_id": "viewer-1",
        "delivery_id": delivery_id,
        "data": {
            "message": "!hello",
            "user_id": "viewer-1",
            "user_login": "viewer",
            "user_name": "Viewer",
        },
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



def executable_action():
    return {
        "schema_version": 1,
        "id": "welcome-action",
        "name": "Welcome",
        "group": "Tests",
        "description": "Offline replay test",
        "enabled": True,
        "options": {
            "enabled": True, "concurrent": False, "always_run": False,
            "exclude_from_history": False, "random_weight": 1, "queue": "default",
        },
        "triggers": [{
            "id": "trigger-1", "type": "chat.command", "enabled": True,
            "config": {"command": "!hello"},
        }],
        "subactions": [{
            "id": "send-1", "type": "chat.send", "enabled": True,
            "name": "Reply", "config": {"message": "Hello \u0024{actor_id}", "platform": "twitch"},
        }],
    }



def executable_moderation_action():
    definition = executable_action()
    definition["subactions"] = [{
        "id": "timeout-1", "type": "moderation.timeout", "enabled": True,
        "name": "Timeout", "config": {"duration_seconds": 60, "reason": "Offline replay test"},
    }]
    return definition


class OfflineEventReplayTests(unittest.TestCase):


    def test_runtime_replay_uses_normalized_intake_queue_and_final_fake_transport(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        result = execute_runtime_event_fixture(fixture([runtime_chat_event()]), [definition])
        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["status"], "completed")
        self.assertEqual(result["fake_outputs"], [{
            "platform": "twitch", "message": "Hello viewer-1",
        }])
        self.assertTrue(result["runtime_connected"])
        self.assertTrue(result["stream_live"])
        self.assertFalse(result["provider_transports_used"])
        self.assertFalse(result["inference_services_used"])
        self.assertFalse(result["moderation_callbacks_configured"])


    def test_runtime_replay_rejects_non_chat_events_and_unrestricted_settings(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        offline_event = dict(event())
        offline_event["event_type"] = "stream.online"
        with self.assertRaisesRegex(ValueError, "chat-message fixtures only"):
            execute_runtime_event_fixture(fixture([offline_event]), [definition])
        with self.assertRaisesRegex(ValueError, "safety-setting overrides"):
            execute_runtime_event_fixture(
                fixture([runtime_chat_event()]), [definition], runtime_settings={"bot_login": "unsafe"},
            )

    def test_runtime_replay_rejects_random_steps(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        definition["subactions"] = [{
            "id": "random-1", "type": "random.number", "enabled": True,
            "name": "Random", "config": {"minimum": 1, "maximum": 10},
        }]
        with self.assertRaisesRegex(ValueError, "nondeterministic random"):
            execute_runtime_event_fixture(fixture([runtime_chat_event()]), [definition])

    def test_runtime_replay_offline_mode_blocks_native_action_delivery(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        result = execute_runtime_event_fixture(
            fixture([runtime_chat_event()]), [definition], runtime_settings={"offline_mode": True},
        )
        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["fake_outputs"], [])

    def test_execution_replay_uses_native_queue_and_captures_chat_in_fake_sink(self):
        result = execute_event_fixture(fixture([event()]), [executable_action()])
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["status"], "completed")
        self.assertEqual(result["fake_outputs"], [{
            "platform": "twitch",
            "message": "Hello viewer-1",
            "reply_parent_message_id": "",
        }])
        self.assertEqual(result["history_count"], 1)
        self.assertFalse(result["provider_transports_used"])
        self.assertFalse(result["inference_services_used"])
        self.assertFalse(result["moderation_callbacks_configured"])

    def test_execution_replay_suppresses_duplicate_delivery_before_queue_admission(self):
        result = execute_event_fixture(fixture([event(), event()]), [executable_action()])
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["status"], "completed")
        self.assertEqual(len(result["fake_outputs"]), 1)
        self.assertEqual(result["events"][1]["job_ids"], [])

    def test_execution_replay_does_not_claim_missing_delivery_ids(self):
        result = execute_event_fixture(fixture([event(None), event(None)]), [executable_action()])
        self.assertEqual(len(result["jobs"]), 2)
        self.assertEqual([job["status"] for job in result["jobs"]], ["completed", "completed"])
        self.assertEqual(len(result["fake_outputs"]), 2)



    def test_execution_replay_rejects_nondeterministic_random_steps(self):
        definition = executable_action()
        definition["subactions"] = [{
            "id": "random-1", "type": "random.number", "enabled": True,
            "name": "Random", "config": {"minimum": 1, "maximum": 10},
        }]
        with self.assertRaisesRegex(ValueError, "nondeterministic random"):
            execute_event_fixture(fixture([event()]), [definition])

    def test_execution_replay_fails_closed_for_moderation_without_provider_callback(self):
        result = execute_event_fixture(fixture([event()]), [executable_moderation_action()])
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["status"], "failed")
        self.assertEqual(result["fake_outputs"], [])
        self.assertFalse(result["moderation_callbacks_configured"])

    def test_execution_replay_keeps_offline_unsafe_output_out_of_queue(self):
        offline_event = {
            "provider": "twitch", "platform": "twitch", "event_type": "stream.offline",
            "channel_id": "channel-1", "data": {},
        }
        definition = executable_action()
        definition["triggers"] = [{
            "id": "offline-trigger", "type": "stream.offline", "enabled": True, "config": {},
        }]
        result = execute_event_fixture(fixture([offline_event]), [definition])
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["fake_outputs"], [])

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
            parse_event_fixture(chr(0xD800))


    def test_fixture_rejects_excessively_nested_json(self):
        nested = "[" * 1100 + "0" + "]" * 1100
        raw = (
            '{"schema_version":1,"events":[{"provider":"twitch",'
            '"platform":"twitch","event_type":"channel.chat.message",'
            '"data":' + nested + ' }]}'
        )
        with self.assertRaises(ValueError):
            parse_event_fixture(raw)

    def test_fixture_rejects_oversized_and_invalid_event_payloads(self):
        with self.assertRaises(ValueError):
            parse_event_fixture(" " * (1024 * 1024 + 1))
        invalid = event()
        invalid["event_type"] = ""
        with self.assertRaises(ValueError):
            parse_event_fixture(fixture([invalid]))


if __name__ == "__main__":
    unittest.main()
