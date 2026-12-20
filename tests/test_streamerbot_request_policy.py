"""Tests for Streamer.bot request-envelope validation."""

import unittest

from streamerbot_request_policy import validate_request_envelope


class RequestEnvelopeValidationTests(unittest.TestCase):
    def test_accepts_valid_integer_and_float_timeouts(self):
        validate_request_envelope("GetInfo", 1, {})
        validate_request_envelope("GetInfo", 0.5, {})
        validate_request_envelope("GetInfo", 120, {})

    def test_rejects_arbitrarily_large_integer_timeout_with_value_error(self):
        with self.assertRaises(ValueError):
            validate_request_envelope("GetInfo", 10 ** 10000, {})

    def test_rejects_non_finite_and_out_of_range_float_timeouts(self):
        for timeout in (float("nan"), float("inf"), float("-inf"), 0.0, -1.0, 120.1):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                validate_request_envelope("GetInfo", timeout, {})

    def test_rejects_boolean_timeout(self):
        with self.assertRaises(ValueError):
            validate_request_envelope("GetInfo", True, {})


if __name__ == "__main__":
    unittest.main()
