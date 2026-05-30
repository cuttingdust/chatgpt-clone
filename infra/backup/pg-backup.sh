#!/usr/bin/env bash
# Postgres logical backup (Phase 6.4) — includes pgvector data in same dump.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

POSTGRES_USER="${POSTGRES_USER:-chatgpt}"
POSTGRES_DB="${POSTGRES_DB:-chatgpt}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$BACKUP_DIR/chatgpt-${STAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

echo "→ pg_dump $POSTGRES_DB → $OUT" >&2
docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T postgres \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-acl \
  | gzip -c > "$OUT"

BYTES="$(wc -c < "$OUT" | tr -d ' ')"
if [[ "$BYTES" -lt 100 ]]; then
  echo "FAIL: backup too small ($BYTES bytes)" >&2
  exit 1
fi

echo "OK: wrote $OUT ($BYTES bytes)" >&2
echo "$OUT"
