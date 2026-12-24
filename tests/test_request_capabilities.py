"""Capability-aware Streamer.bot request handling tests."""

import unittest

from streamerbot_request_policy import classify_request_capability_failure


class RequestCapabilityClassificationTests(unittest.TestCase):
    def test_classifies_unsupported_request_responses(self):
        cases = (
            {"status": "error", "error": "Unknown request"},
            {"status": "error", "message": "This request is not supported"},
            {"status": "error", "code": "REQUEST_NOT_FOUND"},
        )
        for response in cases:
            with self.subTest(response=response):
                self.assertEqual(classify_request_capability_failure(response), "unsupported")

    def test_classifies_permission_rejections(self):
        cases = (
            {"status": "error", "error": "Unauthorized"},
            {"status": "error", "message": "Permission denied"},
            {"status": "error", "code": "FORBIDDEN"},
        )
        for response in cases:
            with self.subTest(response=response):
                self.assertEqual(classify_request_capability_failure(response), "unauthorized")

    def test_transient_and_unstructured_errors_do_not_mark_capability(self):
        cases = (
            {"status": "error", "error": "Internal server error"},
            {"status": "error", "message": "Temporary timeout"},
            {"status": "ok"},
            {},
        )
        for response in cases:
            with self.subTest(response=response):
                self.assertIsNone(classify_request_capability_failure(response))

    def test_non_object_response_is_not_a_capability_failure(self):
        self.assertIsNone(classify_request_capability_failure(None))


if __name__ == "__main__":
    unittest.main()
