#!/bin/bash
cd "$(dirname "$(readlink -f "$0")")" || exit 1

BACKUP_DIR="$HOME/backups/bb"
mkdir -p "$BACKUP_DIR"
DATE=$(date +%Y-%m-%d_%H-%M)

docker compose exec -T postgres pg_dump -U postgres bb_postgres > "$BACKUP_DIR/bb_$DATE.sql"

ls -t "$BACKUP_DIR"/bb_*.sql | tail -n +8 | xargs -r rm