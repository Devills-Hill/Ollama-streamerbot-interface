"""Tests for bounded local GGUF metadata inspection."""
import struct
import tempfile
import unittest
from pathlib import Path

from model_manager import inspect_gguf_file


def gguf_string(value):
    encoded = value.encode("utf-8")
    return struct.pack("<Q", len(encoded)) + encoded


class GGUFInspectionTests(unittest.TestCase):
    def test_reads_architecture_name_quantization_and_context_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test-Q4_K_M.gguf"
            data = bytearray(b"GGUF" + struct.pack("<IQQ", 3, 1, 3))
            data += gguf_string("general.architecture") + struct.pack("<I", 8) + gguf_string("llama")
            data += gguf_string("llama.context_length") + struct.pack("<I", 4) + struct.pack("<I", 8192)
            data += gguf_string("general.name") + struct.pack("<I", 8) + gguf_string("Test Model")
            path.write_bytes(data)
            result = inspect_gguf_file(path)
            self.assertEqual(result["architecture"], "llama")
            self.assertEqual(result["context_length"], 8192)
            self.assertEqual(result["quantization"], "Q4_K_M")
            self.assertEqual(result["name"], "Test Model")

    def test_rejects_non_gguf_and_unsupported_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.gguf"
            path.write_bytes(b"NOPE" + b"\0" * 40)
            with self.assertRaises(ValueError):
                inspect_gguf_file(path)


if __name__ == "__main__":
    unittest.main()
