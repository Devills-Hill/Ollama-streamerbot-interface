#!/usr/bin/env bash
# Run all tests in three balanced batches inside an isolated backend-image container.
# Production containers, volumes and model files are never mounted or restarted.
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${TEST_IMAGE:-ollama-streamerbot-interface-backend}"
RESULTS_DIR="${TEST_RESULTS_DIR:-$ROOT/test-results}"

if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker is required to run the isolated test suite." >&2
    exit 127
fi

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "ERROR: Docker image '$IMAGE' was not found." >&2
    echo "Build it first with: docker build -t $IMAGE ." >&2
    exit 1
fi

mkdir -p "$RESULTS_DIR"
RESULTS_DIR="$(cd -- "$RESULTS_DIR" && pwd)"

echo "Running the complete unittest suite in three balanced batches."
echo "Image: $IMAGE"
echo "Detailed logs: $RESULTS_DIR"
echo "Source is read-only; networking and production volumes are disabled."

docker run --rm \
    --network none \
    --read-only \
    --user "$(id -u):$(id -g)" \
    --tmpfs /tmp:rw,nosuid,nodev,size=512m \
    --mount "type=bind,src=$ROOT,dst=/src,readonly" \
    --mount "type=bind,src=$RESULTS_DIR,dst=/test-results" \
    --workdir /src \
    --env PYTHONDONTWRITEBYTECODE=1 \
    --env APP_DATA_DIR=/tmp/nr5-test-data \
    --env TEST_RESULTS_DIR=/test-results \
    --entrypoint sh \
    "$IMAGE" \
    -c 'mkdir -p "$APP_DATA_DIR" && exec python scripts/run_test_batches.py'
