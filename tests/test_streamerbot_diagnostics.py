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

    def test_unknown_request_error_uses_safe_generic_type(self):
        report = format_capability_dashboard({
            "last_request_error": {"message": "token=private-secret"},
            "last_request_error_at": "2026-12-20T12:00:00Z",
        })
        self.assertIn("Last request error (2026-12-20T12:00:00Z): RequestError. Details withheld.", report)
        self.assertNotIn("private-secret", report)


if __name__ == "__main__":
    unittest.main()
