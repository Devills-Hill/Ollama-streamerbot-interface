from __future__ import annotations

import pathlib
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestRunnerSelectionTests(unittest.TestCase):
    def test_focus_rejects_pattern_that_matches_no_test_module(self):
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "run-tests.sh"),
                "--focus",
                "test_module_that_does_not_exist_v2.py",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("no test modules match", result.stderr)
        self.assertNotIn("test-results", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
