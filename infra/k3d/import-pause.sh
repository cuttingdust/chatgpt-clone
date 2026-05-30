#!/usr/bin/env bash
# k3s 沙箱镜像 rancher/mirrored-pause:3.6 — 集群内无法拉 Docker Hub 时需预导入。
set -euo pipefail

CLUSTER="${1:-chatgpt-clone}"
NODE="k3d-${CLUSTER}-server-0"

if ! docker ps --format '{{.Names}}' | grep -qx "$NODE"; then
  echo "ERROR: $NODE not running" >&2
  exit 1
fi

if docker exec "$NODE" ctr -n k8s.io images ls -q 2>/dev/null | grep -q 'rancher/mirrored-pause'; then
  echo "OK: pause image already in k3s"
  exit 0
fi

echo "→ pull rancher/mirrored-pause:3.6 (host proxy if set)"
PROXY="${HTTP_PROXY:-http://127.0.0.1:7890}"
HTTP_PROXY="$PROXY" HTTPS_PROXY="$PROXY" docker pull rancher/mirrored-pause:3.6

echo "→ ctr import into $NODE"
docker save rancher/mirrored-pause:3.6 | docker exec -i "$NODE" ctr -n k8s.io images import -
echo "OK: pause image imported"
