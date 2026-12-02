#!/bin/sh
# Daily PostgreSQL backup loop used by the `backup` service in docker-compose.prod.yml.
# Keeps the last $BACKUP_RETENTION_DAYS days of dumps in /backups.
set -eu
RETENTION="${BACKUP_RETENTION_DAYS:-7}"
while true; do
  FILE="/backups/docflow_$(date +%Y%m%d_%H%M%S).sql.gz"
  pg_dump -h db -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "$FILE"
  echo "Backup written: $FILE"
  find /backups -name 'docflow_*.sql.gz' -mtime +"$RETENTION" -delete
  sleep 86400
done
