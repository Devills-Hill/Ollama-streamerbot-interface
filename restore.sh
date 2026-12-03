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

if [[ -f "$BACKUP_DIR/.env" ]]; then
  install -m 600 "$BACKUP_DIR/.env" "$ROOT_DIR/.env"
  echo "Restored .env (GPU UUID, model filename and service secrets)."
fi

if [[ ! -f "$ROOT_DIR/.env" ]]; then
  echo "No .env is available; restore it from the backup or create one from .env.example first." >&2
  exit 1
fi

docker compose config --quiet

# Validate both compressed tar streams and every member's extraction path before
# stopping services or deleting the existing named-volume contents.
echo "Validating backup archives before touching the current deployment..."
docker compose run --rm -i -T --no-deps backend python -c 'import sys,tarfile; from collections import deque; archive=tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz"); deque((tarfile.data_filter(member,"/data") for member in archive),maxlen=0); archive.close()' < "$BACKUP_DIR/data.tar.gz"
docker compose run --rm -i -T --no-deps backend python -c 'import sys,tarfile; from collections import deque; archive=tarfile.open(fileobj=sys.stdin.buffer,mode="r|gz"); deque((tarfile.data_filter(member,"/models") for member in archive),maxlen=0); archive.close()' < "$BACKUP_DIR/models.tar.gz"

echo "Stopping the current deployment..."
docker compose down

echo "Restoring the nr5-data and nr5-models named volumes..."
docker compose run --rm -i -T --no-deps backend python -c 'import os,shutil,sys,tarfile; root="/data"; [shutil.rmtree(os.path.join(root,n)) if os.path.isdir(os.path.join(root,n)) and not os.path.islink(os.path.join(root,n)) else os.unlink(os.path.join(root,n)) for n in os.listdir(root)]; archive=tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz"); archive.extractall(root, filter="data"); archive.close()' < "$BACKUP_DIR/data.tar.gz"
docker compose run --rm -i -T --no-deps backend python -c 'import os,shutil,sys,tarfile; root="/models"; [shutil.rmtree(os.path.join(root,n)) if os.path.isdir(os.path.join(root,n)) and not os.path.islink(os.path.join(root,n)) else os.unlink(os.path.join(root,n)) for n in os.listdir(root)]; archive=tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz"); archive.extractall(root, filter="data"); archive.close()' < "$BACKUP_DIR/models.tar.gz"

echo "Starting the restored deployment..."
bash docker-up.sh
echo "Restore complete. Check: docker compose ps && docker compose logs backend"
