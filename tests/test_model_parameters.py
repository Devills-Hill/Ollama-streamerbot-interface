"""Tests for per-model inference override storage and context validation."""
import tempfile
import unittest
from pathlib import Path

from model_parameters import read_model_parameters, save_model_parameters, validate_model_parameters


class ModelParameterTests(unittest.TestCase):
    def test_saves_and_reads_overrides_per_model(self):
        with tempfile.TemporaryDirectory() as directory:
            saved = save_model_parameters(Path(directory), "model-a.gguf", {"temperature": 0.4, "num_ctx": 4096}, 8192)
            self.assertEqual(saved["temperature"], 0.4)
            self.assertEqual(read_model_parameters(Path(directory), "model-a.gguf")["num_ctx"], 4096)
            self.assertEqual(read_model_parameters(Path(directory), "model-b.gguf"), {})

    def test_context_limit_and_unsupported_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_model_parameters({"num_ctx": 8192}, 4096)
        with self.assertRaises(ValueError):
            validate_model_parameters({"stream_url": "ws://example"})

    def test_empty_override_resets_model_to_global_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            save_model_parameters(Path(directory), "model-a.gguf", {"temperature": 0.4})
            save_model_parameters(Path(directory), "model-a.gguf", {})
            self.assertEqual(read_model_parameters(Path(directory), "model-a.gguf"), {})


if __name__ == "__main__":
    unittest.main()
