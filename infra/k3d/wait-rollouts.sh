#!/usr/bin/env bash
# Wait for chatgpt-clone Rollouts to reach Healthy (Phase 6.1).
set -euo pipefail

CTX="${1:-}"
TIMEOUT="${2:-180}"
KUBECTL=(kubectl)
if [ -n "$CTX" ]; then
  KUBECTL+=(--context "$CTX")
fi

wait_one() {
  local name="$1"
  local deadline=$((SECONDS + TIMEOUT))
  while [ "$SECONDS" -lt "$deadline" ]; do
    phase="$("${KUBECTL[@]}" get rollout "$name" -o jsonpath='{.status.phase}' 2>/dev/null || true)"
    if [ "$phase" = "Healthy" ]; then
      echo "OK: rollout/$name phase=Healthy"
      return 0
    fi
    echo "… rollout/$name phase=${phase:-Pending}"
    sleep 3
  done
  echo "FAIL: rollout/$name not Healthy within ${TIMEOUT}s" >&2
  "${KUBECTL[@]}" describe rollout "$name" | tail -20 >&2 || true
  return 1
}

wait_one chatgpt-clone-backend
wait_one chatgpt-clone-frontend
