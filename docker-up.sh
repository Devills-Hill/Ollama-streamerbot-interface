#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\n' "$*"; }

[[ -f .env ]] || fail "Missing .env. Start with: cp .env.example .env"
command -v docker >/dev/null 2>&1 || fail "Docker is not installed. Install Docker Engine and the Compose plugin first."
docker info >/dev/null 2>&1 || fail "Docker daemon is unavailable or the current user lacks permission."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
command -v nvidia-smi >/dev/null 2>&1 || fail "nvidia-smi is unavailable. This script will not install or change NVIDIA drivers."

read_env() {
  local key="$1"
  local value
  value="$(sed -n "s/^\${key}=//p" .env | tail -n 1)"
  value="${value%\"}"; value="${value#\"}"
  printf '%s' "$value"
}

GPU_UUID="$(read_env NVIDIA_GPU_UUID)"
MODEL_FILE="$(read_env MODEL_FILE)"
[[ "$GPU_UUID" =~ ^GPU-[A-Za-z0-9-]+$ ]] || fail "Set NVIDIA_GPU_UUID in .env to the RTX 2070 SUPER GPU UUID."
[[ -n "$MODEL_FILE" && "$MODEL_FILE" != *".."* && "$MODEL_FILE" != /* ]] || fail "Set MODEL_FILE to a relative GGUF path under ./models."

GPU_NAME="$(nvidia-smi --query-gpu=uuid,name --format=csv,noheader | awk -F', ' -v uuid="$GPU_UUID" '$1 == uuid {print $2; exit}')"
[[ "$GPU_NAME" == *"RTX 2070 SUPER"* ]] || fail "GPU UUID $GPU_UUID does not identify an RTX 2070 SUPER (detected: ${GPU_NAME:-not found}). Refusing to start; the Quadro P4000 must remain reserved for transcoding."

MODEL_PATH="$(realpath -m "models/$MODEL_FILE")"
MODEL_ROOT="$(realpath -m models)"
[[ "$MODEL_PATH" == "$MODEL_ROOT/"* && -f "$MODEL_PATH" ]] || fail "GGUF model not found inside ./models: $MODEL_FILE"

info "Verified inference GPU: $GPU_NAME ($GPU_UUID)"
info "Verified model file: $MODEL_PATH"
info "Validating Docker Compose configuration..."
docker compose config --quiet
info "Building and starting the local web UI and llama.cpp services..."
docker compose up -d --build
printf '\nOpen http://127.0.0.1:%s after startup.\n' "$(read_env WEB_PORT)"
printf 'Retrieve the first-run access token with: docker compose logs backend\n'
