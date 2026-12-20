#!/usr/bin/env bash
# Local regression runner with shareable, split test reports.
# No Docker, network, deployment, or persistent application-data access.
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

  --all  Run the complete Python unittest suite (default).
  --ui   Run only the static dashboard UI contract tests.

Every run creates a timestamped report directory under test-results/,
plus a ZIP bundle and a latest-report.txt pointer. Reports are split into
summary, environment, shell-check, Python-test, and failure files.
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
  echo "  shell-checks.txt    Host shell syntax-check output"
  echo "  python-tests.txt    Complete unittest output"
  echo "  failures.txt        Complete failure/error excerpts (may be large)"
  echo "  failures-part-*.txt Copy/paste-sized failure chunks (8,000 chars max each)"
  echo "  failure-parts-index.txt Ordered chunk list and character counts"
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
} > "$SHELL_LOG" 2>&1

export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1
if [[ "$MODE" == "--ui" ]]; then
  TEST_DESCRIPTION="Dashboard UI contract tests"
  "$PYTHON" -m unittest discover -s tests -p 'test_web_ui_contracts.py' -v > "$PYTHON_LOG" 2>&1
  PYTHON_STATUS=$?
else
  TEST_DESCRIPTION="Complete Python regression suite"
  "$PYTHON" -m unittest discover -s tests -p 'test_*.py' -v > "$PYTHON_LOG" 2>&1
  PYTHON_STATUS=$?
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

# Split the full failures report into ordered, copy/paste-sized text files.
# The 8,000-character ceiling includes each part's header.
FAILURE_PART_COUNT=0
FAILURE_INDEX="$REPORT_DIR/failure-parts-index.txt"
"$PYTHON" - "$FAILURES" "$REPORT_DIR" "$FAILURE_INDEX" <<'PY'
import pathlib
import sys

source = pathlib.Path(sys.argv[1])
output_dir = pathlib.Path(sys.argv[2])
index_path = pathlib.Path(sys.argv[3])
max_chars = 8000
header_reserve = 120
payload_limit = max_chars - header_reserve
content = source.read_text(encoding="utf-8", errors="replace")

chunks = []
current = ""

def flush():
    global current
    if current:
        chunks.append(current)
        current = ""

for line in content.splitlines(keepends=True):
    while line:
        available = payload_limit - len(current)
        if available <= 0:
            flush()
            available = payload_limit
        if len(line) <= available:
            current += line
            line = ""
        else:
            # Prefer a line boundary. Very long individual traceback/log lines
            # are split only when they cannot fit in an otherwise empty part.
            if current:
                flush()
            else:
                current = line[:payload_limit]
                line = line[payload_limit:]
                flush()
flush()

if not content:
    chunks = []

entries = []
total = len(chunks)
for number, chunk in enumerate(chunks, 1):
    name = f"failures-part-{number:03d}-of-{total:03d}.txt"
    header = f"FAILURES PART {number}/{total} | {len(chunk)} content characters | Send parts in order\n"
    body = header + chunk
    if len(body) > max_chars:
        raise SystemExit(f"Internal chunk sizing error: {name} has {len(body)} characters")
    (output_dir / name).write_text(body, encoding="utf-8")
    entries.append((name, len(body)))

with index_path.open("w", encoding="utf-8") as index:
    index.write("Failure report copy/paste index\n")
    index.write(f"Source: failures.txt ({len(content)} characters)\n")
    index.write(f"Chunk limit: {max_chars} characters including headers\n")
    index.write(f"Chunks: {total}\n")
    if not chunks:
        index.write("No failure excerpts were recorded.\n")
    else:
        index.write("Paste each part into ChatGPT in numeric order. Do not skip parts.\n\n")
        for name, size in entries:
            index.write(f"{name} — {size} characters\n")
print(total)
PY
FAILURE_PART_COUNT=$?

if [[ "$SHELL_STATUS" -eq 0 && "$PYTHON_STATUS" -eq 0 ]]; then
  RESULT="PASS"
else
  RESULT="FAIL"
fi

{
  echo
  echo "Result: $RESULT"
  echo "Shell syntax checks: $([[ "$SHELL_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "$TEST_DESCRIPTION: $([[ "$PYTHON_STATUS" -eq 0 ]] && echo PASS || echo FAIL)"
  echo "Python exit code: $PYTHON_STATUS"
  echo "Shell-check exit code: $SHELL_STATUS"
  echo "Finished (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo
  if [[ "$RESULT" == "PASS" ]]; then
    echo "WHAT TO SEND:"
    echo "  Send summary.txt for a quick status review."
    echo "  Attach the ZIP report if you want me to inspect the full run."
    echo "  The individual logs are also available in this directory."
  else
    echo "WHAT TO SEND:"
    echo "  Send summary.txt and failure-parts-index.txt first."
    echo "  Then copy/paste failures-part-001-of-NNN.txt, followed by each next part."
    echo "  Each part is limited to 8,000 characters; send one part per message."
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
