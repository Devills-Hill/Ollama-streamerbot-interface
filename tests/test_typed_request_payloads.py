"""Streamer.bot request envelope validation used by the headless transport."""

import unittest

from streamerbot_request_policy import validate_request_envelope


class TypedRequestPayloadBuilderTests(unittest.TestCase):
    def test_request_envelope_accepts_valid_request_and_payload(self):
        self.assertIsNone(validate_request_envelope("GetInfo", 10, {"includeMetadata": True}))

    def test_request_names_must_be_valid_api_identifiers(self):
        for name in ("", " getInfo", "Get Info", "A" * 65, None, 42):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_request_envelope(name, 10, {})

    def test_request_timeouts_must_be_finite_and_bounded(self):
        for timeout in (0, -1, True, float("inf"), float("nan"), "10", 121):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                validate_request_envelope("GetInfo", timeout, {})

    def test_payload_cannot_override_correlation_fields(self):
        for payload in ({"id": "attacker-controlled"}, {"request": "SendMessage"}, None):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                validate_request_envelope("GetInfo", 10, payload)


if __name__ == "__main__":
    unittest.main()
