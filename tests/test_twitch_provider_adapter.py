"""Contract tests for the composed native Twitch provider adapter."""
import json
from dataclasses import replace
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

from provider_contracts import NormalizedEvent, OutboundMessage, ProviderIdentity
from twitch_provider_adapter import NativeTwitchProviderAdapter, normalized_twitch_event_to_runtime
from twitch_user_oauth import TwitchUserOAuthTransientError
from chat_trigger_policy import evaluate_chat_trigger


class NativeTwitchCanonicalRuntimeActorTests(unittest.TestCase):
    def test_runtime_boundary_enforces_normalized_actor_for_every_event_mapper(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.test",
            channel_id="100", account_id="100", actor_id="canonical-actor",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="actor-boundary-1",
            data={},,
            actor_id=None, delivery_id=None,
        )
        with patch(
            "twitch_provider_adapter._normalized_twitch_event_to_runtime",
            return_value={
                "timestamp": event.occurred_at, "source": "Twitch",
                "type": "Fixture", "data": {"actor_id": "untrusted-payload-actor"},
            },
        ):
            mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["actor_id"], "canonical-actor")

    def test_runtime_boundary_preserves_explicit_null_actor(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.test",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-29T12:00:00Z", delivery_id="actor-boundary-null",
            data={},,
            actor_id=None, delivery_id=None,
        )
        with patch(
            "twitch_provider_adapter._normalized_twitch_event_to_runtime",
            return_value={
                "timestamp": event.occurred_at, "source": "Twitch",
                "type": "Fixture", "data": {"actor_id": "must-not-survive"},
            },
        ):
            mapped = normalized_twitch_event_to_runtime(event)
        self.assertIsNone(mapped["data"]["actor_id"])


class FakeOAuth:
    def __init__(self, bot_id="bot-1"):
        self.store = Mock()
        self.store.status.return_value = {
            "connected": True, "user_id": bot_id,
            "scopes": ["user:read:chat", "user:write:chat", "moderator:read:followers"],
        }

    def get_valid_access_token(self):
        return "fixture-token"


class FakeSocket:
    def __init__(self, bot_user_id="bot-1"):
        self.bot_user_id = bot_user_id
        self.state = "stopped"
        self.started = 0
        self.stopped = 0

    def start(self, *, on_status=None):
        self.on_status = on_status
        self.started += 1
        self.state = "connected"

    def stop(self):
        self.stopped += 1
        self.state = "stopped"
        return True


class NativeTwitchHeldMessageMappingTests(unittest.TestCase):
    def test_update_rejects_unhashable_status_as_validation_error(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.user_message_update",
            channel_id="channel-1", account_id="channel-1",
            data={
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "message_id": "message-1",
                "message": {"text": "hello"}, "status": ["approved"],
            },,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(event)


class NativeTwitchFollowTimestampTests(unittest.TestCase):
    def make_event(self, followed_at):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="channel-1", account_id="channel-1",
            occurred_at="2026-12-29T10:00:00Z", delivery_id="follow-1",
            data={
                "broadcaster_user_id": "channel-1",
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "followed_at": followed_at,
            },,
            actor_id=None, delivery_id=None,
        )

    def test_follow_accepts_rfc3339_timestamp_variants(self):
        for value in ("2026-12-29T10:00:00Z", "2026-12-29T10:00:00.123Z",
                      "2026-12-29T11:00:00+01:00"):
            with self.subTest(value=value):
                mapped = normalized_twitch_event_to_runtime(self.make_event(value))
                self.assertEqual(mapped["data"]["followed_at"], value)

    def test_follow_rejects_non_rfc3339_or_impossible_timestamps(self):
        for value in ("2026-12-29 10:00:00Z", "2026-02-30T10:00:00Z",
                      "2026-12-29T10:00:00", "2026-12-29T10:00:00+2500"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(value))


class NativeTwitchAdBreakMappingTests(unittest.TestCase):
    def test_ad_break_event_maps_to_existing_event_reaction_contract(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.ad_break.begin", channel_id="channel-1",
            account_id="channel-1", actor_id="requester-1",
            occurred_at="2026-12-24T12:00:00Z", delivery_id="delivery-1",
            data={
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "requester_user_id": "requester-1",
                "requester_user_login": "moderator",
                "requester_user_name": "Moderator",
                "duration_seconds": 90, "started_at": "2026-12-24T12:00:00Z",
                "is_automatic": False,
            },,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual((mapped["source"], mapped["type"]), ("Twitch", "AdBreakStarting"))
        self.assertEqual(mapped["delivery_id"], "delivery-1")
        self.assertEqual(mapped["data"]["lengthSeconds"], 90)
        self.assertIs(mapped["data"]["isAutomatic"], False)
        self.assertEqual(mapped["data"]["requestor"]["login"], "moderator")
        self.assertEqual(mapped["data"]["requestor"]["identity"]["actor_id"], "requester-1")
        self.assertEqual(mapped["data"]["broadcaster"]["id"], "channel-1")

    def test_ad_break_mapping_rejects_mismatched_broadcaster(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.ad_break.begin", channel_id="channel-1",
            account_id="channel-1",
            data={"broadcaster_user_id": "other", "duration_seconds": 60,
                  "started_at": "2026-12-24T12:00:00Z", "is_automatic": True},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(event)



class NativeTwitchGoalMappingTests(unittest.TestCase):
    def make_event(self, **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "id": "goal-1",
            "current_amount": 25,
            "target_amount": 100,
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.goal.progress", channel_id="channel-1",
            account_id="channel-1", occurred_at="2026-12-27T05:00:00Z",
            delivery_id="goal-delivery-1", data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_goal_maps_valid_nonnegative_amounts(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "Goal")
        self.assertEqual(mapped["data"]["current_amount"], 25)
        self.assertEqual(mapped["data"]["target_amount"], 100)

    def test_goal_rejects_blank_id_and_negative_current_amount(self):
        for overrides in ({"id": "  "}, {"current_amount": -1}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))

    def test_goal_rejects_zero_target_and_boolean_amounts(self):
        for overrides in ({"target_amount": 0}, {"current_amount": True}, {"target_amount": False}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))


class NativeTwitchShoutoutMappingTests(unittest.TestCase):
    def make_event(self, viewer_count=12, *, occurred_at="2026-12-27T05:00:00Z", **overrides):
        data = {
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "streamer",
                "broadcaster_user_name": "Streamer",
                "to_broadcaster_user_id": "target-1",
                "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target",
                "moderator_user_id": "mod-1",
                "moderator_user_login": "moderator",
                "moderator_user_name": "Moderator",
                "viewer_count": viewer_count,
            }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.shoutout.create", channel_id="channel-1",
            account_id="channel-1", occurred_at=occurred_at,
            delivery_id="shoutout-delivery-1",
            data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_shoutout_maps_nonnegative_viewer_count(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "Shoutout")
        self.assertEqual(mapped["data"]["viewer_count"], 12)

    def test_shoutout_rejects_negative_viewer_count(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(-1))

    def test_shoutout_rejects_boolean_viewer_count(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(True))

    def test_shoutout_rejects_invalid_timestamp_and_viewer_count_bounds(self):
        for timestamp in ("not-a-date", "2026-12-27T05:00:00", "x" * 65):
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(occurred_at=timestamp))
        for count in (10_000_001, 2**63):
            with self.subTest(count=count), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(count))

    def test_shoutout_validates_optional_cooldown_timestamps(self):
        for timestamp in ("2026-12-27T05:05:00Z", "2026-12-27T05:05:00.123Z",
                          "2026-12-27T05:05:00+01:00"):
            with self.subTest(timestamp=timestamp):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(cooldown_ends_at=timestamp)
                )
                self.assertEqual(mapped["data"]["cooldown_ends_at"], timestamp)
        for value in ("invalid", "2026-12-27T04:59:59Z", "2026-12-27T05:05:00"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(cooldown_ends_at=value))

    def test_shoutout_rejects_unsafe_participant_text(self):
        for key, value in (("moderator_user_name", "bad\\x01name"),
                           ("to_broadcaster_user_login", "x" * 257)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**{key: value}))

    def test_shoutout_rejects_missing_target_or_moderator_identity(self):
        for key in ("to_broadcaster_user_id", "moderator_user_login"):
            event = self.make_event()
            payload = dict(event.data)
            payload.pop(key)
            event = replace(event, data=payload)
            with self.subTest(key=key), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(event)


class NativeTwitchCheerMappingTests(unittest.TestCase):
    def make_event(self, *, anonymous=False, actor_id="cheerer-1", **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "user_id": None if anonymous else "cheerer-1",
            "user_login": None if anonymous else "cheerer",
            "user_name": None if anonymous else "Cheerer",
            "bits": 250,
            "message": "Cheer250 Thanks!",
            "is_anonymous": anonymous,
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.cheer",
            channel_id="channel-1", account_id="channel-1",
            actor_id=actor_id, delivery_id="cheer-delivery-1", data=data,,
            occurred_at=None, delivery_id=None,
        )

    def test_cheer_maps_bits_message_and_verified_actor_identity(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "Cheer")
        self.assertEqual(mapped["data"]["bits"], 250)
        self.assertEqual(mapped["data"]["message"], "Cheer250 Thanks!")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["user"]["identity"]["actor_id"], "cheerer-1")
        self.assertEqual(mapped["data"]["user"]["identity"]["account_id"], "channel-1")

    def test_cheer_does_not_attach_identity_when_event_actor_disagrees(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(actor_id="different-user")
        )
        self.assertNotIn("identity", mapped["data"]["user"])

    def test_anonymous_cheer_has_no_user_identity(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(anonymous=True, actor_id=None)
        )
        self.assertIsNone(mapped["data"]["user"])
        self.assertIs(mapped["data"]["is_anonymous"], True)

    def test_anonymous_cheer_rejects_identity_fields(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(
                self.make_event(anonymous=True, actor_id=None, user_id="unexpected")
            )

    def test_cheer_rejects_boolean_bits_count(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(bits=True))


class NativeTwitchRaidMappingTests(unittest.TestCase):
    def make_event(self, **overrides):
        data = {
            "from_broadcaster_user_id": "source-1",
            "from_broadcaster_user_login": "source",
            "from_broadcaster_user_name": "Source",
            "to_broadcaster_user_id": "channel-1",
            "to_broadcaster_user_login": "streamer",
            "to_broadcaster_user_name": "Streamer",
            "viewers": 42,
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="channel-1", account_id="channel-1",
            actor_id="source-1", delivery_id="raid-delivery-1", data=data,,
            occurred_at=None, delivery_id=None,
        )

    def test_raid_maps_complete_source_and_target_identity(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "Raid")
        self.assertEqual(mapped["data"]["to_broadcaster"]["userLogin"], "streamer")
        self.assertEqual(mapped["data"]["to_broadcaster"]["userName"], "Streamer")
        self.assertEqual(mapped["data"]["viewers"], 42)

    def test_raid_source_gets_identity_only_when_actor_matches(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        identity = mapped["data"]["from_broadcaster"]["identity"]
        self.assertEqual(identity["actor_id"], "source-1")
        self.assertEqual(identity["account_id"], "channel-1")

    def test_raid_source_identity_is_omitted_when_actor_disagrees(self):
        event = self.make_event()
        event = NormalizedEvent(
            provider=event.provider, platform=event.platform,
            event_type=event.event_type, channel_id=event.channel_id,
            account_id=event.account_id, actor_id="unexpected-actor",
            delivery_id=event.delivery_id, data=event.data,,
            actor_id=None, occurred_at=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertNotIn("identity", mapped["data"]["from_broadcaster"])

    def test_raid_rejects_viewer_count_above_eventsub_limit(self):
        for value in (10_000_001, 2**63):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(viewers=value))

    def test_raid_rejects_source_equal_to_target_broadcaster(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(
                self.make_event(from_broadcaster_user_id="channel-1")
            )

    def test_raid_rejects_missing_target_identity(self):
        for key in ("to_broadcaster_user_login", "to_broadcaster_user_name"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**{key: ""}))

    def test_raid_preserves_explicit_shared_chat_and_notice_type(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(shared_chat=True, raid_notice_type="raid")
        )
        self.assertIs(mapped["data"]["shared_chat"], True)
        self.assertEqual(mapped["data"]["raid_notice_type"], "raid")

    def test_raid_rejects_malformed_shared_chat_flag(self):
        for value in ("true", 1, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(shared_chat=value))

    def test_raid_rejects_blank_or_non_string_notice_type(self):
        for value in (" ", [], {}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(
                    self.make_event(raid_notice_type=value)
                )

    def test_raid_rejects_partial_optional_source_broadcaster(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(
                self.make_event(source_broadcaster_user_id="source-origin")
            )


class NativeTwitchStreamMarkerMappingTests(unittest.TestCase):
    def make_event(self, **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "id": "marker-1",
            "position_seconds": 42,
            "description": "Segment start",
            "created_at": "2026-12-27T05:00:00Z",
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.stream.marker", channel_id="channel-1",
            account_id="channel-1", occurred_at="2026-12-27T05:00:00Z",
            delivery_id="marker-delivery-1", data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_stream_marker_maps_valid_identity_and_position(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "StreamMarker")
        self.assertEqual(mapped["data"]["id"], "marker-1")
        self.assertEqual(mapped["data"]["position_seconds"], 42)
        self.assertEqual(mapped["data"]["meta"]["channel_id"], "channel-1")

    def test_stream_marker_rejects_blank_marker_id(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(id="  "))

    def test_stream_marker_rejects_negative_position(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(position_seconds=-1))

    def test_stream_marker_rejects_boolean_position(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(position_seconds=True))

    def test_stream_marker_enforces_provider_bounds_and_timestamp(self):
        invalid = (
            {"id": "x" * 257},
            {"id": "bad\\x01id"},
            {"description": "x" * 141},
            {"description": "bad\\x01description"},
            {"position_seconds": 2**31},
            {"created_at": "2026-12-27T05:00:00"},
            {"created_at": "2026-12-27T05:01:00Z"},
        )
        for overrides in invalid:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))

    def test_stream_marker_rejects_unsafe_urls(self):
        for url in (
            "http://clips.twitch.tv/marker", "https://user:pass@example.com/marker",
            "https://example.com:8443/marker", "https://example.com/marker#fragment",
            "https:///missing-host", "https://example.com/" + ("x" * 2050),
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(url=url))

    def test_stream_marker_accepts_valid_https_url(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(url="https://clips.twitch.tv/marker-1")
        )
        self.assertEqual(mapped["data"]["url"], "https://clips.twitch.tv/marker-1")

class NativeTwitchSharedChatRuntimeValidationTests(unittest.TestCase):
    def make_event(self, event_type="channel.shared_chat.begin", **overrides):
        data = {"broadcaster_user_id": "channel-1", "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer", "host_broadcaster_user_id": "host-1",
            "host_broadcaster_user_login": "host", "host_broadcaster_user_name": "Host",
            "session_id": "session-1", "participants": [
                {"broadcaster_user_id": "channel-1", "broadcaster_user_login": "streamer", "broadcaster_user_name": "Streamer"},
                {"broadcaster_user_id": "host-1", "broadcaster_user_login": "host", "broadcaster_user_name": "Host"}]}
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
            channel_id="channel-1", account_id="channel-1", delivery_id="shared-chat-1", data=data,
            actor_id=None, occurred_at=None, delivery_id=None,
        )

    def test_shared_chat_begin_maps_complete_channel_and_participant_identity(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "SharedChat")
        self.assertEqual(mapped["data"]["session_id"], "session-1")
        self.assertEqual(len(mapped["data"]["participants"]), 2)

    def test_shared_chat_rejects_missing_host_identity_and_blank_session(self):
        for overrides in ({"host_broadcaster_user_login": ""}, {"session_id": "  "}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))

    def test_shared_chat_rejects_duplicate_or_incomplete_participants(self):
        duplicate = {"broadcaster_user_id": "channel-1", "broadcaster_user_login": "other", "broadcaster_user_name": "Other"}
        for participants in ([duplicate, duplicate], [{"broadcaster_user_id": "channel-1"}]):
            with self.subTest(participants=participants), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(participants=participants))

    def test_shared_chat_end_does_not_require_participant_snapshot(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event("channel.shared_chat.end", participants=None))
        self.assertEqual(mapped["data"]["event_type"], "end")


class NativeTwitchProviderAdapterTests(unittest.TestCase):
    def make_adapter(self, root, socket=None, oauth=None, sender=None, callback=None, broadcaster_user_id="channel-1"):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id=broadcaster_user_id,
            on_event=callback or (lambda event: None),
            oauth_client=oauth or FakeOAuth(), websocket_client=socket,
            chat_sender=sender or Mock(),
        )

    def test_disconnect_waits_for_inflight_connect_transaction(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket, oauth=oauth)
            status_entered = threading.Event()
            release_status = threading.Event()
            connect_errors = []
            disconnect_errors = []
            def blocked_status():
                status_entered.set()
                if not release_status.wait(2):
                    raise RuntimeError("connect status fixture timed out")
                return {
                    "connected": True, "user_id": "bot-1",
                    "scopes": ["user:read:chat", "user:write:chat", "moderator:read:followers"],
                }
            oauth.store.status.side_effect = blocked_status
            connector = threading.Thread(
                target=lambda: self._capture_error(adapter.connect, connect_errors)
            )
            connector.start()
            self.assertTrue(status_entered.wait(2), "connect did not reach OAuth status")
            disconnected = threading.Event()
            def disconnect():
                self._capture_error(adapter.disconnect, disconnect_errors)
                disconnected.set()
            stopper = threading.Thread(target=disconnect)
            stopper.start()
            self.assertFalse(disconnected.wait(0.05), "disconnect overtook connect")
            release_status.set()
            connector.join(2)
            stopper.join(2)
            self.assertFalse(connector.is_alive())
            self.assertFalse(stopper.is_alive())
            self.assertEqual(connect_errors, [])
            self.assertEqual(disconnect_errors, [])
            self.assertEqual(socket.started, 1)
            self.assertEqual(socket.stopped, 1)
            self.assertIsNone(adapter._redemption_reconcile_thread)
            self.assertEqual(adapter.redemption_reconciliation_health()["state"], "stopped")

    @staticmethod
    def _capture_error(callback, errors):
        try:
            callback()
        except BaseException as exc:
            errors.append(exc)

    def test_reconciliation_worker_starts_and_stops_with_provider_lifecycle(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._start_redemption_reconciliation()
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "waiting")
            self.assertIsInstance(health["next_run_at"], str)
            adapter._stop_redemption_reconciliation()
            stopped = adapter.redemption_reconciliation_health()
            self.assertEqual(stopped["state"], "stopped")
            self.assertIsNone(stopped["next_run_at"])
            self.assertIsNone(adapter._redemption_reconcile_thread)

    def test_reconciliation_worker_start_failure_rolls_back_scheduler_state(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch.object(threading.Thread, "start", side_effect=RuntimeError("thread start failed")):
                with self.assertRaisesRegex(RuntimeError, "thread start failed"):
                    adapter._start_redemption_reconciliation()
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["next_run_at"])
            self.assertIsNone(adapter._redemption_reconcile_thread)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())

    def test_reconciliation_worker_runs_immediately_on_startup(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            completed = threading.Event()
            results = []
            def reconcile():
                results.append({"checked": 0, "reconciled": 0, "unchanged": 0, "not_in_status_filter": 0, "missing": 0})
                completed.set()
                return results[-1]
            adapter.reconcile_reward_redemptions = reconcile
            adapter._start_redemption_reconciliation()
            self.assertTrue(completed.wait(2), "startup reconciliation did not run promptly")
            adapter._stop_redemption_reconciliation()
            self.assertEqual(len(results), 1)
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["runs_completed"], 1)
            self.assertEqual(health["state"], "stopped")

    def test_reconciliation_worker_suppresses_status_callback_during_shutdown(self):
        with tempfile.TemporaryDirectory() as root:
            statuses = []
            adapter = self.make_adapter(root)
            adapter.on_status = lambda *args: statuses.append(args)
            entered = threading.Event()
            release = threading.Event()

            def reconcile():
                entered.set()
                self.assertTrue(release.wait(2), "reconciliation was not released")
                return {"checked": 0, "reconciled": 0, "unchanged": 0,
                        "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0}

            adapter.reconcile_reward_redemptions = reconcile
            adapter._start_redemption_reconciliation()
            self.assertTrue(entered.wait(2), "startup reconciliation did not begin")
            adapter._redemption_reconcile_stop.set()
            release.set()
            worker = adapter._redemption_reconcile_thread
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(statuses, [])
            adapter._stop_redemption_reconciliation()

    def test_reconciliation_shutdown_waits_for_admitted_status_callback(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            callback_entered = threading.Event()
            callback_release = threading.Event()
            stop_returned = threading.Event()

            def on_status(*_args):
                callback_entered.set()
                self.assertTrue(callback_release.wait(2), "status callback was not released")

            adapter.on_status = on_status
            adapter.reconcile_reward_redemptions = lambda: {
                "checked": 0, "reconciled": 0, "unchanged": 0,
                "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0,
            }
            adapter._start_redemption_reconciliation()
            self.assertTrue(callback_entered.wait(2), "status callback did not begin")
            stopper = threading.Thread(
                target=lambda: (adapter._stop_redemption_reconciliation(), stop_returned.set())
            )
            stopper.start()
            self.assertFalse(stop_returned.wait(0.05))
            callback_release.set()
            stopper.join(2)
            self.assertFalse(stopper.is_alive())
            self.assertTrue(stop_returned.is_set())
            self.assertEqual(adapter.redemption_reconciliation_health()["state"], "stopped")

    def test_reconciliation_thread_start_failure_clears_scheduler_state(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch.object(
                threading.Thread, "start",
                side_effect=RuntimeError("thread start unavailable"),
            ):
                with self.assertRaisesRegex(RuntimeError, "thread start unavailable"):
                    adapter._start_redemption_reconciliation()
            self.assertIsNone(adapter._redemption_reconcile_thread)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["next_run_at"])

    def test_reconciliation_restart_rejects_worker_still_stopping(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            entered = threading.Event()
            release = threading.Event()

            def old_worker():
                entered.set()
                release.wait(2)

            worker = threading.Thread(target=old_worker)
            adapter._redemption_reconcile_thread = worker
            adapter._redemption_reconcile_stop.set()
            worker.start()
            self.assertTrue(entered.wait(2))
            try:
                with self.assertRaisesRegex(RuntimeError, "still stopping"):
                    adapter._start_redemption_reconciliation()
                self.assertIs(adapter._redemption_reconcile_thread, worker)
                self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            finally:
                release.set()
                worker.join(2)
                self.assertFalse(worker.is_alive())
                with adapter._redemption_reconcile_lock:
                    adapter._redemption_reconcile_thread = None

    def test_reconciliation_status_callback_can_disconnect_reentrantly(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            callback_entered = threading.Event()
            callback_calls = []

            callback_health = []

            def on_status(*args):
                callback_calls.append(args)
                adapter.disconnect()
                callback_health.append(adapter.redemption_reconciliation_health())
                callback_entered.set()

            adapter.on_status = on_status
            adapter.reconcile_reward_redemptions = lambda: {
                "checked": 0, "reconciled": 0, "unchanged": 0,
                "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0,
            }
            adapter._start_redemption_reconciliation()
            self.assertTrue(callback_entered.wait(2), "status callback did not run")
            worker = adapter._redemption_reconcile_thread
            if worker is not None:
                worker.join(2)
                self.assertFalse(worker.is_alive())
            self.assertEqual(len(callback_calls), 1)
            self.assertEqual(callback_health[0]["state"], "stopping")
            self.assertIsNotNone(adapter._redemption_reconcile_thread)
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["next_run_at"])

    def test_reconciliation_health_remains_stopping_during_inflight_shutdown(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            entered = threading.Event()
            release = threading.Event()

            def reconcile():
                entered.set()
                self.assertTrue(release.wait(2), "reconciliation was not released")
                return {"checked": 0, "reconciled": 0, "unchanged": 0,
                        "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0}

            adapter.reconcile_reward_redemptions = reconcile
            adapter._start_redemption_reconciliation()
            self.assertTrue(entered.wait(2), "startup reconciliation did not begin")
            stopper = threading.Thread(target=adapter._stop_redemption_reconciliation)
            stopper.start()
            for _ in range(100):
                if adapter.redemption_reconciliation_health()["state"] == "stopping":
                    break
                time.sleep(0.01)
            self.assertEqual(adapter.redemption_reconciliation_health()["state"], "stopping")
            self.assertIsNone(adapter.redemption_reconciliation_health()["next_run_at"])
            release.set()
            stopper.join(2)
            self.assertFalse(stopper.is_alive())
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["next_run_at"])

    def test_reconciliation_worker_rejects_dict_subclass_results(self):
        class HostileDict(dict):
            def get(self, *_args, **_kwargs):
                raise AssertionError("untrusted dict subclass method invoked")

        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: HostileDict(
                reason="completed", recovered=0,
            )
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: HostileDict(checked=1)
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["last_result"]["overflow_recovery"], {
                "reason": "invalid_recovery_result",
            })
            self.assertEqual(health["last_result"]["checked"], "invalid_reconciliation_result")
            self.assertIn("overflow_recovery", health["last_result"]["recovery_issues"])
            self.assertIn("helix_reconciliation", health["last_result"]["recovery_issues"])
            self.assertEqual(health["state"], "degraded")
            self.assertEqual(health["consecutive_failures"], 1)

    def test_reconciliation_worker_rejects_hostile_recovery_reason_subclasses(self):
        class HostileString(str):
            def __hash__(self):
                raise AssertionError("untrusted reason hash invoked")

            def __eq__(self, _other):
                raise AssertionError("untrusted reason comparison invoked")

        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": HostileString("completed"), "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": HostileString("completed"), "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {
                "checked": 0, "reconciled": 0, "unchanged": 0,
                "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0,
            }
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertEqual(
                health["last_result"]["recovery_issues"],
                ["overflow_recovery", "pending_delivery_recovery"],
            )

    def test_reconciliation_stop_during_helix_exception_discards_failure(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            entered_helix = threading.Event()
            release_helix = threading.Event()
            observer_called = threading.Event()
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "checked": 0, "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }

            def blocked_helix_scan():
                entered_helix.set()
                release_helix.wait(2)
                raise RuntimeError("request cancelled during shutdown")

            adapter.reconcile_reward_redemptions = blocked_helix_scan
            adapter.on_status = lambda *_args: observer_called.set()
            adapter._start_redemption_reconciliation()
            self.assertTrue(entered_helix.wait(2))
            stop_thread = threading.Thread(target=adapter._stop_redemption_reconciliation)
            stop_thread.start()
            deadline = time.monotonic() + 2
            while not adapter._redemption_reconcile_stop.is_set() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            release_helix.set()
            stop_thread.join(2)
            self.assertFalse(stop_thread.is_alive())
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["runs_completed"], 0)
            self.assertIsNone(health["last_result"])
            self.assertEqual(health["state"], "stopped")
            self.assertFalse(observer_called.is_set())

    def test_reconciliation_worker_does_not_enter_syncing_after_stop(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            entered_wait = threading.Event()
            release_wait = threading.Event()
            original_wait = adapter._redemption_reconcile_stop.wait

            def coordinated_wait(timeout=None):
                entered_wait.set()
                release_wait.wait(2)
                return original_wait(timeout=0)

            adapter._redemption_reconcile_stop.wait = coordinated_wait
            adapter.recover_overflowed_reward_redemptions = lambda: self.fail(
                "recovery must not start after shutdown"
            )
            adapter._start_redemption_reconciliation()
            self.assertTrue(entered_wait.wait(2))
            stop_thread = threading.Thread(target=adapter._stop_redemption_reconciliation)
            stop_thread.start()
            deadline = time.monotonic() + 2
            while not adapter._redemption_reconcile_stop.is_set() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            release_wait.set()
            stop_thread.join(2)
            self.assertFalse(stop_thread.is_alive())
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["last_run"])
            self.assertEqual(health["runs_completed"], 0)

    def test_reconciliation_stop_during_helix_scan_discards_cycle_result(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            entered_helix = threading.Event()
            release_helix = threading.Event()
            observer_called = threading.Event()
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "checked": 0, "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }

            def blocked_helix_scan():
                entered_helix.set()
                release_helix.wait(2)
                return {"checked": 1}

            adapter.reconcile_reward_redemptions = blocked_helix_scan
            adapter.on_status = lambda *_args: observer_called.set()
            adapter._start_redemption_reconciliation()
            self.assertTrue(entered_helix.wait(2))
            stop_thread = threading.Thread(target=adapter._stop_redemption_reconciliation)
            stop_thread.start()
            deadline = time.monotonic() + 2
            while not adapter._redemption_reconcile_stop.is_set() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            release_helix.set()
            stop_thread.join(2)
            self.assertFalse(stop_thread.is_alive())
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["runs_completed"], 0)
            self.assertIsNone(health["last_result"])
            self.assertEqual(health["state"], "stopped")
            self.assertFalse(observer_called.is_set())

    def test_reconciliation_status_observer_cannot_mutate_health_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            observed = threading.Event()

            def mutate_status(_status, payload):
                payload["overflow_recovery"]["reason"] = "observer-corrupted"
                payload["recovery_issues"].append("observer-corrupted")
                observed.set()

            adapter.on_status = mutate_status
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 1,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {"checked": 1}
            adapter._start_redemption_reconciliation()
            self.assertTrue(observed.wait(2), "reconciliation status was not published")
            health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(
                health["last_result"]["overflow_recovery"]["reason"], "completed",
            )
            self.assertNotIn("observer-corrupted", health["last_result"]["recovery_issues"])

    def test_reconciliation_worker_requires_complete_summary_counters(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {}
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertEqual(
                health["last_result"]["result"], "invalid_reconciliation_result",
            )
            self.assertTrue(health["last_result"]["invalid_summary"])

    def test_reconciliation_worker_requires_recovery_summary_counters(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed",
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {"checked": 0}
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertTrue(
                health["last_result"]["overflow_recovery"]["invalid_summary"]
            )
            self.assertIn("overflow_recovery", health["last_result"]["recovery_issues"])

    def test_reconciliation_worker_degrades_on_malformed_helix_counters(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {
                "checked": True, "reconciled": 0,
            }
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertEqual(
                health["last_result"]["result"], "invalid_reconciliation_result",
            )
            self.assertTrue(health["last_result"]["invalid_summary"])
            self.assertIn("helix_reconciliation", health["last_result"]["recovery_issues"])

    def test_reconciliation_worker_rejects_partial_reasons_without_partial_flag(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 0,
                "partial": False, "partial_reasons": ["history_window_limited"],
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {"checked": 0}
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertTrue(
                health["last_result"]["overflow_recovery"]["invalid_summary"]
            )
            self.assertIn("overflow_recovery", health["last_result"]["recovery_issues"])

    def test_reconciliation_worker_degrades_on_malformed_overflow_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 1, "partial": "false",
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {"checked": 1}
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            self.assertEqual(health["state"], "degraded")
            self.assertIn("overflow_recovery", health["last_result"]["recovery_issues"])
            self.assertTrue(
                health["last_result"]["overflow_recovery"]["invalid_summary"]
            )

    def test_reconciliation_worker_sanitizes_exact_dict_result_fields(self):
        class HostileValue:
            def __repr__(self):
                raise AssertionError("untrusted value repr invoked")

        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 60
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "recovered": 2, "unexpected": HostileValue(),
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 1,
                "unexpected": HostileValue(),
            }
            adapter.reconcile_reward_redemptions = lambda: {
                "checked": 3, "reconciled": 2, "unexpected": HostileValue(),
            }
            adapter._start_redemption_reconciliation()
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["runs_completed"] < 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            adapter._stop_redemption_reconciliation()
            result = health["last_result"]
            self.assertEqual(result["checked"], 3)
            self.assertEqual(result["reconciled"], 2)
            self.assertEqual(result["overflow_recovery"]["recovered"], 2)
            self.assertEqual(result["pending_delivery_recovery"]["retried"], 1)
            self.assertNotIn("unexpected", result)
            self.assertEqual(health["state"], "healthy")

    def test_reconciliation_worker_exponentially_backs_off_after_failures(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 30
            failed = threading.Event()
            def reconcile():
                failed.set()
                raise RuntimeError("temporary Helix failure")
            adapter.reconcile_reward_redemptions = reconcile
            adapter._start_redemption_reconciliation()
            self.assertTrue(failed.wait(2), "startup reconciliation did not fail")
            deadline = time.monotonic() + 2
            health = adapter.redemption_reconciliation_health()
            while health["consecutive_failures"] != 1 and time.monotonic() < deadline:
                time.sleep(0.01)
                health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "degraded")
            self.assertEqual(health["consecutive_failures"], 1)
            scheduled = datetime.fromisoformat(health["next_run_at"])
            remaining = (scheduled - datetime.now().astimezone()).total_seconds()
            self.assertGreater(remaining, 25)
            self.assertLessEqual(remaining, 30)
            adapter._stop_redemption_reconciliation()

    def test_reconciliation_worker_resets_backoff_after_success(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_interval = 0.05
            attempts = []
            recovered = threading.Event()
            def reconcile():
                attempts.append(None)
                if len(attempts) == 1:
                    raise RuntimeError("temporary Helix failure")
                recovered.set()
                return {"checked": 0, "reconciled": 0, "unchanged": 0,
                        "stale_ignored": 0, "not_in_status_filter": 0, "missing": 0}
            adapter.reconcile_reward_redemptions = reconcile
            adapter._start_redemption_reconciliation()
            self.assertTrue(recovered.wait(2), "reconciliation did not recover")
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "healthy")
            self.assertEqual(health["consecutive_failures"], 0)
            scheduled = datetime.fromisoformat(health["next_run_at"])
            remaining = (scheduled - datetime.now().astimezone()).total_seconds()
            self.assertGreater(remaining, 0)
            self.assertLessEqual(remaining, 0.05)
            adapter._stop_redemption_reconciliation()

    def test_reconciliation_health_tracks_schedule_and_failure_streak(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopped")
            self.assertIsNone(health["next_run_at"])
            self.assertEqual(health["runs_completed"], 0)
            self.assertEqual(health["consecutive_failures"], 0)
            with adapter._redemption_reconcile_lock:
                adapter._redemption_reconcile_health.update(
                    state="degraded", last_run="2026-12-26T14:30:00+01:00",
                    next_run_at="2026-12-26T14:35:00+01:00",
                    runs_completed=4, consecutive_failures=2,
                    last_result={"error": "RuntimeError"},
                )
            snapshot = adapter.redemption_reconciliation_health()
            self.assertEqual(snapshot["runs_completed"], 4)
            self.assertEqual(snapshot["consecutive_failures"], 2)
            self.assertEqual(snapshot["next_run_at"], "2026-12-26T14:35:00+01:00")

    def test_redemption_reconciliation_health_returns_deep_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with adapter._redemption_reconcile_lock:
                adapter._redemption_reconcile_health["last_result"] = {
                    "recovery_issues": ["pending_delivery_recovery"],
                    "pending_delivery_recovery": {"pending": 2, "retried": 1},
                }

            snapshot = adapter.redemption_reconciliation_health()
            snapshot["last_result"]["recovery_issues"].clear()
            snapshot["last_result"]["pending_delivery_recovery"]["pending"] = 0

            stored = adapter.redemption_reconciliation_health()
            self.assertEqual(stored["last_result"]["recovery_issues"], [
                "pending_delivery_recovery",
            ])
            self.assertEqual(
                stored["last_result"]["pending_delivery_recovery"]["pending"], 2,
            )

    def test_new_redemption_is_tracked_before_callback_for_reconciliation(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-add-1",
                data={"redemption_id": "redemption-1", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            adapter._receive_normalized_event(event)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")
            self.assertEqual(received, [event])
            adapter._receive_normalized_event(event)
            self.assertEqual(received, [event])

    def test_invalid_redemption_lifecycle_is_rejected_before_runtime_admission(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            invalid_events = [
                NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.reward_redemption",
                    channel_id="123", account_id="123", actor_id="viewer-1",
                    occurred_at="2026-12-26T12:00:00Z", delivery_id="invalid-create",
                    data={"redemption_id": "redemption-invalid", "status": "fulfilled",
                          "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        ),
                NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.reward_redemption_update",
                    channel_id="123", account_id="123", actor_id="viewer-1",
                    occurred_at="2026-12-26T12:00:00Z", delivery_id="invalid-update",
                    data={"redemption_id": "redemption-invalid", "status": "unfulfilled",
                          "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        ),
            ]
            for event in invalid_events:
                with self.subTest(event_type=event.event_type):
                    with self.assertRaises(ValueError):
                        adapter._receive_normalized_event(event)
            self.assertEqual(received, [])
            self.assertFalse(adapter._redemption_status_store.has_delivery("invalid-create"))
            self.assertFalse(adapter._redemption_status_store.has_delivery("invalid-update"))
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-invalid"))

    def test_redemption_status_update_is_recorded_after_callback_admission(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=lambda event: (
                received.append(event),
                self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-1")),
            ), broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption_update",
                channel_id="123", account_id="123",
                actor_id="viewer-1", occurred_at="2026-12-26T12:00:00Z",
                delivery_id="eventsub-update-1",
                data={
                    "broadcaster_user_id": "123",
                    "redemption_id": "redemption-1",
                    "status": "fulfilled",
                    "reward": {"id": "reward-1", "title": "Bonus", "cost": 100},
                },,
            occurred_at=None,
        )
            adapter._receive_normalized_event(event)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "fulfilled")
            self.assertEqual(received, [event])
            adapter._receive_normalized_event(event)
            self.assertEqual(received, [event])

    def test_redemption_delivery_ledger_preflight_is_read_only(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.record_creation(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="already-seen",
            )
            self.assertTrue(adapter._redemption_status_store.has_delivery("already-seen"))
            self.assertFalse(adapter._redemption_status_store.has_delivery("not-seen"))

    def test_failed_runtime_admission_does_not_consume_redemption_delivery(self):
        with tempfile.TemporaryDirectory() as root:
            attempts = []
            def reject_once(event):
                attempts.append(event)
                if len(attempts) == 1:
                    raise RuntimeError("dispatch queue unavailable")
            adapter = self.make_adapter(root, callback=reject_once, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-add-retry",
                data={"redemption_id": "redemption-retry", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            with self.assertRaisesRegex(RuntimeError, "dispatch queue unavailable"):
                adapter._receive_normalized_event(event)
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-retry"))
            adapter._receive_normalized_event(event)
            self.assertEqual(len(attempts), 2)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-retry")["status"], "unfulfilled")
            adapter._receive_normalized_event(event)
            self.assertEqual(len(attempts), 2)

    def test_false_runtime_admission_does_not_consume_redemption_delivery(self):
        with tempfile.TemporaryDirectory() as root:
            attempts = []
            def reject_once(event):
                attempts.append(event)
                return len(attempts) > 1
            adapter = self.make_adapter(root, callback=reject_once, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-false-retry",
                data={"redemption_id": "redemption-false-retry", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(adapter._receive_normalized_event(event), False)
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-false-retry"))
            self.assertFalse(adapter._redemption_status_store.has_delivery("eventsub-false-retry"))
            self.assertNotIn("eventsub-false-retry", adapter._pending_redemption_deliveries)
            adapter._receive_normalized_event(event)
            self.assertEqual(len(attempts), 2)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-false-retry")["status"], "unfulfilled")

    def test_explicit_admission_outcomes_preserve_redemption_commit_boundary(self):
        from provider_contracts import EventAdmissionOutcome
        with tempfile.TemporaryDirectory() as root:
            outcomes = [EventAdmissionOutcome.RETRY, EventAdmissionOutcome.ACCEPTED]
            attempts = []
            def callback(event):
                attempts.append(event)
                return outcomes.pop(0)
            adapter = self.make_adapter(root, callback=callback, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-explicit-retry",
                data={"redemption_id": "redemption-explicit-retry", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(
                adapter._receive_normalized_event(event), EventAdmissionOutcome.RETRY,
            )
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-explicit-retry"))
            self.assertFalse(adapter._redemption_status_store.has_delivery("eventsub-explicit-retry"))
            self.assertNotIn("eventsub-explicit-retry", adapter._pending_redemption_deliveries)
            self.assertIsNone(adapter._receive_normalized_event(event))
            self.assertEqual(len(attempts), 2)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-explicit-retry")["status"], "unfulfilled")

    def test_terminal_admission_rejection_does_not_commit_redemption_status(self):
        from provider_contracts import EventAdmissionOutcome
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(
                root, callback=lambda _event: EventAdmissionOutcome.REJECTED,
                broadcaster_user_id="123",
            )
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-terminal-reject",
                data={"redemption_id": "redemption-terminal-reject", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(
                adapter._receive_normalized_event(event), EventAdmissionOutcome.REJECTED,
            )
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-terminal-reject"))
            self.assertFalse(adapter._redemption_status_store.has_delivery("eventsub-terminal-reject"))
            self.assertNotIn("eventsub-terminal-reject", adapter._pending_redemption_deliveries)

    def test_false_runtime_admission_does_not_persist_redemption_status_update(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(
                root, callback=lambda event: False, broadcaster_user_id="123",
            )
            adapter._redemption_status_store.record_creation(
                broadcaster_id="123", redemption_id="status-retry",
                reward_id="456", status="unfulfilled", delivery_id="prior-create",
            )
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption_update",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:01:00Z", delivery_id="eventsub-status-retry",
                data={"redemption_id": "status-retry", "status": "fulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(adapter._receive_normalized_event(event), False)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "status-retry")["status"], "unfulfilled")
            self.assertFalse(adapter._redemption_status_store.has_delivery("eventsub-status-retry"))
            self.assertNotIn("eventsub-status-retry", adapter._pending_redemption_deliveries)

    def test_adapter_identity_mismatch_is_a_terminal_admission_rejection(self):
        from provider_contracts import EventAdmissionOutcome
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.message",
                channel_id="123", account_id="different-account", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-wrong-account",
                data={"broadcaster_user_id": "123", "message": "hello", "user_id": "viewer-1"},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(
                adapter._receive_normalized_event(event), EventAdmissionOutcome.REJECTED,
            )
            self.assertEqual(received, [])

    def test_false_runtime_admission_propagates_chat_rejection_for_retry(self):
        with tempfile.TemporaryDirectory() as root:
            attempts = []
            def reject_once(event):
                attempts.append(event)
                return len(attempts) > 1
            adapter = self.make_adapter(root, callback=reject_once, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.message",
                channel_id="123", account_id="123", actor_id="456",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-chat-retry",
                data={"broadcaster_user_id": "123", "message": "hello", "user_id": "456"},,
            actor_id=None, delivery_id=None,
        )
            self.assertIs(adapter._receive_normalized_event(event), False)
            self.assertIsNone(adapter._receive_normalized_event(event))
            self.assertEqual(len(attempts), 2)

    def test_runtime_health_exposes_sanitized_optional_worker_failures(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "retry_scheduler": {"metrics": {
                    "optional_worker_errors": 4,
                    "last_optional_worker_error": "RuntimeError",
                    "secret": "must-not-leak",
                }},
            }
            health = adapter.runtime_health()
            self.assertEqual(health["subscription_recovery_worker"], {
                "errors": 4, "last_error": "RuntimeError",
            })
            adapter._websocket.diagnostics.return_value["retry_scheduler"]["metrics"].update({
                "optional_worker_errors": True,
                "last_optional_worker_error": "/private/token=secret",
            })
            self.assertEqual(adapter.runtime_health()["subscription_recovery_worker"], {
                "errors": 0, "last_error": "",
            })

    def test_runtime_health_exposes_bounded_subscription_revocation_summary(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            adapter.diagnostics = lambda: {
                "subscription_revocations": [
                    {"family": "channel.follow", "type": "channel.follow", "status": "authorization_revoked",
                     "subscription_id": "private-id", "token": "must-not-leak"},
                    {"family": "channel.subscribe", "type": "channel.subscribe", "status": "user_removed",
                     "subscription_id": "private-id-2"},
                ]
            }
            adapter._websocket.diagnostics.return_value.update({
                "optional_recovery_history": [{
                    "family": "channel.follow", "event_type": "channel.follow",
                    "result": "recovered", "recorded_at": 1767000000.25,
                    "duration_ms": 125.5,
                }],
            })
            revocations = adapter.runtime_health()["subscription_revocations"]
            self.assertEqual(len(revocations), 2)
            self.assertEqual(revocations[0], {
                "family": "channel.follow", "type": "channel.follow",
                "status": "authorization_revoked",
                "resolved": False, "resolved_at": None,
                "recovery_action": "reauthorize_account",
                "retry": {
                    "status": "idle", "attempts": 0,
                    "last": {"outcome": "recovered", "at": 1767000000.25, "duration_ms": 125.5},
                },
            })
            self.assertNotIn("private-id", str(revocations))
            self.assertNotIn("must-not-leak", str(revocations))

    def test_runtime_health_reports_sanitized_chat_delivery_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            adapter._chat_sender.cooldown_health = lambda: {
                "active": True, "remaining_seconds": 17.4, "account_id": "must-not-leak",
            }
            health = adapter.runtime_health()["chat_delivery_cooldown"]
            self.assertEqual(health, {"active": True, "remaining_seconds": 17.4})
            adapter._chat_sender.cooldown_health = lambda: {
                "active": True, "remaining_seconds": 10 ** 1000,
            }
            health = adapter.runtime_health()["chat_delivery_cooldown"]
            self.assertEqual(health, {"active": False, "remaining_seconds": 0.0})
            adapter._chat_sender.cooldown_health = lambda: {"active": True, "remaining_seconds": None}
            self.assertEqual(adapter.runtime_health()["chat_delivery_cooldown"],
                             {"active": False, "remaining_seconds": 0.0})
            adapter._chat_sender.cooldown_health = lambda: {}
            self.assertEqual(adapter.runtime_health()["chat_delivery_cooldown"],
                             {"active": False, "remaining_seconds": 0.0})

    def test_runtime_health_includes_redemption_delivery_recovery(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            recovery = adapter.runtime_health()["redemption_delivery_recovery"]
            self.assertEqual(recovery["pending"], 0)
            self.assertEqual(recovery["failed"], 0)
            self.assertIn("last_attempt_at", recovery)

    def test_redemption_recovery_health_exposes_failures_and_manual_retry(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            store = adapter._redemption_status_store
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="conflict-redemption",
                reward_id="789", status="fulfilled", delivery_id="conflicting-pending",
            )
            store.record_creation(
                broadcaster_id="123", redemption_id="conflict-redemption",
                reward_id="456", status="unfulfilled", delivery_id="existing-delivery",
            )
            adapter._recover_pending_redemption_deliveries()
            health = adapter.redemption_delivery_recovery_health()
            self.assertEqual(health["pending"], 1)
            self.assertEqual(health["failed"], 1)
            self.assertEqual(health["failure_types"], {"ValueError": 1})
            self.assertEqual(health["last_error"], "ValueError")
            self.assertNotIn("conflicting-pending", str(health))
            store.clear_pending_delivery("conflicting-pending")
            retry = adapter.retry_pending_redemption_recovery()
            self.assertEqual(retry["pending"], 0)
            self.assertEqual(retry["failed"], 0)
            self.assertIsNone(retry["last_error"])
            self.assertIsNotNone(retry["last_attempt_at"])

    def test_in_memory_redemption_admission_is_retried_after_ledger_write_failure(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(
                root, callback=received.append, broadcaster_user_id="123",
            )
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-29T10:00:00Z",
                delivery_id="eventsub-ledger-write-retry",
                data={"redemption_id": "ledger-write-retry", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None,
        )
            store = adapter._redemption_status_store
            original_stage = store.stage_pending_delivery
            attempts = []

            def fail_once_then_stage(**kwargs):
                attempts.append(1)
                if len(attempts) == 1:
                    raise OSError("simulated durable write failure")
                return original_stage(**kwargs)

            with patch.object(store, "stage_pending_delivery", side_effect=fail_once_then_stage):
                with self.assertRaisesRegex(OSError, "simulated durable write failure"):
                    adapter._receive_normalized_event(event)
                self.assertEqual(received, [event])
                self.assertIn(event.delivery_id, adapter._pending_redemption_deliveries)
                # The operator-facing health snapshot must include retained
                # in-memory admissions even before a durable journal entry exists.
                self.assertEqual(adapter.redemption_delivery_recovery_health()["pending"], 1)

                # EventSub checkpoints callback exceptions as ambiguous terminal
                # outcomes; local reconciliation must finish persistence without
                # invoking the runtime admission callback a second time.
                adapter._recover_pending_redemption_deliveries()

            self.assertEqual(received, [event])
            self.assertEqual(len(attempts), 2)
            self.assertEqual(store.get("123", "ledger-write-retry")["status"], "unfulfilled")
            self.assertTrue(store.has_delivery(event.delivery_id))
            self.assertNotIn(event.delivery_id, adapter._pending_redemption_deliveries)

    def test_redemption_recovery_does_not_double_count_journal_commit_failure(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(
                root, callback=lambda _event: None, broadcaster_user_id="123",
            )
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-29T10:00:00Z",
                delivery_id="journal-commit-failure",
                data={"redemption_id": "commit-failure-redemption",
                      "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None,
        )
            store = adapter._redemption_status_store
            attempts = []

            def fail_commit(**kwargs):
                attempts.append(1)
                raise OSError("simulated commit failure")

            with patch.object(store, "commit_pending_delivery", side_effect=fail_commit):
                with self.assertRaisesRegex(OSError, "simulated commit failure"):
                    adapter._receive_normalized_event(event)
                health = adapter.retry_pending_redemption_recovery()
            self.assertEqual(len(attempts), 2)
            self.assertEqual(health["pending"], 1)
            self.assertEqual(health["failed"], 1)
            self.assertEqual(health["failure_types"], {"OSError": 1})
            self.assertIn(event.delivery_id, adapter._pending_redemption_deliveries)
            self.assertEqual(len(store.pending_deliveries()), 1)

    def test_redemption_recovery_health_counts_overlapping_memory_and_journal_once(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-29T10:00:00Z",
                delivery_id="overlapping-recovery-id",
                data={"redemption_id": "overlap-redemption", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None,
        )
            adapter._redemption_status_store.stage_pending_delivery(
                kind="creation", broadcaster_id="123",
                redemption_id="overlap-redemption", reward_id="456",
                status="unfulfilled", delivery_id=event.delivery_id,
                updated_at=event.occurred_at,
            )
            adapter._pending_redemption_deliveries[event.delivery_id] = event
            self.assertEqual(adapter.redemption_delivery_recovery_health()["pending"], 1)
            health = adapter.retry_pending_redemption_recovery()
            self.assertEqual(health["pending"], 0)
            self.assertEqual(health["failed"], 0)

    def test_redemption_recovery_health_counts_successful_journal_replay(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            store = adapter._redemption_status_store
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123", redemption_id="recovered-redemption",
                reward_id="456", status="unfulfilled",
                delivery_id="recovered-delivery",
                updated_at="2026-12-29T10:00:00Z",
            )
            recovered = adapter._recover_pending_redemption_deliveries()
            health = adapter.redemption_delivery_recovery_health()
            self.assertEqual(recovered, 1)
            self.assertEqual(health["recovered"], 1)
            self.assertEqual(health["failed"], 0)
            self.assertEqual(health["pending"], 0)
            self.assertEqual(
                store.get("123", "recovered-redemption")["status"], "unfulfilled",
            )

    def test_redemption_recovery_health_is_a_detached_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            snapshot = adapter.redemption_delivery_recovery_health()
            snapshot["failure_types"]["FakeError"] = 10
            self.assertNotIn("FakeError", adapter.redemption_delivery_recovery_health()["failure_types"])

    def test_pending_redemption_journal_recovers_after_adapter_restart(self):
        with tempfile.TemporaryDirectory() as root:
            first_received = []
            adapter = self.make_adapter(root, callback=first_received.append, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="restart-pending",
                data={"redemption_id": "restart-redemption", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            def fail(**kwargs):
                raise OSError("simulated process interruption")
            adapter._redemption_status_store.commit_pending_delivery = lambda delivery_id: fail()
            with self.assertRaisesRegex(OSError, "simulated process interruption"):
                adapter._receive_normalized_event(event)
            self.assertEqual(first_received, [event])
            self.assertEqual(len(adapter._redemption_status_store.pending_deliveries()), 1)

            second_received = []
            restarted = self.make_adapter(root, callback=second_received.append, broadcaster_user_id="123")
            self.assertEqual(second_received, [])
            self.assertEqual(restarted._redemption_status_store.pending_deliveries(), {})
            self.assertEqual(restarted._redemption_status_store.get(
                "123", "restart-redemption")["status"], "unfulfilled")
            restarted._receive_normalized_event(event)
            self.assertEqual(second_received, [])

    def test_startup_recovery_skips_conflicting_pending_delivery_and_continues(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")
            store = adapter._redemption_status_store
            store.record_creation(
                broadcaster_id="123", redemption_id="conflict-redemption",
                reward_id="456", status="unfulfilled",
                delivery_id="existing-delivery",
            )
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123",
                redemption_id="conflict-redemption", reward_id="789",
                status="fulfilled", delivery_id="conflicting-pending",
            )
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123",
                redemption_id="recoverable-redemption", reward_id="456",
                status="unfulfilled", delivery_id="recoverable-pending",
            )

            restarted = self.make_adapter(root, callback=lambda _event: None, broadcaster_user_id="123")

            self.assertEqual(
                restarted._redemption_status_store.get("123", "recoverable-redemption")["status"],
                "unfulfilled",
            )
            self.assertIn("conflicting-pending", restarted._redemption_status_store.pending_deliveries())
            self.assertNotIn("recoverable-pending", restarted._redemption_status_store.pending_deliveries())

    def test_redemption_ledger_write_retry_does_not_enqueue_event_twice(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-26T12:00:00Z", delivery_id="eventsub-ledger-retry",
                data={"redemption_id": "redemption-ledger-retry", "status": "unfulfilled",
                      "reward": {"id": "456", "title": "Bonus", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
            record = adapter._redemption_status_store.commit_pending_delivery
            attempts = []
            def fail_once(delivery_id):
                attempts.append(delivery_id)
                if len(attempts) == 1:
                    raise OSError("ledger temporarily unavailable")
                return record(delivery_id)
            adapter._redemption_status_store.commit_pending_delivery = fail_once

            with self.assertRaisesRegex(OSError, "ledger temporarily unavailable"):
                adapter._receive_normalized_event(event)
            self.assertEqual(received, [event])
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-ledger-retry"))
            self.assertIn("eventsub-ledger-retry", adapter._pending_redemption_deliveries)

            # A duplicate EventSub delivery completes only the failed ledger
            # write. It must not send the already-admitted event to runtime again.
            retry_with_changed_body = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="attacker",
                occurred_at="2026-12-26T12:00:01Z", delivery_id="eventsub-ledger-retry",
                data={"redemption_id": "different-redemption", "status": "unfulfilled",
                      "reward": {"id": "999", "title": "Altered", "cost": 1}},,
            actor_id=None, delivery_id=None,
        )
            adapter._receive_normalized_event(retry_with_changed_body)
            self.assertEqual(received, [event])
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-ledger-retry")["reward_id"], "456")
            self.assertIsNone(adapter._redemption_status_store.get("123", "different-redemption"))
            self.assertNotIn("eventsub-ledger-retry", adapter._pending_redemption_deliveries)
            adapter._receive_normalized_event(event)
            self.assertEqual(received, [event])

    def test_reconciliation_skips_oauth_when_no_unfulfilled_redemptions_exist(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_reconcile_item_cursors["stale-reward"] = 9
            with patch.object(adapter, "_broadcaster_access_token") as token, \
                    patch("twitch_provider_adapter.requests.get") as request:
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result, {
                "checked": 0, "reconciled": 0, "refreshed": 0, "unchanged": 0,
                "stale_ignored": 0, "unordered": 0,
                "not_in_status_filter": 0, "missing": 0,
            })
            token.assert_not_called()
            request.assert_not_called()
            self.assertEqual(adapter._redemption_reconcile_item_cursors, {})

    def test_reconciliation_accepts_read_only_redemption_grant(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="read-only-redemption",
                reward_id="456", status="unfulfilled", delivery_id="read-only-seed",
            )
            class ReadOnlyBroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = ReadOnlyBroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "read-only-redemption", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result["reconciled"], 1)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "read-only-redemption")["status"], "fulfilled")

    def test_reward_selection_rotates_across_restart(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            for redemption_id, reward_id in (("reward-a", "456"), ("reward-b", "789")):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id=reward_id, status="unfulfilled",
                    delivery_id="seed-" + redemption_id,
                )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            seen_rewards = []
            def get_response(*args, **kwargs):
                params = kwargs["params"]
                reward_id = next(value for key, value in params if key == "reward_id")
                seen_rewards.append(reward_id)
                redemption_id = next(value for key, value in params if key == "id")
                response = Mock()
                response.status_code = 200
                response.iter_content.return_value = [json.dumps({"data": [{
                    "id": redemption_id, "status": "UNFULFILLED",
                    "reward": {"id": reward_id},
                }]}).encode()]
                return response
            with patch("twitch_provider_adapter.requests.get", side_effect=get_response):
                adapter.reconcile_reward_redemptions(batch_size=1)
            restarted = self.make_adapter(root, broadcaster_user_id="123")
            restarted.broadcaster_oauth = BroadcasterOAuth()
            with patch("twitch_provider_adapter.requests.get", side_effect=get_response):
                restarted.reconcile_reward_redemptions(batch_size=1)
            self.assertEqual(seen_rewards, ["456", "789"])
            self.assertEqual(
                restarted._redemption_status_store.reconciliation_last_reward_id(), "789",
            )

    def test_successful_reconciliation_rotates_backlog_slice_after_restart(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            for redemption_id in ("rotate-a", "rotate-b", "rotate-c"):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="seed-" + redemption_id,
                )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            seen_batches = []
            def get_response(*args, **kwargs):
                ids = [value for key, value in kwargs["params"] if key == "id"]
                seen_batches.append(ids)
                response = Mock()
                response.status_code = 200
                response.iter_content.return_value = [json.dumps({"data": [
                    {"id": item, "status": "UNFULFILLED", "reward": {"id": "456"}}
                    for item in ids
                ]}).encode()]
                return response
            with patch("twitch_provider_adapter.requests.get", side_effect=get_response):
                adapter.reconcile_reward_redemptions(batch_size=2)
            restarted = self.make_adapter(root, broadcaster_user_id="123")
            restarted.broadcaster_oauth = BroadcasterOAuth()
            with patch("twitch_provider_adapter.requests.get", side_effect=get_response):
                restarted.reconcile_reward_redemptions(batch_size=2)
            self.assertEqual(seen_batches, [
                ["rotate-a", "rotate-b"], ["rotate-c", "rotate-a"],
            ])
            self.assertEqual(restarted._redemption_status_store.reconciliation_cursor("456"), 1)

    def test_failed_reconciliation_batch_resumes_after_adapter_restart(self):
        import json
        import requests
        with tempfile.TemporaryDirectory() as root:
            first = self.make_adapter(root, broadcaster_user_id="123")
            first._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="retry-redemption",
                reward_id="456", status="unfulfilled", delivery_id="retry-seed",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            first.broadcaster_oauth = BroadcasterOAuth()
            with patch("twitch_provider_adapter.requests.get",
                       side_effect=requests.Timeout()):
                with self.assertRaisesRegex(RuntimeError, "timed out"):
                    first.reconcile_reward_redemptions()
            checkpoint = first._redemption_status_store.reconciliation_checkpoint()
            self.assertEqual(checkpoint, {
                "reward_id": "456", "redemption_ids": ["retry-redemption"],
            })

            restarted = self.make_adapter(root, broadcaster_user_id="123")
            restarted.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "retry-redemption", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response) as request:
                result = restarted.reconcile_reward_redemptions()
            self.assertEqual(result["reconciled"], 1)
            self.assertEqual(request.call_args.kwargs["params"][-1],
                             ("id", "retry-redemption"))
            self.assertIsNone(restarted._redemption_status_store.reconciliation_checkpoint())
            self.assertEqual(restarted._redemption_status_store.get(
                "123", "retry-redemption")["status"], "fulfilled")

    def test_checkpoint_clear_failure_replays_applied_batch_idempotently(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="clear-retry",
                reward_id="456", status="unfulfilled", delivery_id="clear-seed",
            )

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "clear-retry", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with patch.object(adapter._redemption_status_store,
                                   "clear_reconciliation_checkpoint",
                                   side_effect=OSError("checkpoint clear failed")):
                    with self.assertRaisesRegex(OSError, "checkpoint clear failed"):
                        adapter.reconcile_reward_redemptions()

            self.assertEqual(adapter._redemption_status_store.get(
                "123", "clear-retry")["status"], "fulfilled")
            self.assertEqual(adapter._redemption_status_store.reconciliation_checkpoint(), {
                "reward_id": "456", "redemption_ids": ["clear-retry"],
            })

            replay = Mock()
            replay.status_code = 200
            replay.iter_content.return_value = [json.dumps({"data": [{
                "id": "clear-retry", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=replay):
                result = adapter.reconcile_reward_redemptions()

            self.assertEqual(result["unchanged"], 1)
            self.assertEqual(result["reconciled"], 0)
            self.assertIsNone(adapter._redemption_status_store.reconciliation_checkpoint())

    def test_malformed_later_record_does_not_partially_apply_helix_page(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            for redemption_id in ("page-first", "page-second"):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="seed-" + redemption_id,
                )
            adapter._redemption_status_store.save_reconciliation_checkpoint(
                reward_id="456", redemption_ids=["page-first", "page-second"],
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [
                {"id": "page-first", "status": "FULFILLED", "reward": {"id": "456"}},
                {"id": "page-second", "status": "FULFILLED", "reward": {"id": "wrong"}},
            ]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaisesRegex(RuntimeError, "mismatched redemption"):
                    adapter.reconcile_reward_redemptions()
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "page-first")["status"], "unfulfilled")
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "page-second")["status"], "unfulfilled")
            self.assertEqual(adapter._redemption_status_store.reconciliation_checkpoint(), {
                "reward_id": "456", "redemption_ids": ["page-first", "page-second"],
            })

    def test_concurrent_reconciliation_calls_are_serialized(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="concurrent-redemption",
                reward_id="456", status="unfulfilled", delivery_id="concurrent-seed",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            active = 0
            maximum_active = 0
            calls = 0
            guard = threading.Lock()
            def get_response(*args, **kwargs):
                nonlocal active, maximum_active, calls
                with guard:
                    active += 1
                    calls += 1
                    maximum_active = max(maximum_active, active)
                try:
                    time.sleep(0.05)
                    response = Mock()
                    response.status_code = 200
                    response.iter_content.return_value = [json.dumps({"data": [{
                        "id": "concurrent-redemption", "broadcaster_id": "123", "status": "UNFULFILLED",
                        "reward": {"id": "456"},
                    }]}).encode()]
                    return response
                finally:
                    with guard:
                        active -= 1
            results = []
            errors = []
            start = threading.Barrier(3)
            def run():
                try:
                    start.wait()
                    results.append(adapter.reconcile_reward_redemptions())
                except Exception as exc:
                    errors.append(exc)
            with patch("twitch_provider_adapter.requests.get", side_effect=get_response):
                workers = [threading.Thread(target=run) for _ in range(2)]
                for worker in workers:
                    worker.start()
                start.wait()
                for worker in workers:
                    worker.join(timeout=3)
            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(errors, [])
            self.assertEqual(len(results), 2)
            self.assertEqual(calls, 2)
            self.assertEqual(maximum_active, 1)
            self.assertIsNone(adapter._redemption_status_store.reconciliation_checkpoint())

    def test_helix_reconciliation_recovers_missed_redemption_status_update(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
            )

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "redemption-1", "broadcaster_id": "123", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response) as request:
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result, {
                "checked": 1, "reconciled": 1, "refreshed": 0, "unchanged": 0,
                "stale_ignored": 0, "unordered": 0,
                "not_in_status_filter": 0, "missing": 0,
            })
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "fulfilled")
            self.assertEqual(request.call_args.kwargs["params"][-1], ("id", "redemption-1"))
            self.assertNotIn("status", [key for key, _ in request.call_args.kwargs["params"]])
            response.close.assert_called_once()



    def test_helix_reconciliation_reports_ids_omitted_by_default_status_filter(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="filtered-redemption",
                reward_id="456", status="unfulfilled", delivery_id="filtered-seed",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": []}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result["checked"], 0)
            self.assertEqual(result["not_in_status_filter"], 1)
            self.assertEqual(result["missing"], 0)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "filtered-redemption")["status"], "unfulfilled")
            self.assertIsNone(adapter._redemption_status_store.reconciliation_checkpoint())

    def test_helix_reconciliation_counts_records_absent_from_local_ledger(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.save_reconciliation_checkpoint(
                reward_id="456", redemption_ids=["orphaned-ledger-entry"],
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "orphaned-ledger-entry", "broadcaster_id": "123", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result["checked"], 1)
            self.assertEqual(result["missing"], 1)
            self.assertEqual(result["not_in_status_filter"], 0)

    def test_helix_reconciliation_reports_refreshed_and_unordered_watermarks(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="fulfilled", delivery_id="initial",
                updated_at="not-a-timestamp",
            )

            class BroadcasterOAuth:
                def __init__(self):
                    self.bot_id = "123"
                    self.store = Mock()
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "redemption-1", "broadcaster_id": "123", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result["checked"], 1)
            self.assertEqual(result["refreshed"], 1)
            self.assertEqual(result["unordered"], 0)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["updated_at"] != "not-a-timestamp", True)

    def test_eventsub_update_during_helix_request_wins_over_inflight_observation(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
                updated_at="2026-12-26T11:00:00Z",
            )

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "redemption-1", "status": "FULFILLED",
                "reward": {"id": "456"},
            }]}).encode()]

            def helix_response(*args, **kwargs):
                # Simulate EventSub committing a later status while the Helix
                # request is in flight, before the older response is applied.
                adapter._receive_normalized_event(NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.reward_redemption_update",
                    channel_id="123", account_id="123", actor_id="viewer-1",
                    occurred_at="2999-01-01T00:00:00Z",
                    delivery_id="eventsub-newer",
                    data={
                        "broadcaster_user_id": "123",
                        "redemption_id": "redemption-1",
                        "status": "canceled",
                        "reward": {"id": "456", "title": "Bonus", "cost": 100},
                    },,
            actor_id=None,
        ))
                return response

            with patch("twitch_provider_adapter.requests.get", side_effect=helix_response):
                result = adapter.reconcile_reward_redemptions()

            self.assertEqual(result["stale_ignored"], 1)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "canceled")
            self.assertEqual(received[0].delivery_id, "eventsub-newer")
            response.close.assert_called_once()

    def test_concurrent_reconciliation_calls_reserve_distinct_redemption_batches(self):
        import json
        import threading
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for redemption_id in ("redemption-1", "redemption-2"):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="initial-" + redemption_id,
                )

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            first_request_entered = threading.Event()
            release_first_request = threading.Event()
            requested_ids = []
            request_lock = threading.Lock()

            def helix_response(*args, **kwargs):
                redemption_id = next(
                    value for key, value in kwargs["params"] if key == "id"
                )
                with request_lock:
                    requested_ids.append(redemption_id)
                    is_first = len(requested_ids) == 1
                if is_first:
                    first_request_entered.set()
                    if not release_first_request.wait(2):
                        raise AssertionError("first Helix request was not released")
                response = Mock()
                response.status_code = 200
                response.iter_content.return_value = [json.dumps({"data": []}).encode()]
                return response

            outcomes = []
            failures = []
            def reconcile():
                try:
                    outcomes.append(adapter.reconcile_reward_redemptions(batch_size=1))
                except Exception as exc:
                    failures.append(exc)

            with patch("twitch_provider_adapter.requests.get", side_effect=helix_response):
                first = threading.Thread(target=reconcile)
                second = threading.Thread(target=reconcile)
                first.start()
                self.assertTrue(first_request_entered.wait(1))
                second.start()
                second.join(1)
                release_first_request.set()
                first.join(1)

            self.assertFalse(first.is_alive())
            self.assertFalse(second.is_alive())
            self.assertEqual(failures, [])
            self.assertEqual(set(requested_ids), {"redemption-1", "redemption-2"})
            self.assertEqual(len(requested_ids), 2)
            self.assertEqual(len(outcomes), 2)

    def test_reconciliation_cursor_reservation_is_serialized(self):
        import threading
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for redemption_id in ("redemption-1", "redemption-2"):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="initial-" + redemption_id,
                )
            adapter._redemption_reconcile_lock.acquire()
            entered = threading.Event()
            completed = threading.Event()
            def reserve():
                entered.set()
                adapter.reconcile_reward_redemptions(batch_size=1)
                completed.set()
            # Exercise the shared lock boundary directly: another caller
            # cannot advance selection cursors while a reservation is held.
            worker = threading.Thread(target=lambda: (
                entered.set(),
                adapter._redemption_reconcile_lock.acquire(),
                adapter._redemption_reconcile_lock.release(),
                completed.set(),
            ))
            worker.start()
            self.assertTrue(entered.wait(1))
            self.assertFalse(completed.wait(0.05))
            adapter._redemption_reconcile_lock.release()
            worker.join(1)
            self.assertTrue(completed.is_set())

    def test_checkpoint_write_failure_does_not_advance_in_memory_item_cursor(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="cursor-redemption",
                reward_id="456", status="unfulfilled", delivery_id="cursor-seed",
            )

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            with patch.object(adapter._redemption_status_store,
                               "save_reconciliation_checkpoint",
                               side_effect=OSError("disk unavailable")):
                with self.assertRaisesRegex(OSError, "disk unavailable"):
                    adapter.reconcile_reward_redemptions(batch_size=1)

            self.assertEqual(adapter._redemption_reconcile_item_cursors, {})
            self.assertIsNone(adapter._redemption_status_store.reconciliation_checkpoint())

    def test_reconciliation_prunes_item_cursors_for_rewards_without_unfulfilled_records(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="active-redemption",
                reward_id="active-reward", status="unfulfilled",
                delivery_id="active-delivery",
            )
            adapter._redemption_reconcile_item_cursors.update({
                "removed-reward": 17, "active-reward": 3,
            })

            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }

            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": []}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                adapter.reconcile_reward_redemptions(batch_size=1)

            self.assertNotIn("removed-reward", adapter._redemption_reconcile_item_cursors)
            self.assertIn("active-reward", adapter._redemption_reconcile_item_cursors)

    def test_reconciliation_does_not_duplicate_ids_when_tracked_set_is_smaller_than_batch(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": []}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response) as request:
                adapter.reconcile_reward_redemptions(batch_size=50)
            ids = [value for key, value in request.call_args.kwargs["params"] if key == "id"]
            self.assertEqual(ids, ["redemption-1"])
            self.assertEqual(len(ids), len(set(ids)))

    def test_reconciliation_counts_ids_absent_from_helix_response(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": []}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                result = adapter.reconcile_reward_redemptions()
            self.assertEqual(result["not_in_status_filter"], 1)
            # Retained as a compatibility alias for absent IDs.
            self.assertEqual(result["missing"], 1)
            self.assertEqual(result["checked"], 0)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")

    def test_helix_reconciliation_fetches_any_status_for_known_redemption_ids(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for redemption_id in ("redemption-1", "redemption-2"):
                adapter._redemption_status_store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="initial-" + redemption_id,
                )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            def response_with(redemption_id, status):
                response = Mock()
                response.status_code = 200
                response.iter_content.return_value = [json.dumps({"data": [{
                    "id": redemption_id, "broadcaster_id": "123", "status": status,
                    "reward": {"id": "456"},
                }]}).encode()]
                return response
            with patch("twitch_provider_adapter.requests.get",
                       side_effect=[response_with("redemption-1", "FULFILLED"),
                                    response_with("redemption-2", "CANCELED")]) as request:
                adapter.reconcile_reward_redemptions(batch_size=1)
                adapter.reconcile_reward_redemptions(batch_size=1)
            for call in request.call_args_list:
                self.assertNotIn("status", [key for key, _ in call.kwargs["params"]])
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "fulfilled")
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-2")["status"], "canceled")

    def test_helix_reconciliation_rejects_cross_broadcaster_record(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "redemption-1", "broadcaster_id": "999",
                "status": "FULFILLED", "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaisesRegex(RuntimeError, "mismatched redemption identity"):
                    adapter.reconcile_reward_redemptions()
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")
            self.assertIsNotNone(adapter._redemption_status_store.reconciliation_checkpoint())
            response.close.assert_called_once()

    def test_helix_reconciliation_rejects_invalid_status_for_known_redemption_id(self):
        import json
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._redemption_status_store.apply_update(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", status="unfulfilled", delivery_id="initial-delivery",
            )
            class BroadcasterOAuth(FakeOAuth):
                def __init__(self):
                    super().__init__(bot_id="123")
                    self.store.status.return_value = {
                        "connected": True, "user_id": "123",
                        "scopes": ["channel:read:redemptions"],
                    }
            adapter.broadcaster_oauth = BroadcasterOAuth()
            response = Mock()
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"data": [{
                "id": "redemption-1", "broadcaster_id": "123", "status": "PENDING",
                "reward": {"id": "456"},
            }]}).encode()]
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaises(RuntimeError):
                    adapter.reconcile_reward_redemptions()
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")
            response.close.assert_called_once()

    def test_all_event_admissions_are_serialized_by_delivery_lock(self):
        with tempfile.TemporaryDirectory() as root:
            ownership = []
            adapter = None
            def callback(event):
                ownership.append(adapter._event_delivery_lock._is_owned())
            adapter = self.make_adapter(root, callback=callback)
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.stream.online", channel_id="channel-1",
                account_id="channel-1", actor_id=None,
                occurred_at="2026-12-28T12:00:00Z",
                delivery_id="delivery-stream-1", data={},,
            actor_id=None,
        )
            adapter._receive_normalized_event(event)
            self.assertEqual(ownership, [True])

    def test_identity_is_broadcaster_scoped_and_platform_neutral(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            self.assertEqual(adapter.identity, ProviderIdentity("twitch", "twitch", "channel-1"))

    def test_chat_receive_capability_reflects_required_eventsub_subscription(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            capability = lambda: next(
                item for item in adapter.capabilities() if item.name == "chat.receive"
            )
            self.assertEqual(capability().state, "unknown")

            adapter._websocket.required_subscription_status = {
                "status": "enabled", "reason": "",
            }
            self.assertEqual(capability().state, "supported")

            adapter._websocket.required_subscription_status = {
                "status": "unavailable", "reason": "PermissionError",
            }
            unavailable = capability()
            self.assertEqual(unavailable.state, "unsupported")
            self.assertIn("authorization", unavailable.reason.lower())

            adapter._websocket.required_subscription_status = {
                "status": "unexpected-provider-value", "reason": "untrusted",
            }
            self.assertEqual(capability().state, "unknown")


    def test_chat_send_capabilities_require_connected_bot_write_scope(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            capabilities = {item.name: item for item in adapter.capabilities()}
            self.assertEqual(capabilities["chat.send"].state, "supported")
            self.assertEqual(capabilities["chat.reply"].state, "supported")

            adapter.oauth.store.status.return_value = {
                "connected": True, "user_id": "bot-1",
                "scopes": ["user:read:chat"],
            }
            capabilities = {item.name: item for item in adapter.capabilities()}
            self.assertEqual(capabilities["chat.send"].state, "unsupported")
            self.assertIn("user:write:chat", capabilities["chat.send"].reason)

            adapter.oauth.store.status.return_value = {
                "connected": False, "user_id": "bot-1",
                "scopes": ["user:write:chat"],
            }
            self.assertEqual(
                next(item for item in adapter.capabilities() if item.name == "chat.send").state,
                "unsupported",
            )

            adapter.oauth.store.status.side_effect = RuntimeError("secret token store detail")
            unknown = next(item for item in adapter.capabilities() if item.name == "chat.send")
            self.assertEqual(unknown.state, "unknown")
            self.assertNotIn("secret", unknown.reason.lower())


    def test_native_twitch_advertises_verified_chat_reply(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            capabilities = adapter.capabilities()
            reply = next(item for item in capabilities if item.name == "chat.reply")
            self.assertEqual(reply.state, "supported")

    def test_missing_optional_follow_scope_does_not_block_chat_startup(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value["scopes"] = ["user:read:chat", "user:write:chat"]
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket, oauth=oauth)
            adapter.connect()
            self.assertEqual(socket.started, 1)
            self.assertTrue(adapter.is_connected)
            adapter._chat_sender.bind_bot_identity.assert_called_once_with("bot-1")
            adapter.disconnect()

    def test_broadcaster_grant_uses_a_second_websocket_session(self):
        class CapturingWorker:
            instances = []
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.bot_user_id = kwargs["bot_user_id"]
                self.state = "stopped"
                self.started = 0
                self.stopped = 0
                type(self).instances.append(self)
            def start(self, *, on_status=None):
                self.on_status = on_status
                self.started += 1
                self.state = "connected"
            def stop(self):
                self.stopped += 1
                self.state = "stopped"
                return True

        with tempfile.TemporaryDirectory() as root:
            CapturingWorker.instances = []
            bot_oauth = FakeOAuth("bot-1")
            broadcaster_oauth = FakeOAuth("channel-1")
            moderator_oauth = FakeOAuth("channel-1")
            moderator_oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1",
                "scopes": ["moderator:read:moderators", "moderator:manage:automod"],
                "missing_required_scopes": [],
            }
            broadcaster_oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1",
                "scopes": ["channel:read:subscriptions", "channel:read:redemptions",
                           "channel:read:ads", "moderator:read:followers"],
                "missing_required_scopes": [],
            }
            adapter = self.make_adapter(root, oauth=bot_oauth)
            adapter.broadcaster_oauth = broadcaster_oauth
            adapter._moderation_oauth = moderator_oauth
            adapter._start_redemption_reconciliation = lambda: None
            adapter._stop_redemption_reconciliation = lambda: None

            with patch("twitch_provider_adapter.TwitchEventSubWebSocketClient", CapturingWorker):
                adapter.connect()
                self.assertEqual(len(CapturingWorker.instances), 2)
                bot_worker, broadcaster_worker = CapturingWorker.instances
                self.assertIs(bot_worker.kwargs["subscription_client"], adapter._subscription_client)
                self.assertIs(bot_worker.kwargs["on_event"], adapter._receive_normalized_event)
                self.assertIsNone(bot_worker.kwargs["broadcaster_subscription_client"])
                self.assertTrue(bot_worker.kwargs["defer_broadcaster_optional"])
                self.assertIs(
                    broadcaster_worker.kwargs["subscription_client"].token_provider,
                    broadcaster_oauth,
                )
                self.assertIs(
                    broadcaster_worker.kwargs["on_event"], adapter._receive_normalized_event,
                )
                self.assertIs(
                    broadcaster_worker.kwargs["broadcaster_subscription_client"],
                    broadcaster_worker.kwargs["subscription_client"],
                )
                self.assertTrue(broadcaster_worker.kwargs["broadcaster_only"])
                self.assertIs(
                    broadcaster_worker.kwargs["moderator_subscription_client"].token_provider,
                    moderator_oauth,
                )
                self.assertEqual([item.started for item in CapturingWorker.instances], [1, 1])

                adapter.disconnect()

            self.assertEqual([item.stopped for item in CapturingWorker.instances], [1, 1])

            # A different moderator identity must never be mixed into the
            # broadcaster-owned WebSocket session.
            CapturingWorker.instances = []
            other_moderator = FakeOAuth("other-moderator-2")
            other_moderator.store.status.return_value = {
                "connected": True, "user_id": "other-moderator-2",
                "scopes": ["moderator:read:moderators", "moderator:manage:automod"],
                "missing_required_scopes": [],
            }
            adapter = self.make_adapter(root, oauth=FakeOAuth("bot-2"))
            adapter.broadcaster_oauth = broadcaster_oauth
            adapter._moderation_oauth = other_moderator
            adapter._start_redemption_reconciliation = lambda: None
            adapter._stop_redemption_reconciliation = lambda: None
            with patch("twitch_provider_adapter.TwitchEventSubWebSocketClient", CapturingWorker):
                adapter.connect()
                self.assertIsNone(CapturingWorker.instances[1].kwargs["moderator_subscription_client"])
                adapter.disconnect()

    def test_connect_starts_eventsub_only_after_bot_scope_validation(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            adapter.connect()
            self.assertEqual(socket.started, 1)
            self.assertTrue(adapter.is_connected)
            adapter.disconnect()
            self.assertEqual(socket.stopped, 1)


    def test_connect_retains_lifecycle_reporter_when_eventsub_start_fails(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            reports = []
            reporter = lambda state: reports.append(state) or True
            adapter.set_lifecycle_reporter(reporter)
            socket.start = Mock(side_effect=RuntimeError("EventSub start failed"))

            with self.assertRaisesRegex(RuntimeError, "EventSub start failed"):
                adapter.connect()

            self.assertIs(adapter._lifecycle_reporter, reporter)
            self.assertEqual(reports, [])

    def test_connect_stops_eventsub_when_reconciliation_worker_fails_to_start(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            with patch.object(adapter, "_start_redemption_reconciliation",
                              side_effect=RuntimeError("reconciliation startup failed")):
                with self.assertRaisesRegex(RuntimeError, "reconciliation startup failed"):
                    adapter.connect()
            self.assertEqual(socket.started, 1)
            self.assertEqual(socket.stopped, 1)
            self.assertFalse(adapter.is_connected)
            self.assertIsNone(adapter._redemption_reconcile_thread)

    def test_connect_rolls_back_partially_started_reconciliation_worker(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            worker_entered = threading.Event()
            worker_release = threading.Event()
            worker_exited = threading.Event()

            def partial_start_then_fail():
                def worker():
                    worker_entered.set()
                    worker_release.wait(2)
                    worker_exited.set()
                thread = threading.Thread(target=worker, daemon=True)
                adapter._redemption_reconcile_thread = thread
                adapter._redemption_reconcile_stop.clear()
                thread.start()
                self.assertTrue(worker_entered.wait(2))
                worker_release.set()
                raise RuntimeError("reconciliation startup failed after thread launch")

            with patch.object(
                adapter, "_start_redemption_reconciliation",
                side_effect=partial_start_then_fail,
            ):
                with self.assertRaisesRegex(RuntimeError, "after thread launch"):
                    adapter.connect()

            self.assertTrue(worker_exited.is_set())
            self.assertIsNone(adapter._redemption_reconcile_thread)
            self.assertTrue(adapter._redemption_reconcile_stop.is_set())
            self.assertEqual(socket.stopped, 1)
            self.assertFalse(adapter.is_connected)

    def test_eventsub_worker_reports_through_captured_operation_reporter(self):
        from provider_contracts import ProviderLifecycleState
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            reports = []
            adapter.set_lifecycle_reporter(lambda state: reports.append(state) or True)

            adapter.connect()

            self.assertTrue(callable(socket.on_status))
            socket.on_status("connected")
            socket.on_status("reconnecting")
            self.assertEqual(reports, [
                ProviderLifecycleState.CONNECTED,
                ProviderLifecycleState.RECONNECTING,
            ])

    def test_disconnect_stops_eventsub_even_when_reconciliation_shutdown_fails(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            reporter_calls = []
            adapter.set_lifecycle_reporter(lambda state: reporter_calls.append(state) or True)
            adapter.connect()
            with patch.object(
                adapter, "_stop_redemption_reconciliation",
                side_effect=RuntimeError("reconciliation worker stuck"),
            ):
                with self.assertRaisesRegex(RuntimeError, "stop cleanly"):
                    adapter.disconnect()
            self.assertEqual(socket.stopped, 1)
            self.assertIsNotNone(adapter._lifecycle_reporter)
            self.assertEqual(reporter_calls, [])

    def test_disconnect_reports_registered_only_after_eventsub_stops(self):
        from provider_contracts import ProviderLifecycleState
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            reports = []
            adapter.set_lifecycle_reporter(lambda state: reports.append(state) or True)

            adapter.disconnect()

            self.assertEqual(reports, [ProviderLifecycleState.REGISTERED])


    def test_disconnect_retains_lifecycle_reporter_when_eventsub_stop_fails(self):
        from provider_contracts import ProviderLifecycleState
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            reports = []
            reporter = lambda state: reports.append(state) or True
            adapter.set_lifecycle_reporter(reporter)
            adapter.connect()
            socket.stop = Mock(return_value=False)

            with self.assertRaisesRegex(RuntimeError, "stop cleanly"):
                adapter.disconnect()

            self.assertIs(adapter._lifecycle_reporter, reporter)
            self.assertEqual(reports, [])
            socket.stop.return_value = True
            adapter.disconnect()
            self.assertIsNone(adapter._lifecycle_reporter)
            self.assertEqual(reports, [ProviderLifecycleState.REGISTERED])

    def test_reconnecting_and_handoff_are_not_reported_as_connected(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket)
            adapter.connect()
            for state in ("reconnecting", "handoff", "connecting"):
                with self.subTest(state=state):
                    socket.state = state
                    self.assertFalse(adapter.is_connected)
            socket.state = "connected"
            self.assertTrue(adapter.is_connected)

    def test_bot_grant_store_failure_prevents_socket_start_cleanly(self):
        for status in (RuntimeError("credential store unavailable"), None, [],
                       {"connected": True, "user_id": "bot-1", "scopes": "user:read:chat"},
                       {"connected": True, "user_id": "bot-1", "scopes": ["user:read:chat", None]},
                       {"connected": False, "user_id": "bot-1", "scopes": ["user:read:chat"]}):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as root:
                oauth = FakeOAuth()
                if isinstance(status, Exception):
                    oauth.store.status.side_effect = status
                else:
                    oauth.store.status.return_value = status
                socket = FakeSocket()
                adapter = self.make_adapter(root, socket=socket, oauth=oauth)
                with self.assertRaises(RuntimeError):
                    adapter.connect()
                self.assertEqual(socket.started, 0)
                self.assertIsNone(adapter._redemption_reconcile_thread)

    def test_missing_chat_scope_prevents_socket_start(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value["scopes"] = ["user:read:chat"]
            socket = FakeSocket()
            adapter = self.make_adapter(root, socket=socket, oauth=oauth)
            with self.assertRaises(RuntimeError):
                adapter.connect()
            self.assertEqual(socket.started, 0)

    def test_changed_bot_identity_requires_adapter_recreation(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket("old-bot")
            adapter = self.make_adapter(root, socket=socket)
            with self.assertRaises(RuntimeError):
                adapter.connect()
            self.assertEqual(socket.started, 0)

    def test_broadcaster_grant_is_composed_only_for_matching_authorized_channel(self):
        with tempfile.TemporaryDirectory() as root:
            broadcaster_oauth = Mock()
            broadcaster_oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1", "scopes": ["channel:read:subscriptions"],
                "missing_required_scopes": [],
            }
            adapter = self.make_adapter(root, socket=FakeSocket())
            adapter.broadcaster_oauth = broadcaster_oauth
            broadcaster_socket = FakeSocket("channel-1")
            adapter._broadcaster_websocket = broadcaster_socket
            adapter.connect()
            self.assertIsNotNone(adapter._broadcaster_subscription_client)
            self.assertIs(adapter._broadcaster_subscription_client.token_provider, broadcaster_oauth)
            self.assertEqual(broadcaster_socket.started, 1)

    def test_broadcaster_grant_for_different_channel_is_not_used(self):
        with tempfile.TemporaryDirectory() as root:
            broadcaster_oauth = Mock()
            broadcaster_oauth.store.status.return_value = {
                "connected": True, "user_id": "other-channel",
                "scopes": ["channel:read:subscriptions"], "missing_required_scopes": [],
            }
            adapter = self.make_adapter(root, socket=FakeSocket())
            adapter.broadcaster_oauth = broadcaster_oauth
            adapter.connect()
            self.assertIsNone(adapter._broadcaster_subscription_client)

    def test_overflow_recovery_does_not_advance_cursor_when_event_admission_fails(self):
        with tempfile.TemporaryDirectory() as root:
            def reject_event(_event):
                raise RuntimeError("runtime admission unavailable")

            adapter = self.make_adapter(root, callback=reject_event, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "not-admitted", "user_id": "12345",
                    "reward_title": "Bonus", "reward_prompt": "", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer", "user_input": "",
                    "redeemed_at": datetime.now().astimezone().isoformat(),
                }],
                "next_cursor": "next-page",
            })

            with self.assertRaisesRegex(RuntimeError, "runtime admission unavailable"):
                adapter.recover_overflowed_reward_redemptions()

            adapter._websocket.set_redemption_recovery_progress.assert_not_called()
            self.assertIsNone(adapter._redemption_status_store.get(
                "123", "not-admitted"))
            self.assertIsNone(
                adapter._redemption_status_store.overflow_recovery_last_reward_id()
            )

    def test_runtime_health_summarizes_subscription_retry_outcomes(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "optional_subscription_retry_details": {
                    "chat": {"status": "running"},
                    "polls": {"status": "blocked"},
                    "raids": {"status": "exhausted"},
                },
                "optional_recovery_history": [
                    {"result": "recovered"}, {"result": "failed"},
                    {"result": "blocked"}, {"result": "untrusted"},
                ],
                "required_chat_recovery_history": [{"result": "failed"}],
            }
            health = adapter.runtime_health()
            self.assertEqual(health["subscription_recovery_detail"], {
                "retry_status_counts": {
                    "scheduled": 0, "manual_pending": 0, "running": 1,
                    "blocked": 1, "exhausted": 1, "stopped": 0,
                },
                "recent_outcomes": {"recovered": 1, "failed": 1, "blocked": 1},
                "required_last_outcome": "failed",
            })

    def test_runtime_health_reports_recovery_history_retry_state_and_failure_count(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "connection_history_storage": {
                    "status": "degraded", "dirty": True,
                    "retry_pending": True, "failures": 3,
                },
            }
            self.assertEqual(adapter.runtime_health()["recovery_history_storage"], {
                "status": "degraded", "configured": True, "dirty": True,
                "retry_pending": True, "failures": 3,
            })

    def test_runtime_health_bounds_iteration_of_diagnostic_mappings(self):
        class CountingDiagnosticMap(dict):
            def __init__(self, values):
                super().__init__(values)
                self.items_read = 0
                self.values_read = 0

            def items(self):
                for item in super().items():
                    self.items_read += 1
                    yield item

            def values(self):
                for value in super().values():
                    self.values_read += 1
                    yield value

        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            retry_details = CountingDiagnosticMap({
                f"family:event.{index}": {
                    "family": "family", "event_type": f"event.{index}",
                    "status": "scheduled", "attempts": 0,
                }
                for index in range(1000)
            })
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "optional_subscription_retry_details": retry_details,
            }
            health = adapter.runtime_health()
            self.assertEqual(len(health["transport_diagnostics"]["optional_subscription_retry_details"]), 128)
            self.assertEqual(health["subscription_recovery_detail"]["retry_status_counts"]["scheduled"], 256)
            self.assertEqual(retry_details.items_read, 128)
            self.assertEqual(retry_details.values_read, 512)

    def test_runtime_health_ignores_unhashable_optional_diagnostic_states(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "retry_last_outcome": ["malformed"],
                    "storage_status": ["malformed"],
                },
                "connection_history_storage": {"status": ["malformed"]},
                "connection_history": [{
                    "at": "2026-12-29T10:00:00Z",
                    "from": ["malformed"], "to": {}, "category": ["malformed"],
                }],
                "broadcaster_subscriptions_status": ["malformed"],
                "optional_subscription_retry_details": {
                    "broken": {"status": ["malformed"]},
                },
                "optional_recovery_history": [
                    {"result": ["malformed"]},
                    {"family": "moderation", "event_type": "channel.moderate",
                     "result": ["malformed"]},
                ],
                "required_subscription_status": {"status": ["malformed"]},
                "retry_scheduler": {"required_status": ["malformed"]},
                "subscription_revocations": [{
                    "type": "channel.moderate", "status": "authorization_revoked",
                    "family": "moderation", "recovery_action": ["malformed"],
                }],
            }
            health = adapter.runtime_health()
            self.assertEqual(health["recovery_history_storage"]["status"], "unknown")
            self.assertEqual(health["transport_diagnostics"]["connection_history"], [])
            self.assertEqual(
                health["transport_diagnostics"]["connection_history_storage"]["status"], "unknown"
            )
            self.assertEqual(
                health["transport_diagnostics"]["broadcaster_subscriptions_status"], "unknown"
            )
            self.assertEqual(health["subscription_recovery"]["required_chat_status"], "unknown")
            self.assertEqual(health["subscription_recovery"]["required_retry_status"], "unknown")
            self.assertEqual(health["notification_admission"]["retry_last_outcome"], "unknown")
            self.assertEqual(health["notification_admission"]["storage_status"], "unknown")
            self.assertEqual(
                health["subscription_revocations"][0]["recovery_action"], "manual_review"
            )

    def test_runtime_health_reports_recovery_history_storage_state_without_error_text(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "connection_history_storage": {
                    "status": "degraded",
                    "error": "/private/path/token=secret",
                },
            }
            self.assertEqual(adapter.runtime_health()["recovery_history_storage"], {
                "status": "degraded", "configured": True,
            })

    def test_runtime_health_exposes_bounded_per_event_recovery_history(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "optional_subscription_retry_details": {
                    ("moderation", "channel.moderate"): {
                        "family": "moderation", "event_type": "channel.moderate",
                        "status": "running", "attempts": 2,
                    },
                },
                "optional_recovery_history": [{
                    "family": "moderation", "event_type": "channel.moderate",
                    "result": "failed", "recorded_at": 1_700_000_000.0, "duration_ms": 125,
                }],
            }
            detail = adapter.runtime_health()["subscription_recovery_detail"]
            self.assertEqual(detail["by_event_type"], [{
                "family": "moderation", "event_type": "channel.moderate",
                "status": "running", "attempts": 2,
                "last": {"outcome": "failed", "at": 1_700_000_000.0, "duration_ms": 125.0},
            }])

    def test_runtime_health_reports_latest_recovery_time_and_duration_safely(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "optional_recovery_history": [
                    {"result": "recovered", "recorded_at": 1_700_000_000.0, "duration_ms": 1250.5},
                    {"result": "failed", "recorded_at": float("nan"), "duration_ms": -1},
                ],
                "required_chat_recovery_history": [
                    {"result": "recovered", "at": 1_700_000_010.0, "duration_ms": 800.0},
                ],
            }
            health = adapter.runtime_health()
            detail = health["subscription_recovery_detail"]
            self.assertEqual(detail["optional_last"], {
                "outcome": "failed", "at": None, "duration_ms": None,
            })
            self.assertEqual(detail["required_last"], {
                "outcome": "recovered", "at": 1_700_000_010.0, "duration_ms": 800.0,
            })

    def test_runtime_health_exposes_only_bounded_subscription_recovery_state(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {},
                "subscription_inventory": {"unavailable": 3},
                "required_subscription_status": {"status": "unavailable", "reason": "sensitive"},
                "retry_scheduler": {"optional_queued": 2, "required_status": "blocked"},
            }
            health = adapter.runtime_health()
            self.assertEqual(health["subscription_recovery"], {
                "required_chat_status": "unavailable",
                "optional_unavailable": 3,
                "optional_retry_queued": 2,
                "required_retry_status": "blocked",
            })
            self.assertNotIn("sensitive", str(health["subscription_recovery"]))

    def test_runtime_health_exposes_bounded_recovery_summary(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_health.update({
                "state": "degraded", "consecutive_failures": 2,
                "last_successful_run": "2026-12-28T01:00:00+00:00",
                "next_run_at": "2026-12-28T01:05:00+00:00",
                "last_result": {
                    "recovery_issues": ["overflow_recovery", "untrusted_payload"],
                },
            })
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {}}
            health = adapter.runtime_health()
            self.assertEqual(health["recovery_summary"], {
                "state": "degraded",
                "issues": ["overflow_recovery"],
                "last_successful_run": "2026-12-28T01:00:00+00:00",
                "next_run_at": "2026-12-28T01:05:00+00:00",
                "consecutive_failures": 2,
            })

    def test_supervised_reconciliation_runs_overflow_recovery_each_cycle(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 3600
            adapter.reconcile_reward_redemptions.assert_not_called()
            recovery_result = {"checked": 3, "recovered": 1, "reason": "completed"}
            pending_result = {"retried": 2, "pending": 0, "reason": "drained"}
            def recover():
                return recovery_result
            def retry_pending():
                adapter._redemption_reconcile_stop.set()
                return pending_result
            adapter.recover_overflowed_reward_redemptions = Mock(side_effect=recover)
            adapter.retry_pending_eventsub_deliveries = Mock(side_effect=retry_pending)

            adapter._redemption_reconciliation_loop()

            adapter.recover_overflowed_reward_redemptions.assert_called_once_with()
            adapter.retry_pending_eventsub_deliveries.assert_called_once_with()
            self.assertEqual(adapter._redemption_reconcile_health["state"], "stopping")

    def test_shutdown_during_overflow_recovery_skips_later_recovery_work(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 3600

            def overflow():
                adapter._redemption_reconcile_stop.set()
                return {"reason": "completed", "partial": False}

            adapter.recover_overflowed_reward_redemptions = Mock(side_effect=overflow)
            adapter.retry_pending_eventsub_deliveries = Mock()
            adapter.reconcile_reward_redemptions = Mock()

            adapter._redemption_reconciliation_loop()

            adapter.recover_overflowed_reward_redemptions.assert_called_once_with()
            adapter.retry_pending_eventsub_deliveries.assert_not_called()
            adapter.reconcile_reward_redemptions.assert_not_called()

    def test_pending_delivery_recovery_rejects_malformed_counters(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 3600
            adapter.reconcile_reward_redemptions.assert_not_called()
            adapter.recover_overflowed_reward_redemptions = Mock(return_value={
                "reason": "completed", "partial": False,
            })
            def pending():
                adapter._redemption_reconcile_stop.set()
                return {"retried": 0, "pending": -1, "reason": "completed"}
            adapter.retry_pending_eventsub_deliveries = Mock(side_effect=pending)

            adapter._redemption_reconciliation_loop()

            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopping")
            self.assertEqual(health["consecutive_failures"], 1)

    def test_successful_helix_scan_still_degrades_health_for_partial_recovery(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 10
            adapter._redemption_reconcile_health["last_successful_run"] = "previous-success"
            adapter.reconcile_reward_redemptions.assert_not_called()
            adapter.recover_overflowed_reward_redemptions = Mock(return_value={
                "checked": 10, "recovered": 2, "reason": "partial",
                "partial": True, "partial_reasons": ["page_limit"],
            })
            def pending():
                adapter._redemption_reconcile_stop.set()
                return {"retried": 1, "pending": 3, "reason": "completed"}
            adapter.retry_pending_eventsub_deliveries = Mock(side_effect=pending)

            adapter._redemption_reconciliation_loop()

            health = adapter.redemption_reconciliation_health()
            self.assertEqual(health["state"], "stopping")
            self.assertEqual(health["consecutive_failures"], 1)
            self.assertEqual(health["last_successful_run"], "previous-success")

    def test_supervised_recovery_failures_are_isolated_and_reported(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 3600
            adapter.reconcile_reward_redemptions.assert_not_called()
            adapter.recover_overflowed_reward_redemptions = Mock(
                side_effect=RuntimeError("overflow scan failed"))
            pending_result = {"retried": 1, "pending": 2, "reason": "partial"}
            def retry_pending():
                adapter._redemption_reconcile_stop.set()
                return pending_result
            adapter.retry_pending_eventsub_deliveries = Mock(side_effect=retry_pending)

            adapter._redemption_reconciliation_loop()

            adapter.recover_overflowed_reward_redemptions.assert_called_once_with()
            adapter.retry_pending_eventsub_deliveries.assert_called_once_with()
            health = adapter._redemption_reconcile_health
            self.assertEqual(health["state"], "stopping")
            self.assertEqual(health["consecutive_failures"], 1)

    def test_supervised_recovery_runs_even_when_helix_reconciliation_fails(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_reconcile_interval = 3600
            recovery_calls = []
            def overflow():
                recovery_calls.append("overflow")
                return {"recovered": 1}
            def pending():
                recovery_calls.append("pending")
                adapter._redemption_reconcile_stop.set()
                return {"retried": 2, "pending": 0}
            adapter.recover_overflowed_reward_redemptions = Mock(side_effect=overflow)
            adapter.retry_pending_eventsub_deliveries = Mock(side_effect=pending)
            adapter.reconcile_reward_redemptions = Mock(
                side_effect=RuntimeError("Helix unavailable"))

            adapter._redemption_reconciliation_loop()

            self.assertEqual(recovery_calls, ["overflow", "pending"])
            self.assertEqual(adapter._redemption_reconcile_health["state"], "stopping")
            self.assertEqual(adapter._redemption_reconcile_health["consecutive_failures"], 1)

    def test_overflow_recovery_replays_only_unfulfilled_reward_history(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": int(datetime.now().timestamp()),
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": int(datetime.now().timestamp()),
                    }
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": "Say hello"}
            ])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "redemption-overflow", "user_id": "viewer-1",
                    "reward_title": "Bonus", "reward_prompt": "Say hello", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer",
                    "user_input": "hello",
                    "redeemed_at": datetime.now().astimezone().isoformat(),
                }],
                "next_cursor": None,
            })

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["recovered"], 1)
            self.assertEqual(result["checked"], 1)
            self.assertEqual(len(received), 1)
            self.assertEqual(received[0].event_type, "channel.reward_redemption")
            self.assertEqual(received[0].delivery_id.startswith("helix-recovery:"), True)
            self.assertEqual(received[0].data["redemption_id"], "redemption-overflow")
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-overflow")["status"], "unfulfilled")

    def test_overflow_recovery_stops_mid_page_without_advancing_cursor(self):
        with tempfile.TemporaryDirectory() as root:
            now = int(datetime.now().timestamp())
            stop = threading.Event()
            received = []

            def receive(event):
                received.append(event)
                stop.set()

            adapter = self.make_adapter(root, callback=receive, broadcaster_user_id="123")
            adapter._redemption_reconcile_stop = stop
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}
            ])

            def redemption(identity):
                return {
                    "id": identity, "user_id": "12345", "reward_title": "Bonus",
                    "reward_prompt": "", "reward_cost": 100, "user_login": "viewer",
                    "user_name": "Viewer", "user_input": "",
                    "redeemed_at": datetime.now().astimezone().isoformat(),
                }

            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [redemption("first"), redemption("second")],
                "next_cursor": "next-page",
            })
            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual([event.data["redemption_id"] for event in received], ["first"])
            self.assertTrue(result["partial"])
            self.assertIn("shutdown_requested", result["partial_reasons"])
            adapter._websocket.set_redemption_recovery_progress.assert_not_called()
            adapter.list_custom_reward_redemptions_page.assert_called_once()
            self.assertIsNone(
                adapter._redemption_status_store.overflow_recovery_last_reward_id()
            )

    def test_overflow_recovery_accepts_uuid_reward_ids_end_to_end(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[{
                "id": "550e8400-e29b-41d4-a716-446655440000", "title": "Bonus", "cost": 100, "prompt": "",
            }])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "redemption-uuid-recovery", "user_id": "12345",
                    "reward_title": "Bonus", "reward_prompt": "", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer", "user_input": "",
                    "redeemed_at": datetime.now().astimezone().isoformat(),
                }],
                "next_cursor": None,
            })

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["reason"], "completed")
            self.assertEqual(result["recovered"], 1)
            self.assertEqual(received[0].data["reward"]["id"], "550e8400-e29b-41d4-a716-446655440000")
            self.assertEqual(
                adapter.list_custom_reward_redemptions_page.call_args.args[0], "550e8400-e29b-41d4-a716-446655440000"
            )
            adapter._websocket.set_redemption_recovery_progress.assert_called_once_with(
                "550e8400-e29b-41d4-a716-446655440000", None,
            )

    def test_overflow_recovery_follows_bounded_helix_cursor_pages(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now,
                    },
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}
            ])
            def redemption(redemption_id):
                return {
                    "id": redemption_id, "user_id": "12345",
                    "reward_title": "Bonus", "reward_prompt": "", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer",
                    "user_input": "", "redeemed_at": datetime.now().astimezone().isoformat(),
                }
            adapter.list_custom_reward_redemptions_page = Mock(side_effect=[
                {"redemptions": [redemption("page-one")], "next_cursor": "cursor-2"},
                {"redemptions": [redemption("page-two")], "next_cursor": None},
            ])

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["recovered"], 2)
            self.assertEqual([event.data["redemption_id"] for event in received],
                             ["page-one", "page-two"])
            self.assertEqual(adapter.list_custom_reward_redemptions_page.call_args_list[1].kwargs["after"],
                             "cursor-2")

    def test_overflow_recovery_resumes_saved_cursor_and_clears_on_completion(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "redemption_recovery_progress": {
                    "456": {"cursor": "saved-cursor", "first_seen": now, "last_seen": now}},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [], "next_cursor": None})

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["reason"], "completed")
            self.assertEqual(adapter.list_custom_reward_redemptions_page.call_args.kwargs["after"],
                             "saved-cursor")
            adapter._websocket.set_redemption_recovery_progress.assert_called_once_with("456", None)

    def test_overflow_recovery_rejects_noncanonical_cursor_without_checkpointing(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [], "next_cursor": "bad cursor"})
            
            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["reason"], "partial")
            self.assertIn("invalid_or_repeated_cursor", result["partial_reasons"])
            adapter._websocket.set_redemption_recovery_progress.assert_not_called()

    def test_overflow_recovery_reports_page_limit_as_partial(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}])
            adapter.list_custom_reward_redemptions_page = Mock(side_effect=[
                {"redemptions": [], "next_cursor": f"cursor-{index}"}
                for index in range(5)
            ])

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["reason"], "partial")
            self.assertTrue(result["partial"])
            self.assertIn("page_limit", result["partial_reasons"])
            self.assertEqual(result["pages_scanned"], 5)
            self.assertEqual(result["rewards_scanned"], 1)

    def test_overflow_recovery_reports_reward_limit_as_partial(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""},
                {"id": "789", "title": "Second", "cost": 200, "prompt": ""},
            ])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [], "next_cursor": None})

            result = adapter.recover_overflowed_reward_redemptions(max_rewards=1)

            self.assertEqual(result["reason"], "partial")
            self.assertIn("reward_limit", result["partial_reasons"])
            self.assertEqual(result["rewards_available"], 2)
            self.assertEqual(result["rewards_scanned"], 1)

    def test_overflow_recovery_keeps_catalog_cursor_on_incomplete_reward(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""},
                {"id": "789", "title": "Other", "cost": 100, "prompt": ""},
            ])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [], "next_cursor": "bad cursor",
            })

            result = adapter.recover_overflowed_reward_redemptions(max_rewards=1)

            self.assertTrue(result["partial"])
            self.assertIn("invalid_or_repeated_cursor", result["partial_reasons"])
            self.assertIsNone(
                adapter._redemption_status_store.overflow_recovery_last_reward_id()
            )

    def test_overflow_recovery_rotates_reward_batches_between_runs(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "pending_admission_overflow_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": 1},
                "pending_admission_overflow_first_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
                "pending_admission_overflow_last_seen_by_type": {
                    "channel.channel_points_custom_reward_redemption.add": now},
            }}
            rewards = [
                {"id": str(1000 + index), "title": f"Reward {index}",
                 "cost": 100, "prompt": ""}
                for index in range(25)
            ]
            adapter.list_custom_rewards = Mock(return_value=rewards)
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [], "next_cursor": None})

            first = adapter.recover_overflowed_reward_redemptions(max_rewards=20)
            first_ids = [
                call.args[0]
                for call in adapter.list_custom_reward_redemptions_page.call_args_list
            ]
            adapter.list_custom_reward_redemptions_page.reset_mock()

            second = adapter.recover_overflowed_reward_redemptions(max_rewards=20)
            second_ids = [
                call.args[0]
                for call in adapter.list_custom_reward_redemptions_page.call_args_list
            ]

            self.assertEqual(first["rewards_scanned"], 20)
            self.assertEqual(second["rewards_scanned"], 20)
            self.assertEqual(first_ids, [str(1000 + index) for index in range(20)])
            self.assertEqual(
                second_ids,
                [str(1000 + index) for index in range(20, 25)]
                + [str(1000 + index) for index in range(15)],
            )

    def test_overflow_recovery_skips_old_unfulfilled_redemptions(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": int(datetime.now().timestamp()),
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": int(datetime.now().timestamp()),
                    },
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}
            ])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "old-redemption", "user_id": "12345",
                    "reward_title": "Bonus", "reward_prompt": "", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer",
                    "user_input": "", "redeemed_at": "2020-01-01T00:00:00Z",
                }],
                "next_cursor": None,
            })

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["recovered"], 0)
            self.assertEqual(result["outside_recovery_window"], 1)
            self.assertEqual(received, [])
            adapter.list_custom_reward_redemptions_page.assert_called_once_with(
                "456", status="UNFULFILLED", first=50, after=None, sort="NEWEST",
            )

    def test_overflow_recovery_skips_redemptions_after_observed_loss_window(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = self.make_adapter(root, callback=received.append, broadcaster_user_id="123")
            now = int(datetime.now().timestamp())
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": 1,
                    },
                    "pending_admission_overflow_first_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now - 3600,
                    },
                    "pending_admission_overflow_last_seen_by_type": {
                        "channel.channel_points_custom_reward_redemption.add": now - 1800,
                    },
                }
            }
            adapter.list_custom_rewards = Mock(return_value=[
                {"id": "456", "title": "Bonus", "cost": 100, "prompt": ""}
            ])
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "later-redemption", "user_id": "12345",
                    "reward_title": "Bonus", "reward_prompt": "", "reward_cost": 100,
                    "user_login": "viewer", "user_name": "Viewer",
                    "user_input": "", "redeemed_at": datetime.now().astimezone().isoformat(),
                }],
                "next_cursor": None,
            })

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["recovered"], 0)
            self.assertEqual(result["outside_recovery_window"], 1)
            self.assertEqual(received, [])

    def test_overflow_recovery_does_not_scan_without_matching_overflow(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "notifications": {
                    "pending_admission_overflow_by_type": {"channel.follow": 4}
                }
            }
            adapter.list_custom_rewards = Mock()

            result = adapter.recover_overflowed_reward_redemptions()

            self.assertEqual(result["reason"], "no_recoverable_overflow")
            adapter.list_custom_rewards.assert_not_called()

    def test_recover_ambiguous_redemption_persists_unfulfilled_state(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            with patch.object(
                adapter, "list_custom_reward_redemptions_page",
                return_value={"redemptions": [{"id": "redemption-1", "reward_id": "456", "status": "UNFULFILLED"}], "next_cursor": None},
            ) as page:
                result = adapter.recover_custom_reward_redemption("456", "redemption-1")
            self.assertTrue(result["confirmed"])
            self.assertEqual(result["status"], "UNFULFILLED")
            self.assertEqual(page.call_count, 1)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")

    def test_recover_ambiguous_redemption_finds_and_persists_terminal_state(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            calls = []
            def page(reward_id, *, status, first=50, after=None, redemption_id=None):
                calls.append((status, first, redemption_id))
                records = ([{"id": "redemption-1", "reward_id": "456", "status": status}] if status == "CANCELED" else [])
                return {"redemptions": records, "next_cursor": None}
            with patch.object(adapter, "list_custom_reward_redemptions_page", side_effect=page):
                result = adapter.recover_custom_reward_redemption("456", "redemption-1")
            self.assertEqual(calls, [("UNFULFILLED", 1, "redemption-1"),
                                     ("FULFILLED", 1, "redemption-1"),
                                     ("CANCELED", 1, "redemption-1")])
            self.assertTrue(result["confirmed"])
            self.assertEqual(result["status"], "CANCELED")
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "canceled")

    def test_recover_ambiguous_redemption_rejects_mismatched_response_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            with patch.object(
                adapter, "list_custom_reward_redemptions_page",
                return_value={"redemptions": [{"id": "different-redemption", "reward_id": "456", "status": "UNFULFILLED"}], "next_cursor": None},
            ):
                with self.assertRaises(ConnectionError):
                    adapter.recover_custom_reward_redemption("456", "redemption-1")

    def test_recover_ambiguous_redemption_keeps_unknown_state_unmodified(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.record_creation(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", delivery_id="delivery-1",
                created_at="2026-12-26T12:00:00+00:00",
            )
            with patch.object(adapter, "list_custom_reward_redemptions_page",
                              return_value={"redemptions": [], "next_cursor": None}) as page:
                result = adapter.recover_custom_reward_redemption("456", "redemption-1")
            self.assertFalse(result["confirmed"])
            self.assertEqual(result["status"], "UNKNOWN")
            self.assertEqual(page.call_count, 3)
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")

    def test_recover_ambiguous_redemption_rejects_mismatched_store_reward(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.record_creation(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="999", delivery_id="delivery-1",
                created_at="2026-12-26T12:00:00+00:00",
            )
            with patch.object(adapter, "list_custom_reward_redemptions_page",
                              return_value={"redemptions": [{"id": "redemption-1"}],
                                            "next_cursor": None}):
                with self.assertRaises(ValueError):
                    adapter.recover_custom_reward_redemption("456", "redemption-1")


    def test_recover_ambiguous_redemption_reports_authoritative_state_without_overwriting_newer_event(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter._redemption_status_store.record_creation(
                broadcaster_id="123", redemption_id="redemption-1",
                reward_id="456", delivery_id="delivery-1",
                created_at="2999-01-01T00:00:00Z",
            )
            with patch.object(
                adapter, "list_custom_reward_redemptions_page",
                return_value={"redemptions": [{
                    "id": "redemption-1", "reward_id": "456", "status": "FULFILLED",
                }], "next_cursor": None},
            ):
                result = adapter.recover_custom_reward_redemption("456", "redemption-1")
            self.assertTrue(result["confirmed"])
            self.assertFalse(result["state_current"])
            self.assertTrue(result["stale"])
            self.assertEqual(result["status"], "UNFULFILLED")
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "unfulfilled")

    def test_redemption_recovery_audit_records_superseded_confirmation_metadata(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"twitch_reward_redemption_recovery_checked"', source)
        self.assertIn('"state_current": result.get("state_current", False)', source)
        self.assertIn('"stale": result.get("stale", False)', source)
        self.assertIn('"unordered": result.get("unordered", False)', source)
        self.assertIn('"redemption_id": result["redemption_id"]', source)

    def test_redemption_admin_persists_only_twitch_confirmed_state(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "redemption-1", "broadcaster_id": "123",
                    "reward": {"id": "456"}, "status": "FULFILLED",
                }]}).encode()
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter.broadcaster_oauth = oauth
            response = Response()
            with patch("twitch_provider_adapter.requests.patch", return_value=response):
                result = adapter.update_custom_reward_redemption(
                    "456", "redemption-1", "FULFILLED",
                )
            self.assertEqual(result["status"], "FULFILLED")
            self.assertTrue(result["confirmed"])
            self.assertTrue(result["state_current"])
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "fulfilled")
            self.assertTrue(response.closed)

    def test_newer_eventsub_update_wins_during_redemption_patch(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "redemption-1", "broadcaster_id": "123",
                    "reward": {"id": "456"}, "status": "FULFILLED",
                }]}).encode()
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            received = []
            adapter = self.make_adapter(root, broadcaster_user_id="123", callback=received.append)
            adapter.broadcaster_oauth = oauth
            response = Response()
            response.closed = False

            def patch_in_flight(*args, **kwargs):
                adapter._receive_normalized_event(NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.reward_redemption_update",
                    channel_id="123", account_id="123", actor_id="viewer-1",
                    occurred_at="2999-01-01T00:00:00Z",
                    delivery_id="eventsub-newer",
                    data={
                        "broadcaster_user_id": "123",
                        "redemption_id": "redemption-1",
                        "status": "canceled",
                        "reward": {"id": "456", "title": "Bonus", "cost": 100},
                    },,
            actor_id=None,
        ))
                return response

            with patch("twitch_provider_adapter.requests.patch", side_effect=patch_in_flight):
                result = adapter.update_custom_reward_redemption(
                    "456", "redemption-1", "FULFILLED",
                )

            self.assertEqual(result["status"], "CANCELED")
            self.assertTrue(result["confirmed"])
            self.assertFalse(result["state_current"])
            self.assertTrue(result["stale"])
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "canceled")
            self.assertEqual(received[0].delivery_id, "eventsub-newer")
            self.assertTrue(response.closed)

    def test_redemption_admin_converts_interrupted_acknowledgement_to_connection_error(self):
        import requests
        from unittest.mock import patch
        class InterruptedResponse:
            status_code = 200
            closed = False
            def iter_content(self, chunk_size=4096):
                raise requests.ConnectionError("connection reset")
                yield b""
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter.broadcaster_oauth = oauth
            response = InterruptedResponse()
            with patch("twitch_provider_adapter.requests.patch", return_value=response):
                with self.assertRaises(ConnectionError):
                    adapter.update_custom_reward_redemption(
                        "456", "redemption-1", "FULFILLED",
                    )
            self.assertTrue(response.closed)

    def test_redemption_admin_rejects_malformed_scope_snapshot(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"] = "channel:manage:redemptions"
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.patch") as request:
                with self.assertRaises(PermissionError):
                    adapter.update_custom_reward_redemption(
                        "456", "redemption-1", "FULFILLED",
                    )
                request.assert_not_called()

    def test_redemption_admin_converts_transport_failures_to_connection_error(self):
        import requests
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.patch", side_effect=requests.Timeout):
                with self.assertRaises(ConnectionError):
                    adapter.update_custom_reward_redemption(
                        "456", "redemption-1", "FULFILLED",
                    )

    def test_redemption_management_requires_explicit_broadcaster_scope(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            with self.assertRaises(PermissionError):
                adapter.update_custom_reward_redemption("reward-1", "redemption-1", "FULFILLED")

    def test_redemption_update_rejects_acknowledgement_for_different_broadcaster(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "redemption-1", "broadcaster_id": "999",
                    "reward": {"id": "456"}, "status": "FULFILLED",
                }]}).encode()
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            adapter.broadcaster_oauth = oauth
            response = Response()
            with patch("twitch_provider_adapter.requests.patch", return_value=response):
                with self.assertRaisesRegex(ConnectionError, "could not be confirmed"):
                    adapter.update_custom_reward_redemption(
                        "456", "redemption-1", "FULFILLED",
                    )
            self.assertTrue(response.closed)
            self.assertIsNone(adapter._redemption_status_store.get("123", "redemption-1"))

    def test_redemption_update_rejects_acknowledgement_for_different_reward(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            def __init__(self):
                self.closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "redemption-1", "reward": {"id": "another-reward"},
                    "status": "FULFILLED",
                }]}).encode()
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            response = Response()
            with patch("twitch_provider_adapter.requests.patch", return_value=response):
                with self.assertRaises(ConnectionError):
                    adapter.update_custom_reward_redemption(
                        "reward-1", "redemption-1", "FULFILLED",
                    )
            self.assertTrue(response.closed)

    def test_redemption_update_rejects_control_characters_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.patch") as request:
                for reward_id, redemption_id in [
                    ("reward-1\\n", "redemption-1"),
                    ("reward-1 with-space", "redemption-1"),
                    ("reward-1", "redemption-1\\x00"),
                    ("reward-1", "redemption-1\\x7f"),
                ]:
                    with self.assertRaises(ValueError):
                        adapter.update_custom_reward_redemption(
                            reward_id, redemption_id, "FULFILLED",
                        )
                request.assert_not_called()

    def test_redemption_management_rejects_invalid_status_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.patch") as request:
                with self.assertRaises(ValueError):
                    adapter.update_custom_reward_redemption("reward-1", "redemption-1", ["FULFILLED"])
                request.assert_not_called()

    def test_redemption_listing_rejects_invalid_query_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:read:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.get") as request:
                with self.assertRaises(ValueError):
                    adapter.list_custom_reward_redemptions("reward-1", status=["UNFULFILLED"])
                request.assert_not_called()

    def test_custom_reward_create_and_update_use_broadcaster_manage_grant(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            def __init__(self, record): self.record = record; self.closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [self.record]}).encode()
            def close(self): self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            created = {"id": "reward-1", "broadcaster_id": "channel-1", "title": "Hello", "cost": 100,
                       "is_enabled": False, "is_user_input_required": False,
                       "is_paused": False, "is_in_stock": True}
            updated = dict(created, title="Hello again")
            with patch("twitch_provider_adapter.requests.request", side_effect=[
                Response(created), Response(updated),
            ]) as request:
                result = adapter.create_custom_reward({
                    "title": "Hello", "cost": 100, "is_enabled": False,
                    "is_user_input_required": False,
                })
                self.assertEqual(result["profile_id"], "twitch:channel-1:redeem:reward-1")
                from provider_contracts import ProviderResourceIdentity
                self.assertEqual(
                    result["resource_identity"],
                    ProviderResourceIdentity("twitch", "twitch", "channel-1",
                                             "channel_point_reward", "reward-1").key,
                )
                changed = adapter.update_custom_reward("reward-1", {"title": "Hello again"})
                self.assertEqual(changed["title"], "Hello again")
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args_list[0].args[0], "POST")
            self.assertEqual(request.call_args_list[1].args[0], "PATCH")
            self.assertEqual(request.call_args_list[0].kwargs["params"], {"broadcaster_id": "channel-1"})
            self.assertEqual(request.call_args_list[1].kwargs["params"],
                             {"broadcaster_id": "channel-1", "id": "reward-1"})

    def test_custom_reward_mutation_rejects_wrong_broadcaster_acknowledgement(self):
        import json
        from unittest.mock import patch
        class Response:
            status_code = 200
            closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "reward-1", "broadcaster_id": "another-channel",
                    "title": "Hello", "cost": 100,
                }]}).encode()
            def close(self): self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            response = Response()
            with patch("twitch_provider_adapter.requests.request", return_value=response):
                with self.assertRaisesRegex(ConnectionError, "identity validation"):
                    adapter.create_custom_reward({"title": "Hello", "cost": 100})
            self.assertTrue(response.closed)

    def test_custom_reward_delete_requires_app_managed_reward_and_confirms_twitch(self):
        from unittest.mock import patch
        class Response:
            status_code = 204
            closed = False
            def close(self): self.closed = True
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            adapter.list_custom_rewards = Mock(return_value=[{"id": "owned-reward"}])
            response = Response()
            with patch("twitch_provider_adapter.requests.request", return_value=response) as request:
                self.assertTrue(adapter.delete_custom_reward("owned-reward"))
            self.assertEqual(request.call_args.args[0], "DELETE")
            self.assertEqual(request.call_args.kwargs["params"],
                             {"broadcaster_id": "channel-1", "id": "owned-reward"})
            self.assertTrue(response.closed)
            adapter.list_custom_rewards.assert_called_once_with(force_refresh=True)

    def test_custom_reward_delete_reports_ambiguous_transport_failures_without_retry(self):
        import requests
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            adapter.list_custom_rewards = Mock(return_value=[{"id": "owned-reward"}])
            cases = (
                (requests.Timeout("timed out"), "timed out; its outcome may be unknown"),
                (requests.ConnectionError("connection reset"), "could not reach the API; its outcome may be unknown"),
            )
            for error, expected in cases:
                with self.subTest(error=type(error).__name__):
                    with patch("twitch_provider_adapter.requests.request", side_effect=error) as request:
                        with self.assertRaisesRegex(ConnectionError, expected):
                            adapter.delete_custom_reward("owned-reward")
                        request.assert_called_once()

    def test_custom_reward_delete_refuses_rewards_not_owned_by_application(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            adapter.list_custom_rewards = Mock(return_value=[{"id": "another-app-reward"}])
            with patch("twitch_provider_adapter.requests.request") as request:
                with self.assertRaises(PermissionError):
                    adapter.delete_custom_reward("someone-elses-reward")
                request.assert_not_called()

    def test_custom_reward_mutation_rejects_invalid_fields_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            with patch("twitch_provider_adapter.requests.request") as request:
                with self.assertRaises(ValueError):
                    adapter.create_custom_reward({"title": "x" * 46, "cost": 10})
                with self.assertRaises(ValueError):
                    adapter.update_custom_reward("reward-1", {"unsupported": True})
                request.assert_not_called()

    def test_custom_reward_mutations_report_ambiguous_transport_failures_without_retry(self):
        import requests
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth("channel-1")
            oauth.store.status.return_value["scopes"].append("channel:manage:redemptions")
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = oauth
            cases = (
                (requests.Timeout("timed out"), "timed out; its outcome may be unknown"),
                (requests.ConnectionError("connection reset"), "could not reach the API; its outcome may be unknown"),
            )
            for error, expected in cases:
                with self.subTest(error=type(error).__name__):
                    with patch("twitch_provider_adapter.requests.request", side_effect=error) as request:
                        with self.assertRaisesRegex(ConnectionError, expected):
                            adapter.create_custom_reward({"title": "Hello", "cost": 100})
                        request.assert_called_once()
                    with patch("twitch_provider_adapter.requests.request", side_effect=error) as request:
                        with self.assertRaisesRegex(ConnectionError, expected):
                            adapter.update_custom_reward("reward-1", {"title": "Hello again"})
                        request.assert_called_once()

    def test_custom_reward_mutation_requires_matching_broadcaster_manage_scope(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter.broadcaster_oauth = FakeOAuth("other-channel")
            with self.assertRaises(PermissionError):
                adapter.create_custom_reward({"title": "Hello", "cost": 100})

    def test_send_chat_delegates_to_native_sender(self):
        with tempfile.TemporaryDirectory() as root:
            sender = Mock()
            expected = Mock(status="sent")
            sender.send_chat.return_value = expected
            adapter = self.make_adapter(root, sender=sender)
            message = OutboundMessage("twitch", "hello")
            self.assertIs(adapter.send_chat(message), expected)
            sender.send_chat.assert_called_once_with(message)


    def test_normalized_chat_event_maps_to_runtime_chat_contract_with_delivery_identity(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1", occurred_at="2026-12-23T12:00:00Z",
            delivery_id="eventsub-message-1",
            data={"message": "hello", "message_id": "message-1",
                  "reply": {"parent_message_id": "parent-1", "parent_user_id": "bot-1",
                            "parent_user_login": "localcastbot", "parent_user_name": "LocalCastBot",
                            "parent_message_body": "hello", "thread_message_id": "thread-1",
                            "thread_user_id": "bot-1"},
                  "user_id": "viewer-1",
                  "user_login": "viewer", "user_name": "Viewer",
                  "broadcaster_user_id": "channel-1", "bot_user_id": "bot-1",
                  "message_type": "chat", "twitch_message_type": "power_ups_gigantified_emote",
                  "chatter_is_first_time": True,
                  "message_fragments": [
                      {"type": "text", "text": "hello "},
                      {"type": "emote", "text": "Kappa", "emote": {"id": "25"}},
                  ],
                  "bits": 100, "roles": ["subscriber", "moderator"]},,
            actor_id=None, occurred_at=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["source"], "Twitch")
        self.assertEqual(mapped["type"], "ChatMessage")
        self.assertEqual(mapped["data"]["message"]["text"], "hello")
        self.assertEqual(mapped["data"]["message"]["message_id"], "message-1")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["user"]["userId"], "200")
        self.assertNotIn("moderator", mapped["data"])
        self.assertEqual(mapped["data"]["reply"]["parentUserLogin"], "localcastbot")
        self.assertEqual(mapped["data"]["reply"]["parentMessageId"], "parent-1")
        self.assertEqual(mapped["data"]["user"]["actor_id"], "viewer-1")
        self.assertEqual(mapped["data"]["user"]["roles"], ["subscriber", "moderator"])
        self.assertIs(mapped["data"]["first_message"], True)
        self.assertEqual(mapped["data"]["message"]["fragments"], [
            {"type": "text", "text": "hello "},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25"}},
        ])
        self.assertEqual(mapped["data"]["message"]["bits"], 100)
        self.assertEqual(mapped["data"]["message"]["message_type"], "chat")
        self.assertEqual(
            mapped["data"]["message"]["twitch_message_type"], "power_ups_gigantified_emote",
        )
        self.assertEqual(mapped["delivery_id"], "eventsub-message-1")
        self.assertEqual(mapped["data"]["meta"]["delivery_id"], "eventsub-message-1")
        self.assertEqual(mapped["data"]["meta"]["channel_id"], "channel-1")
        self.assertEqual(mapped["data"]["meta"]["account_id"], "channel-1")

    def test_normalized_chat_event_validates_typed_fragment_metadata(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        valid_fragments = [
            {"type": "text", "text": "hello"},
            {"type": "cheermote", "text": "Cheer100", "cheermote": {
                "prefix": "Cheer", "bits": 100, "tier": 1,
            }},
            {"type": "emote", "text": "Kappa", "emote": {"id": "25"}},
            {"type": "mention", "text": "@viewer", "mention": {"user_id": "viewer-1"}},
        ]
        for fragment in valid_fragments:
            with self.subTest(fragment=fragment):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                    data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1",
                          "message_fragments": [fragment]},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
                mapped = normalized_twitch_event_to_runtime(event)
                self.assertEqual(mapped["data"]["message"]["fragments"], [fragment])

        invalid_fragments = [
            {"type": "unknown", "text": "hello"},
            {"type": "text", "text": 1},
            {"type": "emote", "text": "Kappa", "emote": {"id": 25}},
            {"type": "cheermote", "text": "Cheer100",
             "cheermote": {"prefix": "Cheer", "bits": True, "tier": 1}},
            {"type": "mention", "text": "@viewer", "mention": {"user_id": ""}},
            {"type": "emote", "text": "Kappa"},
        ]
        for fragment in invalid_fragments:
            with self.subTest(fragment=fragment):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                    data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1",
                          "message_fragments": [fragment]},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
                with self.assertRaisesRegex(ValueError, "fragment"):
                    normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_normalizes_recursive_fragment_metadata(self):
        nested = {}
        cursor = nested
        for _ in range(1500):
            child = {}
            cursor["child"] = child
            cursor = child
        fragment = {"type": "emote", "text": "Kappa", "emote": {"id": "25", "extra": nested}}
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            data={"message": "hello", "message_id": "message-recursive",
                  "user_id": "viewer-1", "message_fragments": [fragment]},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "supported nesting depth"):
            normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_requires_safe_message_identity(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        for message_id in (None, "", 42, "bad\\nidentity", "x" * 257, "\\ud800"):
            with self.subTest(message_id=repr(message_id)):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                    data={"message": "hello", "message_id": message_id,
                          "user_id": "viewer-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
                with self.assertRaisesRegex(ValueError, "message identity"):
                    normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_rejects_incomplete_or_invalid_reply_context(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        valid_reply = {
            "parent_message_id": "parent-1", "parent_user_id": "parent-user-1",
            "parent_user_login": "parent", "parent_user_name": "Parent",
            "parent_message_body": "original message",
            "thread_message_id": "thread-1", "thread_user_id": "thread-user-1",
        }
        invalid_replies = [
            [],
            "not-an-object",
            {**valid_reply, "parent_user_id": ""},
            {**valid_reply, "parent_user_login": None},
            {**valid_reply, "thread_message_id": "x" * 257},
            {**valid_reply, "parent_message_body": 42},
            {key: value for key, value in valid_reply.items() if key != "thread_user_id"},
        ]
        for reply in invalid_replies:
            with self.subTest(reply=reply):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                    data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1", "reply": reply},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
                with self.assertRaisesRegex(ValueError, "reply context"):
                    normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_without_reply_keeps_empty_reply_envelope(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["reply"], {})

    def test_normalized_chat_event_rejects_unsupported_twitch_message_type(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1",
            data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1",
                  "twitch_message_type": "whisper", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "message type"):
            normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_rejects_non_boolean_first_message_flag(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1",
            data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1",
                  "chatter_is_first_time": "false", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "first-message flag"):
            normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_rejects_mismatched_actor_identity(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1",
            actor_id="different-viewer", delivery_id="actor-mismatch",
            data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1", "roles": []},,
            occurred_at=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "actor does not match"):
            normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_preserves_badges_and_color(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-23T12:00:00Z", delivery_id="chat-context-2",
            data={
                "message": "hello", "user_id": "viewer-1",
                "roles": ["subscriber"],
                "badges": [{"set_id": "subscriber", "id": "12", "info": "12"}],
                "color": "#123456",
            },,
            actor_id=None, delivery_id=None,
        )

        mapped = normalized_twitch_event_to_runtime(event)

        self.assertEqual(mapped["data"]["user"]["badges"], [
            {"set_id": "subscriber", "id": "12", "info": "12"},
        ])
        self.assertEqual(mapped["data"]["user"]["color"], "#123456")

    def test_normalized_chat_event_rejects_messages_over_twitch_limit(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1",
            data={"message": "é" * 501, "user_id": "viewer-1", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "exceeds Twitch message limits"):
            normalized_twitch_event_to_runtime(event)

    def test_normalized_chat_event_accepts_exactly_500_characters(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime

        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1",
            data={"message": "é" * 500, "user_id": "viewer-1", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(len(mapped["data"]["message"]["text"]), 500)
    def test_normalized_stream_lifecycle_event_maps_to_runtime_contract(self):
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        common = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "stream_id": "stream-1",
        }
        online_at = "2026-12-23T12:00:00Z"
        cases = (
            ("stream.online", "StreamOnline", {
                **common, "stream_type": "live", "started_at": online_at,
            }, online_at),
            ("stream.offline", "StreamOffline", dict(common), "2026-12-23T13:00:00Z"),
        )
        for kind, expected, data, occurred_at in cases:
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=kind,
                channel_id="channel-1", account_id="channel-1", actor_id=None,
                occurred_at=occurred_at, delivery_id="delivery-" + kind, data=data,,
            actor_id=None, delivery_id=None,
        )
            mapped = normalized_twitch_event_to_runtime(event)
            self.assertEqual(mapped["type"], expected)
            self.assertEqual(mapped["data"]["meta"]["provider"], "twitch")
            self.assertEqual(mapped["data"]["meta"]["channel_id"], "channel-1")
            self.assertEqual(mapped["data"]["stream"], data)

    def test_normalized_stream_lifecycle_rejects_invalid_identity_and_timestamps(self):
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        base = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "stream_id": "stream-1",
            "stream_type": "live",
            "started_at": "2026-12-23T12:00:00Z",
        }
        cases = (
            ("stream.online", {**base, "broadcaster_user_id": "other"}, "2026-12-23T12:00:00Z"),
            ("stream.online", {**base, "stream_id": ""}, "2026-12-23T12:00:00Z"),
            ("stream.online", {**base, "stream_type": "unknown"}, "2026-12-23T12:00:00Z"),
            ("stream.online", {**base, "broadcaster_user_login": "bad\x01login"}, "2026-12-23T12:00:00Z"),
            ("stream.online", {**base, "started_at": "2026-12-23T12:00:00"}, "2026-12-23T12:00:00"),
            ("stream.online", {**base, "started_at": "2026-12-23T12:00:00Z"},
             "2026-12-23T12:01:00Z"),
            ("stream.offline", {k: v for k, v in base.items() if k not in {"stream_type", "started_at"}},
             "2026-12-23T13:00:00"),
            ("stream.offline", base, "2026-12-23T13:00:00Z"),
        )
        for kind, data, occurred_at in cases:
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type=kind,
                channel_id="channel-1", account_id="channel-1", actor_id=None,
                occurred_at=occurred_at, delivery_id="invalid-" + kind, data=data,,
            actor_id=None, delivery_id=None,
        )
            with self.subTest(kind=kind, data=data), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(event)

    def test_account_scoped_actor_identity_flows_into_runtime_user(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            data={"message": "hello", "message_id": "message-test", "user_id": "viewer-1", "user_login": "viewer",
                  "user_name": "Viewer", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        identity = mapped["data"]["user"]["identity"]
        self.assertEqual(identity["provider"], "twitch")
        self.assertEqual(identity["platform"], "twitch")
        self.assertEqual(identity["account_id"], "channel-1")
        self.assertEqual(identity["actor_id"], "viewer-1")
        self.assertEqual(identity["key"], event.actor_identity.key)

    def test_actor_identity_is_omitted_when_payload_actor_disagrees(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="trusted-viewer",
            data={"message": "hello", "message_id": "message-test", "user_id": "different-viewer", "roles": []},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertNotIn("identity", mapped["data"]["user"])

    def test_follow_event_maps_to_native_runtime_event(self):
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.follow",
            channel_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-23T12:00:00Z", delivery_id="follow-1",
            data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                  "user_login": "viewer", "user_name": "Viewer",
                  "followed_at": "2026-12-23T12:00:00Z"},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "Follow")
        self.assertEqual(mapped["data"]["user"]["actor_id"], "viewer-1")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["meta"]["delivery_id"], "follow-1")


    def test_native_follow_rejects_missing_or_malformed_followed_at(self):
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        from provider_contracts import NormalizedEvent
        base = {
            "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
            "user_login": "viewer", "user_name": "Viewer",
        }
        for value in (None, "", "not-a-timestamp", "2026-12-23T12:00:00",
                      "2026-12-23T12:00:00Z" + ("x" * 70)):
            data = dict(base)
            if value is not None:
                data["followed_at"] = value
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                occurred_at="2026-12-23T12:00:00Z", delivery_id="follow-invalid",
                data=data,,
            actor_id=None, delivery_id=None,
        )
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(event)

    def test_shared_chat_raid_event_uses_native_raid_runtime_mapping(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="channel-1", account_id="channel-1", actor_id="raider-1", delivery_id="shared-raid-delivery",
            data={"from_broadcaster_user_id": "raider-1", "from_broadcaster_user_login": "raider",
                  "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "channel-1", "viewers": 37},
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "Raid")
        self.assertEqual(mapped["data"]["from_broadcaster"]["actor_id"], "raider-1")
        self.assertEqual(mapped["data"]["viewers"], 37)

    def test_raid_event_maps_to_native_runtime_event(self):
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.raid",
            channel_id="channel-1", account_id="channel-1", actor_id="raider-1", occurred_at="2026-12-23T12:05:00Z", delivery_id="raid-1",
            data={"from_broadcaster_user_id": "raider-1", "from_broadcaster_user_login": "raider",
                  "from_broadcaster_user_name": "Raider", "to_broadcaster_user_id": "channel-1",
                  "to_broadcaster_user_login": "channel", "to_broadcaster_user_name": "Channel", "viewers": 42},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "Raid")
        self.assertEqual(mapped["data"]["from_broadcaster"]["actor_id"], "raider-1")
        self.assertEqual(mapped["data"]["from_broadcaster"]["identity"]["provider"], "twitch")
        self.assertEqual(mapped["data"]["from_broadcaster"]["identity"]["account_id"], "channel-1")
        self.assertEqual(mapped["data"]["from_broadcaster"]["identity"]["actor_id"], "raider-1")
        self.assertEqual(mapped["data"]["to_broadcaster"]["actor_id"], "channel-1")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["viewers"], 42)
        self.assertEqual(mapped["delivery_id"], "raid-1")
    def test_subscription_variants_map_to_shared_native_trigger_contract(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.message",
            channel_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-23T12:10:00Z", delivery_id="sub-1",
            data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                  "tier": "1000", "cumulative_months": 1, "duration_months": 1, "message": {"text": "Thanks!"}},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "Subscription")
        self.assertEqual(mapped["data"]["meta"]["event_type"], "channel.subscription.message")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["subscription"]["message"]["text"], "Thanks!")
        self.assertEqual(mapped["data"]["subscription"]["actor_identity"]["account_id"], "channel-1")
        self.assertEqual(mapped["data"]["subscription"]["actor_identity"]["actor_id"], "viewer-1")
        self.assertEqual(mapped["delivery_id"], "sub-1")

    def test_subscription_variants_expose_consistent_lifecycle_semantics(self):
        from provider_contracts import NormalizedEvent
        cases = (
            ("channel.subscribe", "sub", False, False, "subscriber_user_id"),
            ("channel.subscription.gift", "sub_gift", True, False, "gifter_user_id"),
            ("channel.subscription.message", "resub", False, False, "subscriber_user_id"),
            ("channel.subscription.end", "sub_end", False, False, "subscriber_user_id"),
        )
        for index, (event_type, notice_type, is_gift, is_upgrade, participant_key) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="channel-1", account_id="channel-1",
                    actor_id="viewer-1", occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-semantic-{index}",
                    data={
                        "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                        "tier": "1000", "is_gift": is_gift,
                        **({"is_prime": True, "is_free_trial": False}
                           if event_type == "channel.subscribe" else {}),
                        **({"total": 1, "is_anonymous": False}
                           if event_type == "channel.subscription.gift" else {}),
                        **({"cumulative_months": 2, "duration_months": 1,
                            "message": {"text": "resub"}}
                           if event_type == "channel.subscription.message" else {}),
                    },,
            occurred_at=None,
        )
                mapped = normalized_twitch_event_to_runtime(event)
                details = mapped["data"]["subscription"]
                self.assertEqual(details["event_type"], event_type)
                self.assertEqual(details["notice_type"], notice_type)
                self.assertIs(details["is_gift"], is_gift)
                if event_type == "channel.subscribe":
                    self.assertIs(details["is_prime"], True)
                    self.assertIs(details["is_free_trial"], False)
                else:
                    self.assertNotIn("is_prime", details)
                    self.assertNotIn("is_free_trial", details)
                self.assertIs(details["is_upgrade"], is_upgrade)
                self.assertIs(
                    details["is_resubscription_notice"], event_type == "channel.subscription.message"
                )
                self.assertFalse(details["is_renewal"])
                self.assertIs(
                    details["is_ended"], event_type == "channel.subscription.end"
                )
                self.assertIs(
                    details["is_active"], event_type != "channel.subscription.end"
                )
                self.assertEqual(details[participant_key], "viewer-1")
                self.assertEqual(details["actor_identity"]["actor_id"], "viewer-1")

    def test_prime_and_free_trial_flags_are_boolean_and_subscribe_only(self):
        from provider_contracts import NormalizedEvent
        base = {
            "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
            "tier": "1000", "is_gift": False,
        }
        cases = (
            ("channel.subscribe", {"is_prime": "true"}),
            ("channel.subscribe", {"is_free_trial": 1}),
            ("channel.subscription.end", {"is_prime": True}),
            ("channel.subscription.gift", {"is_free_trial": False}),
        )
        for index, (event_type, extra) in enumerate(cases):
            with self.subTest(event_type=event_type, extra=extra):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="channel-1", account_id="channel-1",
                    actor_id="viewer-1", occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-flag-invalid-{index}",
                    data={**base, **extra, **(
                        {"total": 1, "is_anonymous": False}
                        if event_type == "channel.subscription.gift" else {}
                    )},,
            occurred_at=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_resubscription_notice_requires_cumulative_and_duration_months(self):
        from provider_contracts import NormalizedEvent
        base = {
            "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
            "tier": "1000", "cumulative_months": 2, "duration_months": 1,
            "message": {"text": ""},
        }
        for field in ("cumulative_months", "duration_months"):
            data = dict(base)
            data.pop(field)
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.subscription.message",
                channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                occurred_at="2026-12-28T12:10:00Z",
                delivery_id=f"sub-missing-{field}", data=data,,
            actor_id=None,
        )
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, f"invalid {field}"):
                normalized_twitch_event_to_runtime(event)

    def test_resubscription_streak_cannot_exceed_cumulative_months(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-streak-range",
            data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                  "tier": "1000", "cumulative_months": 2, "streak_months": 3,
                  "duration_months": 1, "message": {"text": ""}},,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "streak exceeds cumulative"):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_lifecycle_requires_matching_actor_identity(self):
        from provider_contracts import NormalizedEvent
        for event_type in (
            "channel.subscribe", "channel.subscription.message",
            "channel.subscription.end",
        ):
            for actor_id in (None, "another-viewer"):
                with self.subTest(event_type=event_type, actor_id=actor_id):
                    event = NormalizedEvent(
                        provider="twitch", platform="twitch", event_type=event_type,
                        channel_id="channel-1", account_id="channel-1",
                        actor_id=actor_id, occurred_at="2026-12-28T12:10:00Z",
                        delivery_id=f"sub-actor-{event_type}-{actor_id}",
                        data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                              "tier": "1000"},,
            occurred_at=None,
        )
                    with self.assertRaisesRegex(ValueError, "actor does not match"):
                        normalized_twitch_event_to_runtime(event)

    def test_subscription_lifecycle_validates_optional_login_and_display_name(self):
        from provider_contracts import NormalizedEvent
        for field, value in (("user_login", "bad\nlogin"), ("user_name", 42)):
            with self.subTest(field=field):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.message",
                    channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
                    occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-invalid-{field}",
                    data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                          "tier": "1000", "cumulative_months": 1, "duration_months": 1, field: value},,
            actor_id=None,
        )
                with self.assertRaisesRegex(ValueError, f"invalid {field}"):
                    normalized_twitch_event_to_runtime(event)

    def test_subscription_event_validates_optional_month_counters(self):
        from provider_contracts import NormalizedEvent
        for field, value in (
            ("duration_months", -1),
            ("duration_months", True),
            ("cumulative_months", "12"),
            ("streak_months", -2),
        ):
            with self.subTest(field=field, value=value):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.message",
                    channel_id="channel-1", account_id="channel-1",
                    actor_id="viewer-1", occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-month-{field}-{value}",
                    data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                          "tier": "1000", "cumulative_months": 1, "duration_months": 1, field: value},,
            occurred_at=None,
        )
                with self.assertRaisesRegex(ValueError, f"invalid {field}"):
                    normalized_twitch_event_to_runtime(event)

    def test_subscription_gift_event_rejects_contradictory_false_gift_flag(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="channel-1", account_id="channel-1", actor_id="gifter-1",
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-contradictory-gift",
            data={"broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                  "tier": "1000", "is_gift": False, "cumulative_months": 1, "duration_months": 1, "cumulative_months": 1, "duration_months": 1},,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_gift_rejects_invalid_totals_and_unhashable_tier(self):
        from provider_contracts import NormalizedEvent
        cases = (
            ({"tier": []}, "invalid subscription tier"),
            ({"total": 0}, "invalid total"),
            ({"total": True}, "invalid total"),
            ({"total": 1.5}, "invalid total"),
            ({"cumulative_total": 0}, "invalid cumulative total"),
            ({"cumulative_total": True}, "invalid cumulative total"),
            ({"total": 3, "cumulative_total": 2}, "invalid cumulative total"),
        )
        for index, (changes, error) in enumerate(cases):
            with self.subTest(changes=changes):
                data = {
                    "broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                    "tier": "1000", "is_anonymous": False, "total": 1,
                }
                data.update(changes)
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.gift",
                    channel_id="channel-1", account_id="channel-1",
                    actor_id="gifter-1", occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-gift-total-{index}", data=data,,
            occurred_at=None,
        )
                with self.assertRaisesRegex(ValueError, error):
                    normalized_twitch_event_to_runtime(event)

    def test_named_subscription_gift_rejects_malformed_gifter_identity(self):
        from provider_contracts import NormalizedEvent
        cases = (
            {"user_id": "gifter-1\n"},
            {"user_login": "bad\nlogin"},
            {"user_name": "bad\x7fname"},
            {"user_login": 123},
        )
        for index, changes in enumerate(cases):
            with self.subTest(changes=changes):
                data = {
                    "broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                    "user_login": "gifter", "user_name": "Gifter",
                    "tier": "1000", "is_anonymous": False, "total": 1,
                }
                data.update(changes)
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.gift",
                    channel_id="channel-1", account_id="channel-1",
                    actor_id=data["user_id"], occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-gift-identity-{index}", data=data,,
            occurred_at=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_subscription_gift_preserves_valid_cumulative_total(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="channel-1", account_id="channel-1", actor_id="gifter-1",
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-gift-cumulative",
            data={"broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                  "tier": "2000", "is_anonymous": False, "total": 3,
                  "cumulative_total": 12},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        details = mapped["data"]["subscription"]
        self.assertEqual(details["total"], 3)
        self.assertEqual(details["cumulative_total"], 12)

    def test_aggregate_subscription_gift_rejects_recipient_attribution(self):
        from provider_contracts import NormalizedEvent
        recipient_fields = (
            "recipient_user_id", "recipient_user_login", "recipient_user_name",
            "subscriber_user_id", "subscriber_user_login", "subscriber_user_name",
        )
        for field in recipient_fields:
            with self.subTest(field=field):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.gift",
                    channel_id="channel-1", account_id="channel-1", actor_id="gifter-1",
                    occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-gift-recipient-{field}",
                    data={"broadcaster_user_id": "channel-1", "user_id": "gifter-1",
                          "tier": "1000", "is_anonymous": False, "total": 2,
                          field: "recipient-1"},,
            actor_id=None,
        )
                with self.assertRaisesRegex(ValueError, "cannot include recipient identity"):
                    normalized_twitch_event_to_runtime(event)

    def test_anonymous_subscription_gift_preserves_event_without_gifter_identity(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="channel-1", account_id="channel-1", actor_id=None,
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-anonymous-gift",
            data={"broadcaster_user_id": "channel-1", "user_id": None,
                  "user_login": None, "user_name": None, "is_anonymous": True,
                  "tier": "1000", "total": 3},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        details = mapped["data"]["subscription"]
        self.assertTrue(details["is_gift"])
        self.assertTrue(details["gifter_is_anonymous"])
        self.assertNotIn("gifter_user_id", details)
        self.assertNotIn("gifter_user_login", details)
        self.assertNotIn("gifter_user_name", details)
        self.assertNotIn("actor_identity", details)
        self.assertEqual(details["total"], 3)

    def test_anonymous_subscription_gift_rejects_exposed_gifter_actor(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.subscription.gift",
            channel_id="channel-1", account_id="channel-1", actor_id="gifter-1",
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-anonymous-actor",
            data={"broadcaster_user_id": "channel-1", "user_id": None,
                  "is_anonymous": True, "tier": "1000", "total": 1},,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "cannot expose a gifter identity"):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_event_rejects_actor_payload_identity_mismatch(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.message",
            channel_id="channel-1", account_id="channel-1",
            actor_id="different-viewer", occurred_at="2026-12-28T12:10:00Z",
            delivery_id="sub-actor-mismatch",
            data={"broadcaster_user_id": "channel-1", "user_id": "subscriber-1",
                  "tier": "1000", "is_gift": False, "cumulative_months": 2,
                  "duration_months": 1, "message": {"text": ""}},,
            occurred_at=None,
        )
        with self.assertRaisesRegex(ValueError, "actor does not match"):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_actor_identity_is_exposed_when_payload_matches(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscription.message",
            channel_id="channel-1", account_id="channel-1",
            actor_id="subscriber-1", occurred_at="2026-12-28T12:10:00Z",
            delivery_id="sub-actor-match",
            data={"broadcaster_user_id": "channel-1", "user_id": "subscriber-1",
                  "tier": "1000", "is_gift": False, "cumulative_months": 2,
                  "duration_months": 1, "message": {"text": ""}},,
            occurred_at=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        details = mapped["data"]["subscription"]
        self.assertEqual(details["subscriber_user_id"], "subscriber-1")
        self.assertEqual(details["actor_identity"]["actor_id"], "subscriber-1")

    def test_subscription_event_rejects_missing_participant_or_unknown_tier(self):
        from provider_contracts import NormalizedEvent
        base = {
            "broadcaster_user_id": "channel-1", "user_id": "viewer-1",
            "tier": "1000", "is_gift": False, "cumulative_months": 2,
            "duration_months": 1, "message": {"text": ""},
        }
        for label, changes in (
            ("missing-user", {"user_id": None}),
            ("empty-user", {"user_id": " "}),
            ("unknown-tier", {"tier": "4000"}),
            ("numeric-tier", {"tier": 1000}),
        ):
            with self.subTest(label=label):
                data = dict(base)
                data.update(changes)
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.subscription.message",
                    channel_id="channel-1", account_id="channel-1",
                    actor_id="viewer-1", occurred_at="2026-12-28T12:10:00Z",
                    delivery_id=f"sub-invalid-{label}", data=data,,
            occurred_at=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_subscription_event_rejects_non_boolean_gift_flag(self):
        from provider_contracts import NormalizedEvent
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.subscribe",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-28T12:10:00Z", delivery_id="sub-invalid-gift-flag",
            data={"broadcaster_user_id": "channel-1", "user_id": "viewer-1",
                  "tier": "1000", "is_gift": "false"},,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(event)

    def test_reward_redemption_maps_to_native_action_event(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-23T12:15:00Z", delivery_id="redeem-1",
            data={"broadcaster_user_id": "channel-1", "redemption_id": "redemption-1",
                  "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
                  "user_input": "hello", "status": "unfulfilled",
                  "reward": {"id": "reward-1", "title": "Say hello", "prompt": "", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "RewardRedemption")
        self.assertEqual(mapped["data"]["reward"]["title"], "Say hello")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["user"]["actor_id"], "viewer-1")
        self.assertEqual(mapped["delivery_id"], "redeem-1")

    def test_reward_redemption_update_maps_to_native_action_event(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.reward_redemption_update",
            channel_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-24T12:15:00Z", delivery_id="update-1",
            data={"broadcaster_user_id": "channel-1", "redemption_id": "redemption-1",
                  "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
                  "user_input": "hello", "status": "fulfilled",
                  "reward": {"id": "reward-1", "title": "Say hello", "prompt": "", "cost": 100}},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["type"], "RewardRedemptionUpdate")
        self.assertEqual(mapped["data"]["redemption"]["status"], "fulfilled")
        self.assertEqual(mapped["delivery_id"], "update-1")

    def test_reward_redemption_update_mapping_rejects_invalid_lifecycle_data(self):
        base = {
            "broadcaster_user_id": "channel-1", "redemption_id": "redemption-1",
            "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
            "user_input": "hello", "status": "fulfilled",
            "reward": {"id": "123", "title": "Say hello", "prompt": "", "cost": 100},
        }
        for index, (field, value) in enumerate((
            ("redemption_id", ""), ("redemption_id", "r" * 65),
            ("status", "pending"), ("status", "unfulfilled"),
            ("status", []), ("user_input", 123),
            ("user_input", "x" * 501), ("reward", {"id": "not-numeric"}),
        )):
            data = {**base, field: value}
            event = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.reward_redemption_update",
                channel_id="channel-1", account_id="channel-1",
                actor_id="viewer-1", occurred_at="2026-12-27T12:00:00Z",
                delivery_id=f"invalid-redemption-update-map-{index}", data=data,,
            occurred_at=None,
        )
            with self.subTest(field=field, value=repr(value)[:30]):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_normalized_event_mapper_rejects_unreviewed_event_types(self):
        from provider_contracts import NormalizedEvent
        from twitch_provider_adapter import normalized_twitch_event_to_runtime
        event = NormalizedEvent(provider="twitch", platform="twitch",
                                event_type="channel.follow", data={},
            actor_id=None, occurred_at=None, delivery_id=None,
        )
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(event)

    def test_reward_catalog_cache_never_bypasses_revoked_scope_and_is_deep_copied(self):
        class Response:
            status_code = 200
            def __init__(self):
                self.closed = False
            def iter_content(self, chunk_size=4096):
                yield json.dumps({"data": [{
                    "id": "12345", "title": "Bonus", "cost": 100,
                    "max_per_stream_setting": {"is_enabled": True, "max_per_stream": 3},
                }], "pagination": {}}).encode("utf-8")
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter.broadcaster_oauth = broadcaster
            response = Response()
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get:
                first = adapter.list_custom_rewards()
                first[0]["max_per_stream_setting"]["max_per_stream"] = 999
                cached = adapter.list_custom_rewards()
                self.assertEqual(cached[0]["max_per_stream_setting"]["max_per_stream"], 3)
                self.assertEqual(get.call_count, 1)
                broadcaster.store.status.return_value["scopes"] = ["user:read:chat"]
                with self.assertRaises(PermissionError):
                    adapter.list_custom_rewards()
                self.assertEqual(get.call_count, 1)
            self.assertTrue(response.closed)


class NativeTwitchAdapterStoppingStateTests(unittest.TestCase):
    def test_stopping_transport_is_not_reported_as_connected(self):
        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=socket,
            )
            adapter.connect()
            socket.state = "stopping"
            self.assertEqual(adapter.state, "stopping")
            self.assertFalse(adapter.is_connected)



class NativeTwitchModerationAdapterTests(unittest.TestCase):
    def test_timeout_is_exposed_only_with_dedicated_grant_and_transport(self):
        from twitch_moderation import MODERATION_SCOPE
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value["scopes"].append(MODERATION_SCOPE)
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            sender = Mock()
            sender.timeout_user.return_value = __import__("provider_contracts").DeliveryResult(
                "twitch", "twitch", "sent", detail="confirmed")
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1", on_event=lambda event: None,
                oauth_client=oauth, websocket_client=FakeSocket(), chat_sender=Mock(),
                moderation_oauth_client=oauth, moderation_client=sender,
            )
            capability = next(item for item in adapter.capabilities() if item.name == "chat.moderation")
            self.assertEqual(capability.state, "supported")
            result = adapter.timeout_user("viewer-1", 60, "reason")
            self.assertEqual(result.status, "sent")
            sender.timeout_user.assert_called_once_with("viewer-1", 60, "reason")

class NativeTwitchRewardRoleResolutionTests(unittest.TestCase):
    def test_role_resolution_rejects_non_string_permission_values(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
            )
            for permission in (None, 1, [], {}, ["subscriber"], {"role": "subscriber"}):
                with self.subTest(permission=permission):
                    self.assertFalse(adapter.resolve_reward_permission(permission, "viewer-1"))

    class Response:
        def __init__(self, status, payload):
            self.status_code = status
            self.payload = payload
            self.closed = False
        def iter_content(self, chunk_size=4096):
            import json
            yield json.dumps(self.payload).encode("utf-8")
        def close(self):
            self.closed = True

    def test_redemption_page_maps_auth_rate_limit_and_server_errors(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            for code, error in ((401, PermissionError), (403, PermissionError),
                                (429, ConnectionError), (503, ConnectionError)):
                response = self.Response(code, {})
                with self.subTest(status=code), patch(
                    "twitch_provider_adapter.requests.get", return_value=response
                ):
                    with self.assertRaises(error):
                        adapter.list_custom_reward_redemptions_page("reward-1")
                self.assertTrue(response.closed)

    def test_redemption_page_translates_transport_and_interrupted_body_failures(self):
        import requests
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with patch("twitch_provider_adapter.requests.get", side_effect=requests.Timeout):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            class Interrupted(self.Response):
                def iter_content(self, chunk_size=4096):
                    raise requests.ConnectionError("reset")
                    yield b""
            response = Interrupted(200, {})
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            self.assertTrue(response.closed)

    def test_redemption_page_returns_validated_cursor_and_forwards_after(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {
                "data": [{
                    "id": "redemption-1", "broadcaster_id": "channel-1",
                    "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                    "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                    "status": "FULFILLED", "redeemed_at": "2026-12-24T00:00:00Z",
                    "user_input": "",
                }],
                "pagination": {"cursor": "next-page"},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get:
                page = adapter.list_custom_reward_redemptions_page(
                    "reward-1", status=None, first=1, after="previous-page",
                )
            self.assertEqual(page["next_cursor"], "next-page")
            self.assertEqual(page["redemptions"][0]["id"], "redemption-1")
            self.assertEqual(page["redemptions"][0]["status"], "FULFILLED")
            from provider_contracts import ProviderResourceIdentity
            self.assertEqual(
                page["redemptions"][0]["resource_identity"],
                ProviderResourceIdentity("twitch", "twitch", "channel-1",
                                         "channel_point_redemption", "redemption-1").key,
            )
            self.assertEqual(
                page["redemptions"][0]["reward_identity"],
                ProviderResourceIdentity("twitch", "twitch", "channel-1",
                                         "channel_point_reward", "reward-1").key,
            )
            self.assertEqual(get.call_args.kwargs["params"]["after"], "previous-page")
            self.assertNotIn("status", get.call_args.kwargs["params"])
            self.assertTrue(response.closed)

    def test_exact_redemption_query_accepts_any_returned_status(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {
                "data": [{
                    "id": "redemption-1", "broadcaster_id": "channel-1",
                    "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                    "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                    "status": "FULFILLED", "redeemed_at": "2026-12-24T00:00:00Z",
                    "user_input": "",
                }],
                "pagination": {},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get:
                page = adapter.list_custom_reward_redemptions_page(
                    "reward-1", status=None, first=1, redemption_id="redemption-1",
                )
            self.assertEqual(page["redemptions"][0]["status"], "FULFILLED")
            self.assertEqual(get.call_args.kwargs["params"]["id"], "redemption-1")
            self.assertNotIn("status", get.call_args.kwargs["params"])
            self.assertTrue(response.closed)
    def test_redemption_grants_reject_malformed_scope_snapshots(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            oauth = FakeOAuth("channel-1")
            adapter.broadcaster_oauth = oauth
            for malformed in (None, [], {"connected": True, "user_id": "channel-1", "scopes": "channel:read:redemptions"}):
                oauth.store.status.return_value = malformed
                with patch("twitch_provider_adapter.requests.get") as request:
                    with self.assertRaises(PermissionError):
                        adapter.list_custom_reward_redemptions_page("reward-1")
                    request.assert_not_called()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1",
                "scopes": ["channel:manage:redemptions"],
            }
            with patch("twitch_provider_adapter.requests.patch") as request:
                with self.assertRaises(PermissionError):
                    adapter.update_custom_reward_redemption(
                        "reward-1", "redemption-1", "FULFILLED",
                    )
                request.assert_not_called()

    def test_redemption_page_rejects_control_characters_in_query_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter.broadcaster_oauth = broadcaster
            with patch("twitch_provider_adapter.requests.get") as request:
                for reward_id, cursor in [
                    ("reward-1\n", None),
                    ("reward-1", "cursor\x7f"),
                ]:
                    with self.assertRaises(ValueError):
                        adapter.list_custom_reward_redemptions_page(
                            reward_id, after=cursor,
                        )
                request.assert_not_called()

    def test_status_agnostic_redemption_lookup_still_rejects_invalid_status(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {
                "data": [{
                    "id": "redemption-1", "broadcaster_id": "channel-1",
                    "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                    "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                    "status": "PENDING", "redeemed_at": "2026-12-24T00:00:00Z",
                    "user_input": "",
                }],
                "pagination": {},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page(
                        "reward-1", status=None, redemption_id="redemption-1",
                    )
            self.assertTrue(response.closed)
    def test_redemption_page_rejects_invalid_or_timezone_naive_timestamp(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter.broadcaster_oauth = broadcaster
            for timestamp in ("not-a-date", "2026-12-26T12:00:00", "2026-99-99T12:00:00Z"):
                response = self.Response(200, {
                    "data": [{
                        "id": "redemption-1", "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                        "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                        "status": "UNFULFILLED", "redeemed_at": timestamp,
                        "user_input": "",
                    }],
                    "pagination": {},
                })
                with patch("twitch_provider_adapter.requests.get", return_value=response):
                    with self.assertRaises(ConnectionError):
                        adapter.list_custom_reward_redemptions_page("reward-1")
                self.assertTrue(response.closed)

    def test_redemption_page_rejects_non_printable_ascii_response_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter.broadcaster_oauth = broadcaster
            for redemption_id in ("redemption with-space", "redemption-\u00e9", "redemption-\x7f"):
                response = self.Response(200, {
                    "data": [{
                        "id": redemption_id, "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                        "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                        "status": "UNFULFILLED", "redeemed_at": "2026-12-24T00:00:00Z",
                        "user_input": "",
                    }],
                    "pagination": {},
                })
                with patch("twitch_provider_adapter.requests.get", return_value=response):
                    with self.assertRaises(ConnectionError):
                        adapter.list_custom_reward_redemptions_page("reward-1")
                self.assertTrue(response.closed)

    def test_redemption_page_rejects_wrong_broadcaster_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter.broadcaster_oauth = broadcaster
            response = self.Response(200, {
                "data": [{
                    "id": "redemption-1", "broadcaster_id": "another-channel",
                    "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                    "user_id": "12345", "user_name": "Viewer", "user_login": "viewer",
                    "status": "UNFULFILLED", "redeemed_at": "2026-12-24T00:00:00Z",
                    "user_input": "",
                }],
                "pagination": {},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaisesRegex(ConnectionError, "failed validation"):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            self.assertTrue(response.closed)

    def test_redemption_page_rejects_malformed_user_fields(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            malformed = self.Response(200, {
                "data": [{
                    "id": "redemption-1", "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                    "user_id": "12345", "user_name": {"unexpected": "object"}, "user_login": "viewer",
                    "status": "UNFULFILLED", "redeemed_at": "2026-12-24T00:00:00Z",
                    "user_input": "",
                }],
                "pagination": {},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=malformed):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            self.assertTrue(malformed.closed)

    def test_redemption_page_rejects_repeated_cursor_and_wrong_status(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            wrong_status = self.Response(200, {
                "data": [{"id": "redemption-1", "reward": {"id": "reward-1", "title": "Bonus", "prompt": "", "cost": 100},
                          "user": {}, "status": "FULFILLED"}],
                "pagination": {},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=wrong_status):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page("reward-1", status="UNFULFILLED")
            self.assertTrue(wrong_status.closed)

            repeated_cursor = self.Response(200, {
                "data": [], "pagination": {"cursor": "same-page"},
            })
            with patch("twitch_provider_adapter.requests.get", return_value=repeated_cursor):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_reward_redemptions_page(
                        "reward-1", status="UNFULFILLED", after="same-page",
                    )
            self.assertTrue(repeated_cursor.closed)

    def test_redemption_page_rejects_malformed_cursor_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(ValueError):
                    adapter.list_custom_reward_redemptions_page(
                        "reward-1", after="bad cursor",
                    )
                get.assert_not_called()

    def test_subscriber_and_moderator_roles_use_separate_verified_grants(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = [
                "channel:read:subscriptions", "channel:read:vips", "moderation:read",
            ]
            # This separate moderator grant is not valid for Helix Get
            # Moderators; the endpoint requires the broadcaster's own token.
            moderator = FakeOAuth("moderator-account")
            moderator.store.status.return_value["scopes"] = ["moderator:read:moderators"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
                # No moderator OAuth grant is needed for Helix Get Moderators.
            )
            subscriber = self.Response(200, {"data": [{"user_id": "viewer-1"}]})
            moderator_response = self.Response(200, {"data": [{"user_id": "viewer-1"}]})
            with patch("twitch_provider_adapter.requests.get",
                       side_effect=[subscriber, moderator_response]) as get:
                self.assertTrue(adapter.resolve_reward_permission("subscriber", "viewer-1"))
                self.assertTrue(adapter.resolve_reward_permission("moderator", "viewer-1"))
            self.assertEqual(get.call_count, 2)
            self.assertTrue(subscriber.closed)
            self.assertTrue(moderator_response.closed)
            moderator_call = get.call_args_list[1]
            self.assertEqual(
                moderator_call.kwargs["headers"]["Authorization"],
                "Bearer " + broadcaster.get_valid_access_token(),
            )
            self.assertEqual(moderator_call.kwargs["params"]["broadcaster_id"], "channel-1")
            self.assertNotEqual(
                moderator_call.kwargs["headers"]["Authorization"],
                "Bearer " + moderator.get_valid_access_token(),
            )

    def test_moderator_role_lookup_accepts_manage_scope_alternative(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:manage:moderators"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {"data": [{"user_id": "viewer-1"}]})
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                self.assertTrue(adapter.resolve_reward_permission("moderator", "viewer-1"))
            self.assertTrue(response.closed)

    def test_moderator_role_lookup_rejects_moderator_grant_and_wrong_broadcaster_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = [
                "channel:read:subscriptions", "channel:read:vips",
            ]
            moderator = FakeOAuth("moderator-account")
            moderator.store.status.return_value["scopes"] = ["moderator:read:moderators"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
                moderation_oauth_client=moderator,
            )
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(PermissionError):
                    adapter.resolve_reward_permission("moderator", "viewer-1")
                get.assert_not_called()

            # Even a correctly scoped grant cannot be used if it belongs to
            # an account other than the broadcaster named by the endpoint.
            broadcaster.store.status.return_value = {
                "connected": True, "user_id": "someone-else",
                "scopes": ["moderation:read"], "missing_required_scopes": [],
            }
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(PermissionError):
                    adapter.resolve_reward_permission("moderator", "viewer-1")
                get.assert_not_called()

    def test_role_lookup_fails_closed_when_token_provider_raises(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:subscriptions"]
            broadcaster.get_valid_access_token = Mock(side_effect=RuntimeError("token failure"))
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(PermissionError):
                    adapter.resolve_reward_permission("subscriber", "viewer-1")
                get.assert_not_called()

    def test_role_lookup_rejects_empty_token_before_network(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:subscriptions"]
            broadcaster.get_valid_access_token = Mock(return_value="  ")
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(PermissionError):
                    adapter.resolve_reward_permission("subscriber", "viewer-1")
                get.assert_not_called()

    def test_role_lookup_rejects_malformed_scope_metadata_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = [
                "channel:read:subscriptions", 42,
            ]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaises(PermissionError):
                    adapter.resolve_reward_permission("subscriber", "viewer-1")
                get.assert_not_called()

    def test_role_lookup_normalizes_network_timeout(self):
        from requests import Timeout
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = [
                "channel:read:subscriptions",
            ]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with patch("twitch_provider_adapter.requests.get", side_effect=Timeout):
                with self.assertRaisesRegex(ConnectionError, "timed out"):
                    adapter.resolve_reward_permission("subscriber", "viewer-1")

    def test_moderator_status_does_not_imply_subscriber_or_vip(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = [
                "channel:read:subscriptions", "channel:read:vips",
            ]
            moderator = FakeOAuth("moderator-account")
            moderator.store.status.return_value["scopes"] = ["moderator:read:moderators"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
                moderation_oauth_client=moderator,
            )
            not_subscriber = self.Response(200, {"data": []})
            not_vip = self.Response(200, {"data": []})
            with patch("twitch_provider_adapter.requests.get",
                       side_effect=[not_subscriber, not_vip]) as get:
                self.assertFalse(adapter.resolve_reward_permission("subscriber", "viewer-1"))
                self.assertFalse(adapter.resolve_reward_permission("vip", "viewer-1"))
            self.assertEqual(get.call_count, 2)
            self.assertTrue(not_subscriber.closed)
            self.assertTrue(not_vip.closed)
            self.assertTrue(all(
                "moderation/moderators" not in call.args[0]
                for call in get.call_args_list
            ))

    def test_reward_discovery_uses_broadcaster_grant_and_caches_results(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {"data": [{
                "id": "reward-1", "broadcaster_id": "channel-1", "title": "Hydrate", "cost": 100,
                "is_enabled": True, "is_user_input_required": False,
                "prompt": "", "is_paused": False, "is_in_stock": True,
            }]})
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get:
                first = adapter.list_custom_rewards()
                second = adapter.list_custom_rewards()
            self.assertEqual(first, second)
            self.assertEqual(first[0]["id"], "reward-1")
            self.assertEqual(get.call_count, 1)
            self.assertEqual(get.call_args.kwargs["params"], {
                "broadcaster_id": "channel-1", "only_manageable_rewards": "true", "first": 50,
            })
            self.assertTrue(response.closed)

    def test_reward_discovery_rejects_wrong_broadcaster_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {"data": [{
                "id": "reward-1", "broadcaster_id": "another-channel",
                "title": "Hydrate", "cost": 100,
            }]})
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaisesRegex(ConnectionError, "invalid reward"):
                    adapter.list_custom_rewards(force_refresh=True)
            self.assertTrue(response.closed)

    def test_reward_discovery_rejects_duplicate_or_malformed_reward_ids(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            response = self.Response(200, {"data": [
                {"id": "reward-1", "broadcaster_id": "channel-1", "title": "One", "cost": 100},
                {"id": "reward-1", "broadcaster_id": "channel-1", "title": "Duplicate", "cost": 200},
            ]})
            with patch("twitch_provider_adapter.requests.get", return_value=response):
                with self.assertRaises(ConnectionError):
                    adapter.list_custom_rewards(force_refresh=True)
            self.assertTrue(response.closed)

    def test_reward_role_lookup_fails_closed_without_required_scope(self):
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            broadcaster = FakeOAuth("channel-1")
            broadcaster.store.status.return_value["scopes"] = []
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                broadcaster_oauth_client=broadcaster,
            )
            with self.assertRaises(PermissionError):
                adapter.resolve_reward_permission("subscriber", "viewer-1")
            self.assertTrue(adapter.resolve_reward_permission("broadcaster", "channel-1"))


if __name__ == "__main__":
    unittest.main()


class NativeTwitchSubscriptionCapabilityTests(unittest.TestCase):
    def test_event_capabilities_reflect_latest_subscription_attempts(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            adapter._websocket.optional_subscription_status = {
                "stream_lifecycle": {"status": "unavailable", "reason": "PermissionError"},
                "follows": {"status": "enabled", "reason": ""},
                "raids": {"status": "unavailable", "reason": "TwitchEventSubError"},
            }
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["stream.lifecycle"], "unsupported")
            self.assertEqual(states["channel.follow"], "supported")
            self.assertEqual(states["channel.raid"], "unsupported")

    def test_event_capabilities_are_unknown_before_subscription_attempt(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["stream.lifecycle"], "unknown")
            self.assertEqual(states["channel.follow"], "unknown")
            self.assertEqual(states["channel.raid"], "unknown")


class NativeTwitchBroadcasterCapabilityIsolationTests(unittest.TestCase):
    def test_partial_broadcaster_subscription_success_is_reported_per_capability(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            adapter._websocket.optional_subscription_status = {
                "reward_redemptions": {"status": "enabled", "reason": ""},
                "channel_subscriptions": {"status": "unavailable", "reason": "PermissionError"},
            }
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["channel.reward_redemption"], "supported")
            self.assertEqual(states["channel.subscription"], "unsupported")

    def test_broadcaster_capabilities_remain_unknown_before_attempt(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["channel.reward_redemption"], "unknown")
            self.assertEqual(states["channel.subscription"], "unknown")




class NativeTwitchBroadcasterStartupGrantTests(unittest.TestCase):
    def test_broadcaster_store_failure_does_not_abort_bot_chat_startup(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            broadcaster = FakeOAuth()
            broadcaster.store.status.side_effect = RuntimeError("store unavailable")
            socket = FakeSocket()
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=oauth,
                broadcaster_oauth_client=broadcaster, websocket_client=socket,
                chat_sender=Mock(),
            )
            adapter.connect()
            self.assertIsNone(socket.broadcaster_subscription_client)

    def test_malformed_broadcaster_grant_does_not_configure_eventsub(self):
        for status in (None, [], {"connected": True, "user_id": "channel-1",
                                  "scopes": "channel:read:redemptions"},
                       {"connected": True, "user_id": "other", "scopes": [],
                        "missing_required_scopes": []}):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as root:
                oauth = FakeOAuth()
                broadcaster = FakeOAuth()
                broadcaster.store.status.return_value = status
                socket = FakeSocket()
                adapter = NativeTwitchProviderAdapter(
                    data_dir=root, broadcaster_user_id="channel-1",
                    on_event=lambda event: None, oauth_client=oauth,
                    broadcaster_oauth_client=broadcaster, websocket_client=socket,
                    chat_sender=Mock(),
                )
                adapter.connect()
                self.assertIsNone(socket.broadcaster_subscription_client)


class NativeTwitchBroadcasterGrantValidationTests(unittest.TestCase):
    def make_adapter(self, root, oauth):
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            broadcaster_oauth_client=oauth, websocket_client=FakeSocket(),
            chat_sender=Mock(),
        )

    def test_subscriber_and_redemption_capabilities_fail_closed_on_bad_store(self):
        cases = (
            RuntimeError("store unavailable"),
            None,
            {"connected": True, "user_id": "channel-1", "scopes": "channel:read:subscriptions"},
            {"connected": True, "user_id": "other-channel",
             "scopes": ["channel:read:subscriptions", "channel:read:redemptions"]},
            {"connected": False, "user_id": "channel-1",
             "scopes": ["channel:read:subscriptions", "channel:read:redemptions"]},
            {"connected": True, "user_id": "channel-1",
             "scopes": ["channel:read:subscriptions", None]},
        )
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            adapter = self.make_adapter(root, oauth)
            for status in cases:
                with self.subTest(status=status):
                    if isinstance(status, Exception):
                        oauth.store.status.side_effect = status
                    else:
                        oauth.store.status.side_effect = None
                        oauth.store.status.return_value = status
                    states = {item.name: item.state for item in adapter.capabilities()}
                    self.assertEqual(states["channel.subscriber_count"], "unsupported")
                    self.assertEqual(states["channel.reward_redemption.reconciliation"], "unsupported")

    def test_read_only_redemption_grant_supports_reconciliation_capability(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1",
                "scopes": ["channel:read:redemptions"],
            }
            adapter = self.make_adapter(root, oauth)
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["channel.reward_redemption.reconciliation"], "supported")

    def test_valid_broadcaster_grant_enables_only_matching_capabilities(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "channel-1",
                "scopes": ["channel:read:subscriptions", "channel:read:redemptions"],
            }
            adapter = self.make_adapter(root, oauth)
            states = {item.name: item.state for item in adapter.capabilities()}
            self.assertEqual(states["channel.subscriber_count"], "supported")
            self.assertEqual(states["channel.reward_redemption.reconciliation"], "supported")



class NativeTwitchAggregateLookupTokenTests(unittest.TestCase):
    def make_adapter(self, root, oauth):
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="123",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            broadcaster_oauth_client=oauth, websocket_client=FakeSocket(),
            chat_sender=Mock(),
        )

    def test_aggregate_lookups_fail_closed_when_token_provider_raises(self):
        for method, scope in (
            ("get_subscriber_count", "channel:read:subscriptions"),
            ("get_follower_count", "moderator:read:followers"),
        ):
            with self.subTest(method=method), tempfile.TemporaryDirectory() as root:
                oauth = FakeOAuth("123")
                oauth.store.status.return_value["scopes"] = [scope]
                oauth.get_valid_access_token.side_effect = RuntimeError("secret detail")
                adapter = self.make_adapter(root, oauth)
                with self.assertRaisesRegex(PermissionError, "access token is unavailable"):
                    getattr(adapter, method)("123")

    def test_aggregate_lookups_reject_empty_and_non_string_tokens(self):
        for token in ("", "   ", None, 123):
            for method, scope in (
                ("get_subscriber_count", "channel:read:subscriptions"),
                ("get_follower_count", "moderator:read:followers"),
            ):
                with self.subTest(token=token, method=method), tempfile.TemporaryDirectory() as root:
                    oauth = FakeOAuth("123")
                    oauth.store.status.return_value["scopes"] = [scope]
                    oauth.get_valid_access_token.return_value = token
                    adapter = self.make_adapter(root, oauth)
                    with self.assertRaisesRegex(PermissionError, "access token is unavailable"):
                        getattr(adapter, method)("123")


class NativeTwitchRedemptionTokenSafetyTests(unittest.TestCase):
    def make_adapter(self, root, oauth):
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="123",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            broadcaster_oauth_client=oauth, websocket_client=FakeSocket(),
            chat_sender=Mock(),
        )

    def test_redemption_listing_rejects_token_provider_failure_before_http(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            Path(root, "twitch-app-credentials.json").write_text(
                '{"client_id":"client-1","client_secret":"secret"}')
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            oauth.get_valid_access_token.side_effect = RuntimeError("secret")
            adapter = self.make_adapter(root, oauth)
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaisesRegex(PermissionError, "access token is unavailable"):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            get.assert_not_called()

    def test_transient_broadcaster_oauth_refresh_is_not_misreported_as_permission_error(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "twitch-app-credentials.json").write_text(
                '{"client_id":"client-1","client_secret":"secret"}')
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"] = ["channel:read:redemptions"]
            oauth.get_valid_access_token.side_effect = TwitchUserOAuthTransientError(
                "sanitized temporary OAuth outage")
            adapter = self.make_adapter(root, oauth)
            with patch("twitch_provider_adapter.requests.get") as get:
                with self.assertRaisesRegex(ConnectionError, "temporarily unavailable"):
                    adapter.list_custom_reward_redemptions_page("reward-1")
            get.assert_not_called()

    def test_redemption_mutation_rejects_invalid_token_before_http(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            Path(root, "twitch-app-credentials.json").write_text(
                '{"client_id":"client-1","client_secret":"secret"}')
            oauth = FakeOAuth("123")
            oauth.store.status.return_value["scopes"] = ["channel:manage:redemptions"]
            oauth.get_valid_access_token.return_value = ""
            adapter = self.make_adapter(root, oauth)
            with patch("twitch_provider_adapter.requests.patch") as patch_request:
                with self.assertRaisesRegex(PermissionError, "access token is unavailable"):
                    adapter.update_custom_reward_redemption("reward-1", "redemption-1", "FULFILLED")
            patch_request.assert_not_called()


class NativeTwitchAdapterDiagnosticsTests(unittest.TestCase):
    def test_eventsub_diagnostics_are_bounded_and_allowlisted(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=Mock(), chat_sender=Mock(),
            )
            adapter._websocket.diagnostics.return_value = {
                "state": "stopping",
                "worker_alive": False,
                "registered_socket_count": 0,
                "pending_socket_close_count": 2,
                "shutdown_detail": "socket_close_pending",
                "secret": "must-not-escape",
            }
            result = adapter.diagnostics()
            self.assertEqual(
                {key: result[key] for key in (
                    "transport", "state", "worker_alive",
                    "registered_socket_count", "pending_socket_close_count",
                    "shutdown_detail",
                )},
                {
                    "transport": "eventsub",
                    "state": "stopping",
                    "worker_alive": False,
                    "registered_socket_count": 0,
                    "pending_socket_close_count": 2,
                    "shutdown_detail": "socket_close_pending",
                },
            )
            self.assertNotIn("secret", result)
            adapter._websocket.diagnostics.return_value["pending_socket_close_count"] = 99999
            self.assertEqual(adapter.diagnostics()["pending_socket_close_count"], 0)

    def test_diagnostics_merge_bot_and_broadcaster_subscription_health(self):
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
            credentials.chmod(0o600)
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=Mock(), chat_sender=Mock(),
            )
            adapter._websocket = Mock()
            adapter._websocket.diagnostics.return_value = {
                "state": "connected", "worker_alive": True,
                "optional_subscription_status": {
                    "chat_notifications": {"status": "enabled"},
                    "chat_message_delete": {"status": "enabled"},
                },
                "broadcaster_subscriptions_status": "not_configured",
            }
            adapter._broadcaster_websocket = Mock()
            adapter._broadcaster_websocket.diagnostics.return_value = {
                "state": "connected", "worker_alive": True,
                "optional_subscription_status": {
                    "channel_subscriptions": {"status": "enabled"},
                    "ad_breaks": {"status": "unavailable", "reason": "authorization_requirement"},
                },
                "broadcaster_subscriptions_status": "partial",
                "broadcaster_subscriptions_error": "authorization_requirement",
            }

            result = adapter.diagnostics()

            self.assertEqual(result["optional_subscription_status"], {
                "chat_notifications": {"status": "enabled"},
                "chat_message_delete": {"status": "enabled"},
                "channel_subscriptions": {"status": "enabled"},
                "ad_breaks": {"status": "unavailable", "reason": "authorization_requirement"},
            })
            self.assertEqual(result["broadcaster_subscriptions_status"], "partial")
            self.assertEqual(result["broadcaster_subscriptions_error"], "authorization_requirement")
            self.assertEqual(result["broadcaster_eventsub_state"], "connected")
            self.assertTrue(result["broadcaster_eventsub_worker_alive"])

    def test_default_chat_sender_uses_runtime_data_directory_for_durable_metrics(self):
        with tempfile.TemporaryDirectory() as root:
            credentials = Path(root) / "twitch-app-credentials.json"
            credentials.write_text('{"client_id":"client-1","client_secret":"secret"}', encoding="utf-8")
            credentials.chmod(0o600)
            with patch("twitch_provider_adapter.TwitchChatSender") as sender_factory:
                NativeTwitchProviderAdapter(
                    data_dir=root, broadcaster_user_id="channel-1",
                    on_event=lambda _event: None, oauth_client=FakeOAuth(),
                )
            self.assertEqual(
                sender_factory.call_args.kwargs["metrics_path"],
                Path(root) / "twitch-chat-delivery-metrics.json",
            )

    def test_adapter_diagnostics_include_bounded_connection_history(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics = Mock(return_value={
                "connection_history": [{
                    "at": "2026-12-29T00:15:00+00:00", "from": "reconnecting",
                    "to": "connected", "category": "recovered",
                }, {"at": "secret", "from": "provider-secret", "to": "connected",
                    "category": "recovered"}],
                "connection_transition_count": 8,
                "connection_duration": {
                    "state": "connected", "state_since": "2026-12-29T00:15:00+00:00",
                    "state_duration_seconds": 18.5, "session_uptime_seconds": 18.5,
                    "outage_duration_seconds": None,
                },
                "connection_reliability": {
                    "sample_sessions": 2, "sample_outages": 2, "history_window": 6,
                    "average_session_uptime_seconds": 10.0,
                    "average_outage_seconds": 15.0, "longest_outage_seconds": 20.0,
                },
                "connection_history_storage": {
                    "status": "healthy", "failures": 0, "dirty": False,
                },
            })
            result = adapter.diagnostics()
            self.assertEqual(len(result["connection_history"]), 1)
            self.assertEqual(result["connection_transition_count"], 8)
            self.assertEqual(result["connection_duration"]["session_uptime_seconds"], 18.5)
            self.assertIsNone(result["connection_duration"]["outage_duration_seconds"])
            self.assertEqual(result["connection_reliability"]["average_outage_seconds"], 15.0)
            self.assertEqual(result["connection_reliability"]["sample_sessions"], 2)
            self.assertEqual(result["connection_history_storage"]["status"], "healthy")
            adapter._websocket.diagnostics.return_value = {
                "connection_duration": {"state": [], "session_uptime_seconds": 1},
            }
            self.assertNotIn("connection_duration", adapter.diagnostics())

    def test_adapter_diagnostics_include_aggregate_chat_delivery_metrics(self):
        with tempfile.TemporaryDirectory() as root:
            sender = Mock()
            sender.delivery_health.return_value = {
                "attempts": 3, "sent": 1, "rejected": 1,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 1,
            }
            adapter = self.make_adapter(root, sender=sender)
            result = adapter.diagnostics()
            self.assertEqual(result["chat_delivery_metrics"], sender.delivery_health.return_value)
            sender.delivery_health.return_value = {"attempts": -1, "sent": 0}
            self.assertEqual(adapter.diagnostics()["chat_delivery_metrics"], {
                "attempts": 0, "sent": 0, "rejected": 0,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
            })

    def test_adapter_diagnostics_include_bounded_chat_delivery_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            sender = Mock()
            sender.cooldown_health.return_value = {"active": True, "remaining_seconds": 18.26}
            adapter = self.make_adapter(root, sender=sender)
            result = adapter.diagnostics()
            self.assertEqual(result["chat_delivery_cooldown"], {
                "active": True, "remaining_seconds": 18.3,
            })
            sender.cooldown_health.return_value = {
                "active": True, "remaining_seconds": float("inf"),
            }
            self.assertEqual(adapter.diagnostics()["chat_delivery_cooldown"], {
                "active": False, "remaining_seconds": 0.0,
            })

    def test_runtime_health_exposes_bounded_chat_delivery_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            sender = Mock()
            sender.cooldown_health.return_value = {
                "active": True, "remaining_seconds": 12.34,
            }
            adapter = self.make_adapter(root, sender=sender)
            health = adapter.runtime_health()
            self.assertEqual(health["chat_delivery_cooldown"], {
                "active": True, "remaining_seconds": 12.3,
            })
            sender.cooldown_health.return_value = {
                "active": True, "remaining_seconds": float("nan"),
            }
            health = adapter.runtime_health()
            self.assertEqual(health["chat_delivery_cooldown"], {
                "active": False, "remaining_seconds": 0.0,
            })

    def test_runtime_health_combines_reconciliation_and_bounded_admission_metrics(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.return_value = {
                "state": "connected",
                "worker_alive": True,
                "registered_socket_count": 1,
                "notifications": {
                    "admitted": 12,
                    "rejected": 3,
                    "callback_errors": 1,
                    "duplicates_suppressed": 4,
                    "pending_admissions": 2,
                    "pending_admission_limit": 64,
                    "pending_admission_overflow": 5,
                    "pending_admission_overflow_by_type": {
                        "channel.channel.chat.message": 2,
                        "channel.channel_points_custom_reward_redemption.add": 3,
                        "bad": "untrusted",
                    },
                    "retry_attempts": 17,
                    "retry_admitted": 9,
                    "retry_last_outcome": "backpressured",
                    "retry_last_attempt_at": 1_800_000_000.12345,
                    "retry_last_success_at": 1_800_000_000.0,
                    "pending_admission_batch_size": 8,
                    "storage_status": "ready",
                    "storage_pending": True,
                },
            }
            adapter._redemption_reconcile_health.update({
                "state": "degraded", "consecutive_failures": 2,
                "last_result": {"error": "TimeoutError"},
            })

            health = adapter.runtime_health()

            self.assertEqual(health["transport"], "eventsub")
            self.assertEqual(health["transport_diagnostics"]["state"], "connected")
            self.assertEqual(health["redemption_reconciliation"]["state"], "degraded")
            self.assertEqual(health["redemption_reconciliation"]["last_result"], {
                "error": "TimeoutError",
            })
            self.assertEqual(health["notification_admission"], {
                "admitted": 12, "rejected": 3, "callback_errors": 1,
                "duplicates_suppressed": 4, "pending_admissions": 2,
                "pending_admission_limit": 64, "pending_admission_overflow": 5,
                "pending_admission_overflow_by_type": {
                    "channel.channel.chat.message": 2,
                    "channel.channel_points_custom_reward_redemption.add": 3,
                },
                "retry_attempts": 17, "retry_admitted": 9,
                "retry_last_outcome": "backpressured",
                "retry_last_attempt_at": 1_800_000_000.123,
                "retry_last_success_at": 1_800_000_000.0,
                "pending_admission_batch_size": 8,
                "storage_status": "ready", "storage_pending": True,
            })

            # Terminal rejections are not backpressure and must remain visible
            # as a distinct, bounded health outcome rather than "unknown".
            adapter._websocket.diagnostics.return_value["notifications"]["retry_last_outcome"] = "terminal_rejection"
            admission = adapter.runtime_health()["notification_admission"]
            self.assertEqual(admission["retry_last_outcome"], "terminal_rejection")

    def test_diagnostics_fail_closed_on_unhashable_state_and_shutdown_values(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=Mock(), chat_sender=Mock(),
            )
            for state, detail in (([], "stopped"), ({"state": "connected"}, "none"),
                                  ("connected", []), ("stopped", {"detail": "none"})):
                with self.subTest(state=state, detail=detail):
                    adapter._websocket.diagnostics.return_value = {
                        "state": state, "shutdown_detail": detail,
                        "worker_alive": False,
                    }
                    result = adapter.diagnostics()
                    expected_state = state if isinstance(state, str) and state in {
                        "connecting", "awaiting_welcome", "subscribing", "connected",
                        "reconnecting", "stopping", "stopped",
                        "authorization_revoked", "authorization_error",
                    } else "unknown"
                    expected_detail = detail if isinstance(detail, str) and detail in {
                        "socket_close_pending", "socket_close_failed",
                        "worker_stopping", "stopped", "none",
                    } else "unknown"
                    self.assertEqual(result["state"], expected_state)
                    self.assertEqual(result["shutdown_detail"], expected_detail)


    def test_old_eventsub_worker_callbacks_are_rejected_across_failed_shutdown_retry(self):
        from provider_registry import ProviderRegistry

        with tempfile.TemporaryDirectory() as root:
            socket = FakeSocket()
            socket.stop = Mock(side_effect=[False, True])
            adapter = self.make_adapter(root, socket=socket)
            registry = ProviderRegistry()
            identity = registry.register(adapter)
            registry.connect(identity)
            old_worker_status = socket.on_status

            with self.assertRaises(RuntimeError):
                registry.disconnect(identity)
            self.assertEqual(registry.health_snapshot()[0]["state"], "error")

            # The original EventSub worker still owns its connect-generation
            # callback. Neither progress nor a terminal "stopped" report from
            # it may overwrite the failed shutdown or its retry.
            old_worker_status("connected")
            self.assertEqual(registry.health_snapshot()[0]["state"], "error")

            registry.disconnect(identity)
            old_worker_status("stopped")
            health = registry.health_snapshot()[0]
            self.assertEqual(health["state"], "registered")
            self.assertEqual(health["last_error"], "")


class NativeTwitchAdapterShutdownPropagationTests(unittest.TestCase):
    def test_disconnect_raises_when_eventsub_worker_does_not_stop(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            adapter._websocket.stop = Mock(return_value=False)

            with self.assertRaisesRegex(RuntimeError, "did not stop cleanly"):
                adapter.disconnect()

            adapter._websocket.stop.assert_called_once_with()


class NativeTwitchChatHttpDeliveryClassificationTests(unittest.TestCase):
    class Response:
        def __init__(self, status_code):
            self.status_code = status_code
            self.closed = False
        def close(self):
            self.closed = True

    def make_sender(self, status_code):
        from twitch_chat_sender import TwitchChatSender
        session = Mock()
        response = self.Response(status_code)
        session.post.return_value = response
        sender = TwitchChatSender(
            "client-1", FakeOAuth(), "channel-1", session=session,
        )
        return sender, session, response

    def test_server_errors_are_ambiguous_and_not_automatically_retryable(self):
        for status_code in (500, 502, 503, 504):
            with self.subTest(status_code=status_code):
                sender, session, response = self.make_sender(status_code)
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "unknown")
                self.assertIn("delivery outcome is unknown", result.detail)
                session.post.assert_called_once()
                self.assertTrue(response.closed)

    def test_explicit_rate_limit_response_remains_retryable(self):
        sender, session, response = self.make_sender(429)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertIn("rate limit", result.detail)
        session.post.assert_called_once()
        self.assertTrue(response.closed)


class NativeTwitchAdapterChatSenderBoundaryTests(unittest.TestCase):
    def make_adapter(self, chat_sender):
        root = tempfile.TemporaryDirectory()
        Path(root.name, "twitch_credentials.json").write_text(
            '{"client_id":"fixture","client_secret":"secret"}')
        adapter = NativeTwitchProviderAdapter(
            data_dir=root.name, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            websocket_client=FakeSocket(), chat_sender=chat_sender,
        )
        self.addCleanup(root.cleanup)
        return adapter

    def test_unexpected_sender_exception_becomes_sanitized_unknown_result(self):
        sender = Mock()
        sender.send_chat.side_effect = RuntimeError("private sender internals")
        adapter = self.make_adapter(sender)
        result = adapter.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("private sender internals", result.detail)
        sender.send_chat.assert_called_once()

    def test_invalid_sender_result_becomes_unknown(self):
        sender = Mock()
        sender.send_chat.return_value = {"status": "sent"}
        adapter = self.make_adapter(sender)
        result = adapter.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertIn("invalid delivery result", result.detail)


class NativeTwitchEventAccountBoundaryTests(unittest.TestCase):
    def test_adapter_rejects_events_without_exact_verified_account_identity(self):
        received = []
        with tempfile.TemporaryDirectory() as root:
            Path(root, "twitch_credentials.json").write_text(
                '{"client_id":"fixture","client_secret":"secret"}')
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=received.append, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(),
            )
            valid = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel-1", account_id="channel-1",
                data={"broadcaster_user_id":"channel-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
            missing_account = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel-1", data={"broadcaster_user_id":"channel-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
            other_account = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel-1", account_id="channel-2",
                data={"broadcaster_user_id":"channel-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
            other_channel = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel-2", account_id="channel-1",
                data={"broadcaster_user_id":"channel-1"},,
            actor_id=None, occurred_at=None, delivery_id=None,
        )
            adapter._receive_normalized_event(missing_account)
            adapter._receive_normalized_event(other_account)
            adapter._receive_normalized_event(other_channel)
            adapter._receive_normalized_event(object())
            adapter._receive_normalized_event(valid)
        self.assertEqual(received, [valid])


class NativeTwitchAdapterCloseDiagnosticNormalizationTests(unittest.TestCase):
    def make_adapter(self, root):
        Path(root, "twitch-app-credentials.json").write_text('{"client_id":"client-1","client_secret":"secret"}')
        Path(root, "twitch-app-credentials.json").chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            websocket_client=Mock(), chat_sender=Mock(),
        )

    def test_mixed_diagnostic_types_are_sanitized_and_sorted(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.return_value = {
                "state": "stopping", "socket_close_error_count": 3,
                "socket_close_error": "RuntimeError",
                "socket_close_error_types": ["RuntimeError", 7, "OSError", "bad type", "OSError"],
            }
            result = adapter.diagnostics()
            self.assertEqual(result["socket_close_error_types"], ["OSError", "RuntimeError"])
            self.assertEqual(result["socket_close_error"], "RuntimeError")

    def test_legacy_scalar_fills_missing_type_list_and_zero_count_clears_stale_fields(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.return_value = {
                "state": "stopping", "socket_close_error_count": 1,
                "socket_close_error": "OSError",
            }
            result = adapter.diagnostics()
            self.assertEqual(result["socket_close_error_types"], ["OSError"])
            adapter._websocket.diagnostics.return_value.update({
                "socket_close_error_count": 0,
                "socket_close_error": "OSError",
                "socket_close_error_types": ["OSError"],
            })
            cleared = adapter.diagnostics()
            self.assertEqual(cleared["socket_close_error"], "")
            self.assertEqual(cleared["socket_close_error_types"], [])

    def test_positive_count_without_valid_summary_uses_unknown_marker(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.return_value = {
                "state": "stopping", "socket_close_error_count": 2,
                "socket_close_error": "not a class!", "socket_close_error_types": [None, 4],
            }
            result = adapter.diagnostics()
            self.assertEqual(result["socket_close_error"], "UnknownError")
            self.assertEqual(result["socket_close_error_types"], ["UnknownError"])

    def test_diagnostics_reader_base_exception_returns_complete_fallback_schema(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.side_effect = SystemExit()
            result = adapter.diagnostics()
            self.assertEqual(result["socket_close_error_count"], 0)
            self.assertEqual(result["socket_close_error"], "")
            self.assertEqual(result["socket_close_error_types"], [])


class NativeTwitchRedemptionRecoveryBoundaryTests(unittest.TestCase):
    def test_recovery_rejects_record_for_different_reward(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "redemption-1", "broadcaster_id": "channel-1",
                    "reward_id": "other-reward", "status": "UNFULFILLED",
                }],
                "next_cursor": "",
            })
            adapter._redemption_status_store.record_confirmed_status = Mock()
            with self.assertRaisesRegex(ConnectionError, "mismatched identity or state"):
                adapter.recover_custom_reward_redemption("reward-1", "redemption-1")
            adapter._redemption_status_store.record_confirmed_status.assert_not_called()
            adapter.list_custom_reward_redemptions_page.assert_called_once_with(
                "reward-1", status="UNFULFILLED", first=1,
                redemption_id="redemption-1",
            )


    def test_recovery_rejects_record_for_different_broadcaster(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="123",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [{
                    "id": "redemption-1", "broadcaster_id": "999",
                    "reward_id": "456", "status": "UNFULFILLED",
                }],
                "next_cursor": "",
            })
            adapter._redemption_status_store.record_confirmed_status = Mock()
            with self.assertRaisesRegex(ConnectionError, "mismatched identity or state"):
                adapter.recover_custom_reward_redemption("456", "redemption-1")
            adapter._redemption_status_store.record_confirmed_status.assert_not_called()

    def test_recovery_rejects_duplicate_records_even_when_identity_matches(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="123",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            record = {"id": "redemption-1", "broadcaster_id": "123", "reward_id": "456", "status": "UNFULFILLED"}
            adapter.list_custom_reward_redemptions_page = Mock(return_value={
                "redemptions": [record, dict(record)], "next_cursor": "",
            })
            adapter._redemption_status_store.record_confirmed_status = Mock()
            with self.assertRaisesRegex(ConnectionError, "mismatched identity or state"):
                adapter.recover_custom_reward_redemption("456", "redemption-1")
            adapter._redemption_status_store.record_confirmed_status.assert_not_called()

    def test_stale_recovery_response_reports_newer_eventsub_state(self):
        with tempfile.TemporaryDirectory() as root:
            received = []
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="123",
                on_event=received.append, oauth_client=FakeOAuth(),
                websocket_client=FakeSocket(), chat_sender=Mock(),
            )
            def recovery_page(*args, **kwargs):
                adapter._receive_normalized_event(NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.reward_redemption_update",
                    channel_id="123", account_id="123", actor_id="viewer-1",
                    occurred_at="2999-01-01T00:00:00Z",
                    delivery_id="eventsub-newer",
                    data={
                        "broadcaster_user_id": "123",
                        "redemption_id": "redemption-1",
                        "status": "canceled",
                        "reward": {"id": "456", "title": "Bonus", "cost": 100},
                    },,
            actor_id=None,
        ))
                return {"redemptions": [{
                    "id": "redemption-1", "reward_id": "456",
                    "status": "UNFULFILLED",
                }], "next_cursor": ""}
            adapter.list_custom_reward_redemptions_page = Mock(side_effect=recovery_page)

            result = adapter.recover_custom_reward_redemption("456", "redemption-1")

            self.assertEqual(result["status"], "CANCELED")
            self.assertTrue(result["confirmed"])
            self.assertFalse(result["state_current"])
            self.assertTrue(result["stale"])
            self.assertEqual(adapter._redemption_status_store.get(
                "123", "redemption-1")["status"], "canceled")





class TwitchModerationCapabilityReportingTests(unittest.TestCase):
    def test_malformed_moderator_grants_report_unsupported_without_raising(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1", on_event=lambda event: None,
                oauth_client=FakeOAuth(), moderation_oauth_client=FakeOAuth(),
                moderation_client=Mock(),
            )
            for grant in (None, [], {"connected": True, "scopes": "moderator:manage:banned_users"},
                          {"connected": True, "scopes": [None, "moderator:manage:banned_users"]},
                          {"connected": False, "scopes": ["moderator:manage:banned_users"]},
                          {"connected": True, "user_id": "²002",
                           "scopes": ["moderator:manage:banned_users"]}):
                adapter._moderation_oauth.store.status.return_value = grant
                capability = next(item for item in adapter.capabilities()
                                  if item.name == "chat.moderation")
                self.assertEqual(capability.state, "unsupported")

    def test_moderator_status_store_exception_reports_unsupported(self):
        with tempfile.TemporaryDirectory() as root:
            moderator_oauth = FakeOAuth()
            moderator_oauth.store.status.side_effect = RuntimeError("credential store failure")
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1", on_event=lambda event: None,
                oauth_client=FakeOAuth(), moderation_oauth_client=moderator_oauth,
                moderation_client=Mock(),
            )
            capability = next(item for item in adapter.capabilities()
                              if item.name == "chat.moderation")
            self.assertEqual(capability.state, "unsupported")

    def test_moderation_capability_requires_all_core_operations(self):
        class PartialModerationClient:
            def timeout_user(self, *args, **kwargs):
                pass
            def ban_user(self, *args, **kwargs):
                pass

        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "2002",
                "scopes": ["moderator:manage:banned_users"],
            }
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                moderation_oauth_client=oauth,
                moderation_client=PartialModerationClient(),
            )
            capability = next(item for item in adapter.capabilities()
                              if item.name == "chat.moderation")
            self.assertEqual(capability.state, "unsupported")


    def test_moderation_capability_reports_unknown_when_grant_status_unreadable(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.side_effect = RuntimeError("private token store failure")
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                moderation_oauth_client=oauth, moderation_client=Mock(),
            )
            capability = next(item for item in adapter.capabilities()
                              if item.name == "chat.moderation")
            self.assertEqual(capability.state, "unknown")
            self.assertNotIn("private", capability.reason.lower())

    def test_moderation_capability_reports_unknown_for_malformed_grant_metadata(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = FakeOAuth()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "not-a-twitch-id",
                "scopes": ["moderator:manage:banned_users"],
            }
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1",
                on_event=lambda event: None, oauth_client=FakeOAuth(),
                moderation_oauth_client=oauth, moderation_client=Mock(),
            )
            capability = next(item for item in adapter.capabilities()
                              if item.name == "chat.moderation")
            self.assertEqual(capability.state, "unknown")


    def test_valid_moderator_grant_reports_supported(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = NativeTwitchProviderAdapter(
                data_dir=root, broadcaster_user_id="channel-1", on_event=lambda event: None,
                oauth_client=FakeOAuth(), moderation_oauth_client=FakeOAuth(),
                moderation_client=Mock(),
            )
            adapter._moderation_oauth.store.status.return_value = {
                "connected": True, "user_id": "2002",
                "scopes": ["moderator:manage:banned_users"],
            }
            capability = next(item for item in adapter.capabilities()
                              if item.name == "chat.moderation")
            self.assertEqual(capability.state, "supported")


def test_native_unban_mapping_preserves_unknown_ban_details_as_none():
    from provider_contracts import NormalizedEvent
    from twitch_provider_adapter import normalized_twitch_event_to_runtime

    event = NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.unban",
        channel_id="123", account_id="123", actor_id="789",
        occurred_at="2026-12-27T00:00:00Z", delivery_id="delivery-unban",
        data={"broadcaster_user_id": "123", "user_id": "789", "user_login": "viewer",
              "user_name": "Viewer", "moderator_user_id": "456", "moderator_user_login": "mod",
              "moderator_user_name": "Mod", "reason": None, "is_permanent": None,
              "ends_at": None, "banned_at": None},,
            actor_id=None, delivery_id=None,
        )
    mapped = normalized_twitch_event_to_runtime(event)
    assert mapped["type"] == "Unban"
    assert mapped["data"]["reason"] is None
    assert mapped["data"]["is_permanent"] is None
    assert mapped["data"]["banned_at"] is None


def test_native_ban_mapping_requires_complete_timeout_semantics():
    import pytest
    from provider_contracts import NormalizedEvent
    from twitch_provider_adapter import normalized_twitch_event_to_runtime

    base = {"broadcaster_user_id": "123", "user_id": "789", "user_login": "viewer",
            "user_name": "Viewer", "moderator_user_id": "456", "moderator_user_login": "mod",
            "moderator_user_name": "Mod", "reason": "", "is_permanent": False,
            "ends_at": "2026-12-27T00:05:00Z", "banned_at": "2026-12-27T00:00:00Z"}
    for patch in ({"ends_at": None}, {"banned_at": None}, {"is_permanent": True}):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.ban",
            channel_id="123", account_id="123", actor_id="789",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="delivery-ban",
            data={**base, **patch},,
            actor_id=None, delivery_id=None,
        )
        with pytest.raises(ValueError):
            normalized_twitch_event_to_runtime(event)


def test_native_ban_and_unban_mapping_include_broadcaster_identity():
    from provider_contracts import NormalizedEvent
    from twitch_provider_adapter import normalized_twitch_event_to_runtime

    for event_type, ban_fields in (
        ("channel.ban", {
            "reason": "spam", "is_permanent": True, "ends_at": None,
            "banned_at": "2026-12-27T00:00:00Z",
        }),
        ("channel.unban", {
            "reason": None, "is_permanent": None, "ends_at": None,
            "banned_at": None,
        }),
    ):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="123", account_id="123", actor_id="789",
            occurred_at="2026-12-27T00:00:00Z", delivery_id="delivery-mod",
            data={
                "broadcaster_user_id": "123", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "789",
                "user_login": "viewer", "user_name": "Viewer",
                "moderator_user_id": "456", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator", **ban_fields,
            },,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["broadcaster"], {
            "userId": "123", "userLogin": "channel", "userName": "Channel",
        })

def test_native_moderation_event_maps_to_provider_marked_runtime_envelope():
    from provider_contracts import NormalizedEvent
    from twitch_provider_adapter import normalized_twitch_event_to_runtime

    event = NormalizedEvent(
        provider="twitch", platform="twitch", event_type="channel.ban",
        channel_id="123", account_id="123", actor_id="789",
        occurred_at="2026-12-27T00:00:00Z", delivery_id="delivery-ban",
        data={"broadcaster_user_id": "123", "user_id": "789", "user_login": "viewer",
              "user_name": "Viewer", "moderator_user_id": "456", "moderator_user_login": "mod",
              "moderator_user_name": "Mod", "reason": "spam", "is_permanent": True, "ends_at": None,
              "banned_at": "2026-12-27T00:00:00Z"},,
            actor_id=None, delivery_id=None,
        )
    mapped = normalized_twitch_event_to_runtime(event)
    assert mapped["type"] == "Ban"
    assert mapped["delivery_id"] == "delivery-ban"
    assert mapped["data"]["meta"]["provider"] == "twitch"
    assert mapped["data"]["user"]["userId"] == "789"
    assert mapped["data"]["reason"] == "spam"


class NativeTwitchAutoModMappingTests(unittest.TestCase):
    def test_automod_hold_and_decision_map_to_native_runtime_events(self):
        base = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "held-1", "message": {"text": "held content"},
        }
        hold = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.hold",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-27T02:00:00Z", delivery_id="delivery-hold",
            data={**base, "held_at": "2026-12-27T02:00:00Z",
                  "level": 3, "category": "aggressive"},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(hold)
        self.assertEqual(mapped["type"], "AutoModMessageHold")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["automod"]["message"]["text"], "held content")
        update = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.update",
            channel_id="100", account_id="100", actor_id="300",
            occurred_at="2026-12-27T02:01:00Z", delivery_id="delivery-update",
            data={**base, "status": "denied"},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(update)
        self.assertEqual(mapped["type"], "AutoModMessageUpdate")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["automod"]["status"], "denied")

    def test_automod_hold_rejects_non_rfc3339_timestamp_shapes(self):
        base = {
            "broadcaster_user_id": "100", "moderator_user_id": "200",
            "user_id": "300", "message_id": "held-1",
            "message": {"text": "held content"}, "level": 3,
            "category": "aggressive",
        }
        for held_at in (
            "2026-12-27 02:00:00Z",
            "20261227T020000Z",
            "2026-12-27T02:00:00",
            "2026-12-27T02:00:00+0000",
        ):
            with self.subTest(held_at=held_at):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="automod.message.hold",
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-27T02:00:00Z", delivery_id="delivery-invalid-shape",
                    data={**base, "held_at": held_at},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_automod_hold_rejects_invalid_or_timezone_naive_held_at(self):
        base = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "user_id": "300", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "held-1", "message": {"text": "held content"},
            "level": 3, "category": "aggressive",
        }
        for held_at in ("not-a-date", "2026-12-27T02:00:00", " "):
            with self.subTest(held_at=held_at):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="automod.message.hold",
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-27T02:00:00Z", delivery_id="delivery-invalid-time",
                    data={**base, "held_at": held_at},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_automod_hold_rejects_levels_outside_twitch_range(self):
        for level in (-1, 5, 100, True, 3.5):
            with self.subTest(level=level), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(level=level))

    def test_automod_decision_rejects_non_string_and_unhashable_status_values(self):
        base = {
            "broadcaster_user_id": "100", "moderator_user_id": "200",
            "user_id": "300", "message": {"text": "held content"},
        }
        for status in (None, 1, [], {}, ["approved"], {"status": "approved"}):
            with self.subTest(status=status):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="automod.message.update",
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-27T02:01:00Z", delivery_id="delivery-invalid",
                    data={**base, "status": status},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)


class NativeTwitchRoleEventMappingTests(unittest.TestCase):
    def test_role_events_reject_incomplete_participant_identity(self):
        for event_type in ("channel.vip.add", "channel.vip.remove",
                           "channel.moderator.add", "channel.moderator.remove"):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100",
                    occurred_at="2026-12-27T06:00:00Z", delivery_id="role-event",
                    data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                          "broadcaster_user_name": "Channel", "user_id": "200",
                          "user_login": "", "user_name": "Moderator"},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_role_events_preserve_complete_participant_identity(self):
        for event_type, expected in (("channel.vip.add", "VIPAdded"),
                                     ("channel.moderator.remove", "ModeratorRemoved")):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100",
                    occurred_at="2026-12-27T06:00:00Z", delivery_id="role-event",
                    data={"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                          "broadcaster_user_name": "Channel", "user_id": "200",
                          "user_login": "mod", "user_name": "Moderator"},,
            actor_id=None, delivery_id=None,
        )
                mapped = normalized_twitch_event_to_runtime(event)
                self.assertEqual(mapped["type"], expected)
                self.assertEqual(mapped["data"]["user"]["userId"], "200")
                self.assertEqual(mapped["data"]["user"]["userLogin"], "mod")
                self.assertEqual(mapped["data"]["user"]["userName"], "Moderator")


class NativeTwitchRoleEventBroadcasterValidationTests(unittest.TestCase):
    def test_role_events_reject_incomplete_broadcaster_identity(self):
        for event_type in ("channel.vip.add", "channel.vip.remove",
                           "channel.moderator.add", "channel.moderator.remove"):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100",
                    occurred_at="2026-12-27T06:10:00Z", delivery_id="role-event",
                    data={"broadcaster_user_id": "100", "broadcaster_user_login": "",
                          "broadcaster_user_name": "Channel", "user_id": "200",
                          "user_login": "mod", "user_name": "Moderator"},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)


class NativeTwitchShieldModeIdentityValidationTests(unittest.TestCase):
    def test_shield_mode_rejects_incomplete_moderator_or_broadcaster_identity(self):
        base = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "moderator_user_id": "200",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
        }
        for key in ("broadcaster_user_login", "broadcaster_user_name",
                    "moderator_user_login", "moderator_user_name"):
            with self.subTest(missing=key):
                data = dict(base)
                data[key] = ""
                event = NormalizedEvent(
                    provider="twitch", platform="twitch",
                    event_type="channel.shield_mode.begin", channel_id="100",
                    account_id="100", occurred_at="2026-12-27T06:20:00Z",
                    delivery_id="shield-mode", data=data,,
            actor_id=None, occurred_at=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)


class NativeTwitchChannelUpdateMappingTests(unittest.TestCase):
    def _event(self, **overrides):
        data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "title": "Live title",
            "language": "en", "category_id": "20", "category_name": "Science",
            "content_classification_labels": ["MatureGame"],
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="100", account_id="100",
            occurred_at="2026-12-27T06:30:00Z", delivery_id="channel-update",
            data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_channel_update_maps_complete_broadcaster_and_metadata(self):
        mapped = normalized_twitch_event_to_runtime(self._event())
        self.assertEqual(mapped["type"], "ChannelUpdate")
        self.assertEqual(mapped["data"]["broadcaster_user_login"], "channel")
        self.assertEqual(mapped["data"]["title"], "Live title")
        self.assertEqual(mapped["data"]["content_classification_labels"], ["MatureGame"])

    def test_channel_update_rejects_missing_broadcaster_identity_and_metadata(self):
        for key, value in (("broadcaster_user_login", ""), ("broadcaster_user_name", ""),
                           ("title", None), ("language", None), ("category_id", None),
                           ("category_name", None), ("content_classification_labels", None)):
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(self._event(**{key: value}))

    def test_channel_update_enforces_eventsub_text_and_label_bounds(self):
        for key, value in (
            ("title", "x" * 501), ("language", "x" * 33),
            ("category_id", "x" * 65), ("category_name", "x" * 257),
            ("broadcaster_user_login", "x" * 65),
            ("broadcaster_user_name", "x" * 129),
            ("title", "bad\x01title"),
            ("category_name", "bad\ud800name"),
        ):
            with self.subTest(field=key, value_length=len(value)), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self._event(**{key: value}))
        for labels in (
            ["x" * 129], ["bad\x01label"], ["label"] * 101,
        ):
            with self.subTest(labels_length=len(labels)), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(
                    self._event(content_classification_labels=labels)
                )

    def test_channel_update_rejects_invalid_label_entries(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self._event(content_classification_labels=["   "]))


class NativeTwitchChatMessageDeleteIdentityValidationTests(unittest.TestCase):
    def _event(self, **overrides):
        data = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "target_user_id": "200",
                "target_user_login": "viewer", "target_user_name": "Viewer",
                "message_id": "message-1"}
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type="channel.chat.message_delete", channel_id="100", account_id="100",
            occurred_at="2026-12-27T06:40:00Z", delivery_id="delete-event", data=data,
            actor_id=None, delivery_id=None,
        )

    def test_message_delete_maps_complete_target_and_message_identity(self):
        mapped = normalized_twitch_event_to_runtime(self._event())
        self.assertEqual(mapped["type"], "ChatMessageDeleted")
        self.assertEqual(mapped["data"]["target_user_id"], "200")
        self.assertEqual(mapped["data"]["message_id"], "message-1")

    def test_message_delete_rejects_missing_or_blank_identity_fields(self):
        for key in ("broadcaster_user_login", "broadcaster_user_name", "target_user_id",
                    "target_user_login", "target_user_name", "message_id"):
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(self._event(**{key: " "}))


class NativeTwitchChatClearIdentityValidationTests(unittest.TestCase):
    def _event(self, event_type, **overrides):
        data = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel"}
        if event_type == "channel.chat.clear_user_messages":
            data.update({"target_user_id": "200", "target_user_login": "viewer",
                         "target_user_name": "Viewer"})
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", occurred_at="2026-12-27T06:50:00Z",
            delivery_id="chat-clear", data=data,
            actor_id=None, occurred_at=None,
        )

    def test_full_chat_clear_requires_and_maps_broadcaster_identity(self):
        mapped = normalized_twitch_event_to_runtime(self._event("channel.chat.clear"))
        self.assertEqual(mapped["type"], "ChatCleared")
        self.assertEqual(mapped["data"]["broadcaster_user_login"], "channel")

    def test_user_message_clear_requires_and_maps_target_identity(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event("channel.chat.clear_user_messages"))
        self.assertEqual(mapped["type"], "ChatMessagesCleared")
        self.assertEqual(mapped["data"]["target_user_id"], "200")

    def test_chat_clear_rejects_missing_broadcaster_or_target_identity(self):
        cases = [
            ("channel.chat.clear", {"broadcaster_user_name": ""}),
            ("channel.chat.clear_user_messages", {"broadcaster_user_login": ""}),
            ("channel.chat.clear_user_messages", {"target_user_id": ""}),
            ("channel.chat.clear_user_messages", {"target_user_login": ""}),
            ("channel.chat.clear_user_messages", {"target_user_name": ""}),
        ]
        for event_type, overrides in cases:
            with self.subTest(event_type=event_type, overrides=overrides):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(self._event(event_type, **overrides))


class NativeTwitchWarningIdentityValidationTests(unittest.TestCase):
    def _event(self, event_type, **overrides):
        data = {"broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer"}
        if event_type == "channel.warning.send":
            data.update({"moderator_user_id": "300", "moderator_user_login": "mod",
                         "moderator_user_name": "Moderator", "reason": "Be respectful"})
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", occurred_at="2026-12-27T07:00:00Z",
            delivery_id="warning-event", data=data,
            actor_id=None, occurred_at=None,
        )

    def test_warning_send_maps_complete_participants_and_reason(self):
        mapped = normalized_twitch_event_to_runtime(self._event("channel.warning.send"))
        self.assertEqual(mapped["type"], "ChannelWarningSent")
        self.assertEqual(mapped["data"]["moderator_user_id"], "300")
        self.assertEqual(mapped["data"]["reason"], "Be respectful")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["user"]["userId"], "200")
        self.assertEqual(mapped["data"]["moderator"]["userId"], "300")

    def test_warning_acknowledgement_maps_complete_broadcaster_and_target(self):
        mapped = normalized_twitch_event_to_runtime(self._event("channel.warning.acknowledge"))
        self.assertEqual(mapped["type"], "ChannelWarningAcknowledged")
        self.assertEqual(mapped["data"]["user_id"], "200")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["user"]["userId"], "200")
        self.assertNotIn("moderator", mapped["data"])

    def test_warning_events_reject_incomplete_required_identity_or_details(self):
        cases = [
            ("channel.warning.send", {"broadcaster_user_login": ""}),
            ("channel.warning.send", {"user_login": ""}),
            ("channel.warning.send", {"moderator_user_id": ""}),
            ("channel.warning.send", {"moderator_user_name": ""}),
            ("channel.warning.send", {"reason": None}),
            ("channel.warning.acknowledge", {"user_name": ""}),
        ]
        for event_type, overrides in cases:
            with self.subTest(event_type=event_type, overrides=overrides):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(self._event(event_type, **overrides))


class NativeTwitchUnbanRequestIdentityValidationTests(unittest.TestCase):
    def _event(self, event_type, **overrides):
        data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "request_id": "request-1",
            "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
        }
        if event_type.endswith(".resolve"):
            data.update({"moderator_user_id": "300", "moderator_user_login": "mod",
                         "moderator_user_name": "Moderator", "status": "approved"})
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event_type, channel_id="100", account_id="100",
            occurred_at="2026-12-27T07:10:00Z", delivery_id="unban-request",
            data=data,
            actor_id=None, delivery_id=None,
        )

    def test_request_creation_maps_complete_broadcaster_and_requester(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event("channel.unban_request.create"))
        self.assertEqual(mapped["type"], "UnbanRequestCreated")
        self.assertEqual(mapped["data"]["user_id"], "200")

    def test_request_resolution_maps_moderator_and_status(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event("channel.unban_request.resolve"))
        self.assertEqual(mapped["type"], "UnbanRequestResolved")
        self.assertEqual(mapped["data"]["moderator_user_id"], "300")
        self.assertEqual(mapped["data"]["status"], "approved")

    def test_request_events_reject_incomplete_required_identity(self):
        cases = [
            ("channel.unban_request.create", {"request_id": ""}),
            ("channel.unban_request.create", {"broadcaster_user_login": ""}),
            ("channel.unban_request.create", {"user_name": ""}),
            ("channel.unban_request.resolve", {"moderator_user_id": ""}),
            ("channel.unban_request.resolve", {"moderator_user_login": ""}),
            ("channel.unban_request.resolve", {"status": "pending"}),
            ("channel.unban_request.resolve", {"user_login": ""}),
        ]
        for event_type, overrides in cases:
            with self.subTest(event_type=event_type, overrides=overrides):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self._event(event_type, **overrides))


class NativeTwitchSuspiciousUserIdentityValidationTests(unittest.TestCase):
    def _event(self, event_type, **overrides):
        data = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer",
            "low_trust_status": "restricted",
        }
        if event_type.endswith(".update"):
            data.update({"moderator_user_id": "300", "moderator_user_login": "mod",
                         "moderator_user_name": "Moderator"})
        else:
            data["message"] = {"message_id": "message-1", "text": "hello"}
        data.update(overrides)
        return NormalizedEvent(provider="twitch", platform="twitch",
            event_type=event_type, channel_id="100", account_id="100",
            occurred_at="2026-12-27T07:20:00Z", delivery_id="suspicious-user",
            data=data,
            actor_id=None, delivery_id=None,
        )

    def test_suspicious_user_update_maps_moderator_and_status(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event("channel.suspicious_user.update"))
        self.assertEqual(mapped["type"], "SuspiciousUserUpdate")
        self.assertEqual(mapped["data"]["moderator_user_id"], "300")
        self.assertEqual(mapped["data"]["low_trust_status"], "restricted")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["user"]["userId"], "200")
        self.assertEqual(mapped["data"]["moderator"]["userId"], "300")

    def test_suspicious_user_message_maps_message_identity(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event("channel.suspicious_user.message"))
        self.assertEqual(mapped["type"], "SuspiciousUserMessage")
        self.assertEqual(mapped["data"]["message"]["message_id"], "message-1")

    def test_suspicious_user_events_reject_incomplete_identity_and_status(self):
        cases = [
            ("channel.suspicious_user.update", {"broadcaster_user_login": ""}),
            ("channel.suspicious_user.update", {"user_name": ""}),
            ("channel.suspicious_user.update", {"moderator_user_id": ""}),
            ("channel.suspicious_user.update", {"low_trust_status": "unknown"}),
            ("channel.suspicious_user.message", {"user_login": ""}),
            ("channel.suspicious_user.message", {"low_trust_status": "no_treatment"}),
            ("channel.suspicious_user.message", {"message": None}),
            ("channel.suspicious_user.message", {"message": {"message_id": "", "text": "x"}}),
        ]
        for event_type, overrides in cases:
            with self.subTest(event_type=event_type, overrides=overrides):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self._event(event_type, **overrides))


class NativeTwitchChatNotificationMappingTests(unittest.TestCase):
    def test_pay_it_forward_notices_expose_validated_gifter_identity(self):
        cases = (
            ("pay_it_forward", {"pay_it_forward": {
                "gifter_is_anonymous": False, "gifter_user_id": "gifter-1",
                "gifter_user_login": "gifter", "gifter_user_name": "Gifter",
            }}, "gifter-1"),
            ("community_pay_it_forward", {
                "community_pay_it_forward": {
                    "gifter_is_anonymous": False, "gifter_user_id": "gifter-2",
                    "gifter_user_login": "gifter2", "gifter_user_name": "Gifter Two",
                },
            }, "gifter-2"),
            ("shared_chat_pay_it_forward", {
                "shared_chat_pay_it_forward": {
                    "gifter_is_anonymous": False, "gifter_user_id": "gifter-3",
                    "gifter_user_login": "gifter3", "gifter_user_name": "Gifter Three",
                },
            }, "gifter-3"),
        )
        for notice_type, notice_data, expected_id in cases:
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(False, notice_data, notice_type=notice_type)
                )
                runtime_notice = mapped["data"]["notice_data"]
                self.assertEqual(runtime_notice["gifter"]["userId"], expected_id)
                self.assertEqual(runtime_notice["gifter"]["userLogin"],
                                 runtime_notice["gifter_user_login"])
                if notice_type != "pay_it_forward":
                    self.assertIn(notice_type, runtime_notice)

    def test_pay_it_forward_rejects_missing_or_exposed_anonymous_gifter(self):
        cases = (
            ("community_pay_it_forward", {"community_pay_it_forward": {}}),
            ("community_pay_it_forward", {"community_pay_it_forward": {
                "gifter_is_anonymous": "false",
            }}),
            ("community_pay_it_forward", {"community_pay_it_forward": {
                "gifter_is_anonymous": True, "gifter_user_id": "private",
            }}),
            ("shared_chat_pay_it_forward", {"shared_chat_pay_it_forward": {
                "gifter_is_anonymous": False, "gifter_user_id": "gifter-1",
            }}),
        )
        for notice_type, notice_data in cases:
            with self.subTest(notice_type=notice_type, notice_data=notice_data):
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self.make_event(False, notice_data, notice_type=notice_type)
                    )

    def make_event(self, anonymous, notice_data=None, notice_type="announcement"):
        return NormalizedEvent(
            provider="twitch", platform="twitch",
            event_type="channel.chat.notification", channel_id="channel-1",
            account_id="channel-1",
            actor_id="user-1" if anonymous is False else None,
            occurred_at="2026-12-27T06:00:00Z",
            delivery_id="notice-delivery-1",
            data={
                "broadcaster_user_id": "channel-1",
                "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel",
                "notice_type": notice_type,
                "system_message": "Announcement",
                "notice_data": notice_data or {},
                "chatter_user_id": None if anonymous is not False else "user-1",
                "chatter_user_login": None if anonymous is not False else "viewer",
                "chatter_user_name": None if anonymous is not False else "Viewer",
                "chatter_is_anonymous": anonymous,
            },
        )

    def test_chat_notification_maps_badges_and_color_to_chatter(self):
        event = self.make_event(False)
        payload = dict(event.data)
        payload.update({
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "system_message": "Announcement",
            "badges": [
                {"set_id": "subscriber", "id": "12", "info": "12"},
                {"set_id": "vip", "id": "1", "info": ""},
            ],
            "color": "#12aBcF",
        })
        event = replace(event, data=payload)

        mapped = normalized_twitch_event_to_runtime(event)

        chatter = mapped["data"]["chatter"]
        self.assertEqual(chatter["badges"], [
            {"set_id": "subscriber", "id": "12", "info": "12"},
            {"set_id": "vip", "id": "1", "info": ""},
        ])
        self.assertEqual(chatter["color"], "#12aBcF")

    def test_chat_notification_rejects_malformed_badges_and_color(self):
        event = self.make_event(False)
        payload = dict(event.data)
        payload.update({
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "system_message": "Announcement",
            "badges": [{"set_id": "subscriber", "id": "12", "info": "x" * 257}],
        })
        event = replace(event, data=payload)
        with self.assertRaisesRegex(ValueError, "badge metadata"):
            normalized_twitch_event_to_runtime(event)

        event = self.make_event(False)
        payload = dict(event.data)
        payload.update({
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "system_message": "Announcement",
            "color": "not-a-color",
        })
        event = replace(event, data=payload)
        with self.assertRaisesRegex(ValueError, "chatter color"):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_recipient_and_subscriber_aliases_are_reconciled(self):
        event = self.make_event(
            False,
            {
                "recipient_user_id": "subscriber-1",
                "recipient_user_login": "viewer",
                "subscriber_user_id": "subscriber-1",
                "subscriber_user_login": "VIEWER",
            },
            notice_type="sub",
        )
        mapped = normalized_twitch_event_to_runtime(event)
        details = mapped["data"]["notice_data"]
        self.assertEqual(details["recipient"]["userId"], "subscriber-1")
        self.assertEqual(details["subscriber"]["userId"], "subscriber-1")
        self.assertEqual(details["subscriber"]["userLogin"], "viewer")

    def test_subscription_rejects_conflicting_recipient_and_subscriber_aliases(self):
        event = self.make_event(
            False,
            {
                "recipient_user_id": "subscriber-1",
                "subscriber_user_id": "subscriber-2",
            },
            notice_type="sub_gift",
        )
        with self.assertRaisesRegex(ValueError, "identities conflict"):
            normalized_twitch_event_to_runtime(event)

    def test_subscription_subscriber_alias_is_preserved_without_recipient(self):
        event = self.make_event(
            False,
            {"subscriber_user_id": "subscriber-3", "subscriber_user_name": "Subscriber"},
            notice_type="resub",
        )
        mapped = normalized_twitch_event_to_runtime(event)
        details = mapped["data"]["notice_data"]
        self.assertEqual(details["subscriber"]["userId"], "subscriber-3")
        self.assertEqual(details["recipient"]["userId"], "subscriber-3")

    def test_chat_notification_rejects_partial_recipient_and_gifter_identity(self):
        for role in ("recipient", "gifter"):
            for field, value in (("user_login", "viewer"), ("user_name", "Viewer")):
                with self.subTest(role=role, field=field):
                    event = self.make_event(
                        False, {"sub_tier": "1000", f"{role}_{field}": value},
                        notice_type="sub",
                    )
                    with self.assertRaisesRegex(ValueError, "missing its user ID"):
                        normalized_twitch_event_to_runtime(event)

    def test_chat_notification_validates_recipient_and_gifter_identity_fields(self):
        cases = (
            {"recipient_user_id": " "},
            {"recipient_user_id": "recipient-1", "recipient_user_login": "bad\nlogin"},
            {"gifter_user_id": "gifter-1", "gifter_user_name": "bad\x7fname"},
            {"gifter_is_anonymous": "true"},
        )
        for notice_data in cases:
            with self.subTest(notice_data=notice_data):
                event = self.make_event(False, notice_data, notice_type="sub_gift")
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_chat_notification_suppresses_anonymous_gifter_identity(self):
        event = self.make_event(
            False,
            {"gifter_is_anonymous": True, "gifter_user_id": "must-not-leak",
             "gifter_user_login": "hidden", "gifter_user_name": "Hidden"},
            notice_type="sub_gift",
        )
        mapped = normalized_twitch_event_to_runtime(event)
        notice_data = mapped["data"]["notice_data"]
        self.assertNotIn("gifter", notice_data)
        self.assertNotIn("gifter_user_id", notice_data)
        self.assertNotIn("gifter_user_login", notice_data)
        self.assertNotIn("gifter_user_name", notice_data)

    def test_chat_notification_rejects_actor_chatter_identity_mismatch(self):
        event = self.make_event(False)
        event = NormalizedEvent(
            provider=event.provider, platform=event.platform,
            event_type=event.event_type, channel_id=event.channel_id,
            account_id=event.account_id, actor_id="different-user",
            occurred_at=event.occurred_at, delivery_id="notice-actor-mismatch",
            data=event.data,,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "actor does not match"):
            normalized_twitch_event_to_runtime(event)

    def test_chat_notification_rejects_control_characters_in_chatter_identity(self):
        for key, value in (
            ("chatter_user_id", "user\n1"),
            ("chatter_user_login", "viewer\tname"),
            ("chatter_user_name", "Viewer\x7fname"),
        ):
            with self.subTest(key=key):
                event = self.make_event(False)
                data = dict(event.data)
                data[key] = value
                malformed = NormalizedEvent(
                    provider=event.provider, platform=event.platform,
                    event_type=event.event_type, channel_id=event.channel_id,
                    account_id=event.account_id, actor_id=event.actor_id,
                    occurred_at=event.occurred_at, delivery_id=f"notice-invalid-{key}",
                    data=data,,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(malformed)

    def test_chat_notification_preserves_explicit_anonymous_state(self):
        for anonymous in (True, False):
            with self.subTest(anonymous=anonymous):
                mapped = normalized_twitch_event_to_runtime(self.make_event(anonymous))
                self.assertIs(mapped["data"]["chatter"]["isAnonymous"], anonymous)
                self.assertEqual(mapped["data"]["actor_id"], None if anonymous else "user-1")
                if anonymous is False:
                    self.assertEqual(
                        mapped["data"]["chatter"]["identity"]["actor_id"], "user-1"
                    )
                    self.assertEqual(
                        mapped["data"]["chatter"]["identity"]["account_id"], "channel-1"
                    )
                else:
                    self.assertNotIn("identity", mapped["data"]["chatter"])

    def test_subscription_notice_preserves_recipient_and_gifter_identity(self):
        notice_data = {
            "recipient_user_id": "recipient-1",
            "recipient_user_login": "recipient",
            "recipient_user_name": "Recipient",
            "gifter_user_id": "gifter-1",
            "gifter_user_login": "gifter",
            "gifter_user_name": "Gifter",
        }
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(False, notice_data)
        )
        runtime_notice = mapped["data"]["notice_data"]
        for role, user_id, login in (
            ("recipient", "recipient-1", "recipient"),
            ("gifter", "gifter-1", "gifter"),
        ):
            with self.subTest(role=role):
                participant = runtime_notice[role]
                self.assertEqual(participant["userId"], user_id)
                self.assertEqual(participant["userLogin"], login)
                self.assertEqual(participant["identity"]["actor_id"], user_id)
                self.assertEqual(participant["identity"]["account_id"], "channel-1")
        self.assertNotIn("recipient", notice_data)
        self.assertNotIn("gifter", notice_data)
        self.assertEqual(
            runtime_notice["subscriber"]["identity"]["actor_id"], "recipient-1"
        )
        self.assertNotEqual(
            runtime_notice["subscriber"]["identity"]["actor_id"],
            runtime_notice["gifter"]["identity"]["actor_id"],
        )

    def test_upgrade_notice_uses_validated_chatter_as_subscriber_fallback(self):
        for notice_type, upgrade_type in (
            ("gift_paid_upgrade", "paid"),
            ("prime_paid_upgrade", "prime"),
        ):
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(False, {}, notice_type=notice_type)
                )
                details = mapped["data"]["notice_data"]
                self.assertEqual(
                    details["subscriber"]["userId"], "viewer-1"
                )
                self.assertEqual(
                    details["recipient"]["userId"], "viewer-1"
                )
                self.assertEqual(
                    details["subscriber"]["identity"]["actor_id"], "viewer-1"
                )
                self.assertEqual(
                    details["subscription"]["upgrade_type"], upgrade_type
                )

    def test_upgrade_notice_rejects_missing_subscriber_identity(self):
        event = self.make_event(True, {}, notice_type="prime_paid_upgrade")
        with self.assertRaisesRegex(ValueError, "missing subscriber identity"):
            normalized_twitch_event_to_runtime(event)

    def test_paid_and_prime_upgrade_notice_types_are_classified_explicitly(self):
        for notice_type, upgrade_type in (
            ("gift_paid_upgrade", "paid"),
            ("prime_paid_upgrade", "prime"),
        ):
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(
                        False,
                        {
                            "recipient_user_id": "subscriber-1",
                            "gifter_user_id": "original-gifter-1",
                        },
                        notice_type=notice_type,
                    )
                )
                details = mapped["data"]["notice_data"]["subscription"]
                self.assertIs(details["is_upgrade"], True)
                self.assertEqual(details["upgrade_type"], upgrade_type)
                self.assertEqual(
                    mapped["data"]["notice_data"]["subscriber"]["userId"],
                    "subscriber-1",
                )
                self.assertEqual(
                    mapped["data"]["notice_data"]["gifter"]["userId"],
                    "original-gifter-1",
                )

    def test_nested_upgrade_metadata_is_normalized_for_regular_and_shared_chat(self):
        cases = (
            ("gift_paid_upgrade", "gift_paid_upgrade", "paid",
             {"gifter_is_anonymous": False, "gifter_user_id": "gifter-1",
              "gifter_user_login": "gifter", "gifter_user_name": "Gifter"}),
            ("prime_paid_upgrade", "prime_paid_upgrade", "prime",
             {"sub_tier": "2000"}),
            ("shared_chat_gift_paid_upgrade", "shared_chat_gift_paid_upgrade", "paid",
             {"gifter_is_anonymous": False, "gifter_user_id": "gifter-2",
              "gifter_user_login": "gifter2", "gifter_user_name": "Gifter Two"}),
            ("shared_chat_prime_paid_upgrade", "shared_chat_prime_paid_upgrade", "prime",
             {"sub_tier": "3000"}),
        )
        for notice_type, nested_key, upgrade_type, metadata in cases:
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(
                        False,
                        {nested_key: metadata},
                        notice_type=notice_type,
                    )
                )
                runtime_notice = mapped["data"]["notice_data"]
                details = runtime_notice["subscription"]
                self.assertTrue(details["is_upgrade"])
                self.assertEqual(details["upgrade_type"], upgrade_type)
                if upgrade_type == "paid":
                    self.assertEqual(runtime_notice["gifter"]["userId"], metadata["gifter_user_id"])
                    self.assertEqual(runtime_notice["gifter"]["userLogin"], metadata["gifter_user_login"])
                else:
                    self.assertEqual(details["sub_tier"], metadata["sub_tier"])
                self.assertEqual(runtime_notice["subscriber"]["userId"], "viewer-1")
                self.assertIn(nested_key, runtime_notice)

    def test_shared_chat_subscription_metadata_is_flattened_for_runtime(self):
        cases = (
            ("shared_chat_sub", {"sub_tier": "2000"}, "sub_tier", "2000"),
            ("shared_chat_resub", {
                "sub_tier": "1000", "cumulative_months": 8, "streak_months": 4,
            }, "cumulative_months", 8),
            ("shared_chat_sub_gift", {
                "sub_tier": "3000", "gifter_is_anonymous": False,
                "gifter_user_id": "gifter-1", "gifter_user_login": "gifter",
                "gifter_user_name": "Gifter",
            }, "sub_tier", "3000"),
            ("shared_chat_community_sub_gift", {
                "total": 5, "gifter_is_anonymous": True,
                "gifter_user_id": None, "gifter_user_login": None,
                "gifter_user_name": None,
            }, "total", 5),
        )
        for notice_type, nested, field, expected in cases:
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(False, {notice_type: nested}, notice_type=notice_type)
                )
                notice = mapped["data"]["notice_data"]
                self.assertEqual(notice["subscription"][field], expected)
                self.assertEqual(notice[field], expected)
                self.assertEqual(notice[notice_type], nested)
                if notice_type == "shared_chat_sub_gift":
                    self.assertEqual(notice["gifter"]["userId"], "gifter-1")
                if notice_type == "shared_chat_community_sub_gift":
                    self.assertNotIn("gifter", notice)

    def test_shared_chat_subscription_rejects_conflicting_flat_and_nested_identity(self):
        event = self.make_event(
            False,
            {
                "shared_chat_sub_gift": {
                    "sub_tier": "1000", "gifter_is_anonymous": False,
                    "gifter_user_id": "nested-gifter",
                    "gifter_user_login": "nested", "gifter_user_name": "Nested",
                },
                "gifter_user_id": "different-gifter",
            },
            notice_type="shared_chat_sub_gift",
        )
        with self.assertRaisesRegex(ValueError, "conflicting gifter_user_id"):
            normalized_twitch_event_to_runtime(event)

    def test_upgrade_notices_require_complete_nested_provider_metadata(self):
        cases = (
            ("gift_paid_upgrade", None),
            ("gift_paid_upgrade", {"gifter_is_anonymous": "false"}),
            ("gift_paid_upgrade", {"gifter_is_anonymous": False,
                                   "gifter_user_id": "gifter-1"}),
            ("gift_paid_upgrade", {"gifter_is_anonymous": True,
                                   "gifter_user_id": "hidden"}),
            ("prime_paid_upgrade", None),
            ("prime_paid_upgrade", {}),
            ("shared_chat_prime_paid_upgrade", {"sub_tier": "4000"}),
        )
        for notice_type, nested in cases:
            with self.subTest(notice_type=notice_type, nested=nested):
                nested_key = notice_type
                data = {} if nested is None else {nested_key: nested}
                event = self.make_event(False, data, notice_type=notice_type)
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(event)

    def test_shared_chat_upgrade_uses_chatter_when_subscriber_aliases_absent(self):
        for notice_type, nested in (
            ("shared_chat_gift_paid_upgrade", {
                "gifter_is_anonymous": False, "gifter_user_id": "gifter-1",
                "gifter_user_login": "gifter", "gifter_user_name": "Gifter",
            }),
            ("shared_chat_prime_paid_upgrade", {"sub_tier": "1000"}),
        ):
            with self.subTest(notice_type=notice_type):
                mapped = normalized_twitch_event_to_runtime(
                    self.make_event(False, {notice_type: nested}, notice_type=notice_type)
                )
                notice = mapped["data"]["notice_data"]
                self.assertEqual(notice["subscriber"]["userId"], "viewer-1")
                self.assertEqual(notice["recipient"]["userId"], "viewer-1")

    def test_prime_upgrade_rejects_malformed_nested_tier(self):
        for tier in ([], {}, True, "4000"):
            with self.subTest(tier=tier):
                event = self.make_event(
                    False,
                    {"prime_paid_upgrade": {"sub_tier": tier}},
                    notice_type="prime_paid_upgrade",
                )
                with self.assertRaisesRegex(ValueError, "invalid sub_tier"):
                    normalized_twitch_event_to_runtime(event)

    def test_anonymous_gift_paid_upgrade_does_not_expose_nested_gifter(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(
                False,
                {"gift_paid_upgrade": {
                    "gifter_is_anonymous": True, "gifter_user_id": None,
                    "gifter_user_login": None, "gifter_user_name": None,
                }},
                notice_type="gift_paid_upgrade",
            )
        )
        runtime_notice = mapped["data"]["notice_data"]
        self.assertNotIn("gifter", runtime_notice)
        self.assertNotIn("gifter_user_id", runtime_notice)
        self.assertTrue(runtime_notice["subscription"]["is_upgrade"])
        self.assertEqual(runtime_notice["subscription"]["upgrade_type"], "paid")

    def test_subscription_gift_notice_is_classified_without_conflating_gifter(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(
                False,
                {
                    "recipient_user_id": "subscriber-1",
                    "gifter_user_id": "gifter-1",
                },
                notice_type="sub_gift",
            )
        )
        details = mapped["data"]["notice_data"]["subscription"]
        self.assertIs(details["is_gift"], True)
        self.assertIs(details["is_upgrade"], False)
        self.assertEqual(
            mapped["data"]["notice_data"]["subscriber"]["userId"], "subscriber-1"
        )
        self.assertEqual(
            mapped["data"]["notice_data"]["gifter"]["userId"], "gifter-1"
        )

    def test_subscription_notice_exposes_tier_months_and_gift_counts(self):
        notice_data = {
            "sub_tier": "1000",
            "cumulative_months": 14,
            "streak_months": 6,
            "gift_months": 3,
            "mass_gift_count": 5,
            "sender_count": 2,
            "total": 9,
            "is_prime": True,
        }
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(False, notice_data, notice_type="community_sub_gift")
        )
        details = mapped["data"]["notice_data"]["subscription"]
        for key, value in notice_data.items():
            self.assertEqual(details[key], value)
        self.assertEqual(details["notice_type"], "community_sub_gift")
        self.assertEqual(details["event_type"], "channel.chat.notification")
        self.assertIs(details["is_gift"], True)
        self.assertIs(details["is_upgrade"], False)
        self.assertEqual(mapped["data"]["notice_data"]["sub_tier"], "1000")
        self.assertEqual(notice_data["cumulative_months"], 14)

    def test_community_gift_aggregation_rejects_invalid_counts_and_flags(self):
        invalid_fields = (
            ("mass_gift_count", -1),
            ("mass_gift_count", True),
            ("sender_count", "2"),
            ("total", 1.5),
            ("gift_months", -2),
            ("is_prime", 1),
            ("gifter_is_anonymous", "false"),
            ("sub_tier", ""),
            ("sub_tier", "4000"),
            ("sub_tier", "tier1"),
            ("sub_tier", 1000),
        )
        for key, value in invalid_fields:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(
                    self.make_event(
                        False, {key: value}, notice_type="community_sub_gift"
                    )
                )

    def test_community_gift_aggregation_preserves_zero_counts(self):
        details = {
            "mass_gift_count": 0, "sender_count": 0, "total": 0,
            "gifter_is_anonymous": False,
        }
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(False, details, notice_type="community_sub_gift")
        )
        self.assertEqual(mapped["data"]["notice_data"]["subscription"], details)

    def test_non_subscription_notice_does_not_get_subscription_summary(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(False, {"sub_tier": "1000", "total": 4})
        )
        self.assertNotIn("subscription", mapped["data"]["notice_data"])

    def test_anonymous_gifter_is_not_exposed_as_a_known_participant(self):
        notice_data = {
            "gifter_is_anonymous": True,
            "gifter_user_id": "should-not-leak",
            "gifter_user_login": "hidden-gifter",
            "gifter_user_name": "Hidden Gifter",
        }
        mapped = normalized_twitch_event_to_runtime(
            self.make_event(False, notice_data)
        )
        self.assertNotIn("gifter", mapped["data"]["notice_data"])
        self.assertNotIn("gifter_user_id", mapped["data"]["notice_data"])
        self.assertNotIn("gifter_user_login", mapped["data"]["notice_data"])
        self.assertNotIn("gifter_user_name", mapped["data"]["notice_data"])

    def test_chat_notification_does_not_infer_anonymous_when_state_is_absent(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event(None))
        self.assertIsNone(mapped["data"]["chatter"]["isAnonymous"])


class NativeTwitchMalformedStatusTypeTests(unittest.TestCase):
    def _event(self, event_type, data):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100",
            occurred_at="2026-12-27T07:30:00Z", delivery_id="malformed-status",
            data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_unban_request_resolution_rejects_non_string_status(self):
        base = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "request_id": "request-1",
            "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
            "moderator_user_id": "300", "moderator_user_login": "mod",
            "moderator_user_name": "Moderator",
        }
        for status in (None, [], {}, 1):
            with self.subTest(status=status):
                data = {**base, "status": status}
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self._event("channel.unban_request.resolve", data))

    def test_suspicious_user_rejects_non_string_status(self):
        base = {
            "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel", "user_id": "200",
            "user_login": "viewer", "user_name": "Viewer",
            "moderator_user_id": "300", "moderator_user_login": "mod",
            "moderator_user_name": "Moderator",
        }
        for status in (None, [], {}, 1):
            with self.subTest(status=status):
                data = {**base, "low_trust_status": status}
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self._event("channel.suspicious_user.update", data))

    def test_automod_decision_rejects_non_string_status(self):
        base = {
            "broadcaster_user_id": "100", "moderator_user_id": "300",
            "moderator_user_login": "mod", "moderator_user_name": "Moderator",
            "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "message-1", "message": {"text": "hello"},
        }
        for status in (None, [], {}, 1):
            with self.subTest(status=status):
                data = {**base, "status": status}
                with self.assertRaises(ValueError):
                    normalized_twitch_event_to_runtime(
                        self._event("automod.message.update", data))


class NativeTwitchChatColorAdapterTests(unittest.TestCase):
    def test_chat_color_delegates_only_to_dedicated_moderation_client(self):
        from provider_contracts import DeliveryResult
        adapter = NativeTwitchProviderAdapter.__new__(NativeTwitchProviderAdapter)
        moderation = Mock(return_value=DeliveryResult("twitch", "twitch", "sent"))
        adapter._moderation_client = moderation
        result = adapter.set_chat_color("hot_pink")
        self.assertEqual(result.status, "sent")
        moderation.assert_called_once_with("hot_pink")

    def test_chat_color_fails_closed_without_dedicated_moderation_client(self):
        adapter = NativeTwitchProviderAdapter.__new__(NativeTwitchProviderAdapter)
        adapter._moderation_client = None
        result = adapter.set_chat_color("blue")
        self.assertEqual(result.status, "permanent_failure")
        self.assertIn("Dedicated Twitch moderation authorization", result.detail)


class NativeTwitchRedemptionRecoveryDashboardDiagnosticsTests(unittest.TestCase):
    def make_adapter(self, root, socket):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth(),
            websocket_client=socket, chat_sender=Mock(),
        )

    def test_diagnostics_publish_bounded_recovery_summary_without_cursor(self):
        with tempfile.TemporaryDirectory() as root:
            socket = Mock()
            socket.state = "connected"
            socket.diagnostics.return_value = {
                "state": "connected",
                "notifications": {
                    "redemption_recovery_checkpoint_count": 1,
                    "redemption_recovery_interrupted_count": 1,
                    "redemption_recovery_resumed_count": 0,
                    "redemption_recovery_progress": {
                        "reward-1": {
                            "cursor": "opaque-pagination-cursor",
                            "first_seen": 1798365600,
                            "last_seen": 1798365900,
                            "interrupted": True,
                        },
                    },
                },
            }
            adapter = self.make_adapter(root, socket)
            result = adapter.diagnostics()
            recovery = result["redemption_recovery"]
            self.assertEqual(recovery["checkpoint_count"], 1)
            self.assertEqual(recovery["interrupted_count"], 1)
            self.assertEqual(recovery["resumed_count"], 0)
            self.assertEqual(recovery["rewards"], [{
                "reward_id": "reward-1", "first_seen": 1798365600,
                "last_seen": 1798365900, "interrupted": True,
            }])
            self.assertNotIn("opaque-pagination-cursor", json.dumps(result))

    def test_diagnostics_tolerate_missing_or_malformed_recovery_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            socket = Mock()
            socket.state = "connected"
            socket.diagnostics.return_value = {"state": "connected", "notifications": []}
            adapter = self.make_adapter(root, socket)
            result = adapter.diagnostics()
            self.assertEqual(result["redemption_recovery"], {
                "checkpoint_count": 0, "interrupted_count": 0,
                "resumed_count": 0, "rewards": [],
            })


class NativeTwitchRecentFollowersAdapterTests(unittest.TestCase):
    def make_adapter(self, root):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        socket = FakeSocket()
        adapter = NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth("channel-1"),
            websocket_client=socket, chat_sender=Mock(),
        )
        return adapter

    @staticmethod
    def response(payload, status=200):
        response = Mock()
        response.status_code = status
        response.close = Mock()
        return response

    def test_latest_follower_rejects_missing_or_inconsistent_total(self):
        record = {"user_id": "123", "user_login": "viewer",
                  "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}
        for payload in (
            {"data": [record]},
            {"total": True, "data": [record]},
            {"total": 0, "data": [record]},
            {"total": 1, "data": []},
            {"total": -1, "data": []},
        ):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as root:
                adapter = self.make_adapter(root)
                response = self.response(payload)
                with patch("twitch_provider_adapter.requests.get", return_value=response), \
                     patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                    with self.assertRaisesRegex(RuntimeError, "invalid response"):
                        adapter.get_latest_follower("channel-1")
                response.close.assert_called_once()

    def test_latest_follower_accepts_consistent_empty_channel(self):
        payload = {"total": 0, "data": []}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            response = self.response(payload)
            with patch("twitch_provider_adapter.requests.get", return_value=response), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                self.assertIsNone(adapter.get_latest_follower("channel-1"))
            response.close.assert_called_once()

    def test_follow_info_rejects_control_characters_in_display_name(self):
        for name in ("Viewer\\nAdmin", "Viewer\\x7f", "Viewer\\u0085", "Viewer\\ud800"):
            payload = {"total": 1, "data": [
                {"user_id": "123", "user_login": "viewer", "user_name": name,
                 "followed_at": "2026-12-27T12:00:00Z"}]}
            with self.subTest(name=repr(name)), tempfile.TemporaryDirectory() as root:
                adapter = self.make_adapter(root)
                with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                     patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                    with self.assertRaisesRegex(RuntimeError, "record is invalid"):
                        adapter.get_follow_info("channel-1", "123")

    def test_follow_info_accepts_valid_filtered_follower_record(self):
        payload = {"total": 42, "data": [
            {"user_id": "123", "user_login": "viewer", "user_name": "Viewer",
             "followed_at": "2026-12-27T12:00:00Z"}]}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                result = adapter.get_follow_info("channel-1", "123")
        self.assertEqual(result["user_id"], "123")
        self.assertEqual(result["name"], "Viewer")

    def test_recent_followers_returns_minimized_page_and_cursor(self):
        payload = {
            "total": 42,
            "data": [{"user_id": "123", "user_login": "viewer_1",
                      "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}],
            "pagination": {"cursor": "opaque-cursor"},
        }
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            response = self.response(payload)
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get, \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                result = adapter.get_recent_followers("channel-1", first=10, after="previous")
            self.assertEqual(result, {
                "followers": [{"user_id": "123", "login": "viewer_1", "name": "Viewer",
                               "followed_at": "2026-12-27T12:00:00Z"}],
                "total": 42, "next_cursor": "opaque-cursor",
            })
            self.assertEqual(get.call_args.kwargs["params"]["after"], "previous")
            self.assertEqual(get.call_args.kwargs["params"]["first"], 10)
            response.close.assert_called_once()

    def test_recent_follower_timeout_statuses_are_transient_and_closed(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for status in (408, 425):
                with self.subTest(status=status):
                    response = self.response({}, status=status)
                    with patch("twitch_provider_adapter.requests.get", return_value=response):
                        with self.assertRaisesRegex(RuntimeError, "temporarily unavailable"):
                            adapter.get_recent_followers("channel-1", first=10)
                    response.close.assert_called_once()

    def test_recent_followers_rejects_bad_page_inputs_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get") as get:
                for kwargs in ({"first": True}, {"first": 0}, {"first": 101},
                               {"after": "bad cursor"}, {"after": "bad\\n"}):
                    with self.subTest(kwargs=kwargs):
                        with self.assertRaises(ValueError):
                            adapter.get_recent_followers("channel-1", **kwargs)
                get.assert_not_called()

    def test_recent_followers_rejects_missing_cursor_when_results_are_truncated(self):
        record = {"user_id": "123", "user_login": "viewer",
                  "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}
        payload = {"total": 42, "data": [record], "pagination": {}}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                with self.assertRaisesRegex(RuntimeError, "pagination is incomplete"):
                    adapter.get_recent_followers("channel-1")

    def test_recent_followers_accepts_helix_record_shape_without_broadcaster_id(self):
        payload = {
            "total": 1,
            "data": [{"user_id": "123", "user_login": "viewer",
                      "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}],
            "pagination": {},
        }
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                result = adapter.get_recent_followers("channel-1")
        self.assertEqual(result["followers"][0]["user_id"], "123")

    def test_recent_followers_rejects_duplicate_identity_and_repeated_cursor(self):
        record = {"user_id": "123", "user_login": "viewer",
                  "user_name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for payload in (
                {"total": 2, "data": [record, record], "pagination": {}},
                {"total": 1, "data": [record], "pagination": {"cursor": "same"}},
            ):
                with self.subTest(payload=payload):
                    with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                         patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                        with self.assertRaises(RuntimeError):
                            adapter.get_recent_followers("channel-1", after="same" if "cursor" in payload["pagination"] else None)


class NativeTwitchRecentSubscribersAdapterTests(unittest.TestCase):
    def make_adapter(self, root):
        credentials = Path(root) / "twitch-app-credentials.json"
        credentials.write_text('{"client_id":"client-1","client_secret":"secret"}')
        credentials.chmod(0o600)
        return NativeTwitchProviderAdapter(
            data_dir=root, broadcaster_user_id="channel-1",
            on_event=lambda event: None, oauth_client=FakeOAuth("channel-1"),
            websocket_client=FakeSocket(), chat_sender=Mock(),
        )

    def test_recent_subscribers_returns_minimized_page_and_cursor(self):
        payload = {"total": 42, "data": [
            {"broadcaster_id": "channel-1", "user_id": "123", "user_login": "viewer_1", "user_name": "Viewer",
             "tier": "1000", "is_gift": False}],
            "pagination": {"cursor": "opaque-cursor"}}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            response = Mock(); response.status_code = 200
            with patch("twitch_provider_adapter.requests.get", return_value=response) as get, \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                result = adapter.get_recent_subscribers("channel-1", first=10, after="previous")
            self.assertEqual(result, {"subscribers": [
                {"user_id": "123", "login": "viewer_1", "name": "Viewer",
                 "tier": "1000", "is_gift": False}],
                "total": 42, "next_cursor": "opaque-cursor"})
            self.assertEqual(get.call_args.kwargs["params"]["after"], "previous")
            self.assertEqual(get.call_args.kwargs["params"]["first"], 10)
            response.close.assert_called_once()

    def test_recent_subscriber_timeout_statuses_are_transient_and_closed(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            for status in (408, 425):
                with self.subTest(status=status):
                    response = Mock()
                    response.status_code = status
                    with patch("twitch_provider_adapter.requests.get", return_value=response):
                        with self.assertRaisesRegex(RuntimeError, "temporarily unavailable"):
                            adapter.get_recent_subscribers("channel-1", first=10)
                    response.close.assert_called_once()

    def test_recent_subscribers_rejects_bad_inputs_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get") as get:
                for kwargs in ({"first": True}, {"first": 0}, {"first": 101},
                               {"after": "bad cursor"}):
                    with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                        adapter.get_recent_subscribers("channel-1", **kwargs)
                get.assert_not_called()



    def test_recent_subscribers_rejects_missing_cursor_when_results_are_truncated(self):
        payload = {"total": 42, "data": [
            {"broadcaster_id": "channel-1", "user_id": "123",
             "user_login": "viewer", "user_name": "Viewer",
             "tier": "1000", "is_gift": False}], "pagination": {}}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                with self.assertRaisesRegex(RuntimeError, "pagination is incomplete"):
                    adapter.get_recent_subscribers("channel-1")

    def test_recent_subscribers_rejects_cross_broadcaster_records(self):
        for record_broadcaster in ("other-channel", None):
            payload = {"total": 1, "data": [
                {"broadcaster_id": record_broadcaster, "user_id": "123",
                 "user_login": "viewer", "user_name": "Viewer",
                 "tier": "1000", "is_gift": False}],
                "pagination": {}}
            with self.subTest(broadcaster_id=record_broadcaster), tempfile.TemporaryDirectory() as root:
                adapter = self.make_adapter(root)
                with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                     patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                    with self.assertRaisesRegex(RuntimeError, "invalid record"):
                        adapter.get_recent_subscribers("channel-1")

    def test_recent_subscribers_rejects_malformed_records(self):
        payload = {"total": 1, "data": [
            {"broadcaster_id": "channel-1", "user_id": "123", "user_login": "viewer", "user_name": "Bad\\nName",
             "tier": "1000", "is_gift": False}], "pagination": {}}
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            with patch("twitch_provider_adapter.requests.get", return_value=self.response(payload)), \
                 patch("twitch_provider_adapter.read_bounded_json", return_value=payload):
                with self.assertRaises(RuntimeError):
                    adapter.get_recent_subscribers("channel-1")


class NativeTwitchAutoModMappingTests(unittest.TestCase):
    def make_event(self, event_type="automod.message.hold", **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer",
            "moderator_user_id": "moderator-1",
            "moderator_user_login": "mod",
            "moderator_user_name": "Moderator",
            "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
            "message_id": "message-1", "message": {"text": "hello"},
            "held_at": "2026-12-27T05:00:00Z", "level": 4, "category": "aggressive",
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="channel-1", account_id="channel-1", actor_id="moderator-1",
            occurred_at="2026-12-27T05:00:00Z", delivery_id="automod-delivery-1", data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_held_message_maps_to_native_runtime_action(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "AutoModMessageHeld")
        self.assertEqual(mapped["data"]["message"]["text"], "hello")
        self.assertEqual(mapped["data"]["level"], 4)
        self.assertEqual(mapped["data"]["moderator"]["userId"], "moderator-1")
        self.assertEqual(mapped["data"]["actor_id"], "moderator-1")
        self.assertEqual(mapped["delivery_id"], "automod-delivery-1")

    def test_moderation_decision_maps_approved_and_denied(self):
        for status in ("approved", "denied"):
            with self.subTest(status=status):
                mapped = normalized_twitch_event_to_runtime(self.make_event(
                    "automod.message.update", status=status,
                ))
                self.assertEqual(mapped["type"], "AutoModMessageModerationUpdated")
                self.assertEqual(mapped["data"]["status"], status)
                self.assertEqual(mapped["data"]["actor_id"], "moderator-1")

    def test_hold_mapping_rejects_out_of_range_levels_and_blank_fields(self):
        for overrides in (
            {"level": -1}, {"level": 5}, {"level": 100}, {"level": True},
            {"level": 2.5}, {"category": " "}, {"held_at": " "},
            {"message": {"text": " "}},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))

    def test_mapping_rejects_mismatched_broadcaster_and_invalid_payload(self):
        for overrides in ({"broadcaster_user_id": "other"}, {"level": True},
                          {"category": " "}, {"message": None}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self.make_event(
                "automod.message.update", status="pending",
            ))


class NativeTwitchGuestStarMappingTests(unittest.TestCase):
    def _event(self, event_type, data):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="channel-1", account_id="channel-1", actor_id=data.get("guest_user_id"),
            occurred_at="2026-12-27T12:00:00Z", delivery_id="guest-delivery-1", data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_guest_star_guest_event_is_exposed_to_runtime_workflows(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.guest_star_guest.update", {
                "broadcaster_user_id": "channel-1", "session_id": "session-1",
                "guest_user_id": "200", "guest_user_login": "guest",
                "guest_user_name": "Guest", "slot_id": "2", "state": "ready",
            }))
        self.assertEqual(mapped["type"], "GuestStarGuestUpdated")
        self.assertEqual(mapped["data"]["guest_user_id"], "200")
        self.assertEqual(mapped["data"]["meta"]["event_type"], "channel.guest_star_guest.update")
        self.assertEqual(mapped["delivery_id"], "guest-delivery-1")

    def test_guest_star_empty_slot_preserves_null_actor(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.guest_star_guest.update", {
                "broadcaster_user_id": "channel-1", "session_id": "session-1",
                "guest_user_id": None, "guest_user_login": None,
                "guest_user_name": None, "slot_id": "2", "state": "removed",
            }))
        self.assertIsNone(mapped["data"]["actor_id"])
        self.assertNotIn("guest", mapped["data"])

    def test_guest_star_guest_update_requires_valid_guest_identity(self):
        for guest_id in (None, "guest-1", "", 200):
            data = {
                "broadcaster_user_id": "channel-1", "session_id": "session-1",
                "guest_user_id": guest_id,
            }
            with self.subTest(guest_id=guest_id), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self._event(
                    "channel.guest_star_guest.update", data))

    def test_guest_star_session_end_requires_valid_host_identity(self):
        for host_id in (None, "host-1", "", 200):
            data = {"broadcaster_user_id": "channel-1", "session_id": "session-1"}
            if host_id is not None:
                data["host_user_id"] = host_id
            with self.subTest(host_id=host_id), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self._event(
                    "channel.guest_star_session.end", data))

    def test_guest_star_settings_event_does_not_require_session(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.guest_star_settings.update", {
                "broadcaster_user_id": "channel-1",
                "is_moderator_send_live_enabled": True,
                "is_browser_source_audio_enabled": False,
                "slot_count": 4, "group_layout": "tiled",
            }))
        self.assertEqual(mapped["type"], "GuestStarSettingsUpdated")
        self.assertEqual(mapped["data"]["slot_count"], 4)
        self.assertIs(mapped["data"]["is_browser_source_audio_enabled"], False)

    def test_guest_star_settings_reject_unhashable_layout_values(self):
        for layout in ([], {}, ["tiled"]):
            with self.subTest(layout=layout), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self._event(
                    "channel.guest_star_settings.update", {
                        "broadcaster_user_id": "channel-1",
                        "is_moderator_send_live_enabled": True,
                        "is_browser_source_audio_enabled": False,
                        "slot_count": 4, "group_layout": layout,
                    }))

    def test_guest_star_session_event_rejects_missing_session(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self._event(
                "channel.guest_star_session.begin", {"broadcaster_user_id": "channel-1"}))


class NativeTwitchSharedChatMappingTests(unittest.TestCase):
    def _event(self, event_type, data):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="shared-chat-1", data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_shared_chat_begin_exposes_host_and_participants(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.shared_chat.begin", {
                "session_id": "session-1",
                "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "host_broadcaster_user_id": "200", "host_broadcaster_user_login": "host",
                "host_broadcaster_user_name": "Host",
                "participants": [
                    {"broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                     "broadcaster_user_name": "Broadcaster"},
                    {"broadcaster_user_id": "200", "broadcaster_user_login": "host",
                     "broadcaster_user_name": "Host"},
                ],
            }))
        self.assertEqual(mapped["type"], "SharedChatSessionStarted")
        self.assertIsNone(mapped["data"]["actor_id"])
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "channel-1")
        self.assertEqual(mapped["data"]["host_broadcaster"]["userId"], "host-1")
        self.assertEqual(mapped["data"]["participants"][1]["broadcaster_user_id"], "200")
        self.assertEqual(mapped["data"]["participants"][1]["broadcaster"], {
            "userId": "200", "userLogin": "host", "userName": "Host",
        })
        self.assertEqual(mapped["data"]["meta"]["event_type"], "channel.shared_chat.begin")

    def test_shared_chat_end_does_not_require_participants(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.shared_chat.end", {
                "session_id": "session-1",
                "broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                "broadcaster_user_name": "Broadcaster",
                "host_broadcaster_user_id": "200", "host_broadcaster_user_login": "host",
                "host_broadcaster_user_name": "Host",
            }))
        self.assertEqual(mapped["type"], "SharedChatSessionEnded")
        self.assertIsNone(mapped["data"]["actor_id"])


class NativeTwitchActorPropagationMappingTests(unittest.TestCase):
    def test_normalized_actor_identity_reaches_moderation_and_community_payloads(self):
        base = {
            "broadcaster_user_id": "100",
            "broadcaster_user_login": "channel",
            "broadcaster_user_name": "Channel",
            "user_id": "200", "user_login": "viewer", "user_name": "Viewer",
        }
        cases = [
            ("channel.chat.clear", dict(base)),
            ("channel.warning.acknowledge", dict(base)),
            ("channel.unban_request.resolve", {
                **base, "request_id": "request-1", "moderator_user_id": "300",
                "moderator_user_login": "mod", "moderator_user_name": "Moderator",
                "status": "approved",
            }),
            ("channel.suspicious_user.update", {
                **base, "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator", "low_trust_status": "restricted",
            }),
            ("channel.shield_mode.begin", {
                **base, "moderator_user_id": "300", "moderator_user_login": "mod",
                "moderator_user_name": "Moderator",
            }),
            ("channel.vip.add", dict(base)),
            ("channel.moderator.add", dict(base)),
            ("channel.shoutout.create", {
                **base, "to_broadcaster_user_id": "400", "to_broadcaster_user_login": "target",
                "to_broadcaster_user_name": "Target", "moderator_user_id": "300",
                "moderator_user_login": "mod", "moderator_user_name": "Moderator",
                "viewer_count": 5,
            }),
            ("channel.shared_chat.end", {
                **base, "host_broadcaster_user_id": "100",
                "host_broadcaster_user_login": "channel",
                "host_broadcaster_user_name": "Channel", "session_id": "session-1",
            }),
        ]
        for index, (event_type, data) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="300",
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id=f"actor-{index}", data=data,,
            actor_id=None,
        )
                mapped = normalized_twitch_event_to_runtime(event)
                self.assertEqual(mapped["data"].get("actor_id"), "300")

    def test_normalized_actor_overrides_payload_actor_and_charity_preserves_it(self):
        cases = [
            ("channel.warning.acknowledge", {
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "user_id": "200",
                "user_login": "viewer", "user_name": "Viewer", "actor_id": "spoofed",
            }),
            ("channel.shared_chat.end", {
                "broadcaster_user_id": "100", "broadcaster_user_login": "channel",
                "broadcaster_user_name": "Channel", "host_broadcaster_user_id": "100",
                "host_broadcaster_user_login": "channel", "host_broadcaster_user_name": "Channel",
                "session_id": "session-1", "actor_id": "spoofed",
            }),
            ("channel.charity_campaign.donate", {
                "broadcaster_user_id": "100", "id": "donation-1",
                "user_id": "200", "actor_id": "spoofed",
            }),
        ]
        for index, (event_type, data) in enumerate(cases):
            with self.subTest(event_type=event_type):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type=event_type,
                    channel_id="100", account_id="100", actor_id="200",
                    occurred_at="2026-12-27T12:00:00Z",
                    delivery_id=f"actor-precedence-{index}", data=data,,
            actor_id=None,
        )
                mapped = normalized_twitch_event_to_runtime(event)
                self.assertEqual(mapped["data"].get("actor_id"), "200")


class NativeTwitchChannelLifecycleMappingTests(unittest.TestCase):
    def _event(self, event_type, data):
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="channel-event-1", data=data,,
            actor_id=None, delivery_id=None,
        )

    def test_hype_train_progress_payload_is_preserved(self):
        mapped = normalized_twitch_event_to_runtime(self._event(
            "channel.hype_train.progress", {
                "broadcaster_user_id": "100", "id": "train-1",
                "level": 3, "progress": 500, "goal": 1000,
                "started_at": "2026-12-27T12:00:00Z",
            }))
        self.assertEqual(mapped["type"], "HypeTrainProgress")
        self.assertEqual(mapped["data"]["progress"], 500)
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["meta"]["event_type"], "channel.hype_train.progress")

    def test_poll_prediction_goal_and_charity_events_have_runtime_types(self):
        cases = [
            ("channel.poll.end", "PollEnded"),
            ("channel.prediction.lock", "PredictionLocked"),
            ("channel.goal.progress", "GoalProgress"),
            ("channel.charity_campaign.donate", "CharityCampaignDonation"),
        ]
        for event_type, runtime_type in cases:
            with self.subTest(event_type=event_type):
                mapped = normalized_twitch_event_to_runtime(self._event(
                    event_type, {"broadcaster_user_id": "100", "id": "resource-1"}))
                self.assertEqual(mapped["type"], runtime_type)
                self.assertEqual(mapped["data"]["id"], "resource-1")
                self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
                self.assertEqual(mapped["delivery_id"], "channel-event-1")
                self.assertIsNone(mapped["data"]["actor_id"])

    def test_charity_donation_preserves_donor_actor_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.charity_campaign.donate",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="donation-1",
            data={"broadcaster_user_id": "100", "id": "donation-1", "user_id": "200"},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["actor_id"], "200")

    def test_channel_event_rejects_broadcaster_identity_mismatch(self):
        with self.assertRaises(ValueError):
            normalized_twitch_event_to_runtime(self._event(
                "channel.poll.begin", {"broadcaster_user_id": "999", "id": "poll-1"}))


class TwitchRuntimeMetadataConsistencyTests(unittest.TestCase):
    def test_runtime_mapping_rejects_missing_broadcaster_channel_identity(self):
        for channel_id in (None, "", "   "):
            with self.subTest(channel_id=repr(channel_id)):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.update",
                    channel_id=channel_id, account_id=None, actor_id=None,
                    occurred_at="2026-12-27T12:00:00Z", delivery_id="missing-channel",
                    data={"title": "Title"},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaisesRegex(ValueError, "broadcaster channel identity"):
                    normalized_twitch_event_to_runtime(event)

    def test_existing_chat_runtime_payload_gets_canonical_event_metadata(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="100", account_id="100", actor_id="200",
            occurred_at="2026-12-27T12:00:00Z", delivery_id="chat-meta-1",
            data={"message": "hello", "message_id": "message-test", "user_id": "200", "user_login": "viewer",
                  "user_name": "Viewer", "roles": []},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["meta"], {
            "provider": "twitch", "platform": "twitch",
            "event_type": "channel.chat.message", "delivery_id": "chat-meta-1",
            "channel_id": "100", "account_id": "100",
        })

    def test_existing_metadata_is_preserved_and_canonical_fields_overwrite(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="channel-meta-1",
            data={"broadcaster_user_id": "100", "broadcaster_user_login": "broadcaster",
                  "broadcaster_user_name": "Broadcaster", "title": "Title",
                  "language": "en", "category_id": "1", "category_name": "Game",
                  "content_classification_labels": [],},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["meta"]["event_type"], "channel.update")
        self.assertEqual(mapped["data"]["meta"]["platform"], "twitch")
        self.assertEqual(mapped["data"]["meta"]["delivery_id"], "channel-meta-1")
        self.assertEqual(mapped["data"]["broadcaster"], {
            "userId": "100", "userLogin": "broadcaster", "userName": "Broadcaster",
        })

    def test_adapter_boundary_adds_broadcaster_to_events_without_specialized_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="channel-meta-2",
            data={"title": "Title", "language": "en"},,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(mapped["data"]["broadcaster"], {"userId": "100"})

    def test_adapter_boundary_rejects_invalid_broadcaster_display_identity(self):
        for identity in ({"userLogin": " "}, {"userName": "x" * 257}, {"userLogin": 123}):
            with self.subTest(identity=identity):
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.update",
                    channel_id="100", account_id="100", actor_id=None,
                    occurred_at="2026-12-27T12:00:00Z", delivery_id="channel-meta-invalid",
                    data={"broadcaster": {"userId": "100", **identity}, "title": "Title"},,
            actor_id=None, delivery_id=None,
        )
                with self.assertRaisesRegex(ValueError, "display identity is invalid"):
                    normalized_twitch_event_to_runtime(event)

    def test_runtime_mapping_does_not_mutate_normalized_source_data(self):
        source_data = {
            "broadcaster": {"userLogin": "broadcaster"},
            "meta": {"custom": "preserved"},
            "message": {"text": "hello", "fragments": [{"text": "hello"}]},
            "title": "Title",
        }
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="immutable-source",
            data=source_data,,
            actor_id=None, delivery_id=None,
        )
        mapped = normalized_twitch_event_to_runtime(event)
        self.assertEqual(source_data, {
            "broadcaster": {"userLogin": "broadcaster"},
            "meta": {"custom": "preserved"},
            "message": {"text": "hello", "fragments": [{"text": "hello"}]},
            "title": "Title",
        })
        mapped["data"]["message"]["fragments"][0]["text"] = "changed"
        self.assertEqual(source_data["message"]["fragments"][0]["text"], "hello")
        self.assertEqual(mapped["data"]["broadcaster"]["userId"], "100")
        self.assertEqual(mapped["data"]["meta"]["custom"], "preserved")

    def test_adapter_boundary_rejects_mismatched_existing_broadcaster_identity(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.update",
            channel_id="100", account_id="100", actor_id=None,
            occurred_at="2026-12-27T12:00:00Z", delivery_id="channel-meta-3",
            data={"broadcaster": {"userId": "999"}, "title": "Title"},,
            actor_id=None, delivery_id=None,
        )
        with self.assertRaisesRegex(ValueError, "does not match event channel"):
            normalized_twitch_event_to_runtime(event)


class NativeTwitchHeldChatMessageValidationTests(unittest.TestCase):
    def make_event(self, event_type="channel.chat.user_message_hold", **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer",
            "user_id": "viewer-1",
            "user_login": "viewer",
            "user_name": "Viewer",
            "message_id": "message-1",
            "message": {"text": "held message", "fragments": []},
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type=event_type,
            channel_id="channel-1", account_id="channel-1",
            delivery_id="held-message-1", data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_hold_maps_complete_participant_and_message_identity(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "ChatMessageHeld")
        self.assertEqual(mapped["data"]["messageId"], "message-1")
        self.assertEqual(mapped["data"]["user"]["userId"], "viewer-1")

    def test_update_requires_documented_moderation_decision(self):
        mapped = normalized_twitch_event_to_runtime(
            self.make_event("channel.chat.user_message_update", status="approved"))
        self.assertEqual(mapped["type"], "ChatMessageModerationUpdated")
        self.assertEqual(mapped["data"]["status"], "approved")
        for status in ("", "pending", "removed", None):
            with self.subTest(status=status), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(
                    self.make_event("channel.chat.user_message_update", status=status))

    def test_hold_and_update_reject_incomplete_identity_or_message(self):
        for overrides in (
            {"user_id": ""}, {"user_login": None}, {"user_name": " "},
            {"broadcaster_user_name": ""}, {"message_id": ""},
            {"message": None}, {"message": {"text": None}},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))


class NativeTwitchChatNotificationValidationTests(unittest.TestCase):
    def make_event(self, **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer",
            "chatter_user_id": "viewer-1",
            "chatter_user_login": "viewer",
            "chatter_user_name": "Viewer",
            "chatter_is_anonymous": False,
            "notice_type": "sub",
            "system_message": "Viewer subscribed",
            "badges": [],
            "notice_data": {},
            "message": None,
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.notification",
            channel_id="channel-1", account_id="channel-1",
            delivery_id="notice-validation-1", data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_valid_notice_and_anonymous_chatter_are_supported(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event())
        self.assertEqual(mapped["type"], "ChatNotification")
        anonymous = normalized_twitch_event_to_runtime(self.make_event(
            chatter_user_id=None, chatter_user_login=None, chatter_user_name=None,
            chatter_is_anonymous=True))
        self.assertIs(anonymous["data"]["chatter"]["isAnonymous"], True)

    def test_notice_rejects_malformed_collections_and_chatter_identity(self):
        for overrides in (
            {"badges": {}}, {"badges": [None]}, {"notice_data": []},
            {"chatter_user_id": "", "chatter_is_anonymous": False},
            {"broadcaster_user_login": " "},
            {"source_broadcaster_user_id": "source-1"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))


class NativeTwitchAutoModIdentityValidationTests(unittest.TestCase):
    def make_event(self, **overrides):
        data = {
            "broadcaster_user_id": "channel-1",
            "broadcaster_user_login": "streamer",
            "broadcaster_user_name": "Streamer",
            "moderator_user_id": "mod-1",
            "moderator_user_login": "moderator",
            "moderator_user_name": "Moderator",
            "user_id": "viewer-1",
            "user_login": "viewer",
            "user_name": "Viewer",
            "message_id": "message-1",
            "message": {"text": "held text"},
            "level": 3,
            "category": "aggressive",
            "held_at": "2026-12-28T00:00:00Z",
            "status": "denied",
        }
        data.update(overrides)
        return NormalizedEvent(
            provider="twitch", platform="twitch", event_type="automod.message.hold",
            channel_id="channel-1", account_id="channel-1",
            delivery_id="automod-identity-1", data=data,,
            actor_id=None, occurred_at=None,
        )

    def test_automod_mapping_allows_absent_optional_profile_fields(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event(
            user_login=None, user_name=None,
            moderator_user_login=None, moderator_user_name=None,
            broadcaster_user_login=None, broadcaster_user_name=None,
        ))
        self.assertEqual(mapped["data"]["user"]["userId"], "viewer-1")
        self.assertEqual(mapped["data"]["moderator"]["userId"], "mod-1")
        self.assertIsNone(mapped["data"]["user"]["userLogin"])

    def test_automod_runtime_envelope_maps_missing_optional_profile_fields(self):
        mapped = normalized_twitch_event_to_runtime(self.make_event(
            user_login=None, user_name=None,
            moderator_user_login=None, moderator_user_name=None,
            broadcaster_user_login=None, broadcaster_user_name=None,
        ))
        self.assertEqual(mapped["data"]["user"]["userId"], "viewer-1")
        self.assertIsNone(mapped["data"]["user"]["userLogin"])
        self.assertEqual(mapped["data"]["moderator"]["userId"], "mod-1")
        self.assertIsNone(mapped["data"]["moderator"]["userName"])

    def test_automod_hold_rejects_missing_required_identity_and_empty_text(self):
        for overrides in (
            {"user_id": ""}, {"moderator_user_id": None}, {"message_id": " "},
            {"message": {"text": ""}}, {"message": {"text": None}},
            {"moderator_user_login": ""},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                normalized_twitch_event_to_runtime(self.make_event(**overrides))


    def test_periodic_reconciliation_retries_durable_journal_and_reports_degraded_health(self):
        for pending, expected_state in ((0, "healthy"), (2, "degraded")):
            with self.subTest(pending=pending), tempfile.TemporaryDirectory() as root:
                adapter = self.make_adapter(root, broadcaster_user_id="123")
                calls = []
                adapter.retry_pending_redemption_recovery = lambda: {
                    "pending": pending, "recovered": 1, "failed": pending,
                }
                adapter.recover_overflowed_reward_redemptions = lambda: {
                    "reason": "completed", "checked": 0, "recovered": 0,
                }
                adapter.retry_pending_eventsub_deliveries = lambda: {
                    "reason": "completed", "pending": 0, "retried": 0,
                }
                adapter.reconcile_reward_redemptions = lambda: {
                    "checked": 0, "reconciled": 0,
                }
                original_retry = adapter.retry_pending_redemption_recovery

                def record_retry():
                    calls.append("durable")
                    return original_retry()

                adapter.retry_pending_redemption_recovery = record_retry
                adapter.on_status = lambda _status, _detail=None: adapter._redemption_reconcile_stop.set()
                adapter._run_redemption_reconciliation()

                self.assertEqual(calls, ["durable"])
                self.assertEqual(adapter._redemption_reconcile_health["state"], expected_state)
                result = adapter._redemption_reconcile_health["last_result"]
                if pending:
                    self.assertIn("durable_delivery_recovery", result["recovery_issues"])
                else:
                    self.assertNotIn("recovery_issues", result)

    def test_periodic_reconciliation_drains_multiple_durable_journal_pages(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            pages = iter((
                {"pending": 2048, "recovered": 1024, "failed": 0},
                {"pending": 1024, "recovered": 1024, "failed": 0},
                {"pending": 0, "recovered": 1024, "failed": 0},
            ))
            calls = []
            def retry_page():
                calls.append("durable")
                return next(pages)
            adapter.retry_pending_redemption_recovery = retry_page
            adapter.recover_overflowed_reward_redemptions = lambda: {
                "reason": "completed", "checked": 0, "recovered": 0,
            }
            adapter.retry_pending_eventsub_deliveries = lambda: {
                "reason": "completed", "pending": 0, "retried": 0,
            }
            adapter.reconcile_reward_redemptions = lambda: {"checked": 0, "reconciled": 0}
            adapter.on_status = lambda _status, _detail=None: adapter._redemption_reconcile_stop.set()

            adapter._run_redemption_reconciliation()

            self.assertEqual(len(calls), 3)
            result = adapter._redemption_reconcile_health["last_result"]
            self.assertEqual(result["durable_delivery_recovery"]["pending"], 0)
            self.assertEqual(result["durable_delivery_recovery"]["retried"], 3072)


    def test_eventsub_recovery_reports_retained_queue_while_reconnecting(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            class ReconnectingWebSocket:
                state = "reconnecting"
                def retry_pending_notification_admissions(self):
                    return {"retried": 0, "pending": 3, "reason": "session_not_ready"}
            adapter._websocket = ReconnectingWebSocket()

            result = adapter.retry_pending_eventsub_deliveries()

            self.assertEqual(result["pending"], 3)
            self.assertEqual(result["reason"], "session_not_ready")

    def test_eventsub_recovery_drains_multiple_bounded_batches(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            class BatchedWebSocket:
                def __init__(self):
                    self.results = iter([
                        {"retried": 8, "pending": 11, "reason": "batch_limit"},
                        {"retried": 8, "pending": 3, "reason": "batch_limit"},
                        {"retried": 3, "pending": 0, "reason": "completed"},
                    ])
                def retry_pending_notification_admissions(self):
                    return next(self.results)
            adapter._websocket = BatchedWebSocket()

            result = adapter.retry_pending_eventsub_deliveries()

            self.assertEqual(result, {"retried": 19, "pending": 0, "reason": "drained"})

    def test_eventsub_recovery_stops_on_backpressure_without_spinning(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            socket = Mock()
            socket.retry_pending_notification_admissions.return_value = {
                "retried": 0, "pending": 5, "reason": "backpressured",
            }
            adapter._websocket = socket

            result = adapter.retry_pending_eventsub_deliveries()

            self.assertEqual(result, {
                "retried": 0, "pending": 5, "reason": "backpressured",
            })
            socket.retry_pending_notification_admissions.assert_called_once_with()

    def test_runtime_health_sanitizes_eventsub_retry_diagnostics(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root)
            adapter._websocket.diagnostics.return_value = {"notifications": {
                "retry_attempts": 4,
                "retry_admitted": 2,
                "retry_last_outcome": "sensitive-token",
                "retry_last_attempt_at": float("nan"),
                "retry_last_success_at": -1,
                "pending_admission_batch_size": 8,
            }}

            admission = adapter.runtime_health()["notification_admission"]

            self.assertEqual(admission["retry_attempts"], 4)
            self.assertEqual(admission["retry_admitted"], 2)
            self.assertEqual(admission["retry_last_outcome"], "unknown")
            self.assertIsNone(admission["retry_last_attempt_at"])
            self.assertIsNone(admission["retry_last_success_at"])
            self.assertEqual(admission["pending_admission_batch_size"], 8)

    def test_normalized_reward_creation_and_update_accept_uuid_reward_ids(self):
        reward_id = "7f8a1b2c-3d4e-4f50-8a9b-0c1d2e3f4a5b"
        base = {
            "broadcaster_user_id": "123", "redemption_id": "redemption-uuid",
            "user_id": "viewer-1", "user_login": "viewer", "user_name": "Viewer",
            "user_input": "", "status": "unfulfilled",
            "reward": {"id": reward_id, "title": "Bonus", "cost": 100},
        }
        created = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption",
            channel_id="123", account_id="123", actor_id="viewer-1",
            occurred_at="2026-12-29T10:00:00Z", delivery_id="uuid-create",
            data=base,,
            actor_id=None, delivery_id=None,
        )
        updated = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.reward_redemption_update",
            channel_id="123", account_id="123", actor_id="viewer-1",
            occurred_at="2026-12-29T10:01:00Z", delivery_id="uuid-update",
            data={**base, "status": "fulfilled"},,
            actor_id=None, delivery_id=None,
        )
        self.assertEqual(normalized_twitch_event_to_runtime(created)["data"]["reward"]["id"], reward_id)
        self.assertEqual(normalized_twitch_event_to_runtime(updated)["data"]["redemption"]["reward"]["id"], reward_id)
        for status in ("fulfilled", "canceled", "unknown"):
            documented = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.reward_redemption",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-29T10:00:00Z", delivery_id=f"uuid-add-{status}",
                data={**base, "status": status},,
            actor_id=None, delivery_id=None,
        )
            self.assertEqual(
                normalized_twitch_event_to_runtime(documented)["data"]["redemption"]["status"],
                status,
            )
        for status in ("unknown", "unfulfilled"):
            documented_update = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.reward_redemption_update",
                channel_id="123", account_id="123", actor_id="viewer-1",
                occurred_at="2026-12-29T10:01:00Z", delivery_id=f"uuid-update-{status}",
                data={**base, "status": status},,
            actor_id=None, delivery_id=None,
        )
            self.assertEqual(
                normalized_twitch_event_to_runtime(documented_update)["data"]["redemption"]["status"],
                status,
            )

    def test_reward_redemption_query_rejects_noncanonical_reward_ids(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = self.make_adapter(root, broadcaster_user_id="123")
            for reward_id in ("", "reward-id", "１２３", "7f8a1b2c-3d4e-4f50-8a9b-0c1d2e3f4a5z"):
                with self.subTest(reward_id=reward_id):
                    with self.assertRaisesRegex(ValueError, "query is invalid"):
                        adapter.list_custom_reward_redemptions_page(reward_id)

class NativeTwitchMentionRoutingContractTests(unittest.TestCase):
    def test_eventsub_mention_fragment_survives_runtime_mapping_and_triggers(self):
        event = NormalizedEvent(
            provider="twitch", platform="twitch", event_type="channel.chat.message",
            channel_id="channel-1", account_id="channel-1", actor_id="viewer-1",
            occurred_at="2026-12-29T12:00:00Z", delivery_id="chat-delivery-1",
            data={
                "message": "hello there",
                "message_id": "chat-message-1",
                "message_fragments": [
                    {"type": "text", "text": "hello "},
                    {"type": "mention", "text": "@LocalCastBot",
                     "user_id": "bot-1", "user_login": "LocalCastBot",
                     "user_name": "LocalCastBot"},
                ],
                "user_id": "viewer-1", "user_login": "viewer",
                "user_name": "Viewer", "roles": [],
            },,
            actor_id=None, delivery_id=None,
        )
        runtime_event = normalized_twitch_event_to_runtime(event)
        runtime_message = runtime_event["data"]["message"]
        self.assertEqual(runtime_message["fragments"][1]["user_login"], "LocalCastBot")
        result = evaluate_chat_trigger(
            runtime_message["text"], "localcastbot",
            runtime_event["data"]["reply"], runtime_message["fragments"],
        )
        self.assertTrue(result["should_trigger"])
