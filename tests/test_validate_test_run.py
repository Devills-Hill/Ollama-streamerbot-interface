from __future__ import annotations

import unittest

from tools.validate_test_run import SMOKE_GROUPS, validate_test_log


def smoke_log(counts):
    sections = []
    for group, count in zip(SMOKE_GROUPS, counts):
        sections.extend((f"===== SMOKE GROUP: {group} =====", f"Ran {count} test{'s' if count != 1 else ''} in 0.001s"))
    return "\n".join(sections) + "\n"


class ValidateTestRunTests(unittest.TestCase):
    def test_accepts_one_non_empty_run_for_each_smoke_group(self):
        self.assertIsNone(validate_test_log(smoke_log([1, 2, 1, 3, 1, 4]), "--smoke"))

    def test_rejects_smoke_group_with_zero_tests(self):
        error = validate_test_log(smoke_log([1, 1, 0, 1, 1, 1]), "--smoke")
        self.assertIsNotNone(error)
        self.assertIn("test_action_execution.py", error)

    def test_rejects_missing_smoke_group(self):
        log = smoke_log([1, 1, 1, 1, 1, 1])
        log = log.replace(f"===== SMOKE GROUP: {SMOKE_GROUPS[2]} =====\nRan 1 test in 0.001s\n", "")
        error = validate_test_log(log, "--smoke")
        self.assertIsNotNone(error)
        self.assertIn(SMOKE_GROUPS[2], error)

    def test_rejects_reordered_smoke_groups(self):
        groups = list(SMOKE_GROUPS)
        groups[0], groups[1] = groups[1], groups[0]
        log = "\n".join(
            f"===== SMOKE GROUP: {group} =====\nRan 1 test in 0.001s"
            for group in groups
        )
        self.assertIsNotNone(validate_test_log(log, "--smoke"))

    def test_rejects_duplicate_smoke_group(self):
        log = smoke_log([1, 1, 1, 1, 1, 1])
        log += f"===== SMOKE GROUP: {SMOKE_GROUPS[-1]} =====\nRan 1 test in 0.001s\n"
        self.assertIsNotNone(validate_test_log(log, "--smoke"))


    def test_rejects_smoke_group_with_multiple_run_summaries(self):
        log = smoke_log([1, 1, 1, 1, 1, 1])
        log = log.replace(
            f"===== SMOKE GROUP: {SMOKE_GROUPS[2]} =====\n"
            "Ran 1 test in 0.001s",
            f"===== SMOKE GROUP: {SMOKE_GROUPS[2]} =====\n"
            "Ran 1 test in 0.001s\nRan 2 tests in 0.002s",
        )
        error = validate_test_log(log, "--smoke")
        self.assertIsNotNone(error)
        self.assertIn(SMOKE_GROUPS[2], error)

    def test_rejects_unittest_summary_outside_smoke_groups(self):
        log = "Ran 99 tests in 0.1s\\n" + smoke_log([1, 1, 1, 1, 1, 1])
        error = validate_test_log(log, "--smoke")
        self.assertIsNotNone(error)
        self.assertIn("outside a named smoke group", error)

    def test_rejects_unexpected_extra_smoke_group(self):
        log = smoke_log([1, 1, 1, 1, 1, 1])
        log += "===== SMOKE GROUP: test_unexpected.py =====\nRan 1 test in 0.001s\n"
        error = validate_test_log(log, "--smoke")
        self.assertIsNotNone(error)

    def test_accepts_one_non_empty_focused_run(self):
        self.assertIsNone(validate_test_log("Ran 7 tests in 0.1s\n", "--focus"))

    def test_rejects_zero_test_focused_run(self):
        error = validate_test_log("Ran 0 tests in 0.1s\n", "--focus")
        self.assertIsNotNone(error)
        self.assertIn("one non-empty unittest run", error)

    def test_rejects_multiple_focused_run_summaries(self):
        log = "Ran 2 tests in 0.1s\nRan 3 tests in 0.1s\n"
        self.assertIsNotNone(validate_test_log(log, "--focus"))

    def test_cli_rejects_wrong_argument_count(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from tools.validate_test_run import main

        stderr = StringIO()
        with redirect_stderr(stderr):
            result = main([])
        self.assertEqual(result, 2)
        self.assertIn("Usage: validate_test_run.py LOG_PATH MODE", stderr.getvalue())

    def test_cli_reports_unreadable_log(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from tools.validate_test_run import main

        stderr = StringIO()
        with redirect_stderr(stderr):
            result = main(["/path/that/does/not/exist/test-run.log", "--focus"])
        self.assertEqual(result, 2)
        self.assertIn("could not read test log", stderr.getvalue())

    def test_cli_rejects_unsupported_mode(self):
        import pathlib
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        from tools.validate_test_run import main

        with tempfile.TemporaryDirectory() as directory:
            log_path = pathlib.Path(directory) / "run.log"
            log_path.write_text("Ran 1 test in 0.001s\n", encoding="utf-8")
            stderr = StringIO()
            with redirect_stderr(stderr):
                result = main([str(log_path), "--unknown"])
        self.assertEqual(result, 1)
        self.assertIn("unsupported test-runner mode: --unknown", stderr.getvalue())



if __name__ == "__main__":
    unittest.main()
