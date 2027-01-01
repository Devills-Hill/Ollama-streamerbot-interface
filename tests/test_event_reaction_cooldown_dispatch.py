"""Focused regression coverage for live event-reaction dispatch policy."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from headless_runtime import HeadlessChatbotRuntime
from headless_event_policy import event_reaction_is_allowed


class EventReactionCooldownDispatchTests(unittest.TestCase):
    def test_repeated_same_event_is_suppressed_by_saved_per_event_cooldown(self):
        settings = {
            "bot_login": "localcastbot",
            "stream_url": "ws://host.docker.internal:8080/",
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":["StreamOnline"]}',
            "event_response_events_json": '{"Twitch":["StreamOnline"]}',
            "event_reaction_cooldowns_json": '{"Twitch":{"StreamOnline":900}}',
            "offline_mode": False,
        }
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: settings,
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="localcast-event-cooldown-")),
        )
        runtime.connection = Mock()
        runtime.connected.set()
        runtime.stream_live.set()
        delivered = threading.Event()
        generated = "A quick break for the humans."
        with patch.object(runtime, "_generate_event_reaction", return_value=generated) as generate, \
             patch.object(runtime, "_send_runtime_message", side_effect=lambda *args, **kwargs: delivered.set() or True):
            runtime._maybe_react_to_event("Twitch", "StreamOnline", runtime.session_generation, {})
            self.assertTrue(delivered.wait(timeout=2), "first event reaction did not complete")
            for _ in range(100):
                if not runtime.event_reaction_in_flight:
                    break
                threading.Event().wait(0.01)
            self.assertEqual(runtime.event_reaction_in_flight, set())
            runtime._maybe_react_to_event("twitch", "streamonline", runtime.session_generation, {})

        generate.assert_called_once_with(settings, "Twitch", "StreamOnline", {})
        self.assertGreater(runtime.event_reaction_last_by_key["twitch/streamonline"], 0)
        self.assertTrue(any("event cooldown has" in line for line in runtime.snapshot()["recent_logs"]))

    def test_failed_delivery_does_not_consume_cooldown_or_block_retry(self):
        settings = {
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":["StreamOnline"]}',
            "event_response_events_json": '{"Twitch":["StreamOnline"]}',
            "event_reaction_cooldowns_json": '{"Twitch":{"StreamOnline":900}}',
            "offline_mode": False,
        }
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: settings,
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="localcast-event-failed-delivery-")),
        )
        runtime.connection = Mock()
        runtime.connected.set()
        runtime.stream_live.set()

        class InlineThread:
            def __init__(self, target, **kwargs):
                self.target = target

            def start(self):
                self.target()

        with patch.object(runtime, "_generate_event_reaction", return_value="A quick break for the humans.") as generate:
            with patch.object(runtime, "_send_runtime_message", return_value=False):
                with patch("headless_runtime.threading.Thread", InlineThread):
                    runtime._maybe_react_to_event("Twitch", "StreamOnline", runtime.session_generation, {})
                    runtime._maybe_react_to_event("Twitch", "StreamOnline", runtime.session_generation, {})

        self.assertEqual(generate.call_count, 2, "a failed delivery must remain eligible for retry")
        self.assertEqual(runtime.event_reaction_last_by_key, {})
        self.assertEqual(runtime.event_reaction_in_flight, set())

    def test_opaque_upcoming_ad_cannot_trigger_public_reaction_even_if_enabled(self):
        settings = {
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":["UpcomingAd"]}',
            "event_response_events_json": '{"Twitch":["UpcomingAd"]}',
            "offline_mode": False,
        }
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: settings,
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="localcast-event-opaque-policy-")),
        )
        runtime.connection = Mock()
        runtime.connected.set()
        runtime.stream_live.set()
        with patch.object(runtime, "_generate_event_reaction") as generate:
            runtime._maybe_react_to_event("Twitch", "UpcomingAd", runtime.session_generation, {})

        generate.assert_not_called()
        self.assertEqual(runtime.event_reaction_last_by_key, {})
        self.assertEqual(runtime.event_reaction_in_flight, set())
        self.assertTrue(any(
            "trusted event policy forbids public reactions" in line
            for line in runtime.snapshot()["recent_logs"]
        ))

    def test_explicitly_opaque_provider_events_are_denied_but_stream_online_is_allowed(self):
        denied = (
            ("Twitch", "UpcomingAd"),
            ("YouTube", "MessageDeleted"),
            ("Crowd Control", "EffectFailure"),
            ("Custom", "CodeEvent"),
            ("DonorDrive", "Donation"),
            ("Elgato", "CameraHubConnected"),
        )
        for source, event_type in denied:
            with self.subTest(source=source, event_type=event_type):
                self.assertFalse(event_reaction_is_allowed(source, event_type))

        self.assertTrue(event_reaction_is_allowed("Twitch", "StreamOnline"))

    def test_saved_cooldown_is_read_again_for_each_new_event(self):
        settings = {
            "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":0}}',
        }
        from headless_event_policy import event_reaction_cooldown_seconds

        self.assertEqual(event_reaction_cooldown_seconds(settings, "Twitch", "UpcomingAd"), 0)
        settings["event_reaction_cooldowns_json"] = '{"Twitch":{"UpcomingAd":900}}'
        self.assertEqual(event_reaction_cooldown_seconds(settings, "Twitch", "UpcomingAd"), 900)


    def test_saved_on_permission_blocks_dispatch_even_if_react_is_enabled(self):
        settings = {
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":[]}',
            "event_response_events_json": '{"Twitch":["UpcomingAd"]}',
            "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":900}}',
            "offline_mode": False,
        }
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: settings,
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="localcast-event-on-gate-")),
        )
        runtime.connection = Mock()
        runtime.connected.set()
        runtime.stream_live.set()
        with patch.object(runtime, "_generate_event_reaction") as generate:
            runtime._maybe_react_to_event("Twitch", "UpcomingAd", runtime.session_generation, {})
        generate.assert_not_called()
        self.assertEqual(runtime.event_reaction_last_by_key, {})
        self.assertTrue(any("listening is disabled under On" in line for line in runtime.snapshot()["recent_logs"]))

    def test_saved_react_permission_blocks_dispatch_even_if_on_is_enabled(self):
        settings = {
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":["UpcomingAd"]}',
            "event_response_events_json": '{"Twitch":[]}',
            "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":900}}',
            "offline_mode": False,
        }
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: settings,
            llama_url="http://llama:8080/v1",
            data_dir=Path(tempfile.mkdtemp(prefix="localcast-event-react-gate-")),
        )
        runtime.connection = Mock()
        runtime.connected.set()
        runtime.stream_live.set()
        with patch.object(runtime, "_generate_event_reaction") as generate:
            runtime._maybe_react_to_event("Twitch", "UpcomingAd", runtime.session_generation, {})
        generate.assert_not_called()
        self.assertEqual(runtime.event_reaction_last_by_key, {})
        self.assertTrue(any("not enabled under React" in line for line in runtime.snapshot()["recent_logs"]))


if __name__ == "__main__":
    unittest.main()
