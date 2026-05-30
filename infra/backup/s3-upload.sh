#!/usr/bin/env bash
# Upload latest Postgres + MinIO backups to S3-compatible storage (Phase 6.4).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

PG_FILE="${1:?postgres backup file}"
MINIO_DIR="${2:?minio backup directory}"

case "$PG_FILE" in
  /*) ;;
  *) PG_FILE="$ROOT/$PG_FILE" ;;
esac
case "$MINIO_DIR" in
  /*) ;;
  *) MINIO_DIR="$ROOT/$MINIO_DIR" ;;
esac

if [[ ! -f "$PG_FILE" ]]; then
  echo "FAIL: pg backup not found: $PG_FILE" >&2
  exit 1
fi
if [[ ! -d "$MINIO_DIR" ]]; then
  echo "FAIL: minio backup dir not found: $MINIO_DIR" >&2
  exit 1
fi

ENDPOINT="${BACKUP_S3_ENDPOINT:?BACKUP_S3_ENDPOINT required}"
BUCKET="${BACKUP_S3_BUCKET:?BACKUP_S3_BUCKET required}"
ACCESS="${BACKUP_S3_ACCESS_KEY:-${MINIO_ROOT_USER:-minioadmin}}"
SECRET="${BACKUP_S3_SECRET_KEY:-${MINIO_ROOT_PASSWORD:-minioadmin}}"
PREFIX="${BACKUP_S3_PREFIX:-chatgpt-clone}"

STAMP="$(basename "$PG_FILE" .sql.gz | sed 's/^chatgpt-//')"
DEST="${PREFIX}/${STAMP}"

echo "→ s3 upload s3://${BUCKET}/${DEST} (endpoint=${ENDPOINT})"
docker run --rm \
  --add-host host.docker.internal:host-gateway \
  -v "$PG_FILE:/pg.sql.gz:ro" \
  -v "$MINIO_DIR:/minio:ro" \
  --entrypoint /bin/sh \
  minio/mc:latest \
  -c "
    set -e
    mc alias set remote '${ENDPOINT}' '${ACCESS}' '${SECRET}'
    mc mb -p 'remote/${BUCKET}' 2>/dev/null || true
    mc cp /pg.sql.gz 'remote/${BUCKET}/${DEST}/postgres.sql.gz'
    mc mirror --overwrite /minio 'remote/${BUCKET}/${DEST}/minio/'
    mc ls -r 'remote/${BUCKET}/${DEST}/'
  "

echo "OK: uploaded to s3://${BUCKET}/${DEST}"
echo "s3://${BUCKET}/${DEST}"
