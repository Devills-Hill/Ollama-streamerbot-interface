"""Consolidated regression coverage for previously unexercised policy modules.

Keep these tests deterministic and offline: no real OBS or Streamer.bot connections,
no model downloads, and no outbound actions.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from headless_event_policy import (
    classify_event_route,
    event_category,
    event_context_from_data,
    event_reaction_cooldown_seconds,
    scene_name_from_event,
    stable_event_key as headless_stable_event_key,
)
from obs_stream_status import query_obs_stream_status
from event_policy import (
    increment_event_type_count,
    parse_event_reaction_categories,
    stable_event_key,
)
from obs_connection_config import (
    obs_connection_config,
    obs_password_revision,
    read_obs_password,
    save_obs_password,
    validate_obs_endpoint,
)
from setup_wizard import (
    build_setup_overview,
    mark_setup_complete,
    read_setup_state,
    reopen_setup,
)
from streamerbot_action_policy import (
    parse_action_allowlist,
    parse_action_argument_defaults,
    parse_action_argument_schemas,
    validate_action_argument_values,
)
from streamerbot_data import (
    classify_contribution_style,
    classify_learning_signal,
    classify_model_prompt_profile,
    summarize_active_viewers,
)
from stream_context import (
    classify_stream_event,
    event_context_summary,
    extract_stream_topics,
    is_question_like,
    summarize_question_threads,
    summarize_stream_threads,
)


class _FakeWebSocket:
    def __init__(self, messages):
        self.messages = list(messages)
        self.sent = []
        self.closed = False

    def recv(self):
        value = self.messages.pop(0)
        return json.dumps(value)

    def send(self, value):
        self.sent.append(json.loads(value))

    def close(self):
        self.closed = True


class CoverageGapRegressionTests(unittest.TestCase):
    def test_action_allowlist_and_fixed_defaults_are_strict_and_deduplicated(self):
        self.assertEqual(parse_action_allowlist('["one", " one ", "two"]'), ["one", "two"])
        self.assertEqual(
            parse_action_argument_defaults('{"one":{"scene":"Starting","enabled":true,"count":2}}'),
            {"one": {"scene": "Starting", "enabled": True, "count": 2}},
        )
        for raw in ("{}", '[1]', '["", "two"]', "not-json"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_action_allowlist(raw)
        for raw in ('{"one":{"nested":[]}}', '{"one":{"bad":null}}', '{"one":{"bad":NaN}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_action_argument_defaults(raw)

    def test_action_argument_schema_and_value_validation_cover_types_bounds_and_enums(self):
        schemas = parse_action_argument_schemas(json.dumps({
            "scene": {
                "name": {"type": "string", "required": True, "min_length": 1, "max_length": 20},
                "count": {"type": "integer", "min": 1, "max": 5, "enum": [1, 2, 3, 4, 5]},
                "enabled": {"type": "boolean"},
                "ratio": {"type": "number", "min": 0.0, "max": 1.0},
            }
        }))
        values = parse_action_argument_defaults(
            '{"scene":{"name":"Starting","count":3,"enabled":true,"ratio":0.5}}'
        )
        self.assertEqual(validate_action_argument_values("scene", values, schemas), values["scene"])
        for bad in (
            {"scene": {"count": 3, "enabled": True, "ratio": 0.5}},
            {"scene": {"name": "Starting", "count": True, "enabled": True, "ratio": 0.5}},
            {"scene": {"name": "Starting", "count": 8, "enabled": True, "ratio": 0.5}},
            {"scene": {"name": "Starting", "count": 3, "enabled": 1, "ratio": 0.5}},
            {"scene": {"name": "Starting", "count": 3, "enabled": True, "ratio": float("inf")}},
            {"scene": {"name": "Starting", "count": 3, "enabled": True, "ratio": 0.5, "extra": 1}},
        ):
            with self.subTest(values=bad), self.assertRaises(ValueError):
                validate_action_argument_values("scene", bad, schemas)
        for raw in (
            '{"scene":{"x":{"type":"object"}}}',
            '{"scene":{"x":{"type":"string","min":1}}}',
            '{"scene":{"x":{"type":"string","min_length":-1}}}',
            '{"scene":{"x":{"type":"integer","min":5,"max":1}}}',
            '{"scene":{"x":{"type":"boolean","enum":["yes"]}}}',
            '{"scene":{"x":{"type":"string","unexpected":true}}}',
        ):
            with self.subTest(schema=raw), self.assertRaises(ValueError):
                parse_action_argument_schemas(raw)

    def test_streamerbot_viewer_summary_discards_identity_and_validates_counts(self):
        result = summarize_active_viewers({
            "status": "ok", "count": 3,
            "viewers": [
                {"login": "alice", "role": "Moderator", "subscribed": True},
                {"name": "bob", "role": "broadcaster", "subscribed": False},
                {"untrusted_extra": "ignored"},
            ],
        })
        self.assertEqual(result, {"total": 2, "subscribed": 1, "moderators": 1, "broadcasters": 1})
        for payload in (
            [],
            {"status": "error", "viewers": []},
            {"status": "ok", "viewers": "not-list"},
            {"status": "ok", "viewers": [], "count": 1},
            {"status": "ok", "viewers": [{"login": "x", "role": 7}]},
            {"status": "ok", "viewers": [{"login": "x", "subscribed": "yes"}]},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                summarize_active_viewers(payload)

    def test_streamerbot_learning_contribution_and_model_profiles(self):
        self.assertEqual(classify_learning_signal("Actually, the correct term is latency"), "possible_correction")
        self.assertEqual(classify_learning_signal("Because the signal is delayed"), "possible_explanation")
        self.assertEqual(classify_learning_signal("hello"), "none")
        self.assertEqual(classify_contribution_style("I am worried about this"), "supportive")
        self.assertEqual(classify_contribution_style("Let's go, huge win!"), "celebratory")
        self.assertEqual(classify_contribution_style("That was hilarious lol"), "playful")
        self.assertEqual(classify_contribution_style("Isn't it amazing how stars form?"), "wonder")
        self.assertEqual(classify_contribution_style("How does a black hole work?"), "answer_and_explore")
        self.assertEqual(classify_contribution_style("Programming is fascinating"), "curiosity")
        self.assertEqual(classify_contribution_style("Hello there"), "conversational")
        self.assertEqual(classify_model_prompt_profile("3B"), "compact")
        self.assertEqual(classify_model_prompt_profile("14B"), "standard")
        self.assertEqual(classify_model_prompt_profile("70 B"), "high_capacity")
        self.assertEqual(classify_model_prompt_profile("unknown"), "standard")

    def test_obs_status_client_handles_offline_live_and_authentication(self):
        hello = {"op": 0, "d": {}}
        identified = {"op": 2, "d": {}}
        response = {"op": 7, "d": {
            "requestId": "localcast-initial-stream-status",
            "requestStatus": {"result": True, "code": 100},
            "responseData": {"outputActive": False},
        }}
        socket = _FakeWebSocket([hello, identified, response])
        websocket_module = SimpleNamespace(create_connection=lambda *a, **k: socket)
        with patch.dict(sys.modules, {"websocket": websocket_module}):
            self.assertEqual(query_obs_stream_status("localhost"), "offline")
        self.assertTrue(socket.closed)
        self.assertEqual(socket.sent[0]["op"], 1)
        self.assertEqual(socket.sent[1]["d"]["requestType"], "GetStreamStatus")

        response["d"]["responseData"]["outputActive"] = True
        live_socket = _FakeWebSocket([hello, identified, response])
        with patch.dict(sys.modules, {"websocket": SimpleNamespace(
            create_connection=lambda *a, **k: live_socket
        )}):
            self.assertEqual(query_obs_stream_status("localhost"), "live")
        self.assertTrue(live_socket.closed)

        auth_hello = {"op": 0, "d": {"authentication": {"challenge": "challenge", "salt": "salt"}}}
        auth_socket = _FakeWebSocket([auth_hello, identified, response])
        with patch.dict(sys.modules, {"websocket": SimpleNamespace(
            create_connection=lambda *a, **k: auth_socket
        )}):
            self.assertEqual(query_obs_stream_status("localhost", password="secret"), "live")
        self.assertIn("authentication", auth_socket.sent[0]["d"])
        self.assertTrue(auth_socket.closed)

    def test_obs_status_client_rejects_bad_endpoints_and_protocol_responses(self):
        for host, port in (("", 4455), ("localhost", 0), ("localhost", 65536), ("not:ipv6:host", 4455)):
            with self.subTest(host=host, port=port), self.assertRaises(ValueError):
                query_obs_stream_status(host, port)
        for messages, error in (
            ([{"op": 5, "d": {}}], ValueError),
            ([{"op": 0, "d": {}}, {"op": 5, "d": {}}], ConnectionError),
            ([{"op": 0, "d": {"authentication": {"challenge": "c", "salt": "s"}}}], PermissionError),
            ([{"op": 0, "d": {}}, {"op": 2, "d": {}},
              {"op": 7, "d": {"requestId": "localcast-initial-stream-status",
                              "requestStatus": {"result": False, "code": 500}}}], RuntimeError),
            ([{"op": 0, "d": {}}, {"op": 2, "d": {}},
              {"op": 7, "d": {"requestId": "localcast-initial-stream-status",
                              "requestStatus": {"result": True}, "responseData": {}}}], ValueError),
        ):
            socket = _FakeWebSocket(messages)
            with self.subTest(error=error), patch.dict(sys.modules, {"websocket": SimpleNamespace(
                create_connection=lambda *a, **k: socket
            )}), self.assertRaises(error):
                query_obs_stream_status("localhost")
            self.assertTrue(socket.closed)

    def test_stream_context_classifies_events_and_filters_private_topics(self):
        self.assertEqual(classify_stream_event(SimpleNamespace(source="OBS", event_type="SceneChanged")), "obs")
        self.assertEqual(classify_stream_event(SimpleNamespace(source="Twitch", event_type="Follow")), "community")
        self.assertEqual(classify_stream_event(SimpleNamespace(source="Twitch", event_type="StreamOnline")), "stream")
        self.assertEqual(classify_stream_event(SimpleNamespace(source="Streamer.bot", event_type="ActionAdded")), "application")
        self.assertEqual(classify_stream_event(SimpleNamespace(source="unknown", event_type="Mystery")), "other")
        self.assertEqual(extract_stream_topics("Astronomy engineering"), ["astronomy", "engineering"])
        for sensitive in ("email me at person@example.com", "visit https://example.com", "my phone number is 123-456-7890", "my password is secret"):
            with self.subTest(message=sensitive):
                self.assertEqual(extract_stream_topics(sensitive), [])
        self.assertTrue(is_question_like("Why is the sky blue?"))
        self.assertTrue(is_question_like("Can someone explain this"))
        self.assertFalse(is_question_like("Just chatting"))

    def test_stream_context_summaries_bound_and_rank_threads(self):
        event = SimpleNamespace(
            source="Twitch", event_type="Follow", data={"count": 4, "amount": True, "message": "private text"},
            parsed_timestamp=None,
        )
        summary = event_context_summary(event)
        self.assertIn("[community]", summary)
        self.assertIn("count=4", summary)
        self.assertNotIn("private text", summary)
        self.assertEqual(event_context_summary(SimpleNamespace(
            source="Twitch", event_type="ChatMessage", data={}, parsed_timestamp=None
        )), "")
        threads = summarize_stream_threads({
            "active": {"last_turn": 9, "mentions": 1},
            "cooling": {"last_turn": 3, "mentions": 2},
            "dormant": {"last_turn": -3, "mentions": 3},
        }, current_turn=10)
        self.assertEqual([item["status"] for item in threads], ["active", "cooling", "dormant"])
        questions = summarize_question_threads({
            "fresh": {"last_turn": 9, "occurrences": 2},
            "old": {"last_turn": 1, "occurrences": 8},
        }, current_turn=10)
        self.assertEqual([item["topic"] for item in questions], ["fresh"])

    def test_headless_event_policy_covers_routes_categories_context_and_cooldowns(self):
        self.assertEqual(classify_event_route("Twitch", "StreamOnline", {}, True), "offline_lifecycle")
        self.assertEqual(classify_event_route("Twitch", "StreamOnline", {}, False), "online")
        self.assertEqual(classify_event_route("Twitch", "StreamOffline", {}, False), "offline")
        self.assertEqual(classify_event_route("Twitch", "ChatMessage", {}, False), "chat")
        self.assertEqual(classify_event_route("Twitch", "Follow", {}, False), "event")
        self.assertEqual(event_category("HypeTrainProgress"), "milestone")
        self.assertEqual(event_category("SceneChanged"), "obs")
        self.assertEqual(event_category("StreamOnline"), "stream")
        self.assertEqual(event_category("Follow"), "community")
        self.assertEqual(event_category("Unknown"), "other")
        details = event_context_from_data({
            "userName": "viewer", "message": "hello",
            "description": "contact private@example.com or visit https://example.com",
            "ignored": {"amount": 5},
        }, "Follow")
        self.assertIn("userName=viewer", details)
        streak_details = event_context_from_data({
            "user": {"login": "eonert_12", "name": "Eonert_12"},
            "broadcaster": {"login": "devills_hill", "name": "Devills Hill"},
            "streakCount": 20,
            "channelPointsAwarded": 450,
        }, "WatchStreak")
        self.assertIn("EVENT SUBJECT (viewer who achieved the watch streak)=Eonert_12 (login: eonert_12)", streak_details)
        self.assertIn("CHANNEL BROADCASTER (not the streak subject)=Devills Hill (login: devills_hill)", streak_details)
        self.assertIn("WATCH STREAK COUNT=20", streak_details)
        self.assertIn("CHANNEL POINTS AWARDED=450", streak_details)
        self.assertNotIn("name=Devills Hill", streak_details)
        role_cases = [
            ("Follow", {"targetUser": {"login": "follower", "name": "Follower"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "FOLLOWER=Follower (login: follower)"),
            ("Cheer", {"user": {"login": "cheerer", "name": "Cheerer"}, "broadcaster": {"login": "owner", "name": "Owner"}, "bits": 500}, "CHEERER=Cheerer (login: cheerer)"),
            ("Sub", {"user": {"login": "subscriber", "name": "Subscriber"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "SUBSCRIBER=Subscriber (login: subscriber)"),
            ("ReSub", {"user": {"login": "subscriber", "name": "Subscriber"}, "gifter": {"login": "gifter", "name": "Gifter"}, "broadcaster": {"login": "owner", "name": "Owner"}, "isGift": True}, "SUBSCRIBER=Subscriber (login: subscriber)"),
            ("GiftSub", {"user": {"login": "gifter", "name": "Gifter"}, "recipient": {"login": "recipient", "name": "Recipient"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "GIFT RECIPIENT=Recipient (login: recipient)"),
            ("GiftBomb", {"user": {"login": "gifter", "name": "Gifter"}, "recipients": [{"login": "one", "name": "One"}, {"login": "two", "name": "Two"}], "broadcaster": {"login": "owner", "name": "Owner"}, "total": 2}, "GIFT RECIPIENTS=One (login: one), Two (login: two)"),
            ("RewardRedemption", {"user": {"login": "redeemer", "name": "Redeemer"}, "broadcaster": {"login": "owner", "name": "Owner"}, "reward": {"title": "Highlight"}}, "REWARD REDEEMER=Redeemer (login: redeemer)"),
            ("Raid", {"raider": {"login": "raider", "name": "Raider"}, "viewers": 42}, "RAIDER=Raider (login: raider)"),
            ("RaidStart", {"targetUser": {"login": "destination", "name": "Destination"}, "broadcaster": {"login": "owner", "name": "Owner"}, "viewers": 42}, "RAID DESTINATION CHANNEL=Destination (login: destination)"),
            ("RaidSend", {"targetUser": {"login": "destination", "name": "Destination"}, "broadcaster": {"login": "owner", "name": "Owner"}, "viewers": 42}, "RAID DESTINATION CHANNEL=Destination (login: destination)"),
            ("UserBanned", {"targetUser": {"login": "banned", "name": "Banned"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}, "reason": "policy"}, "BANNED USER=Banned (login: banned)"),
            ("UserTimedOut", {"targetUser": {"login": "timedout", "name": "TimedOut"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}, "duration": 300}, "TIMED-OUT USER=TimedOut (login: timedout)"),
            ("UserUnbanned", {"targetUser": {"login": "unbanned", "name": "Unbanned"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "UNBANNED USER=Unbanned (login: unbanned)"),
            ("UserUntimedOut", {"targetUser": {"login": "untimeout", "name": "Untimeout"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "UNTIMED-OUT USER=Untimeout (login: untimeout)"),
            ("WarnedUser", {"user": {"login": "warned", "name": "Warned"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "WARNED USER=Warned (login: warned)"),
            ("WarningAcknowledged", {"user": {"login": "acknowledger", "name": "Acknowledger"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "USER ACKNOWLEDGING WARNING=Acknowledger (login: acknowledger)"),
            ("UnbanRequestCreated", {"user": {"login": "requester", "name": "Requester"}, "broadcaster": {"login": "owner", "name": "Owner"}, "text": "please review"}, "UNBAN REQUESTER=Requester (login: requester)"),
            ("UnbanRequestApproved", {"user": {"login": "requester", "name": "Requester"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "UNBAN REQUESTER=Requester (login: requester)"),
            ("UnbanRequestDenied", {"user": {"login": "requester", "name": "Requester"}, "moderator": {"login": "mod", "name": "Mod"}, "broadcaster": {"login": "owner", "name": "Owner"}}, "UNBAN REQUESTER=Requester (login: requester)"),
        ]
        for event_name, payload, expected_role in role_cases:
            with self.subTest(event=event_name):
                role_context = event_context_from_data(payload, event_name)
                self.assertIn(expected_role, role_context)
                if "broadcaster" in payload:
                    self.assertIn("CHANNEL BROADCASTER (context, not the event actor)=Owner (login: owner)", role_context)
        moderation_conflict = event_context_from_data({
            "targetUser": {"login": "viewer_123", "name": "Viewer 123"},
            "moderator": {"login": "devills_hill", "name": "Devills Hill"},
            "broadcaster": {"login": "channel_owner", "name": "Channel Owner"},
            "reason": "rules", "duration": 300,
        }, "UserTimedOut")
        self.assertIn("TIMED-OUT USER=Viewer 123 (login: viewer_123)", moderation_conflict)
        self.assertIn("MODERATOR/ACTOR=Devills Hill (login: devills_hill)", moderation_conflict)
        self.assertIn("CHANNEL BROADCASTER (context, not the event actor)=Channel Owner", moderation_conflict)
        self.assertIn("TIMEOUT DURATION SECONDS=300", moderation_conflict)
        self.assertNotIn("TIMED-OUT USER=Devills Hill", moderation_conflict)
        missing_moderation_target = event_context_from_data({
            "targetUser": None, "moderator": {"login": "mod", "name": "Mod"},
            "broadcaster": {"login": "owner", "name": "Owner"},
        }, "UserBanned")
        self.assertIn("BANNED USER=unknown", missing_moderation_target)
        self.assertNotIn("BANNED USER=Mod", missing_moderation_target)
        request_roles = event_context_from_data({
            "user": {"login": "requester"}, "moderator": {"login": "reviewer"},
            "broadcaster": {"login": "owner"},
        }, "UnbanRequestApproved")
        self.assertIn("UNBAN REQUESTER=requester", request_roles)
        self.assertIn("MODERATOR/DECISION MAKER=reviewer", request_roles)
        self.assertNotIn("UNBAN REQUESTER=reviewer", request_roles)
        missing_follow = event_context_from_data({
            "targetUser": None, "broadcaster": {"login": "owner", "name": "Owner"}
        }, "Follow")
        self.assertIn("FOLLOWER=unknown", missing_follow)
        self.assertNotIn("FOLLOWER=Owner", missing_follow)
        gift_roles = event_context_from_data({
            "user": {"login": "gifter"}, "recipient": {"login": "recipient"},
            "broadcaster": {"login": "owner"}
        }, "GiftSub")
        self.assertIn("GIFT GIVER=gifter", gift_roles)
        self.assertIn("GIFT RECIPIENT=recipient", gift_roles)
        self.assertNotIn("GIFT GIVER=recipient", gift_roles)
        missing_subject = event_context_from_data({
            "user": None,
            "broadcaster": {"login": "devills_hill", "name": "Devills Hill"},
            "streakCount": 20,
        }, "WatchStreak")
        self.assertIn("EVENT SUBJECT (viewer who achieved the watch streak)=unknown", missing_subject)
        self.assertIn("CHANNEL BROADCASTER (not the streak subject)=Devills Hill", missing_subject)
        self.assertNotIn("EVENT SUBJECT (viewer who achieved the watch streak)=Devills Hill", missing_subject)
        empty_identity = event_context_from_data({
            "user": {"login": None, "name": None},
            "broadcaster": {"login": "devills_hill"},
        }, "WatchStreak")
        self.assertIn("EVENT SUBJECT (viewer who achieved the watch streak)=unknown", empty_identity)
        self.assertIn("[email]", details)
        self.assertIn("[link]", details)
        self.assertNotIn("private@example.com", details)
        self.assertEqual(event_context_from_data(None), "No additional event details were supplied.")
        self.assertEqual(scene_name_from_event({"eventData": {"sceneName": "Starting Soon"}}), "Starting Soon")
        self.assertEqual(scene_name_from_event({"sceneName": "bad\nname"}), "bad name")
        first = headless_stable_event_key("Twitch", "Follow", {"eventId": "123"})
        self.assertEqual(first, headless_stable_event_key("twitch", "follow", {"eventId": "123"}))
        self.assertIsNone(headless_stable_event_key("Twitch", "Follow", {}, timestamp=float("nan")))
        self.assertEqual(event_reaction_cooldown_seconds({
            "event_reaction_cooldowns_json": '{"twitch":{"follow":"30"}}'
        }, "Twitch", "Follow"), 30)
        self.assertEqual(event_reaction_cooldown_seconds({
            "event_reaction_cooldowns_json": "not-json"
        }, "Twitch", "Follow"), 0)



    def test_event_policy_categories_counts_and_stable_identity_boundaries(self):
        self.assertEqual(
            parse_event_reaction_categories('["community","obs","community"]'),
            ["community", "obs"],
        )
        for raw in ('{"community":true}', '["unknown"]', '["community"]' + " " * 4096):
            with self.subTest(raw=raw[:32]), self.assertRaises(ValueError):
                parse_event_reaction_categories(raw)
        counts = increment_event_type_count({}, "Twitch!", "Follow")
        self.assertEqual(counts, {"twitch/Follow": 1})
        self.assertEqual(increment_event_type_count(counts, "Twitch!", "Follow")["twitch/Follow"], 2)
        self.assertEqual(increment_event_type_count(counts, "Twitch", "") , counts)
        for limit in (0, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                increment_event_type_count({}, "Twitch", "Follow", limit)
        event = SimpleNamespace(source="Twitch", event_type="Follow", data={"eventId": 123})
        self.assertEqual(stable_event_key(event), stable_event_key(
            SimpleNamespace(source="Twitch", event_type="Follow", data={"eventId": "123"})
        ))
        self.assertIsNone(stable_event_key(SimpleNamespace(
            source="Twitch", event_type="Follow", data={"eventId": {"nested": True}}
        )))

    def test_obs_connection_configuration_secret_sources_and_atomic_lifecycle(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ",
            {"OBS_WEBSOCKET_HOST": "env-host", "OBS_WEBSOCKET_PORT": "4456",
             "OBS_WEBSOCKET_PASSWORD": "environment-secret"},
            clear=True,
        ):
            self.assertEqual(read_obs_password(Path(directory)), "environment-secret")
            self.assertEqual(obs_password_revision(Path(directory)), "environment")
            config = obs_connection_config({}, Path(directory))
            self.assertEqual((config["host"], config["port"], config["password_source"]),
                             ("env-host", 4456, "environment"))
            save_obs_password(Path(directory), "dashboard-secret")
            self.assertEqual(read_obs_password(Path(directory)), "dashboard-secret")
            self.assertTrue(obs_password_revision(Path(directory)).startswith("dashboard:"))
            config = obs_connection_config(
                {"obs_websocket_host": " localhost ", "obs_websocket_port": 4455},
                Path(directory),
            )
            self.assertEqual(config["password_source"], "dashboard")
            save_obs_password(Path(directory), None)
            self.assertEqual(read_obs_password(Path(directory)), "dashboard-secret")
            save_obs_password(Path(directory), None, clear=True)
            self.assertEqual(read_obs_password(Path(directory)), "environment-secret")
            self.assertEqual(obs_password_revision(Path(directory)), "environment")

    def test_obs_endpoint_and_secret_validation_reject_unsafe_inputs(self):
        for host, port in (("bad host", 4455), ("host/path", 4455), ("host", True),
                           ("host", "4455.0"), ("host", 65536)):
            with self.subTest(host=host, port=port), self.assertRaises(ValueError):
                validate_obs_endpoint(host, port)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                save_obs_password(Path(directory), "x" * 4097)
            secret = Path(directory) / "obs-websocket-secret"
            secret.write_text("external", encoding="utf-8")
            with tempfile.TemporaryDirectory() as outside:
                target = Path(outside) / "secret"
                target.write_text("external", encoding="utf-8")
                secret.unlink()
                secret.symlink_to(target)
                with self.assertRaises(ValueError):
                    read_obs_password(Path(directory))
                with self.assertRaises(ValueError):
                    save_obs_password(Path(directory), "replacement")

    def test_setup_state_validation_completion_and_non_destructive_overview(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(read_setup_state(root), {"completed": False})
            completed = mark_setup_complete(root)
            self.assertTrue(completed["completed"])
            self.assertTrue(read_setup_state(root)["completed"])
            state_path = root / "setup-state.json"
            state_path.write_text(json.dumps({
                "schema_version": 1, "completed": True, "completed_at": "not-a-date"
            }), encoding="utf-8")
            self.assertEqual(read_setup_state(root), {"completed": False})
            state_path.write_text(json.dumps({
                "schema_version": 1, "completed": True,
                "completed_at": "2026-12-20T12:00:00",
            }), encoding="utf-8")
            self.assertEqual(read_setup_state(root), {"completed": False})
            state_path.write_text(json.dumps({
                "schema_version": 1, "completed": False,
            }), encoding="utf-8")
            self.assertFalse(read_setup_state(root)["completed"])
            overview = build_setup_overview(
                root,
                {"bot_login": "valid_bot", "personality_preset": "Balanced companion",
                 "event_reactions_enabled": True,
                 "event_response_events_json": '{"Twitch":["Follow","Raid","Follow"]}'},
                {"connected": True},
                {"connected": True},
                {"connected": True},
                {},
                hardware={"hardware": {"cpu": {"model": "CPU", "logical_cores": 8},
                                       "gpu": {"available": True, "name": "GPU", "memory_mb": 8192}}},
                obs={"configured": False, "connected": False},
            )
            self.assertTrue(overview["required_ready"])
            self.assertTrue(overview["go_live_ready"])
            self.assertTrue(overview["non_destructive"])
            reopen_setup(root)
            self.assertEqual(read_setup_state(root), {"completed": False})

if __name__ == "__main__":
    unittest.main()
