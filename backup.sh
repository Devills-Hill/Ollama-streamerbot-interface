#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${1:-$ROOT_DIR/backups/$STAMP}"

if ! docker compose ps --status running --services | grep -qx backend; then
  echo "The backend container must be running before a backup can be taken." >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
echo "Backing up the nr5-data volume..."
docker compose exec -T backend python -c 'import sys,tarfile; archive=tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); archive.add("/data", arcname="."); archive.close()' > "$BACKUP_DIR/data.tar.gz"
chmod 600 "$BACKUP_DIR/data.tar.gz"

echo "Backing up the nr5-models volume..."
docker compose exec -T backend python -c 'import sys,tarfile; archive=tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); archive.add("/models", arcname="."); archive.close()' > "$BACKUP_DIR/models.tar.gz"
chmod 600 "$BACKUP_DIR/models.tar.gz"

if [[ -f "$ROOT_DIR/.env" ]]; then
  install -m 600 "$ROOT_DIR/.env" "$BACKUP_DIR/.env"
fi

echo "Backup complete: $BACKUP_DIR"
echo "Keep this directory private: it contains the web token, settings, viewer notes, audit data and .env secrets."
