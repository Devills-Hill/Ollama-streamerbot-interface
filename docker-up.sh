#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\n' "$*"; }

# This helper starts the production deployment. Development work on develop
# must never be started in the production Compose project.
if git -C "$ROOT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  CURRENT_BRANCH="$(git -C "$ROOT_DIR" branch --show-current)"
  [[ "$CURRENT_BRANCH" == "main" ]] || fail "Production startup is pinned to stable main; current branch is '${CURRENT_BRANCH:-detached}'."
fi

[[ -f .env ]] || fail "Missing .env. Start with: cp .env.example .env"
command -v docker >/dev/null 2>&1 || fail "Docker is not installed. Install Docker Engine and the Compose plugin first."
docker info >/dev/null 2>&1 || fail "Docker daemon is unavailable or the current user lacks permission."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
COMPOSE_VERSION="$(docker compose version --short 2>/dev/null | sed -E 's/^[^0-9]*//')"
[[ "$COMPOSE_VERSION" =~ ^([0-9]+)\.([0-9]+) ]] || fail "Could not determine Docker Compose version."
COMPOSE_MAJOR="${BASH_REMATCH[1]}"
COMPOSE_MINOR="${BASH_REMATCH[2]}"
if (( COMPOSE_MAJOR < 2 || (COMPOSE_MAJOR == 2 && COMPOSE_MINOR < 20) )); then
  fail "Docker Compose v2.20.0 or newer is required (detected: $COMPOSE_VERSION)."
fi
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

GPU_MEMORY_MB="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits -i "$GPU_UUID" | head -n 1 | tr -d '[:space:]')"
[[ "$GPU_MEMORY_MB" =~ ^[0-9]+$ ]] || GPU_MEMORY_MB=0
export NVIDIA_GPU_UUID="$GPU_UUID" NVIDIA_GPU_NAME="$GPU_NAME" NVIDIA_GPU_MEMORY_MB="$GPU_MEMORY_MB"
APP_VERSION="$(tr -d '[:space:]' < VERSION 2>/dev/null || printf 'unknown')"
APP_BRANCH="$(git branch --show-current 2>/dev/null || printf 'unknown')"
APP_COMMIT="$(git rev-parse HEAD 2>/dev/null || printf 'unknown')"
export APP_VERSION APP_BRANCH APP_COMMIT
info "Application build: $APP_VERSION · $APP_BRANCH · $APP_COMMIT"
info "Verified inference GPU: $GPU_NAME ($GPU_UUID, ${GPU_MEMORY_MB} MiB)"
info "Validating Docker Compose configuration..."
docker compose config --quiet
info "Building and starting the browser backend..."
docker compose up -d --build backend

# A model selected in the dashboard is persisted in the nr5-data volume.
# Prefer it over the legacy .env value without granting the web container
# access to the host Docker socket or host configuration files.
SELECTED_MODEL="$(docker compose exec -T backend python -c '
import json
from pathlib import Path
from model_manager import validate_repo_path
path = Path("/data/model-selection.json")
try:
    value = json.loads(path.read_text(encoding="utf-8")).get("path", "")
except FileNotFoundError:
    value = ""
if isinstance(value, str) and value:
    print(validate_repo_path(value))
elif value == "":
    print("")
' 2>/dev/null)" || fail "Could not read the dashboard model selection from the backend volume."
if [[ -n "$SELECTED_MODEL" ]]; then
  [[ "$SELECTED_MODEL" == *.gguf && "$SELECTED_MODEL" != /* && "$SELECTED_MODEL" != *".."* && "$SELECTED_MODEL" != *"\\"* ]] || fail "Dashboard model selection is invalid; clear it in the Model Manager."
  MODEL_FILE="$SELECTED_MODEL"
  export MODEL_FILE
  info "Using dashboard-selected model: $MODEL_FILE"
fi

# Dashboard-managed inference settings are stored in the persistent data
# volume. They override .env defaults for the next controlled llama-only
# recreation; the backend and data/model volumes are not restarted/deleted here.
HARDWARE_SETTINGS="$(docker compose exec -T backend python -c '
from pathlib import Path
from hardware_detection import read_hardware_settings
settings = read_hardware_settings(Path("/data"))
print("|".join(str(settings[key]) for key in ("tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")))
' 2>/dev/null)" || fail "Could not read validated hardware settings from the backend data volume."
IFS='|' read -r HARDWARE_TUNING HARDWARE_MODE HARDWARE_THREADS HARDWARE_GPU_LAYERS HARDWARE_CONTEXT HARDWARE_PARALLEL <<< "$HARDWARE_SETTINGS"
[[ "$HARDWARE_THREADS" =~ ^[0-9]+$ && "$HARDWARE_GPU_LAYERS" =~ ^[0-9]+$ && "$HARDWARE_CONTEXT" =~ ^[0-9]+$ && "$HARDWARE_PARALLEL" =~ ^[1-4]$ ]] || fail "Dashboard hardware settings are invalid."

docker compose exec -T backend python -c '
import sys
from pathlib import Path
from model_manager import validate_repo_path, inspect_gguf_file
root = Path("/models").resolve()
path = (root / validate_repo_path(sys.argv[1])).resolve(strict=True)
if not path.is_relative_to(root):
    raise SystemExit("Selected model escapes the models volume.")
metadata = inspect_gguf_file(path)
limit = metadata.get("context_length")
if isinstance(limit, int) and int(sys.argv[2]) > limit:
    raise SystemExit(f"Configured context {sys.argv[2]} exceeds model limit {limit}.")
' "$MODEL_FILE" "$HARDWARE_CONTEXT" >/dev/null || fail "Selected model metadata is invalid or configured context exceeds its declared limit."
export LLAMA_THREADS="$HARDWARE_THREADS" LLAMA_GPU_LAYERS="$HARDWARE_GPU_LAYERS" LLAMA_CONTEXT_SIZE="$HARDWARE_CONTEXT" LLAMA_PARALLEL="$HARDWARE_PARALLEL"
info "Using dashboard inference settings: mode=$HARDWARE_MODE threads=$LLAMA_THREADS GPU-layers=$LLAMA_GPU_LAYERS context=$LLAMA_CONTEXT_SIZE parallel=$LLAMA_PARALLEL"

# If neither the dashboard nor MODEL_FILE selected a path, recover an existing
# model from the persistent volume. LLAMA_MODEL is a model identifier, but when
# it matches an installed GGUF filename it is a safe, deterministic preference.
if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  # The existing .env uses LLAMA_MODEL as the GGUF filename. Honour that
  # exact filename directly before doing broader discovery in the volume.
  if [[ "$LEGACY_MODEL_ID" == *.gguf && "$LEGACY_MODEL_ID" != */* && "$LEGACY_MODEL_ID" != *".."* && "$LEGACY_MODEL_ID" != *"\\"* ]]; then
    if docker compose exec -T backend python -c '
from pathlib import Path
p = Path("/models") / __import__("sys").argv[1]
try:
    with p.open("rb") as model:
        raise SystemExit(0 if p.is_file() and model.read(4) == b"GGUF" else 1)
except OSError:
    raise SystemExit(1)
' "$LEGACY_MODEL_ID" >/dev/null 2>&1; then
      MODEL_FILE="$LEGACY_MODEL_ID"
      export MODEL_FILE
      info "Using existing GGUF named by LLAMA_MODEL: $MODEL_FILE"
    fi
  fi
fi

if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  DISCOVERED_MODEL="$(docker compose exec -T backend python -c '
import os, sys
from pathlib import Path

root = Path("/models").resolve()
preferred = Path(sys.argv[1]).name if sys.argv[1] else ""
candidates = []
for directory, dirs, files in os.walk(root, followlinks=False):
    base = Path(directory)
    dirs[:] = [name for name in dirs if not (base / name).is_symlink()]
    for name in files:
        candidate = base / name
        if not name.casefold().endswith(".gguf") or candidate.is_symlink():
            continue
        try:
            resolved = candidate.resolve(strict=True)
            if not resolved.is_relative_to(root) or not resolved.is_file():
                continue
            with resolved.open("rb") as model:
                if model.read(4) == b"GGUF":
                    candidates.append(resolved.relative_to(root).as_posix())
        except OSError:
            continue

matches = [path for path in candidates if Path(path).name == preferred] if preferred else []
if len(matches) == 1:
    print(matches[0])
elif len(candidates) == 1:
    print(candidates[0])
elif len(candidates) > 1:
    print("Multiple valid GGUF files found; set MODEL_FILE or select one in the Model Manager: " + ", ".join(sorted(candidates)), file=sys.stderr)
' "$LEGACY_MODEL_ID" 2>/dev/null)" || fail "Could not scan the persistent models volume for existing GGUF files."
  if [[ -n "$DISCOVERED_MODEL" ]]; then
    MODEL_FILE="$DISCOVERED_MODEL"
    export MODEL_FILE
    info "Recovered existing GGUF from the persistent models volume: $MODEL_FILE"
  elif [[ -n "$LEGACY_MODEL_ID" ]]; then
    info "LLAMA_MODEL '$LEGACY_MODEL_ID' did not uniquely identify an installed GGUF; checking MODEL_FILE and host import paths."
  fi
fi

# The previous installation used this exact Qwen GGUF. If it is absent from
# the persistent volume, restore it from its checksum-pinned Hugging Face copy
# instead of stopping at the first-run Model Manager message.
if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  if [[ "$LEGACY_MODEL_ID" == "Qwen3.5-9B-Q4_K_M.gguf" ]]; then
    info "Qwen GGUF is missing; downloading the verified model into the persistent models volume (about 5.63 GB)..."
    docker compose exec -T backend python -c '
from pathlib import Path
from model_manager import download_gguf

repo = "Canfield/Qwen3.5-9B-Q4_K_M-GGUF"
filename = "Qwen3.5-9B-Q4_K_M.gguf"
destination = Path("/models")
target = destination / filename
expected_size = 5627044256
expected_sha256 = "cd76ec205963b3b33350093e6904d9de16c4e666fd104e1f632d25c7f15f2a13"

if target.is_symlink():
    raise SystemExit("Refusing to overwrite a symbolic link at the model path.")
if target.exists():
    valid = False
    if target.is_file() and target.stat().st_size == expected_size:
        import hashlib
        digest = hashlib.sha256()
        with target.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        valid = digest.hexdigest() == expected_sha256
    if valid:
        print(filename)
        raise SystemExit(0)
    target.unlink()

# download_gguf checks free space for only the remaining source-bound partial bytes.
def progress(done, total):
    if done == total or done % (256 * 1024 * 1024) < 1024 * 1024:
        print(f"Qwen GGUF download: {done:,}/{total or expected_size:,} bytes", flush=True)
download_gguf(
    repo, filename, destination, progress=progress,
    expected_size=expected_size, expected_sha256=expected_sha256,
    revision="bdc3d03184b1bc6faf697517fa48980878915111", resume=True,
)
print(filename)
' || fail "Automatic Qwen GGUF download failed. Check disk space and network access; the partial download is retained for resuming."
    MODEL_FILE="$LEGACY_MODEL_ID"
    export MODEL_FILE
    info "Verified Qwen GGUF is ready in the persistent models volume."
  fi
fi

MODEL_AVAILABLE=0
if [[ -n "$MODEL_FILE" ]]; then
  if docker compose exec -T backend python -c '
import sys
from pathlib import Path
root = Path("/models").resolve()
relative = Path(sys.argv[1])
if relative.is_absolute() or ".." in relative.parts:
    raise SystemExit("Unsafe model path")
candidate = root / relative
try:
    resolved = candidate.resolve(strict=True)
except OSError:
    print("no")
    raise SystemExit(0)
if candidate.is_symlink() or not resolved.is_relative_to(root) or not resolved.is_file():
    print("no")
else:
    with resolved.open("rb") as model:
        print("yes" if resolved.stat().st_size >= 4 and model.read(4) == b"GGUF" else "no")
' "$MODEL_FILE" 2>/dev/null | grep -qx yes; then
    MODEL_AVAILABLE=1
  else
    MODEL_PATH="$(realpath -m "models/$MODEL_FILE")"
    MODEL_ROOT="$(realpath -m models)"
    if [[ "$MODEL_PATH" == "$MODEL_ROOT/"* && -f "$MODEL_PATH" ]]; then
      if [[ "$(head -c 4 -- "$MODEL_PATH")" != "GGUF" ]]; then
        docker compose --profile inference stop llama >/dev/null 2>&1 || true
        fail "Selected host model is not a valid GGUF file (missing GGUF signature): $MODEL_FILE"
      fi
      info "Importing existing GGUF into the persistent models volume..."
      # Stream the host file into the named model volume as appuser. A docker cp
      # staging file in /tmp would duplicate multi-gigabyte GGUFs in the container
      # writable layer and could also preserve host-only restrictive permissions.
      docker compose exec -T backend python -c '
import os, sys, tempfile
from pathlib import Path
root = Path("/models").resolve()
relative = Path(sys.argv[1])
if relative.is_absolute() or ".." in relative.parts:
    raise SystemExit("Unsafe model path")
target = root / relative
target.parent.mkdir(parents=True, exist_ok=True)
parent = target.parent.resolve()
if not parent.is_relative_to(root):
    raise SystemExit("Model path escapes the mounted volume")
fd, temporary = tempfile.mkstemp(prefix=".model-import-", dir=parent)
try:
    with os.fdopen(fd, "wb") as output:
        while True:
            chunk = sys.stdin.buffer.read(8 * 1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
    os.chmod(temporary, 0o644)
    os.replace(temporary, target)
finally:
    if os.path.exists(temporary):
        os.unlink(temporary)
' "$MODEL_FILE" < "$MODEL_PATH"
      MODEL_AVAILABLE=1
    fi
  fi
fi

if [[ "$MODEL_AVAILABLE" -eq 1 ]]; then
  info "Starting the RTX-pinned llama.cpp inference profile with the selected model..."
  # Compose cannot detect that bytes inside a named volume changed. Recreate
  # llama-server so it never keeps serving a model loaded before a replacement.
  docker compose --profile inference up -d --force-recreate llama
  LLAMA_HEALTHY=0
  for attempt in $(seq 1 150); do
    HEALTH_STATUS="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' saint-nr5-llama 2>/dev/null || true)"
    if [[ "$HEALTH_STATUS" == "healthy" ]]; then LLAMA_HEALTHY=1; break; fi
    if [[ "$HEALTH_STATUS" == "unhealthy" || "$HEALTH_STATUS" == "exited" || "$HEALTH_STATUS" == "dead" ]]; then break; fi
    sleep 2
  done
  [[ "$LLAMA_HEALTHY" -eq 1 ]] || fail "llama.cpp did not become healthy; the previous applied-settings marker was not changed. The data and model volumes remain untouched."
  docker compose exec -T backend python -c '
import sys
from pathlib import Path
from hardware_detection import mark_hardware_applied
mark_hardware_applied(Path("/data"), {
    "tuning_mode": sys.argv[1], "backend_mode": sys.argv[2], "cpu_threads": int(sys.argv[3]),
    "gpu_layers": int(sys.argv[4]), "context_size": int(sys.argv[5]), "parallel": int(sys.argv[6]),
})
' "$HARDWARE_TUNING" "$HARDWARE_MODE" "$LLAMA_THREADS" "$LLAMA_GPU_LAYERS" "$LLAMA_CONTEXT_SIZE"
else
  # Do not leave an old model serving when the configured model is missing or
  # invalid. The dashboard remains available for the first model download.
  docker compose --profile inference stop llama >/dev/null 2>&1 || true
  info "No valid GGUF is available at MODEL_FILE in the persistent models volume; inference is stopped and the browser Model Manager is ready for first download."
fi

printf '\nOpen http://127.0.0.1:%s after startup.\n' "$(read_env WEB_PORT)"
printf 'Retrieve the first-run access token with: docker compose logs backend\n'
if [[ "$MODEL_AVAILABLE" -eq 0 ]]; then
  printf 'Download a GGUF in the dashboard, set MODEL_FILE to its relative path in .env, then run bash docker-up.sh again.\n'
fi
\\t' read -r HARDWARE_MODE HARDWARE_THREADS HARDWARE_GPU_LAYERS HARDWARE_CONTEXT <<< "$HARDWARE_SETTINGS"
[[ "$HARDWARE_THREADS" =~ ^[0-9]+$ && "$HARDWARE_GPU_LAYERS" =~ ^[0-9]+$ && "$HARDWARE_CONTEXT" =~ ^[0-9]+$ ]] || fail "Dashboard hardware settings are invalid."
export LLAMA_THREADS="$HARDWARE_THREADS" LLAMA_GPU_LAYERS="$HARDWARE_GPU_LAYERS" LLAMA_CONTEXT_SIZE="$HARDWARE_CONTEXT"
info "Using dashboard inference settings: mode=$HARDWARE_MODE threads=$LLAMA_THREADS GPU-layers=$LLAMA_GPU_LAYERS context=$LLAMA_CONTEXT_SIZE"

# If neither the dashboard nor MODEL_FILE selected a path, recover an existing
# model from the persistent volume. LLAMA_MODEL is a model identifier, but when
# it matches an installed GGUF filename it is a safe, deterministic preference.
if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  # The existing .env uses LLAMA_MODEL as the GGUF filename. Honour that
  # exact filename directly before doing broader discovery in the volume.
  if [[ "$LEGACY_MODEL_ID" == *.gguf && "$LEGACY_MODEL_ID" != */* && "$LEGACY_MODEL_ID" != *".."* && "$LEGACY_MODEL_ID" != *"\\"* ]]; then
    if docker compose exec -T backend python -c '
from pathlib import Path
p = Path("/models") / __import__("sys").argv[1]
try:
    with p.open("rb") as model:
        raise SystemExit(0 if p.is_file() and model.read(4) == b"GGUF" else 1)
except OSError:
    raise SystemExit(1)
' "$LEGACY_MODEL_ID" >/dev/null 2>&1; then
      MODEL_FILE="$LEGACY_MODEL_ID"
      export MODEL_FILE
      info "Using existing GGUF named by LLAMA_MODEL: $MODEL_FILE"
    fi
  fi
fi

if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  DISCOVERED_MODEL="$(docker compose exec -T backend python -c '
import os, sys
from pathlib import Path

root = Path("/models").resolve()
preferred = Path(sys.argv[1]).name if sys.argv[1] else ""
candidates = []
for directory, dirs, files in os.walk(root, followlinks=False):
    base = Path(directory)
    dirs[:] = [name for name in dirs if not (base / name).is_symlink()]
    for name in files:
        candidate = base / name
        if not name.casefold().endswith(".gguf") or candidate.is_symlink():
            continue
        try:
            resolved = candidate.resolve(strict=True)
            if not resolved.is_relative_to(root) or not resolved.is_file():
                continue
            with resolved.open("rb") as model:
                if model.read(4) == b"GGUF":
                    candidates.append(resolved.relative_to(root).as_posix())
        except OSError:
            continue

matches = [path for path in candidates if Path(path).name == preferred] if preferred else []
if len(matches) == 1:
    print(matches[0])
elif len(candidates) == 1:
    print(candidates[0])
elif len(candidates) > 1:
    print("Multiple valid GGUF files found; set MODEL_FILE or select one in the Model Manager: " + ", ".join(sorted(candidates)), file=sys.stderr)
' "$LEGACY_MODEL_ID" 2>/dev/null)" || fail "Could not scan the persistent models volume for existing GGUF files."
  if [[ -n "$DISCOVERED_MODEL" ]]; then
    MODEL_FILE="$DISCOVERED_MODEL"
    export MODEL_FILE
    info "Recovered existing GGUF from the persistent models volume: $MODEL_FILE"
  elif [[ -n "$LEGACY_MODEL_ID" ]]; then
    info "LLAMA_MODEL '$LEGACY_MODEL_ID' did not uniquely identify an installed GGUF; checking MODEL_FILE and host import paths."
  fi
fi

# The previous installation used this exact Qwen GGUF. If it is absent from
# the persistent volume, restore it from its checksum-pinned Hugging Face copy
# instead of stopping at the first-run Model Manager message.
if [[ -z "$MODEL_FILE" ]]; then
  LEGACY_MODEL_ID="$(read_env LLAMA_MODEL)"
  if [[ "$LEGACY_MODEL_ID" == "Qwen3.5-9B-Q4_K_M.gguf" ]]; then
    info "Qwen GGUF is missing; downloading the verified model into the persistent models volume (about 5.63 GB)..."
    docker compose exec -T backend python -c '
from pathlib import Path
from model_manager import download_gguf

repo = "Canfield/Qwen3.5-9B-Q4_K_M-GGUF"
filename = "Qwen3.5-9B-Q4_K_M.gguf"
destination = Path("/models")
target = destination / filename
expected_size = 5627044256
expected_sha256 = "cd76ec205963b3b33350093e6904d9de16c4e666fd104e1f632d25c7f15f2a13"

if target.is_symlink():
    raise SystemExit("Refusing to overwrite a symbolic link at the model path.")
if target.exists():
    valid = False
    if target.is_file() and target.stat().st_size == expected_size:
        import hashlib
        digest = hashlib.sha256()
        with target.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        valid = digest.hexdigest() == expected_sha256
    if valid:
        print(filename)
        raise SystemExit(0)
    target.unlink()

# download_gguf checks free space for only the remaining source-bound partial bytes.
def progress(done, total):
    if done == total or done % (256 * 1024 * 1024) < 1024 * 1024:
        print(f"Qwen GGUF download: {done:,}/{total or expected_size:,} bytes", flush=True)
download_gguf(
    repo, filename, destination, progress=progress,
    expected_size=expected_size, expected_sha256=expected_sha256,
    revision="bdc3d03184b1bc6faf697517fa48980878915111", resume=True,
)
print(filename)
' || fail "Automatic Qwen GGUF download failed. Check disk space and network access; the partial download is retained for resuming."
    MODEL_FILE="$LEGACY_MODEL_ID"
    export MODEL_FILE
    info "Verified Qwen GGUF is ready in the persistent models volume."
  fi
fi

MODEL_AVAILABLE=0
if [[ -n "$MODEL_FILE" ]]; then
  if docker compose exec -T backend python -c '
import sys
from pathlib import Path
root = Path("/models").resolve()
relative = Path(sys.argv[1])
if relative.is_absolute() or ".." in relative.parts:
    raise SystemExit("Unsafe model path")
candidate = root / relative
try:
    resolved = candidate.resolve(strict=True)
except OSError:
    print("no")
    raise SystemExit(0)
if candidate.is_symlink() or not resolved.is_relative_to(root) or not resolved.is_file():
    print("no")
else:
    with resolved.open("rb") as model:
        print("yes" if resolved.stat().st_size >= 4 and model.read(4) == b"GGUF" else "no")
' "$MODEL_FILE" 2>/dev/null | grep -qx yes; then
    MODEL_AVAILABLE=1
  else
    MODEL_PATH="$(realpath -m "models/$MODEL_FILE")"
    MODEL_ROOT="$(realpath -m models)"
    if [[ "$MODEL_PATH" == "$MODEL_ROOT/"* && -f "$MODEL_PATH" ]]; then
      if [[ "$(head -c 4 -- "$MODEL_PATH")" != "GGUF" ]]; then
        docker compose --profile inference stop llama >/dev/null 2>&1 || true
        fail "Selected host model is not a valid GGUF file (missing GGUF signature): $MODEL_FILE"
      fi
      info "Importing existing GGUF into the persistent models volume..."
      # Stream the host file into the named model volume as appuser. A docker cp
      # staging file in /tmp would duplicate multi-gigabyte GGUFs in the container
      # writable layer and could also preserve host-only restrictive permissions.
      docker compose exec -T backend python -c '
import os, sys, tempfile
from pathlib import Path
root = Path("/models").resolve()
relative = Path(sys.argv[1])
if relative.is_absolute() or ".." in relative.parts:
    raise SystemExit("Unsafe model path")
target = root / relative
target.parent.mkdir(parents=True, exist_ok=True)
parent = target.parent.resolve()
if not parent.is_relative_to(root):
    raise SystemExit("Model path escapes the mounted volume")
fd, temporary = tempfile.mkstemp(prefix=".model-import-", dir=parent)
try:
    with os.fdopen(fd, "wb") as output:
        while True:
            chunk = sys.stdin.buffer.read(8 * 1024 * 1024)
            if not chunk:
                break
            output.write(chunk)
    os.chmod(temporary, 0o644)
    os.replace(temporary, target)
finally:
    if os.path.exists(temporary):
        os.unlink(temporary)
' "$MODEL_FILE" < "$MODEL_PATH"
      MODEL_AVAILABLE=1
    fi
  fi
fi

if [[ "$MODEL_AVAILABLE" -eq 1 ]]; then
  info "Starting the RTX-pinned llama.cpp inference profile with the selected model..."
  # Compose cannot detect that bytes inside a named volume changed. Recreate
  # llama-server so it never keeps serving a model loaded before a replacement.
  docker compose --profile inference up -d --force-recreate llama
else
  # Do not leave an old model serving when the configured model is missing or
  # invalid. The dashboard remains available for the first model download.
  docker compose --profile inference stop llama >/dev/null 2>&1 || true
  info "No valid GGUF is available at MODEL_FILE in the persistent models volume; inference is stopped and the browser Model Manager is ready for first download."
fi

printf '\nOpen http://127.0.0.1:%s after startup.\n' "$(read_env WEB_PORT)"
printf 'Retrieve the first-run access token with: docker compose logs backend\n'
if [[ "$MODEL_AVAILABLE" -eq 0 ]]; then
  printf 'Download a GGUF in the dashboard, set MODEL_FILE to its relative path in .env, then run bash docker-up.sh again.\n'
fi
