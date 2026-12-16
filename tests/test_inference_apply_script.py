"""Static contract tests for the host-side inference apply helper."""
import unittest
from pathlib import Path


class InferenceApplyScriptTests(unittest.TestCase):
    def test_success_and_rollback_markers_persist_parallel_argument(self):
        script = (Path(__file__).resolve().parents[1] / "docker-apply-inference.sh").read_text(encoding="utf-8")
        expected = '"parallel": int(sys.argv[6])'
        self.assertEqual(script.count(expected), 3)


if __name__ == "__main__":
    unittest.main()
