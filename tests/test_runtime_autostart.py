"""Regression tests for automatic chatbot startup with the web application."""

import unittest
from unittest.mock import Mock, patch

import _test_environment  # noqa: F401 - configure isolated APP_DATA_DIR before webapp import
import webapp


class RuntimeAutostartTests(unittest.TestCase):
    def test_server_boot_starts_the_chatbot_runtime(self):
        runtime = Mock()
        with patch.object(webapp, "get_runtime", return_value=runtime):
            self.assertTrue(webapp.start_runtime_on_server_boot())
        runtime.start.assert_called_once_with()

    def test_runtime_start_failure_does_not_prevent_dashboard_startup(self):
        with patch.object(webapp, "get_runtime", side_effect=RuntimeError("invalid settings")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            self.assertFalse(webapp.start_runtime_on_server_boot())
        log_exception.assert_called_once()


if __name__ == "__main__":
    unittest.main()
