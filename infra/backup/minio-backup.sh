#!/usr/bin/env bash
# MinIO bucket mirror backup (Phase 6.4) — object-level copy to host backups/.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

MINIO_ROOT_USER="${MINIO_ROOT_USER:-minioadmin}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-minioadmin}"
MINIO_BUCKET="${MINIO_BUCKET:-chatgpt-files}"
# Host-run scripts reach MinIO via published port (works when inter-container DNS is flaky).
MINIO_ENDPOINT="${MINIO_BACKUP_ENDPOINT:-http://host.docker.internal:9000}"
STAMP="$(date +%Y%m%d-%H%M%S)"

# docker run -v requires absolute host paths
case "$BACKUP_DIR" in
  /*) ;;
  *) BACKUP_DIR="$ROOT/$BACKUP_DIR" ;;
esac

OUT_ROOT="$BACKUP_DIR/minio"
OUT="$OUT_ROOT/${MINIO_BUCKET}-${STAMP}"

mkdir -p "$OUT_ROOT"

echo "→ mc mirror ${MINIO_ENDPOINT}/${MINIO_BUCKET} → $OUT" >&2
docker run --rm \
  --add-host host.docker.internal:host-gateway \
  --entrypoint /bin/sh \
  -v "$OUT:/backup" \
  minio/mc:latest \
  -c "
    set -e
    mc alias set local '${MINIO_ENDPOINT}' '${MINIO_ROOT_USER}' '${MINIO_ROOT_PASSWORD}'
    mc mirror --overwrite 'local/${MINIO_BUCKET}' /backup
  " >&2

LATEST_LINK="$OUT_ROOT/${MINIO_BUCKET}-latest"
rm -f "$LATEST_LINK"
ln -s "$(basename "$OUT")" "$LATEST_LINK"

OBJECTS="$(find "$OUT" -type f 2>/dev/null | wc -l | tr -d ' ')"
echo "OK: mirrored $OBJECTS object(s) to $OUT" >&2
echo "$OUT"
