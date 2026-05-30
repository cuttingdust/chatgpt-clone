#!/bin/sh
# Render Alertmanager YAML to stdout (Phase 6.4).
set -eu

DEV="${ALERTMANAGER_DEV:-/etc/alertmanager/alertmanager.dev.yml}"
SLACK_TEMPLATE="${ALERTMANAGER_SLACK_TEMPLATE:-/etc/alertmanager/alertmanager.slack.yml.template}"
PAGERDUTY_TEMPLATE="${ALERTMANAGER_PAGERDUTY_TEMPLATE:-/etc/alertmanager/alertmanager.pagerduty.yml.template}"
COMBINED_TEMPLATE="${ALERTMANAGER_COMBINED_TEMPLATE:-/etc/alertmanager/alertmanager.combined.yml.template}"

has_slack=false
has_pagerduty=false

if [ -n "${SLACK_WEBHOOK_URL:-}" ]; then
  has_slack=true
fi
if [ -n "${PAGERDUTY_ROUTING_KEY:-}" ]; then
  has_pagerduty=true
fi

if [ "$has_slack" = true ] && [ "$has_pagerduty" = true ]; then
  echo "alertmanager: Slack + PagerDuty (critical → PD, all → Slack)" >&2
  sed \
    -e "s|__SLACK_WEBHOOK_URL__|${SLACK_WEBHOOK_URL}|g" \
    -e "s|__SLACK_CHANNEL__|${SLACK_CHANNEL:-#alerts}|g" \
    -e "s|__SLACK_USERNAME__|${SLACK_USERNAME:-Alertmanager}|g" \
    -e "s|__PAGERDUTY_ROUTING_KEY__|${PAGERDUTY_ROUTING_KEY}|g" \
    -e "s|__PAGERDUTY_SEVERITY__|${PAGERDUTY_SEVERITY:-}|g" \
    "$COMBINED_TEMPLATE"
elif [ "$has_slack" = true ]; then
  echo "alertmanager: Slack enabled (channel=${SLACK_CHANNEL:-#alerts})" >&2
  sed \
    -e "s|__SLACK_WEBHOOK_URL__|${SLACK_WEBHOOK_URL}|g" \
    -e "s|__SLACK_CHANNEL__|${SLACK_CHANNEL:-#alerts}|g" \
    -e "s|__SLACK_USERNAME__|${SLACK_USERNAME:-Alertmanager}|g" \
    "$SLACK_TEMPLATE"
elif [ "$has_pagerduty" = true ]; then
  echo "alertmanager: PagerDuty enabled" >&2
  sed \
    -e "s|__PAGERDUTY_ROUTING_KEY__|${PAGERDUTY_ROUTING_KEY}|g" \
    -e "s|__PAGERDUTY_SEVERITY__|${PAGERDUTY_SEVERITY:-}|g" \
    "$PAGERDUTY_TEMPLATE"
else
  echo "alertmanager: UI-only (set SLACK_WEBHOOK_URL and/or PAGERDUTY_ROUTING_KEY in .env)" >&2
  cat "$DEV"
fi
