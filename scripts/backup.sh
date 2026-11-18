#!/usr/bin/env bash
# Snapshot of active installation before upgrades; no automatic deletion.
set -euo pipefail
PROJECT_DIR="${PROJECT_DIR:-/opt/ideas-ai}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ideas-ai}"
cd "$PROJECT_DIR"
umask 077
mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
echo 'Alltagshelfer Backup (inklusive Zugangsdaten: vertraulich behandeln)'
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$BACKUP_DIR/db-$STAMP.dump"
tar --exclude='./.git' --exclude='./frontend/node_modules' --exclude='./frontend/dist' -czf "$BACKUP_DIR/source-$STAMP.tar.gz" .
docker compose exec -T api sh -lc 'tar -C /data/documents -czf - .' > "$BACKUP_DIR/documents-$STAMP.tar.gz"
test -s "$BACKUP_DIR/db-$STAMP.dump"
test -s "$BACKUP_DIR/source-$STAMP.tar.gz"
test -s "$BACKUP_DIR/documents-$STAMP.tar.gz"
echo "Fertig: $BACKUP_DIR/*-$STAMP.*"
