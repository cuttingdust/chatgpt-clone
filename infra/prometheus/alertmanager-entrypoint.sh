#!/bin/sh
# Start Alertmanager with rendered config (Slack / PagerDuty / UI-only).
set -eu

CFG=/tmp/alertmanager.yml
RENDER="${ALERTMANAGER_RENDER:-/etc/alertmanager/render.sh}"

"$RENDER" > "$CFG"

exec /bin/alertmanager \
  --config.file="$CFG" \
  --storage.path=/alertmanager \
  --web.listen-address=:9093
