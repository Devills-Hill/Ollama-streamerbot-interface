"""Static contract tests for the host-side inference apply helper."""
import unittest
from pathlib import Path


class InferenceApplyScriptTests(unittest.TestCase):
    def test_success_and_rollback_markers_persist_parallel_argument(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        expected = '"parallel": int(sys.argv[6])'
        self.assertEqual(script.count(expected), 3)

    def test_rollback_restores_the_model_from_the_previous_container(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        self.assertIn('docker inspect --format \'{{json .Config.Cmd}}\' localcast-ai-llama', script)
        self.assertIn('PREVIOUS_MODEL_FILE', script)
        self.assertIn('"$PREVIOUS_MODEL_FILE" "${RESTORE_GPU_UUIDS[@]}"', script)
        self.assertIn('Previous model is no longer available', script)

    def test_cpu_apply_does_not_require_nvidia_smi(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        self.assertIn('if [[ "$HARDWARE_MODE" == "cuda" ]]; then', script)
        self.assertIn('command -v nvidia-smi', script)
        self.assertLess(script.index('if [[ "$HARDWARE_MODE" == "cuda" ]]; then'), script.index('command -v nvidia-smi'))
        self.assertIn('nvidia-smi --query-gpu=uuid,name,memory.total', script)


if __name__ == "__main__":
    unittest.main()
