"""Tests for the secret-free Streamer.bot capability dashboard."""

import unittest

from streamerbot_diagnostics import format_capability_dashboard


class CapabilityDashboardRequestStatusTests(unittest.TestCase):
    def test_dashboard_shows_known_request_states(self):
        rendered = format_capability_dashboard({
            "connection": "connected",
            "request_capabilities": {
                "GetInfo": "supported",
                "GetActiveViewers": "unsupported",
                "TwitchGetUserGlobal": "unauthorized",
            },
        })
        self.assertIn("GetInfo: supported", rendered)
        self.assertIn("GetActiveViewers: unsupported", rendered)
        self.assertIn("TwitchGetUserGlobal: unauthorized", rendered)

    def test_dashboard_handles_empty_capability_cache(self):
        rendered = Chatbot.format_capability_dashboard({"request_capabilities": {}})
        self.assertIn("No request support has been confirmed", rendered)

    def test_dashboard_ignores_invalid_request_names_and_states(self):
        rendered = Chatbot.format_capability_dashboard({
            "request_capabilities": {
                "GetInfo\npassword=secret": "supported",
                "GetGlobal": "arbitrary",
            },
        })
        self.assertNotIn("password=secret", rendered)
        self.assertIn("GetGlobal: unknown", rendered)

    def test_dashboard_does_not_render_secrets_from_request_cache(self):
        rendered = Chatbot.format_capability_dashboard({
            "request_capabilities": {"GetInfo": "supported"},
            "last_request_error": "GetInfo: request rejected",
        })
        self.assertNotIn("password", rendered.casefold())
        self.assertNotIn("token", rendered.casefold())


if __name__ == "__main__":
    unittest.main()
