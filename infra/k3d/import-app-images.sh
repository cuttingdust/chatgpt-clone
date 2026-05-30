#!/usr/bin/env bash
# 将 chatgpt-clone-*:local 导入 k3d（tar 方式，兼容 Colima 多 Docker config）。
set -euo pipefail

CLUSTER="${1:-chatgpt-clone}"
DOCKER_CONFIG="${K3D_DOCKER_CONFIG:-/tmp/docker-noproxy-chatgpt}"
export DOCKER_CONFIG
mkdir -p "$DOCKER_CONFIG"
if [[ ! -f "$DOCKER_CONFIG/config.json" ]]; then
  echo '{}' > "$DOCKER_CONFIG/config.json"
fi

for img in chatgpt-clone-backend:local chatgpt-clone-frontend:local; do
  if ! DOCKER_CONFIG="$DOCKER_CONFIG" docker image inspect "$img" >/dev/null 2>&1; then
    echo "ERROR: missing image $img — run: make k3d-build-images" >&2
    exit 1
  fi
done

TMP="${TMPDIR:-/tmp}"
BE="$TMP/chatgpt-k3d-backend.tar"
FE="$TMP/chatgpt-k3d-frontend.tar"

echo "→ docker save app images"
DOCKER_CONFIG="$DOCKER_CONFIG" docker save chatgpt-clone-backend:local -o "$BE"
DOCKER_CONFIG="$DOCKER_CONFIG" docker save chatgpt-clone-frontend:local -o "$FE"

echo "→ k3d image import"
k3d image import "$BE" "$FE" -c "$CLUSTER"
echo "OK: app images imported into k3d cluster $CLUSTER"
