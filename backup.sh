#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="${1:-$ROOT_DIR/backups/$STAMP}"
BACKUP_PARENT="$(dirname "$BACKUP_DIR")"
BACKUP_NAME="$(basename "$BACKUP_DIR")"

if ! docker compose ps --status running --services | grep -qx backend; then
  echo "The backend container must be running before a backup can be taken." >&2
  exit 1
fi

mkdir -p "$BACKUP_PARENT"
BACKUP_PARENT="$(cd "$BACKUP_PARENT" && pwd)"
BACKUP_DIR="$BACKUP_PARENT/$BACKUP_NAME"
if [[ -e "$BACKUP_DIR" ]]; then
  echo "Backup destination already exists; refusing to overwrite it: $BACKUP_DIR" >&2
  exit 1
fi

# Build beside the destination so the final rename is atomic on the same filesystem.
STAGING_DIR="$(mktemp -d "$BACKUP_PARENT/.${BACKUP_NAME}.tmp.XXXXXX")"
chmod 700 "$STAGING_DIR"
cleanup() {
  if [[ -n "${STAGING_DIR:-}" && -d "$STAGING_DIR" ]]; then
    rm -rf -- "$STAGING_DIR"
  fi
}
trap cleanup EXIT

echo "Backing up the nr5-data volume..."
docker compose exec -T backend python -c 'import sys,tarfile; archive=tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); archive.add("/data", arcname="."); archive.close()' > "$STAGING_DIR/data.tar.gz"
chmod 600 "$STAGING_DIR/data.tar.gz"
[[ -s "$STAGING_DIR/data.tar.gz" ]]

echo "Backing up the nr5-models volume..."
docker compose exec -T backend python -c 'import sys,tarfile; archive=tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz"); archive.add("/models", arcname="."); archive.close()' > "$STAGING_DIR/models.tar.gz"
chmod 600 "$STAGING_DIR/models.tar.gz"
[[ -s "$STAGING_DIR/models.tar.gz" ]]

if [[ -f "$ROOT_DIR/.env" ]]; then
  install -m 600 "$ROOT_DIR/.env" "$STAGING_DIR/.env"
fi

if [[ -e "$BACKUP_DIR" ]]; then
  echo "Backup destination appeared while backup was running; refusing to overwrite it." >&2
  exit 1
fi
mv -T -- "$STAGING_DIR" "$BACKUP_DIR"
STAGING_DIR=""

echo "Backup complete: $BACKUP_DIR"
echo "Keep this directory private: it contains the web token, settings, viewer notes, audit data and .env secrets."
