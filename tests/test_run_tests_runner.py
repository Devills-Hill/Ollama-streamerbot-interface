from __future__ import annotations

import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
import zipfile


ROOT = pathlib.Path(__file__).resolve().parents[1]


class TestRunnerSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp_dir.name)
        (self.root / "tests").mkdir()
        shutil.copy2(ROOT / "run-tests.sh", self.root / "run-tests.sh")
        (self.root / "tools").mkdir()
        shutil.copy2(
            ROOT / "tools" / "validate_test_run.py",
            self.root / "tools" / "validate_test_run.py",
        )
        shutil.copy2(
            ROOT / "tools" / "redact_test_output.py",
            self.root / "tools" / "redact_test_output.py",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_runner(self, *args, env=None):
        return subprocess.run(
            ["bash", str(self.root / "run-tests.sh"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
            env=env,
        )

    def assert_rejected_before_reports(self, result, expected_message):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(expected_message, result.stderr)
        self.assertFalse((self.root / "test-results").exists())

    def test_report_directory_allocation_failure_exits_cleanly(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        self.assertTrue(True)\n",
            encoding="utf-8",
        )

        fake_bin = self.root / "fake-bin"
        fake_bin.mkdir()
        fake_mktemp = fake_bin / "mktemp"
        fake_mktemp.write_text("#!/bin/sh\nexit 73\n", encoding="utf-8")
        fake_mktemp.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")

        result = self.run_runner("--focus", "test_example.py", env=env)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("could not allocate a unique test report directory", result.stderr)
        self.assertFalse(any((self.root / "test-results").iterdir()))

    def test_disposable_data_allocation_failure_removes_report_directory(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        self.assertTrue(True)\n",
            encoding="utf-8",
        )

        fake_bin = self.root / "fake-bin"
        fake_bin.mkdir()
        fake_mktemp = fake_bin / "mktemp"
        fake_mktemp.write_text(
            "#!/bin/sh\n"
            'if [ ! -f "$MK_TEMP_CALLED" ]; then\n'
            '  : > "$MK_TEMP_CALLED"\n'
            '  exec "$REAL_MKTEMP" "$@"\n'
            "fi\n"
            "exit 73\n",
            encoding="utf-8",
        )
        fake_mktemp.chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")
        env["MK_TEMP_CALLED"] = str(self.root / "mktemp-called")
        env["REAL_MKTEMP"] = shutil.which("mktemp") or "/usr/bin/mktemp"

        result = self.run_runner("--focus", "test_example.py", env=env)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("could not allocate disposable test data directory", result.stderr)
        report_root = self.root / "test-results"
        self.assertTrue(report_root.is_dir())
        self.assertEqual(list(report_root.iterdir()), [])

    def test_focus_rejects_existing_module_with_zero_tests(self):
        (self.root / "tests" / "test_empty_module.py").write_text(
            "# Deliberately contains no unittest cases.\n", encoding="utf-8"
        )

        result = self.run_runner("--focus", "test_empty_module.py")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("expected one non-empty unittest run", result.stdout + result.stderr)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        self.assertIn("Ran 0 tests", (report_dir / "python-tests.txt").read_text(encoding="utf-8"))

    def test_smoke_rejects_modules_with_zero_tests(self):
        required_modules = (
            "test_provider_contracts.py",
            "test_offline_event_replay.py",
            "test_action_execution.py",
            "test_command_redeem_runtime.py",
            "test_safety_controls.py",
            "test_web_ui_contracts.py",
        )
        for module in required_modules:
            (self.root / "tests" / module).write_text(
                "# Deliberately contains no unittest cases.\n", encoding="utf-8"
            )

        result = self.run_runner("--smoke")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("every smoke group must contain exactly one non-empty unittest run", result.stdout + result.stderr)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        self.assertIn("Ran 0 tests", (report_dir / "python-tests.txt").read_text(encoding="utf-8"))

    def test_smoke_rejects_one_empty_group_when_other_groups_pass(self):
        required_modules = (
            "test_provider_contracts.py",
            "test_offline_event_replay.py",
            "test_action_execution.py",
            "test_command_redeem_runtime.py",
            "test_safety_controls.py",
            "test_web_ui_contracts.py",
        )
        for index, module in enumerate(required_modules):
            source = (
                "# Deliberately empty smoke group.\n"
                if index == 2
                else "import unittest\n"
                     "class SmokePlaceholder(unittest.TestCase):\n"
                     "    def test_placeholder(self):\n"
                     "        self.assertTrue(True)\n"
            )
            (self.root / "tests" / module).write_text(source, encoding="utf-8")

        result = self.run_runner("--smoke")

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("invalid groups: ['test_action_execution.py']", result.stdout + result.stderr)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        report = (report_dir / "python-tests.txt").read_text(encoding="utf-8")
        self.assertEqual(report.count("Ran 1 test in "), 5)
        self.assertEqual(report.count("Ran 0 tests in "), 1)

    def test_zip_creation_failure_fails_run_and_corrects_summary(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        self.assertTrue(True)\n",
            encoding="utf-8",
        )
        fake_python = self.root / "fake-python"
        fake_python.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-" ]; then\n'
            '  input="$(cat)"\n'
            '  case "$input" in *"zipfile.ZipFile"*) exit 74 ;; esac\n'
            '  printf "%s\n" "$input" | "$REAL_PYTHON" "$@"\n'
            "else\n"
            '  exec "$REAL_PYTHON" "$@"\n'
            "fi\n",
            encoding="utf-8",
        )
        fake_python.chmod(0o755)
        env = os.environ.copy()
        env["PYTHON"] = str(fake_python)
        env["REAL_PYTHON"] = shutil.which("python3") or shutil.which("python") or "python3"

        result = self.run_runner("--focus", "test_example.py", env=env)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        summary = (report_dir / "summary.txt").read_text(encoding="utf-8")
        self.assertIn("Result: FAIL", summary)
        self.assertIn("Report packaging: FAIL", summary)
        self.assertNotIn("Result: PASS", summary)
        self.assertIn(
            "Test report ZIP creation failed",
            (report_dir / "failures.txt").read_text(encoding="utf-8"),
        )

    def test_dashboard_token_is_redacted_from_log_and_archive(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_token_output(self):\n"
            "        print('First-run web UI token (shown once): SUCCESS_PATH_SECRET')\n"
            "        self.assertTrue(True)\n",
            encoding="utf-8",
        )

        result = self.run_runner("--focus", "test_example.py")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("SUCCESS_PATH_SECRET", result.stdout + result.stderr)
        self.assertIn("[REDACTED: first-run dashboard access token]", result.stdout)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        log = (report_dir / "python-tests.txt").read_text(encoding="utf-8")
        self.assertNotIn("SUCCESS_PATH_SECRET", log)
        self.assertIn("[REDACTED: first-run dashboard access token]", log)
        self.assertIn("Dashboard-token redaction: PASS",
                      (report_dir / "summary.txt").read_text(encoding="utf-8"))

        archive_path = next((self.root / "test-results").glob("test-report-*.zip"))
        with zipfile.ZipFile(archive_path) as archive:
            packaged_text = "\n".join(
                archive.read(name).decode("utf-8", errors="replace")
                for name in archive.namelist()
            )
        self.assertNotIn("SUCCESS_PATH_SECRET", packaged_text)
        self.assertIn("[REDACTED: first-run dashboard access token]", packaged_text)

    @unittest.skipUnless(os.name == "posix", "POSIX process-group signal handling")
    def test_interrupted_run_redacts_partial_log_before_exit(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import time\n"
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_interrupt(self):\n"
            "        print('First-run web UI token (shown once): INTERRUPT_SECRET', flush=True)\n"
            "        time.sleep(30)\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["PYTHON"] = shutil.which("python3") or shutil.which("python") or "python3"
        process = subprocess.Popen(
            ["bash", str(self.root / "run-tests.sh"), "--focus", "test_example.py"],
            cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )
        report_log = None
        deadline = time.monotonic() + 10
        try:
            while time.monotonic() < deadline and process.poll() is None:
                candidates = list((self.root / "test-results").glob("*/python-tests.txt"))
                for candidate in candidates:
                    content = candidate.read_text(encoding="utf-8", errors="replace")
                    if "[REDACTED: first-run dashboard access token]" in content:
                        report_log = candidate
                        break
                if report_log is not None:
                    break
                time.sleep(0.05)
            self.assertIsNotNone(report_log, "test output did not reach the report log before timeout")
            os.killpg(process.pid, signal.SIGINT)
            stdout, stderr = process.communicate(timeout=10)
            self.assertNotEqual(process.returncode, 0, stdout + stderr)
            log = report_log.read_text(encoding="utf-8")
            self.assertNotIn("INTERRUPT_SECRET", log)
            self.assertIn("[REDACTED: first-run dashboard access token]", log)
            report_dir = report_log.parent
            summary = (report_dir / "summary.txt").read_text(encoding="utf-8")
            self.assertIn("Run status: INCOMPLETE", summary)
            self.assertNotIn("Result: PASS", summary)
            self.assertIn("Run interrupted before report finalization", (
                report_dir / "failures.txt"
            ).read_text(encoding="utf-8"))
            self.assertFalse(list((self.root / "test-results").glob("test-report-*.zip")))
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate(timeout=10)

    def test_redaction_failure_withholds_original_log_and_fails_run(self):
        (self.root / "tests" / "test_example.py").write_text(
            "import unittest\n"
            "class Example(unittest.TestCase):\n"
            "    def test_token_output(self):\n"
            "        print('First-run web UI token (shown once): SUPER_SECRET_TOKEN')\n"
            "        self.assertTrue(True)\n",
            encoding="utf-8",
        )
        fake_python = self.root / "fake-python"
        fake_python.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-" ]; then\n'
            '  input="$(cat)"\n'
            '  case "$input" in *"First-run web UI token"*) exit 75 ;; esac\n'
            '  printf "%s\n" "$input" | "$REAL_PYTHON" "$@"\n'
            "else\n"
            '  exec "$REAL_PYTHON" "$@"\n'
            "fi\n",
            encoding="utf-8",
        )
        fake_python.chmod(0o755)
        env = os.environ.copy()
        env["PYTHON"] = str(fake_python)
        env["REAL_PYTHON"] = shutil.which("python3") or shutil.which("python") or "python3"

        result = self.run_runner("--focus", "test_example.py", env=env)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report_dir = pathlib.Path(
            (self.root / "test-results" / "latest-report.txt").read_text(encoding="utf-8").strip()
        )
        log = (report_dir / "python-tests.txt").read_text(encoding="utf-8")
        self.assertNotIn("SUPER_SECRET_TOKEN", log)
        self.assertIn("Report log withheld", log)
        self.assertIn(
            "Dashboard-token redaction failed",
            (report_dir / "failures.txt").read_text(encoding="utf-8"),
        )
        summary = (report_dir / "summary.txt").read_text(encoding="utf-8")
        self.assertIn("Dashboard-token redaction: FAIL", summary)
        self.assertIn("Result: FAIL", summary)
        archive_path = next((self.root / "test-results").glob("test-report-*.zip"))
        with zipfile.ZipFile(archive_path) as archive:
            packaged_text = "\\n".join(
                archive.read(name).decode("utf-8", errors="replace")
                for name in archive.namelist()
            )
        self.assertNotIn("SUPER_SECRET_TOKEN", packaged_text)
        self.assertIn("Report log withheld", packaged_text)

    def test_focus_rejects_pattern_that_matches_no_test_module(self):
        result = self.run_runner(
            "--focus", "test_module_that_does_not_exist_v2.py"
        )

        self.assert_rejected_before_reports(result, "no test modules match")

    def test_ui_rejects_missing_contract_module(self):
        result = self.run_runner("--ui")

        self.assert_rejected_before_reports(
            result, "UI contract test module is missing"
        )

    def test_smoke_preflights_every_required_module(self):
        required_modules = (
            "test_provider_contracts.py",
            "test_offline_event_replay.py",
            "test_action_execution.py",
            "test_command_redeem_runtime.py",
            "test_safety_controls.py",
            "test_web_ui_contracts.py",
        )

        for missing_module in required_modules:
            with self.subTest(missing_module=missing_module):
                for module in required_modules:
                    if module != missing_module:
                        (self.root / "tests" / module).touch()

                result = self.run_runner("--smoke")

                self.assert_rejected_before_reports(
                    result,
                    f"required smoke test module is missing: tests/{missing_module}",
                )

                for module in required_modules:
                    path = self.root / "tests" / module
                    if path.exists():
                        path.unlink()

    def test_focus_rejects_path_traversal_pattern(self):
        result = self.run_runner("--focus", "../test_module.py")

        self.assert_rejected_before_reports(
            result, "Focus pattern must be a test_*.py filename pattern"
        )

    def test_focus_rejects_extra_arguments(self):
        result = self.run_runner("--focus", "test_example.py", "unexpected")

        self.assert_rejected_before_reports(
            result, "Usage: bash run-tests.sh"
        )

    def test_smoke_rejects_a_test_pattern_argument(self):
        result = self.run_runner("--smoke", "test_example.py")

        self.assert_rejected_before_reports(
            result, "--smoke does not accept a test pattern"
        )


if __name__ == "__main__":
    unittest.main()
