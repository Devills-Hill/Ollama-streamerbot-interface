#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\n' "$*"; }

# This deployment is deliberately pinned to the project's develop branch.
command -v git >/dev/null 2>&1 || fail "Git is required to update this checkout."
[[ -d .git ]] || fail "Run this script from the Ollama-streamerbot-interface Git checkout."
BRANCH="$(git branch --show-current)"
[[ "$BRANCH" == "develop" ]] || fail "Expected branch 'develop'; current branch is '${BRANCH:-detached}'. Switch to develop first."

if ! git diff --quiet || ! git diff --cached --quiet; then
  fail "Tracked changes are present. Commit or stash them before deploying; this script will not overwrite local work."
fi
info "Fetching the latest origin/develop..."
git fetch --prune origin develop

# Preserve unrelated untracked files. Block only when an incoming tracked path
# would collide with an untracked file/directory (including parent/child paths).
mapfile -d '' -t UNTRACKED_PATHS < <(git ls-files --others --exclude-standard -z)
mapfile -d '' -t INCOMING_PATHS < <(git diff --diff-filter=ACMRT --name-only -z HEAD FETCH_HEAD)
for incoming in "${INCOMING_PATHS[@]}"; do
  for local_path in "${UNTRACKED_PATHS[@]}"; do
    if [[ "$local_path" == "$incoming" || "$local_path" == "$incoming/"* || "$incoming" == "$local_path/"* ]]; then
      fail "Incoming Git path '$incoming' conflicts with your untracked local path '$local_path'. Move that specific path safely, then rerun; no local files were deleted."
    fi
  done
done

info "Fast-forwarding the develop checkout (unrelated untracked files are preserved)..."
git merge --ff-only FETCH_HEAD

[[ -f .env ]] || fail "Missing .env. Create it from .env.example and configure the RTX 2070 SUPER UUID first."
command -v docker >/dev/null 2>&1 || fail "Docker Engine is not installed."
command -v ss >/dev/null 2>&1 || fail "The ss command is required (install iproute2)."
docker info >/dev/null 2>&1 || fail "Docker Engine is unavailable or the current user lacks permission."
docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
COMPOSE_VERSION="$(docker compose version --short 2>/dev/null | sed -E 's/^[^0-9]*//')"
[[ "$COMPOSE_VERSION" =~ ^([0-9]+)\.([0-9]+) ]] || fail "Could not determine Docker Compose version."
COMPOSE_MAJOR="${BASH_REMATCH[1]}"
COMPOSE_MINOR="${BASH_REMATCH[2]}"
if (( COMPOSE_MAJOR < 2 || (COMPOSE_MAJOR == 2 && COMPOSE_MINOR < 20) )); then
  fail "Docker Compose v2.20.0 or newer is required (detected: $COMPOSE_VERSION)."
fi

# Docker Desktop may have been removed while its credential helper remains
# configured in ~/.docker/config.json. Detect missing helpers before stopping
# any running project containers or attempting registry pulls.
python3 - <<'PY' || fail "Docker credential configuration references a missing helper. Repair ~/.docker/config.json before deployment; no project containers have been stopped."
import json
import os
import shutil
from pathlib import Path

config_dir = Path(os.environ.get("DOCKER_CONFIG", Path.home() / ".docker"))
config_file = config_dir / "config.json"
if not config_file.exists():
    raise SystemExit(0)
try:
    config = json.loads(config_file.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as exc:
    print(f"[ERROR] Cannot read Docker client config {config_file}: {exc}")
    raise SystemExit(1)

helpers = set()
store = config.get("credsStore")
if isinstance(store, str) and store:
    helpers.add(store)
per_registry = config.get("credHelpers", {})
if isinstance(per_registry, dict):
    helpers.update(value for value in per_registry.values() if isinstance(value, str) and value)

missing = sorted(
    helper for helper in helpers
    if shutil.which("docker-credential-" + helper) is None
)
if missing:
    for helper in missing:
        print(f"[ERROR] Missing Docker credential helper: docker-credential-{helper}")
    print(f"[ERROR] Docker client config: {config_file}")
    print("[ERROR] Remove only the stale credsStore/credHelpers entry after backing up config.json; preserve auths and other settings.")
    raise SystemExit(1)
PY

# Keep the Compose project and named-volume identities stable regardless of
# the directory name or the shell's current working directory.
export COMPOSE_PROJECT_NAME="ollama-streamerbot-interface"

read_env() {
  local key="$1" value
  value="$(sed -n "s/^${key}=//p" .env | tail -n 1)"
  value="${value%\"}"; value="${value#\"}"
  printf '%s' "$value"
}

WEB_PORT="$(read_env WEB_PORT)"
WEB_PORT="${WEB_PORT:-8000}"
[[ "$WEB_PORT" =~ ^[0-9]+$ ]] && (( WEB_PORT >= 1 && WEB_PORT <= 65535 )) || fail "WEB_PORT must be a TCP port from 1 to 65535."

info "Validating the updated Compose configuration..."
docker compose config --quiet

# Detect unrelated host listeners before stopping the currently working stack.
# An existing saint-nr5-web container is expected and will be replaced below;
# Docker Desktop or another process must be stopped/reconfigured by its owner.
LISTENERS="$(ss -H -ltnp "sport = :${WEB_PORT}" 2>/dev/null || true)"
if [[ -n "$LISTENERS" ]]; then
  PUBLISHED_BACKEND="$(docker ps --filter "publish=${WEB_PORT}" --format '{{.Names}}' | grep -Fx 'saint-nr5-web' || true)"
  if [[ -z "$PUBLISHED_BACKEND" ]]; then
    printf '%s\n' "$LISTENERS" >&2
    fail "Host port ${WEB_PORT} is occupied by a process outside this Compose backend. Nothing was stopped. Free the port, then rerun this script."
  fi
fi

info "Stopping and removing containers in Compose project ${COMPOSE_PROJECT_NAME}..."
# Deliberately omit -v: application data and GGUF model volumes must survive.
docker compose down --remove-orphans

# Clean up only the two legacy fixed-name containers belonging to this app.
# Refuse to remove a same-name container running an unexpected image.
for name in saint-nr5-web saint-nr5-llama; do
  if docker inspect "$name" >/dev/null 2>&1; then
    image="$(docker inspect --format '{{.Config.Image}}' "$name")"
    case "$name:$image" in
      saint-nr5-web:ollama-streamerbot-interface-backend|saint-nr5-web:ollama-streamerbot-interface-backend:*)
        ;;
      saint-nr5-llama:ghcr.io/ggml-org/llama.cpp:server-cuda)
        ;;
      *)
        fail "Container name '$name' is still occupied by unexpected image '$image'; refusing to remove it."
        ;;
    esac
    info "Removing stale project container: $name"
    docker rm -f "$name" >/dev/null
  fi
done

info "Pulling the current llama.cpp server image..."
docker compose pull llama
info "Building the backend against the current base image..."
docker compose build --pull backend

info "Starting the updated deployment..."
bash "$ROOT_DIR/docker-up.sh"

info "Deployment command completed. Persistent nr5-data and nr5-models volumes were preserved."
