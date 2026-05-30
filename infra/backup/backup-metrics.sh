#!/usr/bin/env bash
# Push backup success/failure gauges to Prometheus Pushgateway (Phase 6.4).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env}"

if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi

PUSHGATEWAY_URL="${BACKUP_PUSHGATEWAY_URL:-http://127.0.0.1:9091}"
JOB="${BACKUP_METRICS_JOB:-chatgpt_backup}"
INSTANCE="${BACKUP_METRICS_INSTANCE:-local}"
ENABLED="${BACKUP_METRICS_ENABLED:-auto}"

backup_metrics_enabled() {
  case "$ENABLED" in
    true|1|yes|always) return 0 ;;
    false|0|no|never) return 1 ;;
    auto)
      curl -fsS "${PUSHGATEWAY_URL}/-/ready" >/dev/null 2>&1
      ;;
    *) return 1 ;;
  esac
}

backup_metrics_push() {
  local body="$1"
  if ! backup_metrics_enabled; then
    echo "→ backup metrics skipped (BACKUP_METRICS_ENABLED=$ENABLED)"
    return 0
  fi
  curl -fsS --data-binary @- \
    "${PUSHGATEWAY_URL}/metrics/job/${JOB}/instance/${INSTANCE}" <<< "$body" >/dev/null
  echo "→ backup metrics pushed to ${PUSHGATEWAY_URL}"
}

backup_metrics_record_success() {
  local ts component body
  ts="$(date +%s)"
  body="backup_last_success_timestamp ${ts}"
  for component in "$@"; do
    body="${body}"$'\n'"backup_last_run_success{component=\"${component}\"} 1"
  done
  backup_metrics_push "$body"
}

backup_metrics_record_failure() {
  local component="$1"
  backup_metrics_push "backup_last_run_success{component=\"${component}\"} 0"
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  case "${1:-}" in
    success)
      shift
      backup_metrics_record_success "$@"
      ;;
    failure)
      backup_metrics_record_failure "${2:?component}"
      ;;
    *)
      echo "usage: $0 success <component...> | failure <component>" >&2
      exit 1
      ;;
  esac
fi
