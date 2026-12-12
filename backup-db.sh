#!/bin/bash

BACKUP_DIR="$HOME/backups/bb"
mkdir -p "$BACKUP_DIR"
DATE=$(date +%Y-%m-%d_%H-%M)

docker compose -f ~/BarberBOT/docker-compose.yml exec -T postgres \
  pg_dump -U postgres bb_postgres > "$BACKUP_DIR/bb_$DATE.sql"

ls -t "$BACKUP_DIR"/bb_*.sql | tail -n +8 | xargs -r rm