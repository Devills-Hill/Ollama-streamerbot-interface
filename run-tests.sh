#!/usr/bin/env bash
# Local regression runner with one complete, unsplit failure report.
# No Docker build, network, deployment, or persistent application-data access.
# Tests receive a disposable APP_DATA_DIR that is removed on exit.
set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

MODE="${1:---all}"
if [[ "$#" -gt 1 ]]; then
  echo "Usage: bash run-tests.sh [--all|--ui]" >&2
  exit 2
fi

case "$MODE" in
  --help|-h)
    cat <<'HELP'
Usage: bash run-tests.sh [--all|--ui]

  --all  Run the complete regression suite, coverage, and all available static/integration checks (default).
  --ui   Run only dashboard UI contract tests plus static checks (without coverage).

Every run creates a timestamped report directory under test-results/,
plus a ZIP bundle and a latest-report.txt pointer. Reports include summary, environment, static-check, Python-test, and one
complete failures.txt file containing every extracted failure/error traceback.
The runner does not use Docker, access the network, or deploy. Tests receive
a disposable APP_DATA_DIR under the system temporary directory; it is removed
when the runner exits. The test-results directory is ignored by Git.
HELP
    exit 0
    ;;
  --all|--ui) ;;
  *)
    echo "Unknown option: $MODE" >&2
    echo "Usage: bash run-tests.sh [--all|--ui]" >&2
    exit 2
    ;;
esac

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
REPORT_DIR="$REPORT_ROOT/$STAMP"
mkdir -p "$REPORT_DIR"
TEST_DATA_DIR="$(mktemp -d "${TMPDIR:-/tmp}/localcast-ai-tests.XXXXXX")"
cleanup_test_data() {
  rm -rf -- "$TEST_DATA_DIR"
}
trap cleanup_test_data EXIT
export APP_DATA_DIR="$TEST_DATA_DIR"
SUMMARY="$REPORT_DIR/summary.txt"
ENVIRONMENT="$REPORT_DIR/environment.txt"
SHELL_LOG="$REPORT_DIR/shell-checks.txt"
PYTHON_LOG="$REPORT_DIR/python-tests.txt"
FAILURES="$REPORT_DIR/failures.txt"
: > "$FAILURES"

{
  echo "Streamer.bot AI — automated test report"
  echo "Run ID: $STAMP"
  echo "Mode: $MODE"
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

export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
COVERAGE_LOG="$REPORT_DIR/coverage.txt"
: > "$COVERAGE_LOG"
if [[ "$MODE" == "--ui" ]]; then
  COVERAGE_STATUS=2
  echo "SKIP: coverage is not collected in --ui mode." > "$COVERAGE_LOG"
  TEST_DESCRIPTION="Dashboard UI contract tests"
  "$PYTHON" -m unittest discover -s tests -p 'test_web_ui_contracts.py' -v > "$PYTHON_LOG" 2>&1
  PYTHON_STATUS=$?
else
  TEST_DESCRIPTION="Complete Python regression suite (with branch coverage)"
  if "$PYTHON" -m coverage --version >/dev/null 2>&1; then
    "$PYTHON" -m coverage run --branch --data-file="$TEST_DATA_DIR/.coverage" --source=. -m unittest discover -s tests -p 'test_*.py' -v > "$PYTHON_LOG" 2>&1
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
  fi
fi

# First-run test environments may emit the generated dashboard bearer token
# into captured application logs. Redact it before reports, failure extraction,
# ZIP creation, or any other report artifact can expose it.
"$PYTHON" - "$PYTHON_LOG" <<'PY'
import pathlib
import re
import sys

path = pathlib.Path(sys.argv[1])
content = path.read_text(encoding="utf-8", errors="replace")
content = re.sub(
    r"(?m)^First-run web UI token \(shown once\):\s*\S+\s*$",
    "[REDACTED: first-run dashboard access token]",
    content,
)
path.write_text(content, encoding="utf-8")
PY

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


if [[ "$SHELL_STATUS" -eq 0 && "$STATIC_STATUS" -eq 0 && "$PYTHON_STATUS" -eq 0 && ( "$MODE" == "--ui" || "$COVERAGE_STATUS" -eq 0 ) ]]; then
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
  echo "Docker Compose config: $([[ "$COMPOSE_STATUS" -eq 0 ]] && echo PASS || ([[ "$COMPOSE_STATUS" -eq 2 ]] && echo SKIP || echo FAIL))"
  echo "Coverage report: $([[ "$COVERAGE_STATUS" -eq 0 ]] && echo PASS || ([[ "$COVERAGE_STATUS" -eq 2 ]] && echo SKIP || echo FAIL))"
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

ARCHIVE="$REPORT_ROOT/test-report-$STAMP.zip"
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
  echo "WARNING: Could not create ZIP archive; individual report files are still available." | tee -a "$SUMMARY"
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

if [[ "$RESULT" == "PASS" ]]; then exit 0; else exit 1; fi
