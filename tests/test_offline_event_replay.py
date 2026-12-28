import json
import unittest
from unittest.mock import patch

from offline_event_replay import (execute_event_fixture, execute_runtime_event_fixture,
                                  parse_event_fixture, replay_event_fixture)


def fixture(events):
    return json.dumps({"schema_version": 1, "events": events})


def event(delivery_id="delivery-1"):
    return {
        "provider": "twitch",
        "platform": "twitch",
        "account_id": "channel-1",
        "event_type": "channel.chat.message",
        "account_id": "channel-1",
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
        "account_id": "channel-1",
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


def runtime_native_event_fixtures():
    return [
        runtime_chat_event(),
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.ad_break.begin",
            "channel_id": "channel-1", "actor_id": "channel-1", "delivery_id": "ad-break-1",
            "data": {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "requester_user_id": "channel-1",
                "requester_user_login": "channel",
                "requester_user_name": "Channel",
                "duration_seconds": 90,
                "started_at": "2026-12-24T00:00:00Z",
                "is_automatic": True,
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.follow",
            "channel_id": "channel-1", "actor_id": "viewer-1", "delivery_id": "follow-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "followed_at": "2026-12-24T00:00:00Z",
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.raid",
            "channel_id": "channel-1", "actor_id": "source-1", "delivery_id": "raid-1",
            "data": {
                "from_broadcaster_user_id": "source-1",
                "from_broadcaster_user_login": "raider",
                "from_broadcaster_user_name": "Raider",
                "to_broadcaster_user_id": "channel-1",
                "to_broadcaster_user_login": "channel",
                "to_broadcaster_user_name": "Channel",
                "viewers": 5,
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.subscribe",
            "channel_id": "channel-1", "actor_id": "viewer-1", "delivery_id": "sub-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer", "tier": "1000",
                "is_gift": False,
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.subscription.gift",
            "channel_id": "channel-1", "actor_id": "gifter-1", "delivery_id": "sub-gift-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                "user_login": "gifter", "user_name": "Gifter", "tier": "1000",
                "total": 3, "is_anonymous": False,
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.subscription.message",
            "channel_id": "channel-1", "actor_id": "viewer-2", "delivery_id": "sub-message-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-2",
                "user_login": "viewer2", "user_name": "Viewer Two", "tier": "1000",
                "message": {"text": "Thanks for the stream"},
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.subscription.end",
            "channel_id": "channel-1", "actor_id": "viewer-3", "delivery_id": "sub-end-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-3",
                "user_login": "viewer3", "user_name": "Viewer Three", "tier": "1000",
                "is_gift": False,
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.reward_redemption",
            "channel_id": "channel-1", "actor_id": "viewer-1", "delivery_id": "reward-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "reward": {"id": "reward-1", "title": "Highlight", "cost": 100},
                "user_input": "", "status": "unfulfilled",
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "channel.reward_redemption_update",
            "channel_id": "channel-1", "actor_id": "viewer-1", "delivery_id": "reward-update-1",
            "data": {
                "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                "user_login": "viewer", "user_name": "Viewer",
                "reward": {"id": "reward-1", "title": "Highlight", "cost": 100},
                "user_input": "", "status": "fulfilled",
            },
        },
        {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "stream.online",
            "channel_id": "channel-1", "delivery_id": "online-1",
            "data": {
                "broadcaster_user_id": "channel-1", "id": "stream-1",
                "type": "live", "started_at": "2026-12-24T00:00:00Z",
            },
        },
    ]


def runtime_action_for_trigger(trigger_type):
    definition = executable_action()
    definition["id"] = "runtime-" + trigger_type.replace(".", "-")
    definition["name"] = "Replay " + trigger_type
    definition["triggers"] = [{
        "id": "trigger-" + trigger_type.replace(".", "-"),
        "type": trigger_type, "enabled": True, "config": {},
    }]
    definition["subactions"] = []
    return definition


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


    def test_runtime_replay_waits_for_overflow_events_not_only_primary_queue(self):
        import time

        from headless_runtime import HeadlessChatbotRuntime

        original_handle = HeadlessChatbotRuntime._handle_event

        def slow_handle(runtime, event, generation):
            time.sleep(0.01)
            return original_handle(runtime, event, generation)

        events = [runtime_chat_event(f"overflow-delivery-{index}") for index in range(90)]
        with patch.object(HeadlessChatbotRuntime, "_handle_event", slow_handle):
            result = execute_runtime_event_fixture(
                fixture(events), [], max_wait_seconds=5.0,
            )

        self.assertEqual(result["events_admitted"], len(events))
        self.assertEqual(result["events_handled"], len(events))
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["fake_outputs"], [])

    def test_runtime_replay_batches_fixtures_larger_than_queue_capacity(self):
        import time

        from headless_runtime import HeadlessChatbotRuntime

        original_handle = HeadlessChatbotRuntime._handle_event

        def slow_handle(runtime, event, generation):
            time.sleep(0.001)
            return original_handle(runtime, event, generation)

        events = [runtime_chat_event(f"large-fixture-{index}") for index in range(400)]
        with patch.object(HeadlessChatbotRuntime, "_handle_event", slow_handle):
            result = execute_runtime_event_fixture(
                fixture(events), [], max_wait_seconds=5.0,
            )

        self.assertEqual(result["events_admitted"], 400)
        self.assertEqual(result["events_handled"], 400)
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["diagnostics"]["events_dropped"], 0)


    def test_runtime_replay_dispatches_native_ban_and_unban_triggers(self):
        events = []
        for event_type, delivery_id in (("channel.ban", "ban-delivery"), ("channel.unban", "unban-delivery")):
            events.append({
                "provider": "twitch", "platform": "twitch", "event_type": event_type,
                "channel_id": "channel-1", "account_id": "channel-1",
                "actor_id": "viewer-1", "delivery_id": delivery_id,
                "occurred_at": "2026-12-27T00:00:00Z",
                "data": {
                    "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                    "user_login": "viewer", "user_name": "Viewer",
                    "moderator_user_id": "channel-1", "moderator_user_login": "streamer",
                    "moderator_user_name": "Streamer", "reason": "Replay fixture",
                    "is_permanent": True, "ends_at": None,
                },
            })
        definitions = [
            runtime_action_for_trigger("channel.ban"),
            runtime_action_for_trigger("channel.unban"),
        ]
        result = execute_runtime_event_fixture(fixture(events), definitions)
        self.assertEqual(result["events_admitted"], 2)
        self.assertEqual(result["events_handled"], 2)
        self.assertEqual(
            {job["action_id"] for job in result["jobs"]},
            {"runtime-channel-ban", "runtime-channel-unban"},
        )
        self.assertEqual({job["status"] for job in result["jobs"]}, {"completed"})
        self.assertEqual(result["fake_outputs"], [])

    def test_runtime_replay_routes_supported_native_event_families(self):
        events = runtime_native_event_fixtures()
        trigger_types = [
            "chat.message", "channel.follow", "channel.raid", "channel.ad_break.begin",
            "channel.subscription", "channel.reward_redemption", "channel.reward_redemption_update", "stream.online",
        ]
        definitions = [runtime_action_for_trigger(kind) for kind in trigger_types]
        result = execute_runtime_event_fixture(fixture(events), definitions)
        self.assertEqual(result["events_admitted"], len(events))
        self.assertEqual(result["events_handled"], len(events))
        self.assertEqual(len(result["jobs"]), len(events))
        self.assertEqual({job["status"] for job in result["jobs"]}, {"completed"})
        expected_action_ids = {
            "runtime-chat-message", "runtime-channel-follow", "runtime-channel-raid",
            "runtime-channel-ad_break-begin", "runtime-channel-subscription", "runtime-channel-reward_redemption",
            "runtime-channel-reward_redemption_update", "runtime-stream-online",
        }
        self.assertEqual({job["action_id"] for job in result["jobs"]}, expected_action_ids)
        self.assertEqual(
            sum(job["action_id"] == "runtime-channel-subscription" for job in result["jobs"]),
            4,
        )
        self.assertEqual(result["fake_outputs"], [])
        self.assertTrue(result["runtime_connected"])
        self.assertTrue(result["stream_live"])
        self.assertFalse(result["provider_transports_used"])
        self.assertFalse(result["inference_services_used"])
        self.assertFalse(result["moderation_callbacks_configured"])

    def test_runtime_replay_handles_stream_offline_and_rejects_unknown_events(self):
        offline_event = {
            "provider": "twitch", "platform": "twitch", "account_id": "channel-1", "event_type": "stream.offline",
            "channel_id": "channel-1", "delivery_id": "offline-1",
            "data": {"broadcaster_user_id": "channel-1"},
        }
        offline_action = runtime_action_for_trigger("stream.offline")
        result = execute_runtime_event_fixture(fixture([offline_event]), [offline_action])
        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["action_id"], "runtime-stream-offline")
        self.assertEqual(result["jobs"][0]["status"], "completed")
        self.assertFalse(result["stream_live"])
        unsupported = dict(event())
        unsupported["account_id"] = "channel-1"
        unsupported["event_type"] = "channel.unsupported"
        with self.assertRaisesRegex(ValueError, "Unsupported normalized Twitch event type"):
            execute_runtime_event_fixture(fixture([unsupported]), [])

    def test_runtime_replay_rejects_unrestricted_settings(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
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
    
    def test_runtime_replay_rejects_random_delay_inside_seeded_random_group(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        definition["subactions"] = [{
            "id": "outer-group", "type": "group", "enabled": True,
            "name": "Outer", "config": {"random": False},
            "children": [{
                "id": "inner-group", "type": "group", "enabled": True,
                "name": "Inner", "config": {"random": True},
                "children": [{
                    "id": "delay-1", "type": "delay", "enabled": True,
                    "name": "Random delay",
                    "config": {"milliseconds": 1, "random": True, "to_milliseconds": 2},
                }],
            }],
        }]
        with self.assertRaisesRegex(ValueError, "nondeterministic random"):
            execute_runtime_event_fixture(fixture([runtime_chat_event()]), [definition])

    def test_runtime_replay_accepts_seeded_random_group_selection(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        definition["subactions"] = [{
            "id": "random-group", "type": "group", "enabled": True,
            "name": "Seeded choices", "config": {"random": True},
            "children": [
                {"id": "branch-a", "type": "chat.send", "enabled": True,
                 "name": "A", "config": {"message": "branch A", "platform": "twitch"}, "weight": 1},
                {"id": "branch-b", "type": "chat.send", "enabled": True,
                 "name": "B", "config": {"message": "branch B", "platform": "twitch"}, "weight": 1},
            ],
        }]
        first = execute_runtime_event_fixture(
            fixture([runtime_chat_event()]), [definition], random_seed=42,
        )
        second = execute_runtime_event_fixture(
            fixture([runtime_chat_event()]), [definition], random_seed=42,
        )
        self.assertEqual(first["outputs"], second["outputs"])
        self.assertEqual(len(first["outputs"]), 1)
        self.assertIn(first["outputs"][0]["message"], {"branch A", "branch B"})

    def test_execution_replay_rejects_random_file_selection_and_quote_mode(self):
        for kind, config in (
            ("file.read_random_line", {"path": "lines.txt"}),
            ("quote.get", {"mode": "random"}),
        ):
            with self.subTest(kind=kind):
                definition = executable_action()
                definition["subactions"] = [{
                    "id": "randomized", "type": kind, "enabled": True,
                    "name": "Randomized", "config": config,
                }]
                with self.assertRaisesRegex(ValueError, "nondeterministic random"):
                    execute_event_fixture(fixture([event()]), [definition])

    def test_runtime_replay_counts_verified_duplicate_suppression_as_handled(self):
        events = [runtime_chat_event(), runtime_chat_event()]
        result = execute_runtime_event_fixture(fixture(events), [])

        self.assertEqual(result["events_admitted"], 2)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["fake_outputs"], [])

    def test_runtime_replay_rejects_events_outside_fake_adapter_account_scope(self):
        mismatched = runtime_chat_event()
        mismatched["account_id"] = "another-account"
        with self.assertRaisesRegex(ValueError, "rejected by the runtime event queue"):
            execute_runtime_event_fixture(fixture([mismatched]), [])


    def test_runtime_replay_emergency_stop_blocks_chat_delivery(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        with patch("headless_runtime.emergency_stop_active", return_value=True):
            result = execute_runtime_event_fixture(
                fixture([runtime_chat_event()]), [definition],
            )

        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(result["fake_outputs"], [])
        # The emergency stop rejects dispatch before queue admission.
        self.assertEqual(result["jobs"], [])

    def test_runtime_replay_fails_when_event_consumer_raises(self):
        with patch(
            "headless_runtime.HeadlessChatbotRuntime._handle_event",
            side_effect=RuntimeError("synthetic event failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "event consumer reported an error"):
                execute_runtime_event_fixture(fixture([runtime_chat_event()]), [])

    def test_runtime_replay_fails_when_admitted_event_is_silently_ignored(self):
        with patch(
            "headless_runtime.HeadlessChatbotRuntime._handle_event",
            return_value=None,
        ):
            with self.assertRaisesRegex(
                RuntimeError, "did not handle every admitted fixture event"
            ):
                execute_runtime_event_fixture(fixture([runtime_chat_event()]), [])

    def test_runtime_replay_ignores_preexisting_general_runtime_error(self):
        from headless_runtime import HeadlessChatbotRuntime

        original_init = HeadlessChatbotRuntime.__init__

        def init_with_existing_diagnostic(runtime, *args, **kwargs):
            original_init(runtime, *args, **kwargs)
            runtime._last_error = "Unrelated startup diagnostic"

        with patch(
            "headless_runtime.HeadlessChatbotRuntime.__init__",
            new=init_with_existing_diagnostic,
        ):
            result = execute_runtime_event_fixture(fixture([runtime_chat_event()]), [])

        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(result["jobs"], [])

    def test_runtime_replay_disabled_action_execution_blocks_native_actions(self):
        definition = executable_action()
        definition["triggers"] = [{
            "id": "chat-message-trigger", "type": "chat.message",
            "enabled": True, "config": {},
        }]
        result = execute_runtime_event_fixture(
            fixture([runtime_chat_event()]), [definition],
            runtime_settings={"action_execution_enabled": False},
        )
        self.assertEqual(result["events_admitted"], 1)
        self.assertEqual(result["events_handled"], 1)
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["fake_outputs"], [])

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

    def test_runtime_replay_disables_unrelated_timer_triggers(self):
        from action_service import NativeActionService

        observed = []
        original_start = NativeActionService.start

        def capture_timer_policy(service, *, timer_safety_check=None):
            observed.append(timer_safety_check() if callable(timer_safety_check) else None)
            return original_start(service, timer_safety_check=timer_safety_check)

        definition = runtime_action_for_trigger("chat.message")
        definition["triggers"].append({
            "id": "timer-trigger", "type": "timer.interval", "enabled": True,
            "config": {"interval_seconds": 5},
        })
        with patch.object(NativeActionService, "start", capture_timer_policy):
            result = execute_runtime_event_fixture(
                fixture([runtime_chat_event()]), [definition], max_wait_seconds=1.0,
            )

        self.assertEqual(observed, [False])
        self.assertEqual(len(result["jobs"]), 1)
        self.assertEqual(result["jobs"][0]["status"], "completed")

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

    def test_fixture_preserves_explicit_account_identity(self):
        parsed = parse_event_fixture(fixture([{**event(), "account_id": "broadcaster-account"}]))
        self.assertEqual(parsed[0].account_id, "broadcaster-account")
        self.assertEqual(parsed[0].deduplication_key,
                         '["twitch","twitch","broadcaster-account","delivery-1"]')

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
        for invalid_version in (1.0, "1", True):
            with self.subTest(schema_version=invalid_version):
                with self.assertRaises(ValueError):
                    parse_event_fixture(json.dumps({"schema_version": invalid_version, "events": []}))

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


    def test_runtime_replay_fails_instead_of_omitting_unretained_job_results(self):
        from action_service import NativeActionService

        definition = runtime_action_for_trigger("chat.message")
        with patch.object(
            NativeActionService, "dispatch_event", return_value=["job-no-longer-retained"]
        ):
            with self.assertRaisesRegex(
                RuntimeError, "exceeded retained job-result capacity"
            ):
                execute_runtime_event_fixture(
                    fixture([runtime_chat_event()]), [definition], max_wait_seconds=1.0,
                )


if __name__ == "__main__":
    unittest.main()
