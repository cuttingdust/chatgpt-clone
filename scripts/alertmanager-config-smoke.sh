#!/usr/bin/env bash
# Validate Alertmanager config rendering (Phase 6.4).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PROM="$ROOT/infra/prometheus"
AM_IMAGE="${ALERTMANAGER_IMAGE:-prom/alertmanager:v0.27.0}"

render() {
  docker run --rm --entrypoint /bin/sh \
    -e SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-}" \
    -e SLACK_CHANNEL="${SLACK_CHANNEL:-}" \
    -e SLACK_USERNAME="${SLACK_USERNAME:-}" \
    -e PAGERDUTY_ROUTING_KEY="${PAGERDUTY_ROUTING_KEY:-}" \
    -v "$PROM/alertmanager-render.sh:/render.sh:ro" \
    -v "$PROM/alertmanager.dev.yml:/etc/alertmanager/alertmanager.dev.yml:ro" \
    -v "$PROM/alertmanager.slack.yml.template:/etc/alertmanager/alertmanager.slack.yml.template:ro" \
    -v "$PROM/alertmanager.pagerduty.yml.template:/etc/alertmanager/alertmanager.pagerduty.yml.template:ro" \
    -v "$PROM/alertmanager.combined.yml.template:/etc/alertmanager/alertmanager.combined.yml.template:ro" \
    "$AM_IMAGE" \
    /render.sh
}

check_config() {
  local cfg="$1"
  local dir name
  dir="$(cd "$(dirname "$cfg")" && pwd)"
  name="$(basename "$cfg")"
  docker run --rm --entrypoint /bin/amtool \
    -v "$dir:/cfg:ro" \
    "$AM_IMAGE" \
    check-config "/cfg/$name" >/dev/null
}

tmpdir="$PROM/.tmp-alertmanager-smoke"
rm -rf "$tmpdir"
mkdir -p "$tmpdir"
trap 'rm -rf "$tmpdir"' EXIT

echo "→ UI-only"
render > "$tmpdir/ui.yml"
grep -q 'receiver: default' "$tmpdir/ui.yml"
check_config "$tmpdir/ui.yml"

echo "→ Slack"
SLACK_WEBHOOK_URL='https://hooks.slack.com/services/T/B/x' \
SLACK_CHANNEL='#alerts' \
  render > "$tmpdir/slack.yml"
grep -q 'slack_configs' "$tmpdir/slack.yml"
grep -q 'api_url:' "$tmpdir/slack.yml"
check_config "$tmpdir/slack.yml"

echo "→ PagerDuty"
PAGERDUTY_ROUTING_KEY='pd-routing-key-test' \
  render > "$tmpdir/pagerduty.yml"
grep -q 'pagerduty_configs' "$tmpdir/pagerduty.yml"
grep -q 'pd-routing-key-test' "$tmpdir/pagerduty.yml"
check_config "$tmpdir/pagerduty.yml"

echo "→ Slack + PagerDuty"
SLACK_WEBHOOK_URL='https://hooks.slack.com/services/T/B/x' \
PAGERDUTY_ROUTING_KEY='pd-routing-key-test' \
  render > "$tmpdir/combined.yml"
grep -q 'slack_configs' "$tmpdir/combined.yml"
grep -q 'pagerduty_configs' "$tmpdir/combined.yml"
grep -q 'severity = critical' "$tmpdir/combined.yml"
check_config "$tmpdir/combined.yml"

echo "OK: alertmanager-config-smoke passed"
