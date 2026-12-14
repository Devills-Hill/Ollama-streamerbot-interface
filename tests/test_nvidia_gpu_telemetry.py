"""Regression tests for safe per-GPU telemetry parsing."""
import unittest

import streamerbot_ai


class NvidiaGpuTelemetryTests(unittest.TestCase):
    def test_parses_inference_and_reserved_transcoding_cards(self):
        output = (
            "0, NVIDIA Quadro P4000, 71, 6200, 8192, GPU-p4000\n"
            "1, NVIDIA GeForce RTX 2070 SUPER, 34, 4100, 8192, GPU-2070\n"
        )
        devices = streamerbot_ai.App.parse_nvidia_gpu_telemetry(output)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0]["gpu_utilization"], "71%")
        self.assertEqual(devices[0]["memory_used_mib"], "6200")
        self.assertEqual(devices[1]["uuid"], "GPU-2070")

    def test_unavailable_metrics_are_reported_as_na(self):
        output = "0, NVIDIA Quadro P4000, N/A, [N/A], 8192, GPU-p4000"
        devices = streamerbot_ai.App.parse_nvidia_gpu_telemetry(output)
        self.assertEqual(devices[0]["gpu_utilization"], "N/A")
        self.assertEqual(devices[0]["memory_used_mib"], "N/A")
        self.assertEqual(devices[0]["memory_total_mib"], "8192")

    def test_malformed_rows_are_skipped(self):
        output = (
            "bad row\n"
            "1, NVIDIA card, 25, 100, 8192, not-a-uuid\n"
            "2, NVIDIA card, 25, 100, 8192, GPU-valid"
        )
        devices = streamerbot_ai.App.parse_nvidia_gpu_telemetry(output)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["index"], "2")


if __name__ == "__main__":
    unittest.main()
