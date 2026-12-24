from __future__ import annotations

import unittest

from twitch_http import read_bounded_json


class FakeResponse:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.requested_chunk_sizes = []

    def iter_content(self, chunk_size):
        self.requested_chunk_sizes.append(chunk_size)
        yield from self.chunks


class BoundedHTTPJSONTests(unittest.TestCase):
    def test_decodes_json_split_across_chunks_at_exact_limit(self):
        response = FakeResponse([b'{"value":', b'123}'])
        self.assertEqual(read_bounded_json(response, 13, chunk_size=4), {"value": 123})
        self.assertEqual(response.requested_chunk_sizes, [4])

    def test_rejects_body_one_byte_over_limit(self):
        response = FakeResponse([b'{"value":1234}'])
        with self.assertRaisesRegex(ValueError, "size limit"):
            read_bounded_json(response, 13)

    def test_rejects_invalid_response_limits(self):
        response = FakeResponse([b"{}"])
        for value in (True, False, 0, -1, 1.5, "10", None, 65_537, 10 ** 1000):
            with self.subTest(max_bytes=value):
                with self.assertRaisesRegex(ValueError, "response limit"):
                    read_bounded_json(response, value)

    def test_rejects_invalid_chunk_sizes_before_reading(self):
        response = FakeResponse([b"{}"])
        for value in (True, False, 0, -1, 1.5, "10", None, 65_537, 10 ** 1000):
            with self.subTest(chunk_size=value):
                with self.assertRaisesRegex(ValueError, "chunk size"):
                    read_bounded_json(response, 16, chunk_size=value)
        self.assertEqual(response.requested_chunk_sizes, [])

    def test_accepts_maximum_supported_chunk_size(self):
        response = FakeResponse([b"{}"])
        self.assertEqual(read_bounded_json(response, 2, chunk_size=65_536), {})
        self.assertEqual(response.requested_chunk_sizes, [65_536])

    def test_rejects_non_byte_stream_chunks(self):
        response = FakeResponse(["{}"])
        with self.assertRaisesRegex(ValueError, "Invalid response stream"):
            read_bounded_json(response, 16)

    def test_rejects_non_standard_json_numeric_constants(self):
        for body in (b'{"value":NaN}', b'{"value":Infinity}', b'{"value":-Infinity}'):
            with self.subTest(body=body):
                with self.assertRaisesRegex(ValueError, "JSON constant"):
                    read_bounded_json(FakeResponse([body]), 64)

    def test_rejects_duplicate_json_keys_at_any_depth(self):
        for body in (b'{"value":1,"value":2}', b'{"outer":{"value":1,"value":2}}'):
            with self.subTest(body=body):
                with self.assertRaisesRegex(ValueError, "Duplicate JSON object key"):
                    read_bounded_json(FakeResponse([body]), 64)

    def test_rejects_json_nested_beyond_decoder_recursion_limit(self):
        body = (b"[" * 2000) + b"0" + (b"]" * 2000)
        self.assertLess(len(body), 8192)
        with self.assertRaisesRegex(ValueError, "nesting depth"):
            read_bounded_json(FakeResponse([body]), 8192)

    def test_rejects_utf16_and_utf32_json_encodings(self):
        for encoding in ("utf-16", "utf-32"):
            body = '{"value":1}'.encode(encoding)
            with self.subTest(encoding=encoding):
                with self.assertRaises(UnicodeDecodeError):
                    read_bounded_json(FakeResponse([body]), 64)



if __name__ == "__main__":
    unittest.main()
