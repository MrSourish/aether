#!/usr/bin/env bash
set -euo pipefail

# AETHER PostgreSQL Backup Script
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

pg_dump "${DATABASE_URL:?DATABASE_URL must be set}" \
  --format=custom \
  --file="$BACKUP_DIR/aether_${TIMESTAMP}.dump"

echo "Backup written to $BACKUP_DIR/aether_${TIMESTAMP}.dump"
