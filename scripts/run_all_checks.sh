#!/usr/bin/env bash
# Run the repository's offline automated checks without touching live data/services.
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/localcast-ai-checks.XXXXXX")"
cleanup() { rm -rf -- "$TEMP_ROOT"; }
trap cleanup EXIT

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "ERROR: Python interpreter '$PYTHON' was not found." >&2
    exit 127
fi

export APP_DATA_DIR="$TEMP_ROOT/app-data"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPYCACHEPREFIX="$TEMP_ROOT/pycache"
mkdir -p "$APP_DATA_DIR"

cd "$ROOT"
echo "== Python syntax compilation =="
"$PYTHON" -m compileall -q -x '/(\.git|\.venv|venv|node_modules|test-results)/' .
echo "PASS: Python compilation"

echo
echo "== Complete Python unittest suite =="
"$PYTHON" -m unittest discover -s tests -v

echo
echo "== Shell syntax =="
while IFS= read -r -d '' file; do
    bash -n "$file"
    printf 'PASS: %s\n' "$file"
done < <(find . -type d \( -name .git -o -name .venv -o -name venv -o -name node_modules -o -name test-results \) -prune -o -type f -name '*.sh' -print0)

echo
if command -v node >/dev/null 2>&1; then
    echo "== JavaScript syntax =="
    while IFS= read -r -d '' file; do
        node --check "$file"
        printf 'PASS: %s\n' "$file"
    done < <(find web -type d -name node_modules -prune -o -type f -name '*.js' -print0)
elif [[ "${REQUIRE_NODE:-0}" == "1" ]]; then
    echo "ERROR: Node.js is required when REQUIRE_NODE=1." >&2
    exit 127
else
    echo "SKIP: JavaScript syntax checks (Node.js is not installed; set REQUIRE_NODE=1 to require it)."
fi

echo
echo "PASS: all available offline checks completed."
echo "Not covered: browser interaction, live Streamer.bot/Twitch/OBS, model inference, GPU and deployment acceptance."
