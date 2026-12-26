#!/usr/bin/env bash
# Local regression runner with one complete, unsplit failure report.
# No Docker build, network, deployment, or persistent application-data access.
# Tests receive a disposable APP_DATA_DIR that is removed on exit.
set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

MODE="${1:---all}"
TEST_PATTERN="${2:-}"
if [[ "$#" -gt 2 ]]; then
  echo "Usage: bash run-tests.sh [--all|--smoke|--ui|--focus test_*.py]" >&2
  exit 2
fi
case "$MODE" in
  --help|-h)
    cat <<'HELP'
Usage: bash run-tests.sh [--all|--smoke|--ui|--focus test_*.py]
  --all              Complete regression suite with branch coverage and static checks (default).
  --smoke            Curated cross-subsystem smoke suite plus static checks (no coverage).
  --ui               Dashboard UI contract tests plus static checks (no coverage).
  --focus PATTERN    Matching test modules, e.g. --focus test_action_execution.py (no coverage).
Use smoke/focus for fast feedback during implementation. Run --all at
integration checkpoints and before release candidates.
Each run creates a timestamped report directory, ZIP bundle and latest-report.txt.
The runner does not use Docker, access the network, or deploy. Tests receive
disposable APP_DATA_DIR data removed when the runner exits.
HELP
    exit 0 ;;
  --all|--smoke|--ui)
    if [[ -n "$TEST_PATTERN" ]]; then echo "$MODE does not accept a test pattern." >&2; exit 2; fi ;;
  --focus)
    if [[ ! "$TEST_PATTERN" == test_*.py || "$TEST_PATTERN" == */* ]]; then
      echo "Focus pattern must be a test_*.py filename pattern (no paths)." >&2; exit 2
    fi ;;
  *)
    echo "Unknown option: $MODE" >&2
    echo "Usage: bash run-tests.sh [--all|--smoke|--ui|--focus test_*.py]" >&2
    exit 2 ;;
esac

# Refuse to report success when a requested test selection matches no files.
# unittest discovery treats an empty selection as a successful zero-test run.
if [[ "$MODE" == "--focus" ]]; then
  if ! find tests -maxdepth 1 -type f -name "$TEST_PATTERN" -print -quit | grep -q .; then
    echo "ERROR: no test modules match '$TEST_PATTERN' in tests/." >&2
    exit 2
  fi
elif [[ "$MODE" == "--ui" ]]; then
  if [[ ! -f tests/test_web_ui_contracts.py ]]; then
    echo "ERROR: UI contract test module is missing: tests/test_web_ui_contracts.py" >&2
    exit 2
  fi
elif [[ "$MODE" == "--smoke" ]]; then
  for pattern in \
    test_provider_contracts.py \
    test_offline_event_replay.py \
    test_action_execution.py \
    test_command_redeem_runtime.py \
    test_safety_controls.py \
    test_web_ui_contracts.py; do
    if [[ ! -f "tests/$pattern" ]]; then
      echo "ERROR: required smoke test module is missing: tests/$pattern" >&2
      exit 2
    fi
  done
fi

if [[ -n "${PYTHON:-}" ]]; then
  PYTHON="$PYTHON"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PYTHON="$ROOT_DIR/.venv/bin/python"
else
  PYTHON="python3"
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: Python interpreter '$PYTHON' was not found." >&2
  exit 127
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
REPORT_ROOT="$ROOT_DIR/test-results"
if ! mkdir -p "$REPORT_ROOT"; then
  echo "ERROR: could not create test report directory: $REPORT_ROOT" >&2
  exit 1
fi
# Multiple local runs can start in the same second. Give each run an atomic,
# collision-free directory so logs and ZIP reports are never overwritten.
if ! REPORT_DIR="$(mktemp -d "$REPORT_ROOT/$STAMP.XXXXXX")"; then
  echo "ERROR: could not allocate a unique test report directory under: $REPORT_ROOT" >&2
  exit 1
fi
RUN_ID="$(basename "$REPORT_DIR")"
if ! TEST_DATA_DIR="$(mktemp -d "${TMPDIR:-/tmp}/localcast-ai-tests.XXXXXX")"; then
  rmdir "$REPORT_DIR" 2>/dev/null || true
  echo "ERROR: could not allocate disposable test data directory." >&2
  exit 1
fi
cleanup_test_data() {
  rm -rf -- "$TEST_DATA_DIR"
}
export APP_DATA_DIR="$TEST_DATA_DIR"
SUMMARY="$REPORT_DIR/summary.txt"
ENVIRONMENT="$REPORT_DIR/environment.txt"
SHELL_LOG="$REPORT_DIR/shell-checks.txt"
PYTHON_LOG="$REPORT_DIR/python-tests.txt"
FAILURES="$REPORT_DIR/failures.txt"
: > "$FAILURES"
REDACTION_STATUS=0
RUN_FINALIZED=0

redact_python_log() {
  "$PYTHON" - "$PYTHON_LOG" <<'PY'
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1])
if not path.exists():
    raise SystemExit(0)
temporary = path.with_name(path.name + ".redacted.tmp")
content = path.read_text(encoding="utf-8", errors="replace")
content = re.sub(
    r"First-run web UI token \(shown once\):\s*\S+",
    "[REDACTED: first-run dashboard access token]",
    content,
)
temporary.write_text(content, encoding="utf-8")
temporary.replace(path)
PY
}

finalize_run() {
  local exit_status=$?
  trap - EXIT INT TERM
  if [[ "$RUN_FINALIZED" -ne 1 ]]; then
    if redact_python_log; then
      REDACTION_STATUS=0
    else
      REDACTION_STATUS=1
      printf 'Report log withheld because dashboard-token redaction failed.\n' > "$PYTHON_LOG"
      printf 'Dashboard-token redaction failed; original Python log was withheld.\n' >> "$FAILURES"
    fi
    {
      echo
      echo "Run status: INCOMPLETE (interrupted before report finalization)."
      echo "Dashboard-token redaction: $([[ "$REDACTION_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
    } >> "$SUMMARY"
    printf 'Run interrupted before report finalization and ZIP packaging; no complete test result is available.\n' >> "$FAILURES"
    printf '%s\n' "$REPORT_DIR" > "$REPORT_ROOT/latest-report.txt"
  fi
  cleanup_test_data
  return "$exit_status"
}
trap finalize_run EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "[$(date -u +%H:%M:%S)] Report: $REPORT_DIR"
echo "[$(date -u +%H:%M:%S)] Running static checks (Bash, JavaScript, Docker Compose and Python compilation)..."

{
  echo "Streamer.bot AI — automated test report"
  echo "Run ID: $RUN_ID"
  echo "Mode: $MODE"
  if [[ -n "$TEST_PATTERN" ]]; then echo "Test selector: $TEST_PATTERN"; fi
  echo "Started (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Repository directory: $ROOT_DIR"
  echo
  echo "Files in this report:"
  echo "  summary.txt         Overall result and exactly what to send"
  echo "  environment.txt     Safe runtime/version metadata"
  echo "  shell-checks.txt    Bash, JavaScript and Python static syntax-check output"
  echo "  python-tests.txt    Complete unittest output"
  echo "  coverage.txt       Branch coverage summary"
  echo "  failures.txt        One complete file containing every failure/error excerpt"
} > "$SUMMARY"

{
  echo "Collected (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Python command: $PYTHON"
  "$PYTHON" --version 2>&1
  echo "Python executable: $("$PYTHON" -c 'import sys; print(sys.executable)' 2>&1)"
  echo "Platform: $("$PYTHON" -c 'import platform; print(platform.platform())' 2>&1)"
  echo "Working directory: $ROOT_DIR"
  if [[ -f VERSION ]]; then echo "Application version: $(tr -d '\r\n' < VERSION)"; fi
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Git branch: $(git branch --show-current 2>/dev/null || echo unknown)"
    echo "Git commit: $(git rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "Git worktree: $(if [[ -z "$(git status --porcelain 2>/dev/null)" ]]; then echo clean; else echo has-local-changes; fi)"
  else
    echo "Git metadata: unavailable"
  fi
} > "$ENVIRONMENT" 2>&1

SHELL_STATUS=0
STATIC_STATUS=0
JS_STATUS=0
COMPILE_STATUS=0
DOCKER_IMPORT_STATUS=0
COMPOSE_STATUS=2
COVERAGE_STATUS=0
{
  echo "Host-side Bash syntax checks"
  echo "============================"
  for script in docker-up.sh docker-deploy.sh docker-apply-inference.sh; do
    if [[ -f "$script" ]]; then
      if bash -n "$script" 2>&1; then
        printf 'PASS  %s\n' "$script"
      else
        status=$?
        printf 'FAIL  %s (exit %s)\n' "$script" "$status"
        printf 'Shell syntax check failed: %s (exit %s)\n' "$script" "$status" >> "$FAILURES"
        SHELL_STATUS=1
      fi
    else
      printf 'SKIP  %s (not present)\n' "$script"
    fi
  done

  echo
  echo "JavaScript syntax checks"
  echo "========================"
  if command -v node >/dev/null 2>&1; then
    JS_COUNT=0
    while IFS= read -r -d '' js_file; do
      JS_COUNT=$((JS_COUNT + 1))
      if node --check "$js_file"; then
        printf 'PASS  %s\n' "$js_file"
      else
        status=$?
        printf 'FAIL  %s (exit %s)\n' "$js_file" "$status"
        printf 'JavaScript syntax check failed: %s (exit %s)\n' "$js_file" "$status" >> "$FAILURES"
        STATIC_STATUS=1
        JS_STATUS=1
      fi
    done < <(find web -type f -name '*.js' -print0 | sort -z)
    printf 'JavaScript files checked: %s\n' "$JS_COUNT"
  else
    echo "SKIP  JavaScript syntax checks (Node.js is not installed)"
    JS_STATUS=2
  fi

  echo
  echo "Docker Compose configuration check"
  echo "=================================="
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    if docker compose config --quiet; then
      echo "PASS  docker compose config --quiet"
      COMPOSE_STATUS=0
    else
      status=$?
      echo "FAIL  docker compose config --quiet (exit $status)"
      printf 'Docker Compose configuration check failed (exit %s).\n' "$status" >> "$FAILURES"
      STATIC_STATUS=1
      COMPOSE_STATUS=1
    fi
  else
    echo "SKIP  Docker Compose check (Docker Compose plugin unavailable)"
    COMPOSE_STATUS=2
  fi

  echo
  echo "Docker startup Python import inventory"
  echo "======================================="
  if "$PYTHON" "$ROOT_DIR/tools/validate_docker_python_modules.py"; then
    echo "PASS  Docker startup Python import inventory"
  else
    status=$?
    echo "FAIL  Docker startup Python import inventory (exit $status)"
    printf 'Docker startup Python import inventory failed (exit %s).\n' "$status" >> "$FAILURES"
    STATIC_STATUS=1
    DOCKER_IMPORT_STATUS=1
  fi

  echo
  echo "Python compile checks"
  echo "====================="
  if PYTHONPYCACHEPREFIX="$TEST_DATA_DIR/pycache" "$PYTHON" -m compileall -q -f ./*.py tests tools; then
    echo "PASS  Python production, test and tools modules compile"
  else
    status=$?
    echo "FAIL  Python compile checks (exit $status)"
    printf 'Python compile checks failed (exit %s).\n' "$status" >> "$FAILURES"
    STATIC_STATUS=1
    COMPILE_STATUS=1
  fi
} > "$SHELL_LOG" 2>&1

echo "[$(date -u +%H:%M:%S)] Static checks finished. Starting $MODE Python tests; live output is also saved to $PYTHON_LOG."

export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
COVERAGE_LOG="$REPORT_DIR/coverage.txt"
: > "$COVERAGE_LOG"
COVERAGE_STATUS=2
if [[ "$MODE" != "--all" ]]; then
  echo "SKIP: coverage is collected only by --all." > "$COVERAGE_LOG"
fi
case "$MODE" in
  --ui)
    TEST_DESCRIPTION="Dashboard UI contract tests"
    "$PYTHON" -m unittest discover -s tests -p 'test_web_ui_contracts.py' -v 2>&1 | "$PYTHON" "$ROOT_DIR/tools/redact_test_output.py" | tee "$PYTHON_LOG"
    PYTHON_STATUS=$? ;;
  --focus)
    TEST_DESCRIPTION="Focused Python tests matching $TEST_PATTERN"
    "$PYTHON" -m unittest discover -s tests -p "$TEST_PATTERN" -v 2>&1 | "$PYTHON" "$ROOT_DIR/tools/redact_test_output.py" | tee "$PYTHON_LOG"
    PYTHON_STATUS=$? ;;
  --smoke)
    TEST_DESCRIPTION="Curated cross-subsystem smoke suite"
    PYTHON_STATUS=0
    for pattern in \
      test_provider_contracts.py \
      test_offline_event_replay.py \
      test_action_execution.py \
      test_command_redeem_runtime.py \
      test_safety_controls.py \
      test_web_ui_contracts.py; do
      {
        echo
        echo "===== SMOKE GROUP: $pattern ====="
        "$PYTHON" -m unittest discover -s tests -p "$pattern" -v
      } 2>&1 | "$PYTHON" "$ROOT_DIR/tools/redact_test_output.py" | tee -a "$PYTHON_LOG" || PYTHON_STATUS=1
    done ;;
  --all)
    TEST_DESCRIPTION="Complete Python regression suite (with branch coverage)"
    if "$PYTHON" -m coverage --version >/dev/null 2>&1; then
      echo "[$(date -u +%H:%M:%S)] Discovering and running all test_*.py modules with branch coverage..."
      "$PYTHON" -m coverage run --branch --data-file="$TEST_DATA_DIR/.coverage" --source=. -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | "$PYTHON" "$ROOT_DIR/tools/redact_test_output.py" | tee "$PYTHON_LOG"
      PYTHON_STATUS=$?
      if [[ "$PYTHON_STATUS" -eq 0 ]]; then
        if "$PYTHON" -m coverage report --data-file="$TEST_DATA_DIR/.coverage" --skip-empty --show-missing > "$COVERAGE_LOG" 2>&1; then
          COVERAGE_STATUS=0
        else
          status=$?
          COVERAGE_STATUS=1
          printf 'Coverage report failed (exit %s).\n' "$status" >> "$FAILURES"
        fi
      fi
    else
      echo "ERROR: coverage is missing. Install development dependencies with: $PYTHON -m pip install -r requirements-dev.txt" > "$PYTHON_LOG"
      echo "Coverage is required for --all; install requirements-dev.txt." > "$COVERAGE_LOG"
      PYTHON_STATUS=127
      COVERAGE_STATUS=1
    fi ;;
esac

# unittest exits successfully when discovery finds zero tests. Treat that as a
# failed selection rather than allowing an empty focused/smoke run to go green.
if [[ "$PYTHON_STATUS" -eq 0 ]]; then
  if ! "$PYTHON" "$ROOT_DIR/tools/validate_test_run.py" "$PYTHON_LOG" "$MODE"; then
    PYTHON_STATUS=1
    printf 'Test selection completed without executing the expected test count.\n' >> "$FAILURES"
    printf 'Zero-test or missing unittest run detected; see python-tests.txt.\n' >> "$PYTHON_LOG"
  fi
fi

# Redact captured application output before failure extraction or packaging.
if ! redact_python_log; then
  REDACTION_STATUS=1
  # Fail closed: never package the original log if token redaction fails.
  printf 'Report log withheld because dashboard-token redaction failed.\n' > "$PYTHON_LOG"
  printf 'Dashboard-token redaction failed; original Python log was withheld.\n' >> "$FAILURES"
fi

if [[ "$PYTHON_STATUS" -ne 0 ]]; then
  # unittest prints each failure/error traceback in a delimited section before
  # its final "Ran N tests" summary. Extract every such section, not just the
  # tail of the log (which can omit the useful tracebacks on large suites).
  "$PYTHON" - "$PYTHON_LOG" "$FAILURES" "$PYTHON_STATUS" <<'PY'
import pathlib
import re
import sys

log_path, report_path, exit_code = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
text = log_path.read_text(encoding="utf-8", errors="replace")
separator = re.compile(r"(?m)^={10,}\s*$")
sections = separator.split(text)
diagnostics = []
for section in sections:
    lines = section.strip().splitlines()
    if lines and re.match(r"^(FAIL|ERROR):\s", lines[0]):
        diagnostics.append(section.strip())

with report_path.open("a", encoding="utf-8") as report:
    report.write(f"Python test command failed with exit code {exit_code}.\n")
    report.write(f"Extracted {len(diagnostics)} unittest failure/error traceback section(s).\n\n")
    if diagnostics:
        for index, diagnostic in enumerate(diagnostics, 1):
            report.write(f"--- Diagnostic {index} ---\n{diagnostic}\n\n")
    else:
        report.write("No standard unittest traceback sections were recognized.\n")
        report.write("The complete Python test log is python-tests.txt.\n")
        report.write(text[-12000:])
PY
fi


if [[ "$SHELL_STATUS" -eq 0 && "$STATIC_STATUS" -eq 0 && "$PYTHON_STATUS" -eq 0 && "$REDACTION_STATUS" -eq 0 && ( "$MODE" != "--all" || "$COVERAGE_STATUS" -eq 0 ) ]]; then
  RESULT="PASS"
else
  RESULT="FAIL"
fi

{
  echo
  echo "Result: $RESULT"
  echo "Shell syntax checks: $([[ "$SHELL_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "JavaScript syntax checks: $([[ "$JS_STATUS" -eq 0 ]] && echo PASS || ([[ "$JS_STATUS" -eq 2 ]] && echo SKIP || echo FAIL))"
  echo "Python compile checks: $([[ "$COMPILE_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "Docker startup import inventory: $([[ "$DOCKER_IMPORT_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "Docker Compose config: $([[ "$COMPOSE_STATUS" -eq 0 ]] && echo PASS || ([[ "$COMPOSE_STATUS" -eq 2 ]] && echo SKIP || echo FAIL))"
  echo "Coverage report: $([[ "$COVERAGE_STATUS" -eq 0 ]] && echo PASS || ([[ "$COVERAGE_STATUS" -eq 2 ]] && echo SKIP || echo FAIL))"
  echo "Dashboard-token redaction: $([[ "$REDACTION_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "$TEST_DESCRIPTION: $([[ "$PYTHON_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "Python exit code: $PYTHON_STATUS"
  echo "Static-check exit code: $STATIC_STATUS"
  echo "Shell-check exit code: $SHELL_STATUS"
  echo "Coverage exit code: $COVERAGE_STATUS"
  echo "Finished (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo
  if [[ "$RESULT" == "PASS" ]]; then
    echo "WHAT TO SEND:"
    echo "  Send summary.txt for a quick status review."
    echo "  Attach the ZIP report if you want me to inspect the full run."
    echo "  The individual logs are also available in this directory."
  else
    echo "WHAT TO SEND:"
    echo "  Send summary.txt, then attach or share the complete failures.txt file."
    echo "  failures.txt contains every extracted failure/error traceback in one file."
    echo "  If preferred, attach the ZIP report instead of pasting the parts."
    echo "  Also attach python-tests.txt if the Python suite failed."
    echo "  Also attach shell-checks.txt if a shell syntax check failed."
    echo "  Or simply attach the ZIP report to include everything."
  fi
} >> "$SUMMARY"

ARCHIVE="$REPORT_ROOT/test-report-$RUN_ID.zip"
if ! "$PYTHON" - "$REPORT_DIR" "$ARCHIVE" <<'PY'
import pathlib, sys, zipfile
source = pathlib.Path(sys.argv[1])
target = pathlib.Path(sys.argv[2])
with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for item in sorted(source.iterdir()):
        if item.is_file():
            archive.write(item, arcname=item.name)
PY
then
  RESULT="FAIL"
  printf 'Test report ZIP creation failed; the run cannot be marked successful.\n' >> "$FAILURES"
  echo "WARNING: Could not create ZIP archive; individual report files are still available." | tee -a "$SUMMARY"
  # The summary was assembled before packaging. Correct its result so it cannot
  # advertise PASS when the required shareable report artifact is missing.
  "$PYTHON" - "$SUMMARY" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
content = path.read_text(encoding="utf-8")
content = content.replace("Result: PASS", "Result: FAIL", 1)
content += "\nReport packaging: FAIL (ZIP creation failed).\n"
path.write_text(content, encoding="utf-8")
PY
  ARCHIVE=""
fi

printf '%s\n' "$REPORT_DIR" > "$REPORT_ROOT/latest-report.txt"
{
  echo
  echo "Report directory: $REPORT_DIR"
  if [[ -n "$ARCHIVE" ]]; then echo "Shareable ZIP: $ARCHIVE"; fi
} | tee -a "$SUMMARY"

echo
cat "$SUMMARY"
if [[ -n "$ARCHIVE" ]]; then
  echo
  echo "ZIP report created: $ARCHIVE"
fi

RUN_FINALIZED=1
if [[ "$RESULT" == "PASS" ]]; then exit 0; else exit 1; fi
