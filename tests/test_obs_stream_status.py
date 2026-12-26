"""Bounded OBS WebSocket frame parsing regression coverage."""
import json
import unittest

from obs_stream_status import _receive_json


class FakeConnection:
    def __init__(self, payload):
        self.payload = payload

    def recv(self):
        return self.payload


class ObsWebSocketFrameTests(unittest.TestCase):
    def test_accepts_valid_text_and_binary_envelopes(self):
        payload = {"op": 0, "d": {"rpcVersion": 1, "events": ["a", "b"]}}
        encoded = json.dumps(payload)
        self.assertEqual(_receive_json(FakeConnection(encoded)), payload)
        self.assertEqual(_receive_json(FakeConnection(encoded.encode("utf-8"))), payload)

    def test_rejects_oversized_frames_before_json_decode(self):
        with self.assertRaisesRegex(ValueError, "1 MiB"):
            _receive_json(FakeConnection(b" " * (1024 * 1024 + 1)))

    def test_rejects_invalid_utf8_and_non_text_frames(self):
        for payload in (b"\xff", 123, None):
            with self.subTest(payload=type(payload).__name__), self.assertRaises(ValueError):
                _receive_json(FakeConnection(payload))

    def test_rejects_invalid_op_data_envelopes(self):
        for payload in (
            {"op": True, "d": {}},
            {"op": -1, "d": {}},
            {"op": 10, "d": {}},
            {"op": 0, "d": []},
            [],
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                _receive_json(FakeConnection(json.dumps(payload)))

    def test_rejects_non_finite_numbers_and_excessive_json_complexity(self):
        for encoded in (
            '{"op":0,"d":{"value":NaN}}',
            json.dumps({"op": 0, "d": {"nested": [[[[[[[[[[[[[[[[[0]]]]]]]]]]]]]]]]]}}),
            json.dumps({"op": 0, "d": {"items": list(range(4097))}}),
            json.dumps({"op": 0, "d": {"text": "x" * 65537}}),
        ):
            with self.subTest(length=len(encoded)), self.assertRaises(ValueError):
                _receive_json(FakeConnection(encoded))

    def test_rejects_excessive_object_fields(self):
        payload = {"op": 0, "d": {f"key-{i}": i for i in range(257)}}
        with self.assertRaisesRegex(ValueError, "too many object fields"):
            _receive_json(FakeConnection(json.dumps(payload)))


if __name__ == "__main__":
    unittest.main()
