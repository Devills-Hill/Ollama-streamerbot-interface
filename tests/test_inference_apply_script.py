"""Static contract tests for the host-side inference apply helper."""
import unittest
from pathlib import Path


class InferenceApplyScriptTests(unittest.TestCase):
    def test_override_publication_is_atomic_and_durable(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        writer = script.split("write_inference_override() {", 1)[1].split("\n}", 1)[0]
        self.assertIn("tempfile.mkstemp", writer)
        self.assertIn('output.write("\\n".join(lines) + "\\n")', writer)
        self.assertNotIn('output.write("\\\\n".join(lines) + "\\\\n")', writer)
        self.assertIn("os.fsync(output.fileno())", writer)
        self.assertIn("os.replace(temporary, target)", writer)
        self.assertIn("os.fsync(directory_fd)", writer)
        self.assertIn("os.chmod(temporary, 0o600)", writer)
        self.assertIn("os.unlink(temporary)", writer)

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

    def test_systemd_timeout_exceeds_bridge_child_timeout(self):
        installer = (Path(__file__).resolve().parents[1] / "install-inference-apply-service.sh").read_text(encoding="utf-8")
        bridge = (Path(__file__).resolve().parents[1] / "host_inference_apply.py").read_text(encoding="utf-8")
        self.assertIn("timeout=900", bridge)
        self.assertIn("TimeoutStartSec=16min", installer)

    def test_cpu_apply_does_not_require_nvidia_smi(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        self.assertIn('if [[ "$HARDWARE_MODE" == "cuda" ]]; then', script)
        self.assertIn('command -v nvidia-smi', script)
        self.assertLess(script.index('if [[ "$HARDWARE_MODE" == "cuda" ]]; then'), script.index('command -v nvidia-smi'))
        self.assertIn('nvidia-smi --query-gpu=uuid,name,memory.total', script)


if __name__ == "__main__":
    unittest.main()
