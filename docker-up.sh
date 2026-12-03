#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

fail() { printf '[ERROR] %s\\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\\n' "$*"; }

[[ -f .env ]] || fail "Missing .env. Start with: cp .env.example .env"
command -v docker >/dev/null 2>&1 || fail "Docker is not installed. Install Docker Engine and the Compose plugin first."
docker info >/dev/null 2>&1 || fail "Docker daemon is unavailable or the current user lacks permission."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
command -v nvidia-smi >/dev/null 2>&1 || fail "nvidia-smi is unavailable. This script will not install or change NVIDIA drivers."

read_env() {
  local key="$1"
  local value
  value="$(sed -n "s/^${key}=//p" .env | tail -n 1)"
  value="${value%\"}"; value="${value#\"}"
  printf '%s' "$value"
}

GPU_UUID="$(read_env NVIDIA_GPU_UUID)"
MODEL_FILE="$(read_env MODEL_FILE)"
[[ "$GPU_UUID" =~ ^GPU-[A-Za-z0-9-]+$ ]] || fail "Set NVIDIA_GPU_UUID in .env to the RTX 2070 SUPER GPU UUID."

GPU_NAME="$(nvidia-smi --query-gpu=uuid,name --format=csv,noheader | awk -F', ' -v uuid="$GPU_UUID" '$1 == uuid {print $2; exit}')"
[[ "$GPU_NAME" == *"RTX 2070 SUPER"* ]] || fail "GPU UUID $GPU_UUID does not identify an RTX 2070 SUPER (detected: ${GPU_NAME:-not found}). Refusing to start; the Quadro P4000 must remain reserved for transcoding."

MODEL_AVAILABLE=0
if [[ -n "$MODEL_FILE" ]]; then
  [[ "$MODEL_FILE" != *".."* && "$MODEL_FILE" != /* ]] || fail "MODEL_FILE must be a relative GGUF path under ./models."
  MODEL_PATH="$(realpath -m "models/$MODEL_FILE")"
  MODEL_ROOT="$(realpath -m models)"
  if [[ "$MODEL_PATH" == "$MODEL_ROOT/"* && -f "$MODEL_PATH" ]]; then
    MODEL_AVAILABLE=1
    info "Verified GGUF model: $MODEL_PATH"
  else
    info "MODEL_FILE is not present under ./models; starting the browser backend only so you can download a GGUF in Model Manager."
  fi
else
  info "No MODEL_FILE selected; starting the browser backend only so you can download a GGUF in Model Manager."
fi

info "Verified inference GPU: $GPU_NAME ($GPU_UUID)"
info "Validating Docker Compose configuration..."
docker compose config --quiet
if [[ "$MODEL_AVAILABLE" -eq 1 ]]; then
  info "Building and starting the browser backend and RTX-pinned llama.cpp inference service..."
  docker compose --profile inference up -d --build
else
  info "Building and starting the browser backend without llama.cpp..."
  docker compose up -d --build backend
fi
printf '\\nOpen http://127.0.0.1:%s after startup.\\n' "$(read_env WEB_PORT)"
printf 'Retrieve the first-run access token with: docker compose logs backend\\n'
if [[ "$MODEL_AVAILABLE" -eq 0 ]]; then
  printf 'After downloading a GGUF in the dashboard, set MODEL_FILE in .env and run bash docker-up.sh again.\\n'
fi
