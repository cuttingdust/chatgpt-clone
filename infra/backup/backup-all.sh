#!/usr/bin/env bash
# Run Postgres + MinIO backups; optional S3 offsite upload + Pushgateway metrics.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"
export ENV_FILE BACKUP_DIR

# shellcheck disable=SC1091
source "$ROOT/infra/backup/backup-metrics.sh"

fail() {
  local component="$1"
  backup_metrics_record_failure "$component" || true
  exit 1
}

echo "=== backup-all $(date -Iseconds) ==="

PG_OUT=""
if ! PG_OUT="$(bash "$ROOT/infra/backup/pg-backup.sh")"; then
  fail postgres
fi
echo "postgres: $PG_OUT"

MINIO_OUT=""
if ! MINIO_OUT="$(bash "$ROOT/infra/backup/minio-backup.sh")"; then
  fail minio
fi
echo "minio: $MINIO_OUT"

COMPONENTS=(postgres minio)

S3_ENABLED="${BACKUP_S3_ENABLED:-false}"
case "$S3_ENABLED" in
  true|1|yes|always)
    if ! bash "$ROOT/infra/backup/s3-upload.sh" "$PG_OUT" "$MINIO_OUT"; then
      fail s3
    fi
    COMPONENTS+=(s3)
    ;;
esac

backup_metrics_record_success "${COMPONENTS[@]}" || true
echo "=== backup-all done ==="
