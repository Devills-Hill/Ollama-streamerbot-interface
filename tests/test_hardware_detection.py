"""Tests for hardware discovery and llama.cpp configuration validation."""
import tempfile
import unittest
from pathlib import Path

from hardware_detection import detect_hardware, hardware_snapshot, read_hardware_settings, save_hardware_settings


class HardwareDetectionTests(unittest.TestCase):
    def test_detect_hardware_returns_safe_recommendations(self):
        result = detect_hardware()
        self.assertGreaterEqual(result["cpu"]["logical_cores"], 1)
        self.assertGreaterEqual(result["recommendations"]["cpu_threads"], 1)
        self.assertEqual(result["recommendations"]["context_size"], 4096)

    def test_save_and_read_hardware_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            hardware = detect_hardware()
            settings = {
                "tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 1,
                "gpu_layers": 0, "context_size": 4096,
            }
            saved = save_hardware_settings(Path(directory), settings)
            self.assertEqual(read_hardware_settings(Path(directory)), saved)
            self.assertTrue(hardware_snapshot(Path(directory))["restart_required"])

    def test_invalid_cpu_gpu_and_context_combinations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            hardware = detect_hardware()
            with self.assertRaises(ValueError):
                save_hardware_settings(Path(directory), {
                    "tuning_mode": "manual", "backend_mode": "cpu", "cpu_threads": 1, "gpu_layers": 20, "context_size": 4096,
                })
            with self.assertRaises(ValueError):
                save_hardware_settings(Path(directory), {
                    "tuning_mode": "manual", "backend_mode": "auto", "cpu_threads": 1, "gpu_layers": 99, "context_size": 4096,
                } if not hardware["gpu"]["available"] else {
                    "backend_mode": "auto", "cpu_threads": 1, "gpu_layers": 99, "context_size": 999999,
                })


if __name__ == "__main__":
    unittest.main()
