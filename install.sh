#!/usr/bin/env bash
set -Eeuo pipefail

# Guided Linux installer for Saint Prototypr NR5.
# Optional PYTHON=/path/to/python3 overrides the detected interpreter.
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
PYTHON_BIN="${PYTHON:-python3}"
APP_NAME="Saint Prototypr NR5"

fail() { printf '\n[ERROR] %s\n' "$*" >&2; exit 1; }
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
info() { printf '[INFO] %s\n' "$*"; }
warn() { printf '[NOTE] %s\n' "$*"; }
ask_yes_no() {
  local prompt="$1" answer
  read -r -p "$prompt [y/N] " answer
  [[ "$answer" =~ ^([yY]|[yY][eE][sS])$ ]]
}
pause_for_manual() {
  printf '\nComplete the step above, then press Enter to continue (or Ctrl+C to stop).'
  read -r
}

[[ "$(uname -s)" == "Linux" ]] || fail "This guided installer currently supports Linux."
[[ -f streamerbot_ai.py && -f requirements.txt ]] || fail "Run this script from the project directory."

OS_ID="unknown"
OS_PRETTY="Linux"
if [[ -r /etc/os-release ]]; then
  . /etc/os-release
  OS_ID="${ID:-unknown}"
  OS_PRETTY="${PRETTY_NAME:-Linux}"
fi

printf '\n============================================================\n'
printf '  %s — guided installation\n' "$APP_NAME"
printf '============================================================\n'
printf 'Detected system: %s\n' "$OS_PRETTY"
printf 'This wizard installs the Python app and guides llama.cpp,\n'
printf 'your local GGUF model, NVIDIA GPU setup and Streamer.bot.\n'
printf 'It will never configure the Quadro P4000 for AI inference.\n'
printf 'System package installation and llama.cpp building require\n'
printf 'your confirmation. No GitHub Actions or cloud inference.\n'

step "1/6 — System prerequisites"
PKG_INSTALL=()
case "$OS_ID" in
  arch|manjaro)
    PKG_CMD=(sudo pacman -S --needed --noconfirm python python-virtualenv tk git cmake base-devel)
    CUDA_HINT="sudo pacman -S --needed cuda"
    ;;
  debian|ubuntu|linuxmint|pop)
    PKG_CMD=(sudo apt-get update)
    PKG_INSTALL=(sudo apt-get install -y python3 python3-venv python3-tk git cmake build-essential)
    CUDA_HINT="Install the NVIDIA CUDA Toolkit using NVIDIA's official instructions for your distribution."
    ;;
  fedora)
    PKG_CMD=(sudo dnf install -y python3 python3-tkinter tk git cmake gcc-c++ make)
    CUDA_HINT="Install the NVIDIA CUDA Toolkit using NVIDIA's official instructions for your distribution."
    ;;
  *)
    PKG_CMD=()
    CUDA_HINT="Install Python 3.10+, Tk/Tkinter, git, CMake, a C++ compiler and the NVIDIA CUDA Toolkit."
    ;;
esac

if (("${#PKG_CMD[@]}" > 0)); then
  info "The following system prerequisites are needed for the app and optional llama.cpp build."
  if ask_yes_no "Install the listed distribution packages now?"; then
    "${PKG_CMD[@]}" || fail "System package installation failed."
    if (("${#PKG_INSTALL[@]}" > 0)); then
      "${PKG_INSTALL[@]}" || fail "System package installation failed."
    fi
  else
    warn "Skipped system packages. Install missing prerequisites before continuing."
  fi
else
  warn "Unknown distribution. Please ensure Python 3.10+, Tkinter, git, CMake and a C++ compiler are installed."
fi

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  fail "Python was not found. Install Python 3.10+ and rerun this wizard."
fi
"$PYTHON_BIN" -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"; print("Python", sys.version.split()[0])' \
  || fail "Python 3.10 or newer is required."
if ! "$PYTHON_BIN" -c 'import tkinter' >/dev/null 2>&1; then
  case "$OS_ID" in
    arch|manjaro) warn "Tkinter missing. Run: sudo pacman -S --needed tk" ;;
    debian|ubuntu|linuxmint|pop) warn "Tkinter missing. Run: sudo apt install python3-tk python3-venv" ;;
    fedora) warn "Tkinter missing. Run: sudo dnf install python3-tkinter tk" ;;
    *) warn "Install your distribution's Python Tk/Tkinter package." ;;
  esac
  fail "Tkinter is required by the desktop application."
fi
info "Python and Tkinter are ready."

step "2/6 — Install the application"
# Reuse only a working environment. Preserve a broken/partial one for diagnosis
# rather than silently deleting files if an earlier venv creation was interrupted.
if [[ -d .venv ]]; then
  if [[ -x .venv/bin/python ]] && .venv/bin/python -m pip --version >/dev/null 2>&1; then
    info "Reusing existing project .venv."
  else
    BROKEN_VENV=".venv.incomplete.$(date +%Y%m%d%H%M%S)"
    warn "The existing .venv is incomplete or has no working pip; preserving it as $BROKEN_VENV."
    mv .venv "$BROKEN_VENV" || fail "Could not preserve the incomplete .venv directory."
  fi
fi

if [[ ! -d .venv ]]; then
  if ! "$PYTHON_BIN" -m venv .venv; then
    warn "The standard-library venv/ensurepip bootstrap failed."
    if [[ -d .venv ]]; then
      BROKEN_VENV=".venv.incomplete.$(date +%Y%m%d%H%M%S)"
      mv .venv "$BROKEN_VENV" || fail "Could not preserve the failed virtual environment."
      warn "Preserved the failed environment as $BROKEN_VENV."
    fi
    if ! "$PYTHON_BIN" -m virtualenv .venv; then
      fail "Could not create .venv with either venv or virtualenv. On Arch Linux install python-virtualenv (sudo pacman -S --needed python-virtualenv), then rerun ./install.sh."
    fi
    info "Created .venv with the virtualenv fallback."
  fi
fi

[[ -x .venv/bin/python ]] || fail "The .venv environment is incomplete: .venv/bin/python is missing."
if ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  fail "The new .venv has no working pip. Check the Python/virtualenv installation and rerun ./install.sh."
fi
.venv/bin/python -m pip install --disable-pip-version-check --upgrade pip \
  || fail "Could not upgrade pip inside .venv. Check your network/package index and rerun ./install.sh."
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt \
  || fail "Could not install requirements.txt into .venv. Review the pip error above and rerun ./install.sh."
.venv/bin/python -c 'import requests, websocket; print("Python dependencies imported successfully.")' \
  || fail "Python dependency verification failed."
info "Application dependencies installed."

step "3/6 — NVIDIA GPU check"
if command -v nvidia-smi >/dev/null 2>&1; then
  nvidia-smi --query-gpu=name,uuid,memory.total --format=csv || true
  if nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | grep -qi 'RTX 2070 SUPER'; then
    info "RTX 2070 SUPER detected. The app will select it by UUID for llama.cpp."
  else
    warn "RTX 2070 SUPER was not detected. Managed AI server startup will fail closed."
  fi
  if nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | grep -qi 'Quadro P4000'; then
    info "Quadro P4000 detected. It remains reserved for transcoding and is never selected for inference."
  fi
else
  warn "nvidia-smi is unavailable. Install/configure the NVIDIA driver before GPU inference."
fi

step "4/6 — llama.cpp (CUDA build)"
if command -v llama-server >/dev/null 2>&1; then
  info "llama-server found: $(command -v llama-server)"
  if ask_yes_no "Build a separate up-to-date CUDA llama.cpp copy anyway?"; then
    BUILD_LLAMA=1
  else
    BUILD_LLAMA=0
  fi
else
  if ask_yes_no "Build llama.cpp with CUDA support now? (Requires CUDA Toolkit, CMake, compiler and internet.)"; then
    BUILD_LLAMA=1
  else
    BUILD_LLAMA=0
  fi
fi

if [[ "$BUILD_LLAMA" == "1" ]]; then
  if ! command -v nvcc >/dev/null 2>&1; then
    warn "CUDA compiler nvcc was not found. $CUDA_HINT"
    pause_for_manual
  fi
  for tool in git cmake; do command -v "$tool" >/dev/null 2>&1 || fail "$tool is required to build llama.cpp."; done
  SRC_DIR="${HOME}/.local/src/llama.cpp"
  BUILD_DIR="$SRC_DIR/build"
  mkdir -p "$(dirname "$SRC_DIR")"
  if [[ ! -d "$SRC_DIR/.git" ]]; then
    git clone https://github.com/ggml-org/llama.cpp.git "$SRC_DIR" || fail "Could not clone the official llama.cpp source."
  else
    info "Using existing llama.cpp source at $SRC_DIR."
    if ask_yes_no "Update that llama.cpp checkout before building?"; then
      git -C "$SRC_DIR" pull --ff-only || fail "Could not fast-forward llama.cpp source."
    fi
  fi
  cmake -S "$SRC_DIR" -B "$BUILD_DIR" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release \
    || fail "llama.cpp CUDA configuration failed. Check CUDA Toolkit and compiler compatibility."
  cmake --build "$BUILD_DIR" --config Release --target llama-server -j "$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)" \
    || fail "llama-server build failed."
  LLAMA_BIN="$BUILD_DIR/bin/llama-server"
  [[ -x "$LLAMA_BIN" ]] || fail "Build completed but llama-server was not found at $LLAMA_BIN."
  info "Built llama-server: $LLAMA_BIN"
  printf '%s\n' "$LLAMA_BIN" > "$ROOT_DIR/.llama-server-path"
else
  warn "Skipped llama.cpp build. Install a CUDA-enabled llama-server yourself, then set its executable path in the app."
fi

step "5/6 — GGUF model and Streamer.bot"
printf 'Model recommendation for the 8 GB RTX 2070 SUPER: start with a 7B–8B GGUF at Q4_K_M and 4096 context.\n'
printf 'The installer does not choose or download a model on your behalf.\n'
read -r -p "Path to an existing GGUF model (leave blank to choose later): " MODEL_PATH
if [[ -n "$MODEL_PATH" ]]; then
  MODEL_PATH="${MODEL_PATH/#\~/$HOME}"
  if [[ -f "$MODEL_PATH" && "$MODEL_PATH" == *.gguf ]]; then
    printf 'Model file found: %s\n' "$(realpath "$MODEL_PATH")"
    printf 'In the app, use Browse… to select this file in the llama.cpp tab.\n'
  else
    warn "That path is not an existing .gguf file. You can select/download a model later."
  fi
else
  info "You can select a GGUF file later with Browse… in the llama.cpp tab."
fi

cat <<'GUIDE'

Streamer.bot setup (required for Twitch chat):
  1. Install and start Streamer.bot on your streaming PC.
  2. Enable its WebSocket Server in Streamer.bot.
  3. Set a WebSocket password; keep it private.
  4. In this app's Streamer.bot tab, enter the WebSocket URL (normally
     ws://127.0.0.1:8080/), password and Twitch bot login:
     saint_prototype_nr5
  5. Save, connect, then refresh capabilities.
  6. Keep action execution disabled until you have reviewed the allowlist.

Twitch:
  The configured Twitch bot account must be connected through Streamer.bot
  with permission to read and send chat messages in your channel.
  The bot responds to mentions/replies addressed to @saint_prototype_nr5.
GUIDE

step "6/6 — Finish and launch"
cat <<'DONE'
Installation steps completed.

Next:
  • Open the llama.cpp tab and set the llama-server executable. If this
    wizard built it, the path is recorded in .llama-server-path.
  • Select your GGUF model with Browse… and keep the inference GPU set to
    the RTX 2070 SUPER. The Quadro P4000 is reserved for transcoding.
  • Click Check setup, then Start llama-server (RTX 2070 SUPER).
  • Refresh models and click Test inference.
  • Configure the Streamer.bot tab and connect.
  • Review ROADMAP.md for remaining live verification.

Your local settings and viewer memory are stored under:
  ~/.config/ollama-streamerbot-interface/

Start the application:
  .venv/bin/python streamerbot_ai.py
DONE

if ask_yes_no "Launch the desktop application now?"; then
  exec .venv/bin/python streamerbot_ai.py
fi
printf '\nAll set. Run .venv/bin/python streamerbot_ai.py whenever you are ready.\n'
