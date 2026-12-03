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
if [[ -n "$MODEL_FILE" ]]; then
  [[ "$MODEL_FILE" == *.gguf && "$MODEL_FILE" != *".."* && "$MODEL_FILE" != /* && "$MODEL_FILE" != *"\\"* ]] || fail "MODEL_FILE must be a safe relative GGUF path under the models volume."
fi

GPU_NAME="$(nvidia-smi --query-gpu=uuid,name --format=csv,noheader | awk -F', ' -v uuid="$GPU_UUID" '$1 == uuid {print $2; exit}')"
[[ "$GPU_NAME" == *"RTX 2070 SUPER"* ]] || fail "GPU UUID $GPU_UUID does not identify an RTX 2070 SUPER (detected: ${GPU_NAME:-not found}). Refusing to start; the Quadro P4000 must remain reserved for transcoding."

info "Verified inference GPU: $GPU_NAME ($GPU_UUID)"
info "Validating Docker Compose configuration..."
docker compose config --quiet
info "Building and starting the browser backend..."
docker compose up -d --build backend

MODEL_AVAILABLE=0
if [[ -n "$MODEL_FILE" ]]; then
  if docker compose exec -T backend python -c 'import sys; from pathlib import Path; p=Path("/models")/sys.argv[1]; print("yes" if p.is_file() else "no")' "$MODEL_FILE" 2>/dev/null | grep -qx yes; then
    MODEL_AVAILABLE=1
  else
    MODEL_PATH="$(realpath -m "models/$MODEL_FILE")"
    MODEL_ROOT="$(realpath -m models)"
    if [[ "$MODEL_PATH" == "$MODEL_ROOT/"* && -f "$MODEL_PATH" ]]; then
      info "Importing existing GGUF into the persistent models volume..."
      docker compose cp "$MODEL_PATH" backend:/tmp/nr5-import.gguf
      docker compose exec -T backend python -c 'import shutil,sys; from pathlib import Path; target=Path("/models")/sys.argv[1]; target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2("/tmp/nr5-import.gguf",target)' "$MODEL_FILE"
      MODEL_AVAILABLE=1
    fi
  fi
fi

if [[ "$MODEL_AVAILABLE" -eq 1 ]]; then
  info "Starting the RTX-pinned llama.cpp inference profile..."
  docker compose --profile inference up -d
else
  info "No GGUF selected in the persistent models volume; the browser Model Manager is ready for first download."
fi

printf '\\nOpen http://127.0.0.1:%s after startup.\\n' "$(read_env WEB_PORT)"
printf 'Retrieve the first-run access token with: docker compose logs backend\\n'
if [[ "$MODEL_AVAILABLE" -eq 0 ]]; then
  printf 'Download a GGUF in the dashboard, set MODEL_FILE to its relative path in .env, then run bash docker-up.sh again.\\n'
fi
