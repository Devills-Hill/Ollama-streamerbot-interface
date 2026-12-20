"""Privacy tests for the Streamer.bot capability dashboard formatter."""

import unittest

from streamerbot_diagnostics import format_capability_dashboard


class StreamerbotDiagnosticsTests(unittest.TestCase):
    def test_request_error_message_and_invalid_timestamp_are_withheld(self):
        report = format_capability_dashboard({
            "last_request_error": "RuntimeError: token=private-secret https://user:pass@example.test/private",
            "last_request_error_at": "token=private-timestamp",
        })
        self.assertIn("Last request error (time unknown): RuntimeError. Details withheld.", report)
        self.assertNotIn("private-secret", report)
        self.assertNotIn("user:pass", report)
        self.assertNotIn("private-timestamp", report)

    def test_discovered_labels_do_not_render_urls_or_key_value_metadata(self):
        report = format_capability_dashboard({
            "connection": "connected token=private-token",
            "instance": {"name": "https://user:pass@example.test", "version": "1.2.3"},
            "connected_platforms": ["Twitch", "token=platform-secret"],
            "event_catalog": {"Chat": ["Message", "https://example.test/private"]},
            "subscriptions": {"OBS": ["SceneChanged", "api_key=subscription-secret"]},
            "actions": [{"name": "Launch", "id": "secret=action-id", "enabled": "true"}],
            "commands": ["!hello", "cookie=command-secret"],
            "code_triggers": ["OnEvent", "https://example.test/trigger"],
        })
        for secret in ("private-token", "user:pass", "platform-secret",
                       "example.test", "subscription-secret", "action-id",
                       "command-secret"):
            self.assertNotIn(secret, report)
        self.assertIn("Twitch", report)
        self.assertIn("Message", report)
        self.assertIn("Launch", report)
        self.assertIn("enabled: true", report)
        self.assertIn("1.2.3", report)

    def test_unknown_request_error_uses_safe_generic_type(self):
        report = format_capability_dashboard({
            "last_request_error": {"message": "token=private-secret"},
            "last_request_error_at": "2026-12-20T12:00:00Z",
        })
        self.assertIn("Last request error (2026-12-20T12:00:00Z): RequestError. Details withheld.", report)
        self.assertNotIn("private-secret", report)

    def test_large_capability_snapshots_have_bounded_previews(self):
        report = format_capability_dashboard({
            "event_catalog": {f"Category{i:02d}": [f"Event{j:02d}" for j in range(100)] for i in range(40)},
            "subscriptions": {f"Source{i:02d}": [f"Event{j:02d}" for j in range(100)] for i in range(40)},
            "commands": [f"!command{i:03d}" for i in range(100)],
            "request_capabilities": {f"Request{i:03d}": "supported" for i in range(100)},
        })
        self.assertIn("and 10 more categories", report)
        self.assertIn("and 10 more request capabilities", report)
        self.assertIn("and 70 more", report)
        self.assertNotIn("Event99", report)
        self.assertNotIn("!command099", report)
        self.assertLess(len(report), 20000)


if __name__ == "__main__":
    unittest.main()
