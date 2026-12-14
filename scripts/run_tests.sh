#!/usr/bin/env bash
# Run the complete unittest suite in the backend image without touching the
# running application, its Docker volumes, or its model files.
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="${TEST_IMAGE:-ollama-streamerbot-interface-backend}"

if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker is required to run the isolated test suite." >&2
    exit 127
fi

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    echo "ERROR: Docker image '$IMAGE' was not found." >&2
    echo "Build it first with: docker build -t $IMAGE ." >&2
    exit 1
fi

echo "Running the complete unittest suite using image: $IMAGE"
echo "Source is mounted read-only; networking and production volumes are disabled."

docker run --rm \
    --network none \
    --read-only \
    --tmpfs /tmp:rw,nosuid,nodev,size=512m \
    --mount "type=bind,src=$ROOT,dst=/src,readonly" \
    --workdir /src \
    --env PYTHONDONTWRITEBYTECODE=1 \
    --env APP_DATA_DIR=/tmp/nr5-test-data \
    --entrypoint sh \
    "$IMAGE" \
    -c 'mkdir -p "$APP_DATA_DIR" && exec python -m unittest discover -s tests -v'
