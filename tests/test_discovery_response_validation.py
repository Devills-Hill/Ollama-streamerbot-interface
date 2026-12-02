"""Tests for validation of Streamer.bot capability discovery responses."""

import unittest

from streamerbot_ai import Chatbot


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
                self.assertIs(Chatbot.validate_discovery_response(name, response), response)

    def test_rejects_unsuccessful_or_unknown_discovery_response(self):
        for name, response in (
            ("GetInfo", {"status": "error"}),
            ("GetEvents", {"status": "ok", "events": []}),
            ("UnknownRequest", {"status": "ok"}),
        ):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    Chatbot.validate_discovery_response(name, response)

    def test_rejects_malformed_event_catalog(self):
        bad = [
            {"status": "ok", "events": {"Twitch": "ChatMessage"}},
            {"status": "ok", "events": {"Twitch": [None]}},
            {"status": "ok", "events": {"Twitch": [{"name": 4}]}},
            {"status": "ok", "events": {"": []}},
        ]
        for response in bad:
            with self.subTest(response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_discovery_response("GetEvents", response)

    def test_rejects_malformed_action_command_and_trigger_lists(self):
        cases = [
            ("GetActions", {"status": "ok", "actions": [None]}),
            ("GetCommands", {"status": "ok", "commands": "bad"}),
            ("GetCodeTriggers", {"status": "ok", "triggers": [{"name": "missing identifier"}]}),
            ("GetActions", {"status": "ok", "actions": [{"name": 99}]}),
        ]
        for name, response in cases:
            with self.subTest(name=name, response=response):
                with self.assertRaises(ValueError):
                    Chatbot.validate_discovery_response(name, response)


    def test_direct_metadata_helpers_share_discovery_validation(self):
        chatbot = object.__new__(Chatbot)
        chatbot.request = lambda name: {
            "status": "ok",
            "info": {"name": "Streamer.bot", "version": "1.0"},
        } if name == "GetInfo" else {"status": "ok", "connected": ["twitch"]}
        self.assertEqual(chatbot.get_info(), {"name": "Streamer.bot", "version": "1.0"})
        self.assertEqual(chatbot.get_broadcaster()["connected"], ["twitch"])

    def test_direct_metadata_helpers_reject_invalid_success_payloads(self):
        chatbot = object.__new__(Chatbot)
        chatbot.request = lambda name: (
            {"status": "ok", "info": {"version": 123}}
            if name == "GetInfo" else {"status": "ok", "connected": ["x" * 41]}
        )
        with self.assertRaises(ValueError):
            chatbot.get_info()
        with self.assertRaises(ValueError):
            chatbot.get_broadcaster()

    def test_rejects_invalid_broadcaster_platform_list(self):
        for connected in ("twitch", ["", "twitch"], [1], ["x" * 41]):
            with self.subTest(connected=connected):
                with self.assertRaises(ValueError):
                    Chatbot.validate_discovery_response(
                        "GetBroadcaster", {"status": "ok", "connected": connected}
                    )


if __name__ == "__main__":
    unittest.main()
