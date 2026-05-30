#!/usr/bin/env bash
# 为 Docker Desktop (macOS) 配置拉镜像代理
# 用法: bash infra/setup-docker-proxy.sh [端口，默认 7890]

set -euo pipefail

PROXY_PORT="${1:-7890}"
# Mac 上 Docker daemon 在 Linux VM 内，必须用 host.docker.internal 访问宿主机 Clash
PROXY_URL="http://host.docker.internal:${PROXY_PORT}"
DOCKER_CONFIG="${HOME}/.docker/config.json"
BACKUP="${DOCKER_CONFIG}.bak.$(date +%Y%m%d%H%M%S)"

echo "==> 代理地址: ${PROXY_URL}"
echo "    (不是 127.0.0.1 — Docker VM 内访问不到宿主机 Clash)"
echo ""

mkdir -p "${HOME}/.docker"

if [[ -f "${DOCKER_CONFIG}" ]]; then
  cp "${DOCKER_CONFIG}" "${BACKUP}"
  echo "==> 已备份: ${BACKUP}"
fi

# 用 python 合并 JSON，保留原有字段
python3 << PY
import json, os
path = os.path.expanduser("${DOCKER_CONFIG}")
data = {}
if os.path.exists(path):
    with open(path) as f:
        data = json.load(f)
data.setdefault("proxies", {})["default"] = {
    "httpProxy": "${PROXY_URL}",
    "httpsProxy": "${PROXY_URL}",
    "noProxy": "localhost,127.0.0.1,host.docker.internal,*.local"
}
with open(path, "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
print("==> 已写入", path)
PY

echo ""
echo "==> 当前 ~/.docker/config.json:"
cat "${DOCKER_CONFIG}"
echo ""
echo "=========================================="
echo "  接下来请你手动做 3 步:"
echo "=========================================="
echo ""
echo "  1. 确认 Clash 已开启，HTTP 代理端口是 ${PROXY_PORT}"
echo "     Clash 设置里打开「允许局域网连接 / Allow LAN」"
echo ""
echo "  2. 完全退出并重启 Docker Desktop"
echo "     (菜单栏 🐳 → Quit Docker Desktop → 再打开)"
echo ""
echo "  3. 验证:"
echo "     docker pull hello-world"
echo "     cd ~/MyFile/workspace/chatgpt-clone && make pull-deps && make up-deps"
echo ""
echo "若仍失败，见 infra/DOCKER_PROXY.md 里的「方案 C: Homebrew 本地安装」"
echo "Phase 1 前端 Mock 不依赖 Docker，可先 npm run dev 继续开发。"
