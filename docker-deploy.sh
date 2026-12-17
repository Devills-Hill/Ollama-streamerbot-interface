#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

fail() { printf '[ERROR] %s\n' "$*" >&2; exit 1; }
info() { printf '[INFO] %s\n' "$*"; }

STATE_FILE="$ROOT_DIR/.nr5-deploy-state"
BACKEND_CONTAINER="localcast-ai-web"
LEGACY_BACKEND_CONTAINER="saint-nr5-web"
PREVIOUS_BACKEND_CONTAINER=""

read_state_value() {
  local key="$1"
  [[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] || return 1
  awk -F= -v key="$key" '$1 == key { sub(/^[^=]*=/, ""); print; exit }' "$STATE_FILE"
}

write_deploy_state() {
  local status="$1" temporary
  [[ ! -L "$STATE_FILE" ]] || fail "Deployment recovery state must not be a symbolic link."
  temporary="$(mktemp "${STATE_FILE}.XXXXXX")"
  umask 077
  {
    printf 'schema_version=1\n'
    printf 'status=%s\n' "$status"
    printf 'candidate_image=%s\n' "$CANDIDATE_IMAGE"
    printf 'rollback_image=%s\n' "$ROLLBACK_IMAGE"
    printf 'previous_app_version=%s\n' "$PREVIOUS_APP_VERSION"
    printf 'previous_app_branch=%s\n' "$PREVIOUS_APP_BRANCH"
    printf 'previous_app_commit=%s\n' "$PREVIOUS_APP_COMMIT"
    printf 'checkpoint=%s\n' "$CHECKPOINT"
    printf 'started_at=%s\n' "$STAMP"
    printf 'updated_at=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "$temporary"
  chmod 600 "$temporary"
  mv -f "$temporary" "$STATE_FILE"
}

wait_for_backend_health() {
  local attempt status
  for attempt in {1..60}; do
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$BACKEND_CONTAINER" 2>/dev/null || true)"
    [[ "$status" == "healthy" ]] && return 0
    [[ "$status" == "unhealthy" || "$status" == "exited" || "$status" == "dead" ]] && return 1
    sleep 2
  done
  return 1
}

recover_incomplete_deployment() {
  [[ -f "$STATE_FILE" && ! -L "$STATE_FILE" ]] || fail "No safe deployment state file was found."
  [[ "$(read_state_value schema_version || true)" == "1" ]] || fail "Deployment state schema is unsupported."
  [[ "$(read_state_value status || true)" == "deploying" ]] || fail "No interrupted deployment is pending recovery."
  CANDIDATE_IMAGE="$(read_state_value candidate_image || true)"
  ROLLBACK_IMAGE="$(read_state_value rollback_image || true)"
  PREVIOUS_APP_VERSION="$(read_state_value previous_app_version || true)"
  PREVIOUS_APP_BRANCH="$(read_state_value previous_app_branch || true)"
  PREVIOUS_APP_COMMIT="$(read_state_value previous_app_commit || true)"
  CHECKPOINT="$(read_state_value checkpoint || true)"
  STAMP="$(read_state_value started_at || true)"
  [[ "$CANDIDATE_IMAGE" =~ ^ollama-streamerbot-interface-backend:release-[a-f0-9]{7,40}-[0-9]{8}T[0-9]{6}Z$ ]] || fail "Candidate image reference in deployment state is invalid."
  [[ "$ROLLBACK_IMAGE" =~ ^ollama-streamerbot-interface-backend:rollback-[0-9]{8}T[0-9]{6}Z$ ]] || fail "Rollback image reference in deployment state is invalid."
  docker image inspect "$ROLLBACK_IMAGE" >/dev/null 2>&1 || fail "The retained rollback image is missing; no container or volume was changed."
  command -v git >/dev/null 2>&1 || fail "Git is required for safe recovery."
  [[ "$(git branch --show-current)" == "main" ]] || fail "Run recovery from the stable main branch so the previous Compose configuration is used."
  [[ -f .env ]] || fail "Missing .env; recovery cannot continue."
  command -v docker >/dev/null 2>&1 || fail "Docker Engine is not installed."
  docker info >/dev/null 2>&1 || fail "Docker Engine is unavailable or the current user lacks permission."
  docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin is unavailable."
  export COMPOSE_PROJECT_NAME="ollama-streamerbot-interface"
  docker compose config --quiet
  PREVIOUS_BACKEND_CONTAINER="$BACKEND_CONTAINER"
  docker inspect "$PREVIOUS_BACKEND_CONTAINER" >/dev/null 2>&1 || PREVIOUS_BACKEND_CONTAINER="$LEGACY_BACKEND_CONTAINER"
  PREVIOUS_PROJECT="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
  PREVIOUS_SERVICE="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.service"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
  [[ "$PREVIOUS_PROJECT" == "$COMPOSE_PROJECT_NAME" && "$PREVIOUS_SERVICE" == "backend" ]] || fail "Expected Compose backend is unavailable; refusing to replace an unrelated container."
  local rollback_tag
  rollback_tag="${ROLLBACK_IMAGE##*:}"
  info "Recovering interrupted deployment by restoring ${ROLLBACK_IMAGE}..."
  APP_IMAGE_TAG="$rollback_tag" APP_VERSION="$PREVIOUS_APP_VERSION" APP_BRANCH="$PREVIOUS_APP_BRANCH" APP_COMMIT="$PREVIOUS_APP_COMMIT" \
    docker compose up -d --no-deps --no-build backend || fail "Rollback could not be started. The previous image remains retained as ${ROLLBACK_IMAGE}."
  wait_for_backend_health || fail "Rollback container did not become healthy. The previous image remains retained as ${ROLLBACK_IMAGE}."
  write_deploy_state rolled_back
  info "Recovery complete. Previous build ${PREVIOUS_APP_VERSION} is healthy again."
  info "Verified pre-update checkpoint: ${CHECKPOINT:-unknown}"
  info "llama.cpp and persistent volumes were not changed."
}

if [[ "${1:-}" == "--recover" ]]; then
  recover_incomplete_deployment
  exit 0
elif [[ "$#" -gt 0 ]]; then
  fail "Unsupported argument. Use no arguments to deploy or --recover to restore the previous backend."
fi

if [[ -f "$STATE_FILE" ]]; then
  [[ ! -L "$STATE_FILE" ]] || fail "Deployment recovery state must not be a symbolic link."
  PREVIOUS_SCHEMA="$(read_state_value schema_version || true)"
  PREVIOUS_STATE="$(read_state_value status || true)"
  [[ "$PREVIOUS_SCHEMA" == "1" && "$PREVIOUS_STATE" =~ ^(healthy|rolled_back)$ ]] || fail "An interrupted or invalid deployment state was detected. Inspect .nr5-deploy-state or run ./docker-deploy.sh --recover."
fi

# Production updates are deliberately pinned to the stable main branch.
command -v git >/dev/null 2>&1 || fail "Git is required to update this checkout."
[[ -d .git ]] || fail "Run this script from the Ollama-streamerbot-interface Git checkout."
BRANCH="$(git branch --show-current)"
[[ "$BRANCH" == "main" ]] || fail "Expected branch 'main'; current branch is '${BRANCH:-detached}'. Switch to main first."

if ! git diff --quiet || ! git diff --cached --quiet; then
  fail "Tracked changes are present. Commit or stash them before deploying; this script will not overwrite local work."
fi
info "Fetching the latest origin/main..."
git fetch --prune origin main

info "Release notes and compatibility information from fetched origin/main:"
git cat-file -e FETCH_HEAD:CHANGELOG.md 2>/dev/null || fail "The fetched main branch has no CHANGELOG.md; refusing to deploy without release/compatibility notes."
git show FETCH_HEAD:CHANGELOG.md | sed -n '1,180p'

# Preserve unrelated untracked files. Block only incoming tracked-path collisions.
mapfile -d '' -t UNTRACKED_PATHS < <(git ls-files --others --exclude-standard -z)
mapfile -d '' -t INCOMING_PATHS < <(git diff --diff-filter=ACMRT --name-only -z HEAD FETCH_HEAD)
for incoming in "${INCOMING_PATHS[@]}"; do
  for local_path in "${UNTRACKED_PATHS[@]}"; do
    if [[ "$local_path" == "$incoming" || "$local_path" == "$incoming/"* || "$incoming" == "$local_path/"* ]]; then
      fail "Incoming Git path '$incoming' conflicts with untracked local path '$local_path'. Move that path safely; no local files were deleted."
    fi
  done
done

info "Fast-forwarding the main checkout (unrelated untracked files are preserved)..."
git merge --ff-only FETCH_HEAD

[[ -f .env ]] || fail "Missing .env. Create it from .env.example and configure the inference GPU first."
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

# Detect missing credential helpers before touching the running deployment.
python3 - <<'PY' || fail "Docker credential configuration references a missing helper. Repair ~/.docker/config.json; the running deployment has not been changed."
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
missing = sorted(helper for helper in helpers if shutil.which("docker-credential-" + helper) is None)
if missing:
    for helper in missing:
        print(f"[ERROR] Missing Docker credential helper: docker-credential-{helper}")
    raise SystemExit(1)
PY

export COMPOSE_PROJECT_NAME="ollama-streamerbot-interface"
APP_VERSION="$(tr -d '[:space:]' < VERSION 2>/dev/null || printf 'unknown')"
APP_BRANCH="$(git branch --show-current 2>/dev/null || printf 'unknown')"
APP_COMMIT="$(git rev-parse HEAD 2>/dev/null || printf 'unknown')"
export APP_VERSION APP_BRANCH APP_COMMIT

read_env() {
  local key="$1" value
  value="$(sed -n "s/^${key}=//p" .env | tail -n 1)"
  value="${value%\"}"; value="${value#\"}"
  printf '%s' "$value"
}

WEB_PORT="$(read_env WEB_PORT)"
WEB_PORT="${WEB_PORT:-8000}"
[[ "$WEB_PORT" =~ ^[0-9]+$ ]] && (( WEB_PORT >= 1 && WEB_PORT <= 65535 )) || fail "WEB_PORT must be a TCP port from 1 to 65535."

info "Validating the candidate Compose configuration..."
docker compose config --quiet

LISTENERS="$(ss -H -ltnp "sport = :${WEB_PORT}" 2>/dev/null || true)"
if [[ -n "$LISTENERS" ]]; then
  PUBLISHED_BACKEND="$(docker ps --filter "publish=${WEB_PORT}" --format '{{.Names}}' | grep -E '^(localcast-ai-web|saint-nr5-web)
  [[ -n "$PUBLISHED_BACKEND" ]] || {
    printf '%s\n' "$LISTENERS" >&2
    fail "Host port ${WEB_PORT} is occupied by a process outside this Compose backend. Nothing was stopped."
  }
fi

# Refuse to replace an unrelated container that happens to use our fixed name.
PREVIOUS_BACKEND_CONTAINER="$BACKEND_CONTAINER"
docker inspect "$PREVIOUS_BACKEND_CONTAINER" >/dev/null 2>&1 || PREVIOUS_BACKEND_CONTAINER="$LEGACY_BACKEND_CONTAINER"
docker inspect "$PREVIOUS_BACKEND_CONTAINER" >/dev/null 2>&1 || fail "No existing backend container was found. Use docker-up.sh for a first installation."
PREVIOUS_PROJECT="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
PREVIOUS_SERVICE="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.service"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
[[ "$PREVIOUS_PROJECT" == "$COMPOSE_PROJECT_NAME" && "$PREVIOUS_SERVICE" == "backend" ]] || fail "The existing backend container is not the expected Compose backend; refusing to replace it."

PREVIOUS_IMAGE_ID="$(docker inspect --format '{{.Image}}' "$PREVIOUS_BACKEND_CONTAINER")"
[[ "$PREVIOUS_IMAGE_ID" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "Could not identify the currently running backend image."
PREVIOUS_APP_VERSION="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_VERSION=//p' | tail -n 1)"
PREVIOUS_APP_BRANCH="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_BRANCH=//p' | tail -n 1)"
PREVIOUS_APP_COMMIT="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_COMMIT=//p' | tail -n 1)"
PREVIOUS_APP_VERSION="${PREVIOUS_APP_VERSION:-unknown}"
PREVIOUS_APP_BRANCH="${PREVIOUS_APP_BRANCH:-unknown}"
PREVIOUS_APP_COMMIT="${PREVIOUS_APP_COMMIT:-unknown}"

IMAGE_NAME="ollama-streamerbot-interface-backend"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
CANDIDATE_TAG="release-${APP_COMMIT:0:12}-${STAMP}"
ROLLBACK_TAG="rollback-${STAMP}"
ROLLBACK_IMAGE="${IMAGE_NAME}:${ROLLBACK_TAG}"
CANDIDATE_IMAGE="${IMAGE_NAME}:${CANDIDATE_TAG}"

info "Preserving the currently running backend image as ${ROLLBACK_IMAGE}..."
docker image tag "$PREVIOUS_IMAGE_ID" "$ROLLBACK_IMAGE"

info "Building candidate backend image ${IMAGE_NAME}:${CANDIDATE_TAG} while production remains online..."
APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose build --pull backend

info "Creating and verifying a pre-update application-data checkpoint..."
CHECKPOINT="$(APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose run --rm --no-deps -T backend python -c 'from pathlib import Path; from update_manager import create_pre_update_checkpoint; print(create_pre_update_checkpoint(Path("/data"))["filename"])')" || fail "Pre-update checkpoint failed. The running backend has not been replaced."
[[ -n "$CHECKPOINT" ]] || fail "Pre-update checkpoint returned no verified archive name."
write_deploy_state deploying



rollback_backend() {
  info "Candidate backend did not become healthy. Restoring the previous backend image..."
  APP_IMAGE_TAG="$ROLLBACK_TAG" APP_VERSION="$PREVIOUS_APP_VERSION" APP_BRANCH="$PREVIOUS_APP_BRANCH" APP_COMMIT="$PREVIOUS_APP_COMMIT" \
    docker compose up -d --no-deps --no-build backend || fail "Automatic backend rollback could not be started. Previous image remains available as ${ROLLBACK_IMAGE}; volumes were not changed."
  wait_for_backend_health || fail "Previous backend image was restored but did not become healthy. Previous image remains available as ${ROLLBACK_IMAGE}; volumes were not changed."
  write_deploy_state rolled_back
  info "Previous backend is healthy again. The verified checkpoint is ${CHECKPOINT}."
  fail "Update was rolled back; the running llama.cpp container and persistent volumes were not changed."
}

info "Replacing only the backend service with the staged candidate..."
if ! APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose up -d --no-deps --no-build backend; then
  rollback_backend
fi
if ! wait_for_backend_health; then
  rollback_backend
fi

write_deploy_state healthy
info "Backend update is healthy."
info "Installed build: ${APP_VERSION} · ${APP_BRANCH} · ${APP_COMMIT}"
info "Verified pre-update checkpoint: ${CHECKPOINT}"
info "Previous backend image retained for rollback: ${ROLLBACK_IMAGE}"
info "The llama.cpp service was not pulled, stopped or recreated."
info "Persistent nr5-data and nr5-models volumes were not removed or recreated."
 || true)"
  [[ -n "$PUBLISHED_BACKEND" ]] || {
    printf '%s\n' "$LISTENERS" >&2
    fail "Host port ${WEB_PORT} is occupied by a process outside this Compose backend. Nothing was stopped."
  }
fi

# Refuse to replace an unrelated container that happens to use our fixed name.
PREVIOUS_BACKEND_CONTAINER="$BACKEND_CONTAINER"
docker inspect "$PREVIOUS_BACKEND_CONTAINER" >/dev/null 2>&1 || PREVIOUS_BACKEND_CONTAINER="$LEGACY_BACKEND_CONTAINER"
docker inspect "$PREVIOUS_BACKEND_CONTAINER" >/dev/null 2>&1 || fail "No existing backend container was found. Use docker-up.sh for a first installation."
PREVIOUS_PROJECT="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
PREVIOUS_SERVICE="$(docker inspect --format '{{index .Config.Labels "com.docker.compose.service"}}' "$PREVIOUS_BACKEND_CONTAINER" 2>/dev/null || true)"
[[ "$PREVIOUS_PROJECT" == "$COMPOSE_PROJECT_NAME" && "$PREVIOUS_SERVICE" == "backend" ]] || fail "The existing backend container is not the expected Compose backend; refusing to replace it."

PREVIOUS_IMAGE_ID="$(docker inspect --format '{{.Image}}' "$PREVIOUS_BACKEND_CONTAINER")"
[[ "$PREVIOUS_IMAGE_ID" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "Could not identify the currently running backend image."
PREVIOUS_APP_VERSION="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_VERSION=//p' | tail -n 1)"
PREVIOUS_APP_BRANCH="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_BRANCH=//p' | tail -n 1)"
PREVIOUS_APP_COMMIT="$(docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$PREVIOUS_BACKEND_CONTAINER" | sed -n 's/^APP_COMMIT=//p' | tail -n 1)"
PREVIOUS_APP_VERSION="${PREVIOUS_APP_VERSION:-unknown}"
PREVIOUS_APP_BRANCH="${PREVIOUS_APP_BRANCH:-unknown}"
PREVIOUS_APP_COMMIT="${PREVIOUS_APP_COMMIT:-unknown}"

IMAGE_NAME="ollama-streamerbot-interface-backend"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
CANDIDATE_TAG="release-${APP_COMMIT:0:12}-${STAMP}"
ROLLBACK_TAG="rollback-${STAMP}"
ROLLBACK_IMAGE="${IMAGE_NAME}:${ROLLBACK_TAG}"
CANDIDATE_IMAGE="${IMAGE_NAME}:${CANDIDATE_TAG}"

info "Preserving the currently running backend image as ${ROLLBACK_IMAGE}..."
docker image tag "$PREVIOUS_IMAGE_ID" "$ROLLBACK_IMAGE"

info "Building candidate backend image ${IMAGE_NAME}:${CANDIDATE_TAG} while production remains online..."
APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose build --pull backend

info "Creating and verifying a pre-update application-data checkpoint..."
CHECKPOINT="$(APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose run --rm --no-deps -T backend python -c 'from pathlib import Path; from update_manager import create_pre_update_checkpoint; print(create_pre_update_checkpoint(Path("/data"))["filename"])')" || fail "Pre-update checkpoint failed. The running backend has not been replaced."
[[ -n "$CHECKPOINT" ]] || fail "Pre-update checkpoint returned no verified archive name."
write_deploy_state deploying



rollback_backend() {
  info "Candidate backend did not become healthy. Restoring the previous backend image..."
  APP_IMAGE_TAG="$ROLLBACK_TAG" APP_VERSION="$PREVIOUS_APP_VERSION" APP_BRANCH="$PREVIOUS_APP_BRANCH" APP_COMMIT="$PREVIOUS_APP_COMMIT" \
    docker compose up -d --no-deps --no-build backend || fail "Automatic backend rollback could not be started. Previous image remains available as ${ROLLBACK_IMAGE}; volumes were not changed."
  wait_for_backend_health || fail "Previous backend image was restored but did not become healthy. Previous image remains available as ${ROLLBACK_IMAGE}; volumes were not changed."
  write_deploy_state rolled_back
  info "Previous backend is healthy again. The verified checkpoint is ${CHECKPOINT}."
  fail "Update was rolled back; the running llama.cpp container and persistent volumes were not changed."
}

info "Replacing only the backend service with the staged candidate..."
if ! APP_IMAGE_TAG="$CANDIDATE_TAG" docker compose up -d --no-deps --no-build backend; then
  rollback_backend
fi
if ! wait_for_backend_health; then
  rollback_backend
fi

write_deploy_state healthy
info "Backend update is healthy."
info "Installed build: ${APP_VERSION} · ${APP_BRANCH} · ${APP_COMMIT}"
info "Verified pre-update checkpoint: ${CHECKPOINT}"
info "Previous backend image retained for rollback: ${ROLLBACK_IMAGE}"
info "The llama.cpp service was not pulled, stopped or recreated."
info "Persistent nr5-data and nr5-models volumes were not removed or recreated."
