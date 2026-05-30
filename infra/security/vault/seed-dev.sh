#!/usr/bin/env bash
# Seed dev Vault KV for chatgpt-clone (Phase 6.3).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

VAULT_ADDR="${VAULT_ADDR:-http://127.0.0.1:8200}"
VAULT_TOKEN="${VAULT_DEV_ROOT_TOKEN:-dev-root-token}"
DATABASE_URL="${VAULT_DATABASE_URL:-postgresql+psycopg://chatgpt:chatgpt_pw@postgres:5432/chatgpt}"
REDIS_URL="${VAULT_REDIS_URL:-redis://redis:6379/0}"
BACKEND_SECRET_KEY="${VAULT_BACKEND_SECRET_KEY:-please-change-me-in-prod}"

echo "→ vault health ($VAULT_ADDR)"
curl -fsS -H "X-Vault-Token: $VAULT_TOKEN" "$VAULT_ADDR/v1/sys/health" >/dev/null

echo "→ kv put secret/chatgpt-clone"
curl -fsS -X POST -H "X-Vault-Token: $VAULT_TOKEN" -H "Content-Type: application/json" \
  -d "$(jq -n \
    --arg db "$DATABASE_URL" \
    --arg redis "$REDIS_URL" \
    --arg key "$BACKEND_SECRET_KEY" \
    '{data: {database_url: $db, redis_url: $redis, backend_secret_key: $key}}')" \
  "$VAULT_ADDR/v1/secret/data/chatgpt-clone" >/dev/null

echo "→ kv get secret/chatgpt-clone"
curl -fsS -H "X-Vault-Token: $VAULT_TOKEN" "$VAULT_ADDR/v1/secret/data/chatgpt-clone" \
  | jq -e '.data.data.database_url != null' >/dev/null

echo "OK: vault seed complete"
