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
printf 'System dependencies are installed first with your confirmation.\n'
printf 'NVIDIA drivers are never installed or changed by this script.\n'
printf 'No GitHub Actions or cloud inference.\n'

step "1/6 — Install ALL system prerequisites (NVIDIA drivers excluded)"
# Install only the explicitly listed prerequisites. Do NOT run a full system
# upgrade here: that could update NVIDIA driver packages, which this installer
# is explicitly forbidden from changing. Pacman mirror 404s are retried across
# configured mirrors; a successful transaction exits with status zero.
PKG_CMD=()
PKG_EXTRA=()
CUDA_HINT=""

case "$OS_ID" in
  arch|manjaro)
    PKG_CMD=(sudo pacman -S --needed python python-virtualenv tk git cmake base-devel)
    CUDA_HINT="The Arch cuda package requires opencl-nvidia. This wizard installs cuda only when that NVIDIA userspace component is already present; it will not add driver components."
    ;;
  debian|ubuntu|linuxmint|pop)
    PKG_CMD=(sudo apt-get update)
    PKG_EXTRA=(sudo apt-get install -y python3 python3-venv python3-tk git cmake build-essential)
    CUDA_HINT="Install NVIDIA's CUDA Toolkit only (the cuda-toolkit package from NVIDIA's CUDA repository); do NOT install cuda, cuda-drivers, or an NVIDIA driver metapackage."
    ;;
  fedora)
    PKG_CMD=(sudo dnf install -y python3 python3-pip python3-virtualenv python3-tkinter tk git cmake gcc-c++ make)
    CUDA_HINT="Install NVIDIA's CUDA Toolkit only from NVIDIA's CUDA repository; do NOT install an NVIDIA driver package."
    ;;
  *)
    fail "Unsupported distribution. Install Python 3.10+, pip/virtualenv, Tk/Tkinter, git, CMake, a C++ compiler and the NVIDIA CUDA Toolkit manually. Do not install or replace NVIDIA drivers with this wizard."
    ;;
esac

info "The system dependency step installs Python tooling, Tkinter, Git, CMake and C/C++ build tools; CUDA Toolkit is added only when it will not pull in a missing NVIDIA driver component."
info "NVIDIA display/compute drivers are NOT installed, upgraded, removed or replaced."
if ask_yes_no "Install/update all listed system dependencies now?"; then
  "${PKG_CMD[@]}" || fail "System dependency installation failed. Resolve the package-manager error, then rerun ./install.sh."
  if (("${#PKG_EXTRA[@]}" > 0)); then
    "${PKG_EXTRA[@]}" || fail "System dependency installation failed. Resolve the package-manager error, then rerun ./install.sh."
  fi
  if [[ "$OS_ID" == "arch" || "$OS_ID" == "manjaro" ]]; then
    if command -v nvcc >/dev/null 2>&1; then
      info "CUDA Toolkit compiler already available: $(command -v nvcc)"
    elif pacman -Q opencl-nvidia >/dev/null 2>&1; then
      info "Existing opencl-nvidia runtime found; installing the CUDA Toolkit without a system-wide upgrade."
      sudo pacman -S --needed cuda || fail "CUDA Toolkit installation failed. NVIDIA driver packages were not intentionally upgraded."
    else
      warn "Skipping the Arch CUDA Toolkit package because it would pull in opencl-nvidia, an NVIDIA userspace driver component that is not currently installed. No NVIDIA driver components will be added. Install a toolkit-only CUDA distribution manually if you want to build llama.cpp with CUDA."
    fi
  fi
else
  fail "Required system dependencies were skipped. Rerun ./install.sh and approve the dependency installation."
fi

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  fail "Python was not found after prerequisite installation."
fi
"$PYTHON_BIN" -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"; print("Python", sys.version.split()[0])' \
  || fail "Python 3.10 or newer is required."
"$PYTHON_BIN" -c 'import tkinter' >/dev/null 2>&1 \
  || fail "Tkinter is still unavailable after installing system prerequisites."
command -v git >/dev/null 2>&1 || fail "Git is still unavailable after installing system prerequisites."
command -v cmake >/dev/null 2>&1 || fail "CMake is still unavailable after installing system prerequisites."
command -v c++ >/dev/null 2>&1 || fail "A C++ compiler is still unavailable after installing system prerequisites."
command -v nvcc >/dev/null 2>&1 || warn "CUDA Toolkit compiler nvcc was not found. $CUDA_HINT"
info "System dependencies installed and checked. NVIDIA drivers were left untouched."

step "2/6 — Install the application"
# A working venv is reusable. An incomplete one is preserved, then rebuilt.
if [[ -d .venv ]]; then
  if [[ -x .venv/bin/python ]] && .venv/bin/python -m pip --version >/dev/null 2>&1; then
    info "Reusing existing project .venv."
  else
    BROKEN_VENV=".venv.incomplete.$(date +%Y%m%d%H%M%S)"
    warn "The existing .venv has no working pip; preserving it as $BROKEN_VENV."
    mv .venv "$BROKEN_VENV" || fail "Could not preserve the incomplete .venv directory."
  fi
fi

if [[ ! -d .venv ]]; then
  # Prefer virtualenv where installed (including Arch), avoiding a broken
  # ensurepip bootstrap from the system Python 3.14 build.
  if command -v virtualenv >/dev/null 2>&1; then
    virtualenv --python "$PYTHON_BIN" .venv || fail "virtualenv could not create .venv."
  else
    "$PYTHON_BIN" -m venv .venv || fail "Could not create .venv. Install python-virtualenv/venv support and rerun ./install.sh."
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

step "3/6 — NVIDIA GPU check (read-only)"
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

if [[ "$BUILD_LLAMA" == "1" ]] && ! command -v nvcc >/dev/null 2>&1; then
  warn "CUDA compiler nvcc was not found. $CUDA_HINT"
  warn "Skipping the llama.cpp CUDA build; install a toolkit compatible with your existing driver, then rerun this step."
  BUILD_LLAMA=0
fi

if [[ "$BUILD_LLAMA" == "1" ]]; then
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
  printf '%s\\n' "$LLAMA_BIN" > "$ROOT_DIR/.llama-server-path"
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
