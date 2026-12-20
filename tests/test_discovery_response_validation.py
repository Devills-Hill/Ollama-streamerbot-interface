"""Tests for validation of Streamer.bot capability discovery responses."""

import unittest

from streamerbot_protocol import StreamerBotProtocol


class DiscoveryResponseValidationTests(unittest.TestCase):
    def test_valid_discovery_responses_are_preserved(self):
        cases = [
            ("GetInfo", {"status": "ok", "info": {"name": "Streamer.bot", "version": "1.0"}}),
            ("GetEvents", {"status": "ok", "events": {"Twitch": ["ChatMessage", {"name": "Follow"}]}}),
            ("GetActions", {"status": "ok", "actions": [{"id": "a1", "name": "Welcome"}]}),
            ("GetCommands", {"status": "ok", "commands": [{"name": "!hello"}]}),
            ("GetCodeTriggers", {"status": "ok", "triggers": [{"name": "Trigger", "eventName": "trigger-id"}]}),
            ("GetBroadcaster", {"status": "ok", "connected": ["twitch"]}),
        ]
        for name, response in cases:
            with self.subTest(name=name):
                self.assertIs(StreamerBotProtocol.validate_discovery_response(name, response), response)

    def test_rejects_unsuccessful_or_unknown_discovery_response(self):
        for name, response in (
            ("GetInfo", {"status": "error"}),
            ("GetEvents", {"status": "ok", "events": []}),
            ("UnknownRequest", {"status": "ok"}),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                StreamerBotProtocol.validate_discovery_response(name, response)

    def test_rejects_malformed_event_catalog(self):
        bad = [
            {"status": "ok", "events": {"Twitch": "ChatMessage"}},
            {"status": "ok", "events": {"Twitch": [None]}},
            {"status": "ok", "events": {"Twitch": [{"name": 4}]}},
            {"status": "ok", "events": {"": []}},
        ]
        for response in bad:
            with self.subTest(response=response), self.assertRaises(ValueError):
                StreamerBotProtocol.validate_discovery_response("GetEvents", response)


if __name__ == "__main__":
    unittest.main()
