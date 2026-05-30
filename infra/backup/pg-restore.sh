#!/usr/bin/env bash
# Restore Postgres from a gzipped pg_dump (DEV ONLY — drops and recreates public schema).
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup.sql.gz>" >&2
  exit 1
fi

BACKUP_FILE="$1"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/infra/docker-compose.yml}"

if [[ ! -f "$BACKUP_FILE" ]]; then
  echo "FAIL: file not found: $BACKUP_FILE" >&2
  exit 1
fi

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

POSTGRES_USER="${POSTGRES_USER:-chatgpt}"
POSTGRES_DB="${POSTGRES_DB:-chatgpt}"

echo "WARNING: This will DROP schema public on $POSTGRES_DB and restore from $BACKUP_FILE"
read -r -p "Type 'restore' to continue: " CONFIRM
if [[ "$CONFIRM" != "restore" ]]; then
  echo "Aborted."
  exit 1
fi

echo "→ restoring..."
gzip -dc "$BACKUP_FILE" | docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T postgres \
  psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1

echo "OK: restore finished — run: make migrate (if needed) && make seed"
