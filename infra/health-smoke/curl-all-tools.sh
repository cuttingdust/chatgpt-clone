#!/usr/bin/env bash
# Curl all /health/tools/* probes against a live backend (Phase 5.C / 6.4).
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
WAIT_SECS="${WAIT_SECS:-30}"

TOOLS=(
  calculator
  web_search
  stt
  tts
  mcp
  sandbox
  image_gen
  vision
  token_plan
  agent_fc
)

echo "→ waiting for ${BASE_URL}/health/live (up to ${WAIT_SECS}s)"
for _ in $(seq 1 "$WAIT_SECS"); do
  if curl -fsS "${BASE_URL}/health/live" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
curl -fsS "${BASE_URL}/health/live" | jq -e '.status != "down"' >/dev/null

echo "→ /health/summary"
SUMMARY=$(curl -fsS "${BASE_URL}/health/summary")
echo "$SUMMARY" | jq -e '.status != "down"' >/dev/null

echo "→ /health/security"
SEC=$(curl -fsS "${BASE_URL}/health/security")
echo "$SEC" | jq -e '.status != "down"' >/dev/null

for path in "${TOOLS[@]}"; do
  echo "→ /health/tools/${path}"
  RESULT=$(curl -fsS "${BASE_URL}/health/tools/${path}")
  echo "$RESULT" | jq .
  STATUS=$(echo "$RESULT" | jq -r '.status')
  if [ "$STATUS" = "down" ]; then
    echo "FAIL: /health/tools/${path} returned down"
    exit 1
  fi
done

echo "OK: health-tools-live-smoke passed (${#TOOLS[@]} tools)"
