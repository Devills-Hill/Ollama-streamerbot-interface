#!/usr/bin/env bash
# Apply dashboard-managed inference settings by recreating only llama.cpp.
# The backend, nr5-data volume and nr5-models volume are left running/untouched.
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\n' "$*"; }

[[ -f .env ]] || fail "Missing .env."
command -v docker >/dev/null 2>&1 || fail "Docker is required."
docker info >/dev/null 2>&1 || fail "Docker daemon is unavailable."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
docker compose ps --status running --services | grep -Fxq backend || fail "The backend must already be running. This helper will not start or rebuild it."

read_env() {
  local key="$1" value
  value="$(sed -n "s/^${key}=//p" .env | tail -n 1)"
  value="${value%\"}"; value="${value#\"}"
  printf '%s' "$value"
}

# Refresh inventory immediately before resolving saved inference settings.
# A stale inventory must not silently turn an explicit GPU assignment into CPU-only inference.
info "Refreshing host GPU inventory before validating saved inference assignment..."
bash docker-detect-gpus.sh || fail "Could not refresh host GPU inventory; inference settings were not changed."
docker compose exec -T backend python -c '
import json
from pathlib import Path
from hardware_detection import detect_hardware
path = Path("/data/inference-hardware.json")
try:
    stored = json.loads(path.read_text(encoding="utf-8"))
except FileNotFoundError:
    stored = {}
settings = stored.get("settings", {}) if isinstance(stored, dict) else {}
selected = settings.get("inference_gpu_uuids", []) if isinstance(settings, dict) else []
if not isinstance(selected, list):
    raise SystemExit("Saved inference GPU assignment is malformed; refusing to apply fallback settings.")
if selected:
    detected = {item.get("uuid") for item in detect_hardware().get("gpus", [])}
    missing = [uuid for uuid in selected if uuid not in detected]
    if missing:
        raise SystemExit("Saved inference GPU assignment is not present in the refreshed host inventory: " + ", ".join(str(uuid) for uuid in missing) + ". No CPU fallback was applied.")
' || fail "Saved GPU assignment could not be verified against the refreshed host inventory; no inference container was recreated."
HARDWARE_SETTINGS="$(docker compose exec -T backend python -c '
from pathlib import Path
from hardware_detection import read_hardware_settings
settings = read_hardware_settings(Path("/data"))
print("|".join([str(settings[key]) for key in ("tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")] + [",".join(settings.get("inference_gpu_uuids", []))]))
' 2>/dev/null)" || fail "Could not read validated hardware settings from the running backend."
IFS='|' read -r HARDWARE_TUNING HARDWARE_MODE HARDWARE_THREADS HARDWARE_GPU_LAYERS HARDWARE_CONTEXT HARDWARE_PARALLEL HARDWARE_GPU_UUIDS <<< "$HARDWARE_SETTINGS"
[[ "$HARDWARE_THREADS" =~ ^[0-9]+$ && "$HARDWARE_GPU_LAYERS" =~ ^[0-9]+$ && "$HARDWARE_CONTEXT" =~ ^[0-9]+$ && "$HARDWARE_PARALLEL" =~ ^[1-4]$ ]] || fail "Saved hardware settings are invalid."
SELECTED_GPU_UUIDS=()
if [[ -n "${HARDWARE_GPU_UUIDS:-}" ]]; then IFS=',' read -r -a SELECTED_GPU_UUIDS <<< "$HARDWARE_GPU_UUIDS"; fi
if [[ "$HARDWARE_MODE" == "cuda" ]]; then
  [[ "${#SELECTED_GPU_UUIDS[@]}" -gt 0 ]] || fail "CUDA mode requires at least one selected GPU."
  command -v nvidia-smi >/dev/null 2>&1 || fail "nvidia-smi is unavailable; no inference container was changed."
  HOST_GPU_ROWS="$(nvidia-smi --query-gpu=uuid,name,memory.total --format=csv,noheader,nounits)" || fail "Could not enumerate host GPUs."
  for uuid in "${SELECTED_GPU_UUIDS[@]}"; do
    [[ "$uuid" =~ ^GPU-[A-Za-z0-9-]+$ ]] || fail "Invalid selected GPU UUID."
    grep -Fq "$uuid," <<< "$HOST_GPU_ROWS" || fail "Selected GPU $uuid is not available on the host. Refresh detection and save a new selection."
  done
fi
mkdir -p runtime

# Override the Compose command with fully explicit, validated values. This
# avoids a stale .env/Compose interpolation value silently keeping llama.cpp
# at its default 4096-token context after the dashboard reports Apply success.
write_inference_override() {
  python3 - "$@" <<'PY'
import json, os, pathlib, sys, tempfile
mode, context, threads, layers, parallel, model, *uuids = sys.argv[1:]
lines = [
    "services:", "  llama:", "    environment:",
    "      NVIDIA_VISIBLE_DEVICES: " + json.dumps(",".join(uuids) if mode == "cuda" else "void"),
    "      NVIDIA_DRIVER_CAPABILITIES: " + json.dumps("compute,utility"),
    "    command:",
]
command = [
    "--jinja", "--model", "/models/" + model, "--host", "0.0.0.0",
    "--port", "8080", "--ctx-size", context, "--threads", threads,
    "--parallel", parallel, "--n-gpu-layers", layers,
]
lines += ["      - " + json.dumps(value) for value in command]
if mode == "cuda":
    lines += ["    deploy:", "      resources:", "        reservations:", "          devices:",
              "            - driver: nvidia", "              device_ids:"]
    lines += ["                - " + json.dumps(uuid) for uuid in uuids]
    lines += ["              capabilities: [gpu]"]
target = pathlib.Path("runtime/inference.override.yml")
target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
fd, temporary = tempfile.mkstemp(prefix=".inference.override.", suffix=".tmp", dir=target.parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write("\\n".join(lines) + "\\n")
        output.flush()
        os.fsync(output.fileno())
    os.chmod(temporary, 0o600)
    os.replace(temporary, target)
    directory_fd = os.open(target.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
finally:
    try:
        os.unlink(temporary)
    except FileNotFoundError:
        pass
PY
}


SELECTED_MODEL="$(docker compose exec -T backend python -c '
from webapp import current_model_selection
from model_manager import validate_repo_path
value = current_model_selection()
print(validate_repo_path(value) if value else "")
')" || fail "Could not read the dashboard model selection; see the backend Python error above."
MODEL_FILE="$SELECTED_MODEL"
if [[ -z "$MODEL_FILE" ]]; then
  MODEL_FILE="$(read_env MODEL_FILE)"
fi

# Remember the model actually running before applying the newly selected one.
# The dashboard selection may already have changed while the old container is
# still serving traffic; rollback must restore that old model, not the new pick.
PREVIOUS_MODEL_FILE=""
PREVIOUS_CONTAINER_CMD="$(docker inspect --format '{{json .Config.Cmd}}' localcast-ai-llama 2>/dev/null || true)"
if [[ -n "$PREVIOUS_CONTAINER_CMD" ]]; then
  PREVIOUS_MODEL_FILE="$(python3 -c '
import json, sys
try:
    command = json.loads(sys.argv[1])
    index = command.index("--model")
    value = command[index + 1]
    prefix = "/models/"
    print(value[len(prefix):] if value.startswith(prefix) else "")
except (ValueError, IndexError, TypeError, json.JSONDecodeError):
    print("")
' "$PREVIOUS_CONTAINER_CMD")"
fi
if [[ -z "$PREVIOUS_MODEL_FILE" ]]; then
  PREVIOUS_MODEL_FILE="$(read_env MODEL_FILE)"
fi
if [[ -z "$MODEL_FILE" ]]; then
  LEGACY="$(read_env LLAMA_MODEL)"
  [[ "$LEGACY" == *.gguf && "$LEGACY" != */* && "$LEGACY" != *".."* ]] && MODEL_FILE="$LEGACY"
fi
[[ -n "$MODEL_FILE" ]] || fail "Select a model in the dashboard before applying inference settings."
docker compose exec -T backend python -c '
import sys
from pathlib import Path
from model_manager import validate_repo_path
relative = validate_repo_path(sys.argv[1])
root = Path("/models").resolve()
path = (root / relative).resolve(strict=True)
if not path.is_relative_to(root) or not path.is_file():
    raise SystemExit("Selected model is not a regular file in the models volume.")
with path.open("rb") as model:
    if model.read(4) != b"GGUF":
        raise SystemExit("Selected model does not have a GGUF signature.")
from model_manager import inspect_gguf_file
metadata = inspect_gguf_file(path)
limit = metadata.get("context_length")
if isinstance(limit, int) and int(sys.argv[2]) > limit:
    raise SystemExit(f"Configured context {sys.argv[2]} exceeds model limit {limit}.")
' "$MODEL_FILE" "$HARDWARE_CONTEXT" >/dev/null || fail "Selected model is missing, invalid or incompatible with the configured context; llama.cpp was not restarted."

write_inference_override "$HARDWARE_MODE" "$HARDWARE_CONTEXT" "$HARDWARE_THREADS" "$HARDWARE_GPU_LAYERS" "$HARDWARE_PARALLEL" "$MODEL_FILE" "${SELECTED_GPU_UUIDS[@]}"

# Only opt into the generated override after it exists. Earlier backend
# reads intentionally use the base Compose file so a first-time apply works.
export COMPOSE_FILE="docker-compose.yml:runtime/inference.override.yml"

PREVIOUS_SETTINGS="$(docker compose exec -T backend python -c '
from pathlib import Path
from hardware_detection import read_applied_hardware_settings
settings = read_applied_hardware_settings(Path("/data"))
print("|".join([str(settings[key]) for key in ("tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel")] + [",".join(settings.get("inference_gpu_uuids", []))]) if settings else "")
' 2>/dev/null)" || fail "Could not read the last known-good inference settings."
if [[ -n "$PREVIOUS_SETTINGS" ]]; then
  IFS='|' read -r PREVIOUS_TUNING PREVIOUS_MODE PREVIOUS_THREADS PREVIOUS_GPU_LAYERS PREVIOUS_CONTEXT PREVIOUS_PARALLEL PREVIOUS_GPU_UUIDS <<< "$PREVIOUS_SETTINGS"
else
  PREVIOUS_THREADS="$(read_env LLAMA_THREADS)"; PREVIOUS_THREADS="${PREVIOUS_THREADS:-8}"
  PREVIOUS_GPU_LAYERS=0
  PREVIOUS_CONTEXT="$(read_env LLAMA_CONTEXT_SIZE)"; PREVIOUS_CONTEXT="${PREVIOUS_CONTEXT:-4096}"
  PREVIOUS_PARALLEL="$(read_env LLAMA_PARALLEL)"; PREVIOUS_PARALLEL="${PREVIOUS_PARALLEL:-1}"
  PREVIOUS_TUNING=manual
  PREVIOUS_MODE=cpu
  PREVIOUS_GPU_UUIDS=""
fi

wait_for_llama_health() {
  local attempt status
  for attempt in $(seq 1 150); do
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' localcast-ai-llama 2>/dev/null || true)"
    [[ "$status" == "healthy" ]] && return 0
    [[ "$status" == "unhealthy" || "$status" == "exited" || "$status" == "dead" ]] && return 1
    sleep 2
  done
  return 1
}

rollback_inference() {
  local reason="$1"
  info "Requested inference settings did not become healthy: $reason"
  info "Restoring the last known-good llama.cpp configuration."
  export LLAMA_THREADS="$PREVIOUS_THREADS" LLAMA_GPU_LAYERS="$PREVIOUS_GPU_LAYERS" LLAMA_CONTEXT_SIZE="$PREVIOUS_CONTEXT" LLAMA_PARALLEL="$PREVIOUS_PARALLEL"
  RESTORE_GPU_UUIDS=()
  if [[ -n "${PREVIOUS_GPU_UUIDS:-}" ]]; then IFS=',' read -r -a RESTORE_GPU_UUIDS <<< "$PREVIOUS_GPU_UUIDS"; fi
  if [[ -z "$PREVIOUS_MODEL_FILE" ]]; then
    fail "Cannot safely roll back because the previous llama.cpp model could not be identified. The new applied-settings marker was not committed."
  fi
  docker compose exec -T backend python -c '
import sys
from pathlib import Path
from model_manager import validate_repo_path
relative = validate_repo_path(sys.argv[1])
root = Path("/models").resolve()
path = (root / relative).resolve(strict=True)
if not path.is_relative_to(root) or not path.is_file():
    raise SystemExit("Previous model is no longer available in the models volume.")
with path.open("rb") as model:
    if model.read(4) != b"GGUF":
        raise SystemExit("Previous model is not a valid GGUF file.")
' "$PREVIOUS_MODEL_FILE" >/dev/null || fail "Cannot safely restore the previous model; the previous llama.cpp model is missing or invalid."
  write_inference_override "$PREVIOUS_MODE" "$PREVIOUS_CONTEXT" "$PREVIOUS_THREADS" "$PREVIOUS_GPU_LAYERS" "$PREVIOUS_PARALLEL" "$PREVIOUS_MODEL_FILE" "${RESTORE_GPU_UUIDS[@]}"
  if ! docker compose exec -T backend python -c '
import sys
from pathlib import Path
from hardware_detection import save_hardware_settings
save_hardware_settings(Path("/data"), {
    "tuning_mode": sys.argv[1], "backend_mode": sys.argv[2], "cpu_threads": int(sys.argv[3]),
    "gpu_layers": int(sys.argv[4]), "context_size": int(sys.argv[5]), "parallel": int(sys.argv[6]), "inference_gpu_uuids": sys.argv[7].split(",") if sys.argv[7] else [],
})
' "$PREVIOUS_TUNING" "$PREVIOUS_MODE" "$PREVIOUS_THREADS" "$PREVIOUS_GPU_LAYERS" "$PREVIOUS_CONTEXT" "$PREVIOUS_PARALLEL" "$PREVIOUS_GPU_UUIDS"; then
    fail "Could not restore the previous desired configuration. The existing model and data volumes remain untouched."
  fi
  if ! docker compose --profile inference up -d --no-deps --force-recreate llama; then
    fail "The new configuration failed and llama.cpp could not be recreated with the previous settings. Backend and persistent volumes remain untouched."
  fi
  if ! wait_for_llama_health; then
    fail "The new configuration failed and the previous llama.cpp configuration did not become healthy. Backend and persistent volumes remain untouched."
  fi
  docker compose exec -T backend python -c '
import sys
from pathlib import Path
from hardware_detection import mark_hardware_applied
mark_hardware_applied(Path("/data"), {
    "tuning_mode": sys.argv[1], "backend_mode": sys.argv[2], "cpu_threads": int(sys.argv[3]),
    "gpu_layers": int(sys.argv[4]), "context_size": int(sys.argv[5]), "parallel": int(sys.argv[6]),
    "inference_gpu_uuids": sys.argv[7].split(",") if len(sys.argv) > 7 and sys.argv[7] else [],
})
' "$PREVIOUS_TUNING" "$PREVIOUS_MODE" "$PREVIOUS_THREADS" "$PREVIOUS_GPU_LAYERS" "$PREVIOUS_CONTEXT" "$PREVIOUS_PARALLEL" "$PREVIOUS_GPU_UUIDS" || fail "Previous llama.cpp settings are running but their applied marker could not be saved."
  fail "New settings were rejected. The last known-good inference configuration was restored."
}

export MODEL_FILE
export LLAMA_THREADS="$HARDWARE_THREADS"
export LLAMA_GPU_LAYERS="$HARDWARE_GPU_LAYERS"
export LLAMA_CONTEXT_SIZE="$HARDWARE_CONTEXT"
export LLAMA_PARALLEL="$HARDWARE_PARALLEL"

info "Applying inference settings: mode=$HARDWARE_MODE threads=$LLAMA_THREADS GPU-layers=$LLAMA_GPU_LAYERS context=$LLAMA_CONTEXT_SIZE"
info "Recreating only the llama.cpp service. Backend and persistent volumes remain untouched."
docker compose config --quiet
if ! docker compose --profile inference up -d --no-deps --force-recreate llama; then
  rollback_inference "Compose could not recreate the inference container."
fi
if ! wait_for_llama_health; then
  rollback_inference "llama.cpp did not report healthy within the startup window."
fi

docker compose exec -T backend python -c '
import sys
from pathlib import Path
from hardware_detection import mark_hardware_applied
mark_hardware_applied(Path("/data"), {
    "tuning_mode": sys.argv[1], "backend_mode": sys.argv[2], "cpu_threads": int(sys.argv[3]),
    "gpu_layers": int(sys.argv[4]), "context_size": int(sys.argv[5]), "parallel": int(sys.argv[6]),
    "inference_gpu_uuids": sys.argv[7].split(",") if sys.argv[7] else [],
})
' "$HARDWARE_TUNING" "$HARDWARE_MODE" "$LLAMA_THREADS" "$LLAMA_GPU_LAYERS" "$LLAMA_CONTEXT_SIZE" "$LLAMA_PARALLEL" "$HARDWARE_GPU_UUIDS" || fail "llama.cpp is healthy but the applied-settings marker could not be saved."

info "Inference settings applied. Only the llama.cpp container was recreated. Only the selected GPU UUIDs were exposed to it."
