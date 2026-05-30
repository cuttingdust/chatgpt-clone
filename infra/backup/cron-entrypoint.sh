#!/usr/bin/env sh
# dcron sidecar for compose profile `backup` (Phase 6.4).
set -eu

CRON_SCHEDULE="${BACKUP_CRON:-0 3 * * *}"
LOG=/var/log/backup-cron.log

apk add --no-cache docker-cli dcron bash gzip curl >/dev/null

mkdir -p /var/log
touch "$LOG"

echo "$CRON_SCHEDULE /repo/infra/backup/backup-all.sh >> $LOG 2>&1" >/etc/crontabs/root
echo "backup-cron: schedule='$CRON_SCHEDULE' log=$LOG"
crond -f -l 2
