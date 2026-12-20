"""Tests for per-model inference override storage and context validation."""
import tempfile
import unittest
from pathlib import Path

from model_parameters import (apply_model_parameters, export_all_model_parameters, read_model_parameters,\n                               save_model_parameters, validate_model_parameter_bundle, validate_model_parameters)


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

    def test_model_parameter_bundle_rejects_normalized_path_collisions(self):
        with self.assertRaisesRegex(ValueError, "duplicate normalized model paths"):
            validate_model_parameter_bundle({
                "models/a.gguf": {"temperature": 0.4},
                "models//a.gguf": {"temperature": 0.8},
            })

    def test_persisted_model_parameter_store_rejects_normalized_path_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-parameters.json"
            path.write_text(json.dumps({
                "schema_version": 1,
                "models": {
                    "models/a.gguf": {"temperature": 0.4},
                    "models//a.gguf": {"temperature": 0.8},
                },
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate normalized model paths"):
                export_all_model_parameters(Path(directory))

    def test_apply_model_parameters_overrides_only_selected_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            save_model_parameters(root, "model-a.gguf", {"temperature": 0.3, "num_predict": 256})
            global_settings = {"temperature": 0.8, "top_k": 40, "num_predict": 180}
            effective = apply_model_parameters(global_settings, root, "model-a.gguf")
            self.assertEqual(effective, {"temperature": 0.3, "top_k": 40, "num_predict": 256})
            other_model = apply_model_parameters(global_settings, root, "model-b.gguf")
            self.assertEqual(other_model, global_settings)

    def test_concurrent_model_updates_do_not_overwrite_each_other(self):
        import threading
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            barrier = threading.Barrier(3)
            failures = []

            def save(model):
                try:
                    barrier.wait()
                    save_model_parameters(root, model, {"temperature": 0.4})
                except Exception as exc:
                    failures.append(exc)

            workers = [
                threading.Thread(target=save, args=("first.gguf",)),
                threading.Thread(target=save, args=("second.gguf",)),
            ]
            for worker in workers:
                worker.start()
            barrier.wait()
            for worker in workers:
                worker.join(timeout=5)
            self.assertFalse(any(worker.is_alive() for worker in workers))
            self.assertEqual(failures, [])
            self.assertEqual(read_model_parameters(root, "first.gguf"), {"temperature": 0.4})
            self.assertEqual(read_model_parameters(root, "second.gguf"), {"temperature": 0.4})

    def test_empty_override_resets_model_to_global_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            save_model_parameters(Path(directory), "model-a.gguf", {"temperature": 0.4})
            save_model_parameters(Path(directory), "model-a.gguf", {})
            self.assertEqual(read_model_parameters(Path(directory), "model-a.gguf"), {})


if __name__ == "__main__":
    unittest.main()
