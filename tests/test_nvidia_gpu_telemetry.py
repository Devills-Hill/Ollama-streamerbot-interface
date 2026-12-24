"""Regression tests for safe per-GPU telemetry parsing."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from hardware_detection import read_host_gpu_telemetry


class NvidiaGpuTelemetryTests(unittest.TestCase):
    def _inventory(self):
        return [
            {"uuid": "GPU-p4000", "name": "NVIDIA Quadro P4000", "memory_mb": 8192},
            {"uuid": "GPU-2070", "name": "NVIDIA GeForce RTX 2070 SUPER", "memory_mb": 8192},
        ]

    def _write_payload(self, directory, gpus):
        path = Path(directory) / "gpu-telemetry.json"
        path.write_text(json.dumps({
            "schema_version": 1,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "status": "live",
            "gpus": gpus,
        }), encoding="utf-8")
        return path

    def test_parses_inference_and_reserved_transcoding_cards(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_payload(directory, [
                {"uuid": "GPU-p4000", "utilization_gpu_pct": 71,
                 "memory_used_mb": 6200, "memory_total_mb": 8192},
                {"uuid": "GPU-2070", "utilization_gpu_pct": 34,
                 "memory_used_mb": 4100, "memory_total_mb": 8192},
            ])
            result = read_host_gpu_telemetry(path, self._inventory())
        self.assertEqual(result["status"], "live")
        self.assertEqual(len(result["gpus"]), 2)
        self.assertEqual(result["gpus"][0]["utilization_gpu_pct"], 71)
        self.assertEqual(result["gpus"][0]["memory_used_mb"], 6200)
        self.assertEqual(result["gpus"][1]["uuid"], "GPU-2070")

    def test_unavailable_metrics_are_reported_as_none(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_payload(directory, [
                {"uuid": "GPU-p4000", "utilization_gpu_pct": None,
                 "memory_used_mb": None, "memory_total_mb": 8192},
            ])
            result = read_host_gpu_telemetry(path, self._inventory())
        self.assertIsNone(result["gpus"][0]["utilization_gpu_pct"])
        self.assertIsNone(result["gpus"][0]["memory_used_mb"])
        self.assertEqual(result["gpus"][0]["memory_total_mb"], 8192)
        self.assertEqual(result["gpus"][0]["telemetry_status"], "live")
        self.assertEqual(result["gpus"][1]["telemetry_status"], "missing")

    def test_malformed_and_unknown_gpu_rows_are_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_payload(directory, [
                {"uuid": "GPU-unknown", "utilization_gpu_pct": 25},
                {"uuid": "GPU-p4000", "utilization_gpu_pct": float("nan"),
                 "memory_used_mb": True, "memory_total_mb": 8192},
                {"uuid": "GPU-2070", "utilization_gpu_pct": 34,
                 "memory_used_mb": 4100, "memory_total_mb": 8192},
            ])
            result = read_host_gpu_telemetry(path, self._inventory())
        self.assertEqual(result["gpus"][0]["utilization_gpu_pct"], None)
        self.assertIsNone(result["gpus"][0]["memory_used_mb"])
        self.assertEqual(result["gpus"][1]["utilization_gpu_pct"], 34)


if __name__ == "__main__":
    unittest.main()
