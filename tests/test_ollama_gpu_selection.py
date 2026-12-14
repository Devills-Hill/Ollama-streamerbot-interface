"""Regression tests for Ollama NVIDIA GPU discovery and selection."""
import unittest
from unittest.mock import Mock, patch

import streamerbot_ai


class OllamaGPUSelectionTests(unittest.TestCase):
    def test_parse_nvidia_smi_output_uses_stable_gpu_uuids(self):
        output = (
            "0, NVIDIA GeForce RTX 2070 SUPER, 8192, GPU-aaaa-1111\n"
            "1, NVIDIA GeForce GTX 1660, 6144, GPU-bbbb-2222\n"
        )
        self.assertEqual(
            streamerbot_ai.App.parse_nvidia_smi_output(output),
            [
                {"index": "0", "name": "NVIDIA GeForce RTX 2070 SUPER",
                 "memory_mib": "8192", "uuid": "GPU-aaaa-1111"},
                {"index": "1", "name": "NVIDIA GeForce GTX 1660",
                 "memory_mib": "6144", "uuid": "GPU-bbbb-2222"},
            ],
        )

    def test_parse_nvidia_smi_output_skips_malformed_rows(self):
        self.assertEqual(
            streamerbot_ai.App.parse_nvidia_smi_output(
                "not a device\n0, NVIDIA GPU, 8192, not-a-uuid\n"
            ),
            [],
        )

    def test_gpu_selection_accepts_auto_cpu_one_or_multiple_devices(self):
        for selection in (
            "auto", "-1", "GPU-aaaa-1111",
            "GPU-aaaa-1111,GPU-bbbb-2222",
        ):
            with self.subTest(selection=selection):
                self.assertTrue(streamerbot_ai.App.valid_gpu_selection(selection))

    def test_gpu_selection_rejects_untrusted_or_malformed_values(self):
        for selection in (None, [], "", "0", "GPU-abc;rm -rf /", "GPU-abc,"):
            with self.subTest(selection=selection):
                self.assertFalse(streamerbot_ai.App.valid_gpu_selection(selection))

    @patch("streamerbot_ai.subprocess.run")
    def test_gpu_detection_queries_uuid_and_memory(self, run):
        run.return_value = Mock(
            stdout="0, NVIDIA GeForce RTX 2070 SUPER, 8192, GPU-aaaa-1111\n"
        )
        self.assertEqual(
            streamerbot_ai.App.detect_nvidia_gpus()[0]["uuid"], "GPU-aaaa-1111"
        )
        run.assert_called_once()
        self.assertIn("--query-gpu=index,name,memory.total,uuid", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
