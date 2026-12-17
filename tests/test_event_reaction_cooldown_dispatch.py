"""Focused regression coverage for live event-reaction dispatch policy."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from headless_runtime import HeadlessChatbotRuntime


class EventReactionCooldownDispatchTests(unittest.TestCase):
    def test_repeated_same_event_is_suppressed_by_saved_per_event_cooldown(self):
        settings = {
            "bot_login": "localcastbot",
            "stream_url": "ws://host.docker.internal:8080/",
            "event_reactions_enabled": True,
            "stream_events_json": '{"Twitch":["UpcomingAd"]}',
            "event_response_events_json": '{"Twitch":["UpcomingAd"]}',
            "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":900}}',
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
            runtime._maybe_react_to_event("Twitch", "UpcomingAd", runtime.session_generation, {})
            self.assertTrue(delivered.wait(timeout=2), "first event reaction did not complete")
            runtime._maybe_react_to_event("twitch", "upcomingad", runtime.session_generation, {})

        generate.assert_called_once_with(settings, "Twitch", "UpcomingAd", {})
        self.assertTrue(any("event cooldown has" in line for line in runtime.snapshot()["recent_logs"]))

    def test_saved_cooldown_is_read_again_for_each_new_event(self):
        settings = {
            "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":0}}',
        }
        from headless_event_policy import event_reaction_cooldown_seconds

        self.assertEqual(event_reaction_cooldown_seconds(settings, "Twitch", "UpcomingAd"), 0)
        settings["event_reaction_cooldowns_json"] = '{"Twitch":{"UpcomingAd":900}}'
        self.assertEqual(event_reaction_cooldown_seconds(settings, "Twitch", "UpcomingAd"), 900)


if __name__ == "__main__":
    unittest.main()
