#!/usr/bin/env bash
# One-command, single-text-file diagnostic run for the complete local suite.
# Python tests/static checks/branch coverage are delegated to run-tests.sh.
# JavaScript runtime tests are executed separately and merged into one report.
set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [[ ! -x "$(command -v bash)" ]]; then
  echo "ERROR: bash is required." >&2
  exit 127
fi
if [[ ! -f "$ROOT_DIR/run-tests.sh" ]]; then
  echo "ERROR: run-tests.sh is missing." >&2
  exit 2
fi

echo "Starting complete Python/static/coverage suite..."
bash "$ROOT_DIR/run-tests.sh" --all
PYTHON_RUN_STATUS=$?

REPORT_ROOT="$ROOT_DIR/test-results"
LATEST_POINTER="$REPORT_ROOT/latest-report.txt"
if [[ ! -s "$LATEST_POINTER" ]]; then
  echo "ERROR: base test runner did not produce a report pointer." >&2
  exit 1
fi
REPORT_DIR="$(cat "$LATEST_POINTER")"
if [[ ! -d "$REPORT_DIR" ]]; then
  echo "ERROR: base test report directory is missing: $REPORT_DIR" >&2
  exit 1
fi

NODE_LOG="$REPORT_DIR/javascript-tests.txt"
NODE_STATUS=2
: > "$NODE_LOG"
mapfile -d '' NODE_TEST_FILES < <(
  find "$ROOT_DIR/tests" -maxdepth 1 -type f \( -name '*.test.mjs' -o -name 'test_*.js' \) -print0 | sort -z
)
{
  echo "JavaScript runtime tests"
  echo "========================"
  if ! command -v node >/dev/null 2>&1; then
    echo "SKIP: Node.js is not installed; JavaScript syntax status is in shell-checks.txt."
  elif [[ "${#NODE_TEST_FILES[@]}" -eq 0 ]]; then
    echo "SKIP: no Node.js test files were discovered."
  else
    echo "Node: $(node --version)"
    echo "Files:"
    printf '  %s\n' "${NODE_TEST_FILES[@]}"
    echo
    node --test "${NODE_TEST_FILES[@]}"
    NODE_STATUS=$?
    echo
    echo "Node test exit code: $NODE_STATUS"
  fi
} 2>&1 | "$ROOT_DIR/${PYTHON:-python3}" "$ROOT_DIR/tools/redact_test_output.py" > "$NODE_LOG"
# Preserve the Node command's status across the redaction pipeline above.
if ! command -v node >/dev/null 2>&1 || [[ "${#NODE_TEST_FILES[@]}" -eq 0 ]]; then
  NODE_STATUS=2
else
  NODE_STATUS="$(grep -Eo 'Node test exit code: [0-9]+' "$NODE_LOG" | tail -1 | awk '{print $5}')"
  NODE_STATUS="${NODE_STATUS:-1}"
fi

TWITCH_LOG="$REPORT_DIR/native-twitch-lifecycle-tests.txt"
TWITCH_STATUS=2
{
  echo "Focused Native Twitch connection and lifecycle regression checks"
  echo "==============================================================="
  if [[ -f "$ROOT_DIR/tests/run_twitch_connection_checks.py" ]]; then
    if [[ -n "${PYTHON:-}" ]]; then
      TEST_PYTHON="$PYTHON"
    elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
      TEST_PYTHON="$ROOT_DIR/.venv/bin/python"
    else
      TEST_PYTHON="python3"
    fi
    "$TEST_PYTHON" -u "$ROOT_DIR/tests/run_twitch_connection_checks.py"
    TWITCH_STATUS=$?
    echo
    echo "Native Twitch lifecycle test exit code: $TWITCH_STATUS"
  else
    echo "SKIP: tests/run_twitch_connection_checks.py is not present."
  fi
} 2>&1 | "$ROOT_DIR/${PYTHON:-python3}" "$ROOT_DIR/tools/redact_test_output.py" > "$TWITCH_LOG"
if [[ -f "$TWITCH_LOG" ]]; then
  TWITCH_STATUS="$(grep -Eo 'Native Twitch lifecycle test exit code: [0-9]+' "$TWITCH_LOG" | tail -1 | awk '{print $7}')"
  TWITCH_STATUS="${TWITCH_STATUS:-1}"
fi

FULL_REPORT="$REPORT_ROOT/full-diagnostic-$(basename "$REPORT_DIR").txt"
{
  echo "============================================================"
  echo "STREAMER.BOT AI — COMPLETE AUTOMATED DIAGNOSTIC REPORT"
  echo "============================================================"
  echo "Generated (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Report directory: $REPORT_DIR"
  echo "Python/static/coverage runner exit: $PYTHON_RUN_STATUS"
  echo "Focused Native Twitch lifecycle exit: $TWITCH_STATUS"
  if [[ "$NODE_STATUS" -eq 0 ]]; then
    echo "JavaScript runtime tests: PASS"
  elif [[ "$NODE_STATUS" -eq 2 ]]; then
    echo "JavaScript runtime tests: SKIPPED (Node unavailable or no tests found)"
  else
    echo "JavaScript runtime tests: FAIL (exit $NODE_STATUS)"
  fi
  echo
  for entry in \
    "SUMMARY|summary.txt" \
    "ENVIRONMENT|environment.txt" \
    "STATIC CHECKS|shell-checks.txt" \
    "PYTHON UNITTESTS — COMPLETE OUTPUT|python-tests.txt" \
    "PYTHON BRANCH COVERAGE|coverage.txt" \
    "JAVASCRIPT NODE TESTS|javascript-tests.txt" \
    "FOCUSED NATIVE TWITCH LIFECYCLE TESTS|native-twitch-lifecycle-tests.txt" \
    "FAILURES AND TRACEBACKS|failures.txt"; do
    label="${entry%%|*}"
    file="${entry#*|}"
    echo
    echo "============================================================"
    echo "$label"
    echo "============================================================"
    if [[ -f "$REPORT_DIR/$file" ]]; then
      cat "$REPORT_DIR/$file"
    else
      echo "NOT PRODUCED: $file"
    fi
  done
  echo
  echo "============================================================"
  echo "END OF COMPLETE REPORT"
  echo "============================================================"
  echo "This report intentionally contains test output and tracebacks."
  echo "Review it for secrets before sharing; one-time dashboard tokens are redacted."
} > "$FULL_REPORT"

echo
echo "============================================================"
echo "COMPLETE REPORT CREATED"
echo "$FULL_REPORT"
echo "============================================================"
echo "Upload this ONE .txt file for review."
if [[ "$PYTHON_RUN_STATUS" -ne 0 || ( "$NODE_STATUS" -ne 0 && "$NODE_STATUS" -ne 2 ) || ( "$TWITCH_STATUS" -ne 0 && "$TWITCH_STATUS" -ne 2 ) ]]; then
  exit 1
fi
exit 0
