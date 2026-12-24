#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
if [[ $# -ne 1 ]]; then
  echo "Usage: bash restore.sh /path/to/backup-directory" >&2
  exit 2
fi
BACKUP_DIR="$(cd "$1" && pwd)"
[[ -f "$BACKUP_DIR/data.tar.gz" && -f "$BACKUP_DIR/models.tar.gz" ]] || {
  echo "Backup must contain data.tar.gz and models.tar.gz." >&2
  exit 1
}

# Stage the backup environment separately. Do not replace the live .env until
# both archives and the Compose configuration have passed validation.
STAGED_ENV=""
if [[ -f "$BACKUP_DIR/.env" ]]; then
  STAGED_ENV="$(mktemp "$ROOT_DIR/.restore-env.XXXXXX")"
  chmod 600 "$STAGED_ENV"
  cp "$BACKUP_DIR/.env" "$STAGED_ENV"
  COMPOSE_ENV_FILE="$STAGED_ENV"
else
  COMPOSE_ENV_FILE="$ROOT_DIR/.env"
fi
cleanup() {
  if [[ -n "$STAGED_ENV" ]]; then
    rm -f -- "$STAGED_ENV"
  fi
}
trap cleanup EXIT

if [[ ! -f "$COMPOSE_ENV_FILE" ]]; then
  echo "No .env is available; restore it from the backup or create one from .env.example first." >&2
  exit 1
fi

docker compose --env-file "$COMPOSE_ENV_FILE" config --quiet

# Validate both compressed tar streams and every member's extraction path before
# stopping services, replacing .env, or deleting named-volume contents.
echo "Validating backup archives before touching the current deployment..."
docker compose --env-file "$COMPOSE_ENV_FILE" run --rm -i -T --no-deps backend python -c 'import sys,tarfile; from collections import deque; archive=tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz"); deque((tarfile.data_filter(member,"/data") for member in archive),maxlen=0); archive.close()' < "$BACKUP_DIR/data.tar.gz"
docker compose --env-file "$COMPOSE_ENV_FILE" run --rm -i -T --no-deps backend python -c 'import sys,tarfile; from collections import deque; archive=tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz"); deque((tarfile.data_filter(member,"/models") for member in archive),maxlen=0); archive.close()' < "$BACKUP_DIR/models.tar.gz"

if [[ -n "$STAGED_ENV" ]]; then
  install -m 600 "$STAGED_ENV" "$ROOT_DIR/.env"
  echo "Restored .env (GPU UUID, model filename and service secrets)."
fi

echo "Stopping the current deployment..."
docker compose down

echo "Restoring the nr5-data and nr5-models named volumes..."
docker compose run --rm -i -T --no-deps backend python -c 'import os,shutil,sys,tarfile; root="/data"; [shutil.rmtree(os.path.join(root,n)) if os.path.isdir(os.path.join(root,n)) and not os.path.islink(os.path.join(root,n)) else os.unlink(os.path.join(root,n)) for n in os.listdir(root)]; archive=tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz"); archive.extractall(root, filter="data"); archive.close()' < "$BACKUP_DIR/data.tar.gz"
docker compose run --rm -i -T --no-deps backend python -c 'import os,shutil,sys,tarfile; root="/models"; [shutil.rmtree(os.path.join(root,n)) if os.path.isdir(os.path.join(root,n)) and not os.path.islink(os.path.join(root,n)) else os.unlink(os.path.join(root,n)) for n in os.listdir(root)]; archive=tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz"); archive.extractall(root, filter="data"); archive.close()' < "$BACKUP_DIR/models.tar.gz"

echo "Starting the restored deployment..."
bash docker-up.sh
echo "Restore complete. Check: docker compose ps && docker compose logs backend"
