"""Static contract tests for the stable host startup helper."""
import unittest
from pathlib import Path


class DockerUpScriptTests(unittest.TestCase):
    def test_startup_persists_all_six_hardware_values(self):
        script = (Path(__file__).resolve().parents[1] / "docker-up.sh").read_text(encoding="utf-8")
        self.assertIn('"parallel": int(sys.argv[6])', script)
        self.assertIn('"$HARDWARE_TUNING" "$HARDWARE_MODE" "$LLAMA_THREADS" "$LLAMA_GPU_LAYERS" "$LLAMA_CONTEXT_SIZE" "$LLAMA_PARALLEL"', script)

    def test_startup_script_has_no_duplicated_legacy_tail(self):
        script = (Path(__file__).resolve().parents[1] / "docker-up.sh").read_text(encoding="utf-8")
        self.assertNotIn("\\\\t' read -r HARDWARE_MODE", script)
        self.assertEqual(script.count("printf '\\nOpen http://127.0.0.1:%s after startup.\\n'"), 1)


if __name__ == "__main__":
    unittest.main()
