#!/usr/bin/env bash
set -Eeuo pipefail

# Set PYTHON to use a specific interpreter, e.g. PYTHON=python3.12 bash install.sh.
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON:-python3}"

fail() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

if [[ "$(uname -s)" != "Linux" ]]; then
  fail "This installer currently supports Linux. See README.md for manual setup requirements."
fi

command -v "$PYTHON_BIN" >/dev/null 2>&1 || fail "Could not find $PYTHON_BIN. Install Python 3.10 or newer first."

"$PYTHON_BIN" - <<'PY' || exit 1
import sys
if sys.version_info < (3, 10):
    print(f"Error: Python 3.10+ is required (found {sys.version.split()[0]}).", file=sys.stderr)
    raise SystemExit(1)
print(f"Using Python {sys.version.split()[0]}")
PY

"$PYTHON_BIN" - <<'PY' || {
  printf '\nTkinter is missing. Install the OS package for your distribution, then run this script again:\n' >&2
  case "$( . /etc/os-release 2>/dev/null; printf '%s' "${ID:-}" )" in
    arch|manjaro) printf '  sudo pacman -S --needed tk\n' >&2 ;;
    debian|ubuntu|linuxmint) printf '  sudo apt install python3-tk python3-venv\n' >&2 ;;
    fedora) printf '  sudo dnf install python3-tkinter tk\n' >&2 ;;
    *) printf '  Install your distribution\x27s Python Tkinter/Tk package.\n' >&2 ;;
  esac
  exit 1
}
import tkinter
print("Tkinter is available")
PY

[[ -f requirements.txt ]] || fail "requirements.txt was not found. Run this installer from the project checkout."

if [[ ! -d .venv ]]; then
  printf '\nCreating the project virtual environment...\n'
  "$PYTHON_BIN" -m venv .venv || fail "Could not create .venv. On Debian/Ubuntu, install python3-venv."
else
  printf '\nReusing the existing .venv virtual environment...\n'
fi

VENV_PYTHON="$ROOT_DIR/.venv/bin/python"
[[ -x "$VENV_PYTHON" ]] || fail "The virtual environment is incomplete. Remove .venv and run the installer again."

printf '\nInstalling Python dependencies...\n'
"$VENV_PYTHON" -m pip install --disable-pip-version-check -r requirements.txt

printf '\nInstallation complete.\n'
printf 'Start the app with:\n'
printf '  .venv/bin/python streamerbot_ai.py\n\n'
printf 'Before connecting, make sure Ollama and Streamer.bot are running and configured.\n'
