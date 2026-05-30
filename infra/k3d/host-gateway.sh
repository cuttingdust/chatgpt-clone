#!/usr/bin/env bash
# Docker 网关 IP — k3d Pod 经此地址访问宿主机 compose 上的 Postgres/Redis。
set -euo pipefail

CLUSTER="${1:-chatgpt-clone}"
NODE="k3d-${CLUSTER}-server-0"

if ! docker ps --format '{{.Names}}' | grep -qx "$NODE"; then
  echo "ERROR: node container $NODE not running (run: make k3d-create)" >&2
  exit 1
fi

docker exec "$NODE" ip route show default | awk '{print $3; exit}'
