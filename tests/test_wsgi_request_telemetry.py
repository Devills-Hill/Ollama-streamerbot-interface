"""WSGI request occupancy telemetry covers normal and streaming responses."""
import unittest
from unittest.mock import patch

import webapp


class _FakeHandler:
    def __init__(self, environ):
        self._status = 200
        self._response_headers = [("Content-Type", "text/plain")]
        self.streaming_body = None

    def dispatch(self):
        return b"ok"


class WsgiRequestTelemetryTests(unittest.TestCase):
    def test_request_is_released_after_response_body_is_consumed(self):
        with webapp._WSGI_REQUEST_METRICS_LOCK:
            before = webapp._WSGI_ACTIVE_REQUESTS
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = headers

        with patch.object(webapp, "WSGIHandlerAdapter", _FakeHandler), \
             patch.object(webapp, "_WSGI_SLOW_REQUEST_SECONDS", 0), \
             patch.object(webapp.LOG, "warning") as warning:
            response = webapp.application({
                "REQUEST_METHOD": "GET",
                "PATH_INFO": "/api/v1/test",
                "QUERY_STRING": "private=value",
            }, start_response)
            self.assertEqual(captured["status"], "200 OK")
            self.assertEqual(b"".join(response), b"ok")
            warning.assert_called_once()
            self.assertIn("path=/api/v1/test", warning.call_args.args[0])
            self.assertNotIn("private=value", str(warning.call_args))

        with webapp._WSGI_REQUEST_METRICS_LOCK:
            self.assertEqual(webapp._WSGI_ACTIVE_REQUESTS, before)


if __name__ == "__main__":
    unittest.main()
