#!/usr/bin/env bash
# Sync headless-init Langfuse keys into project root .env
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"
LF_ENV="${LF_ENV:-$(dirname "$0")/.env}"
LF_EXAMPLE="$(dirname "$0")/.env.example"

read_lf_var() {
  local key="$1" default="$2" file=""
  if [[ -f "$LF_ENV" ]]; then
    file="$LF_ENV"
  elif [[ -f "$LF_EXAMPLE" ]]; then
    file="$LF_EXAMPLE"
  else
    echo "$default"
    return
  fi
  local line
  line="$(grep -m1 "^${key}=" "$file" || true)"
  if [[ -z "$line" ]]; then
    echo "$default"
    return
  fi
  local val="${line#*=}"
  val="${val%\"}"
  val="${val#\"}"
  echo "$val"
}

HOST="$(read_lf_var NEXTAUTH_URL http://localhost:3100)"
PK="$(read_lf_var LANGFUSE_INIT_PROJECT_PUBLIC_KEY pk-lf-chatgpt-clone-dev)"
SK="$(read_lf_var LANGFUSE_INIT_PROJECT_SECRET_KEY sk-lf-chatgpt-clone-dev)"

if [[ ! -f "$ENV_FILE" ]]; then
  cp "$ROOT/.env.example" "$ENV_FILE"
fi

upsert() {
  local key="$1" val="$2" file="$3"
  if grep -q "^${key}=" "$file" 2>/dev/null; then
    if [[ "$(uname)" == Darwin ]]; then
      sed -i '' "s|^${key}=.*|${key}=${val}|" "$file"
    else
      sed -i "s|^${key}=.*|${key}=${val}|" "$file"
    fi
  else
    printf '\n%s=%s\n' "$key" "$val" >> "$file"
  fi
}

upsert LANGFUSE_HOST "$HOST" "$ENV_FILE"
upsert LANGFUSE_PUBLIC_KEY "$PK" "$ENV_FILE"
upsert LANGFUSE_SECRET_KEY "$SK" "$ENV_FILE"
upsert LANGFUSE_TRACES_ENABLED auto "$ENV_FILE"

echo "OK: synced Langfuse keys to $ENV_FILE"
echo "   LANGFUSE_HOST=$HOST"
echo "   LANGFUSE_PUBLIC_KEY=$PK"
