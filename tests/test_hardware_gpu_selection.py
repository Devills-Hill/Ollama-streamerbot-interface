"""Regression tests for the current host GPU inventory and selection contract."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hardware_detection import detect_host_gpus, validate_hardware_settings


class HardwareGPUSelectionTests(unittest.TestCase):
    def _hardware(self):
        return {
            "cpu": {"logical_cores": 16},
            "gpu": {"available": True},
            "gpus": [
                {"uuid": "GPU-aaaa-1111", "name": "NVIDIA GeForce RTX 2070 SUPER", "memory_mb": 8192},
                {"uuid": "GPU-bbbb-2222", "name": "NVIDIA GeForce GTX 1660", "memory_mb": 6144},
            ],
            "recommendations": {
                "backend_mode": "cpu", "cpu_threads": 8, "gpu_layers": 0,
                "context_size": 4096, "parallel": 1,
            },
        }

    def test_inventory_uses_stable_gpu_uuids_and_validated_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-inventory.json"
            path.write_text(json.dumps({"gpus": [
                {"uuid": "GPU-aaaa-1111", "name": "RTX 2070 SUPER",
                 "memory_total_mb": 8192, "memory_free_mb": 7000},
                {"uuid": "GPU-bbbb-2222", "name": "GTX 1660",
                 "memory_total_mb": 6144, "memory_free_mb": 5000},
            ]}), encoding="utf-8")
            self.assertEqual(
                detect_host_gpus(path),
                [
                    {"uuid": "GPU-aaaa-1111", "name": "RTX 2070 SUPER",
                     "memory_mb": 8192, "memory_free_mb": 7000},
                    {"uuid": "GPU-bbbb-2222", "name": "GTX 1660",
                     "memory_mb": 6144, "memory_free_mb": 5000},
                ],
            )

    def test_inventory_skips_malformed_rows_and_duplicate_uuids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-inventory.json"
            path.write_text(json.dumps({"gpus": [
                {"uuid": "GPU-aaaa-1111", "name": "Valid", "memory_total_mb": 8192, "memory_free_mb": 7000},
                {"uuid": "GPU-aaaa-1111", "name": "Duplicate", "memory_total_mb": 8192, "memory_free_mb": 7000},
                {"uuid": "not-a-uuid", "name": "Invalid", "memory_total_mb": 8192, "memory_free_mb": 7000},
                {"uuid": "GPU-bbbb-2222", "name": "Boolean memory", "memory_total_mb": True, "memory_free_mb": 1},
            ]}), encoding="utf-8")
            with patch.dict("os.environ", {"HOST_GPU_TELEMETRY_FILE": str(Path(directory) / "missing-telemetry.json")}):
                self.assertEqual(
                    detect_host_gpus(path),
                    [{"uuid": "GPU-aaaa-1111", "name": "Valid",
                      "memory_mb": 8192, "memory_free_mb": 7000}],
                )

    def test_inventory_fifo_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-inventory.json"
            os.mkfifo(path)
            with patch.dict("os.environ", {"HOST_GPU_TELEMETRY_FILE": str(Path(directory) / "missing.json")}):
                self.assertEqual(detect_host_gpus(path), [])

    def test_inventory_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            external = root / "external.json"
            external.write_text(json.dumps({"gpus": [{
                "uuid": "GPU-aaaa-1111", "name": "External",
                "memory_total_mb": 8192, "memory_free_mb": 7000,
            }]}), encoding="utf-8")
            link = root / "gpu-inventory.json"
            link.symlink_to(external)
            with patch.dict("os.environ", {"HOST_GPU_TELEMETRY_FILE": str(root / "missing.json")}):
                self.assertEqual(detect_host_gpus(link), [])

    def test_inventory_json_size_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gpu-inventory.json"
            path.write_text(" " * (1_048_577), encoding="utf-8")
            with patch.dict("os.environ", {"HOST_GPU_TELEMETRY_FILE": str(Path(directory) / "missing.json")}):
                self.assertEqual(detect_host_gpus(path), [])

    def test_telemetry_fifo_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            inventory = Path(directory) / "gpu-inventory.json"
            inventory.write_text(json.dumps({"gpus": []}), encoding="utf-8")
            telemetry = Path(directory) / "gpu-telemetry.json"
            os.mkfifo(telemetry)
            with patch.dict("os.environ", {"HOST_GPU_TELEMETRY_FILE": str(telemetry)}):
                self.assertEqual(detect_host_gpus(inventory), [])

    def test_gpu_selection_accepts_one_or_multiple_detected_devices(self):
        hardware = self._hardware()
        for selected in (["GPU-aaaa-1111"], ["GPU-aaaa-1111", "GPU-bbbb-2222"]):
            with self.subTest(selected=selected):
                result = validate_hardware_settings({
                    "tuning_mode": "automatic", "backend_mode": "cpu",
                    "cpu_threads": 8, "gpu_layers": 0, "context_size": 4096,
                    "parallel": 1, "inference_gpu_uuids": selected,
                }, hardware)
                self.assertEqual(result["inference_gpu_uuids"], selected)
                self.assertEqual(result["backend_mode"], "cuda")
                self.assertGreater(result["gpu_layers"], 0)

    def test_gpu_selection_rejects_untrusted_or_malformed_values(self):
        hardware = self._hardware()
        base = {
            "tuning_mode": "automatic", "backend_mode": "cpu",
            "cpu_threads": 8, "gpu_layers": 0, "context_size": 4096,
            "parallel": 1,
        }
        for selection in (None, "", "0", ["GPU-abc;rm -rf /"], ["GPU-abc,"],
                          ["GPU-aaaa-1111", "GPU-aaaa-1111"], ["GPU-cccc-3333"]):
            with self.subTest(selection=selection):
                with self.assertRaises(ValueError):
                    validate_hardware_settings({**base, "inference_gpu_uuids": selection}, hardware)

    def test_manual_cuda_requires_explicit_gpu_and_positive_offload(self):
        hardware = self._hardware()
        base = {
            "tuning_mode": "manual", "backend_mode": "cuda",
            "cpu_threads": 8, "gpu_layers": 1, "context_size": 4096,
            "parallel": 1,
        }
        with self.assertRaisesRegex(ValueError, "explicitly selected GPU"):
            validate_hardware_settings({**base, "inference_gpu_uuids": []}, hardware)
        with self.assertRaisesRegex(ValueError, "at least one GPU offload layer"):
            validate_hardware_settings({**base, "gpu_layers": 0,
                                         "inference_gpu_uuids": ["GPU-aaaa-1111"]}, hardware)


if __name__ == "__main__":
    unittest.main()
