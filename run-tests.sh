#!/usr/bin/env bash
# Local, offline regression runner. Does not build images, start services, or touch application data.
set -Eeuo pipefail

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

The runner also performs Bash syntax checks on the host-side scripts.
It does not use Docker, access the network, deploy, or modify application data.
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

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: Python interpreter '$PYTHON' was not found." >&2
  exit 127
fi

echo "=== Host script syntax ==="
for script in docker-up.sh docker-deploy.sh docker-apply-inference.sh; do
  if [[ -f "$script" ]]; then
    bash -n "$script"
    printf 'PASS  %s\n' "$script"
  fi
done

export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1

if [[ "$MODE" == "--ui" ]]; then
  echo
  echo "=== Dashboard UI contract tests ==="
  "$PYTHON" -m unittest discover -s tests -p 'test_web_ui_contracts.py' -v
else
  echo
  echo "=== Complete Python regression suite ==="
  "$PYTHON" -m unittest discover -s tests -p 'test_*.py' -v
fi

echo
echo "All selected checks passed."
