"""The former desktop chatbot entrypoint stays explicitly retired."""
import contextlib
import io
import unittest

import streamerbot_ai


class DesktopEntrypointRetirementTests(unittest.TestCase):
    def test_retired_desktop_api_is_not_reintroduced(self):
        for name in ("Chatbot", "Settings", "NormalizedEvent"):
            with self.subTest(name=name):
                self.assertFalse(hasattr(streamerbot_ai, name))

    def test_legacy_entrypoint_exits_with_dashboard_migration_guidance(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            streamerbot_ai.main()
        self.assertIn("desktop interface has been retired", str(caught.exception))
        self.assertIn("Docker/browser dashboard", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
