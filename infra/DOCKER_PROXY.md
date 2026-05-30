# Docker 拉镜像 — 代理配置指南 (macOS + Clash 7890)

## 为什么 Resources 里没有 Manual？

Docker Desktop **不同版本界面不一样**：

| 版本 | 代理设置位置 |
|---|---|
| 较旧 | Settings → Resources → **Proxies** → Manual |
| 较新 (4.3+) | Settings → **Network** → Proxy → Manual |
| 部分版本 | Settings → **Docker Engine**（用 registry-mirrors，见下文） |
| 找不到 GUI | **直接用配置文件**（推荐，见方法二） |

---

## 关键：Mac 上不能用 127.0.0.1:7890

Docker daemon 跑在 **Linux 虚拟机**里，`127.0.0.1` 指向 VM 自身，**不是**你 Mac 上的 Clash。

必须用：

```text
http://host.docker.internal:7890
```

同时 Clash 要打开：**允许局域网连接 (Allow LAN)**

---

## 方法一：一键脚本（推荐）

```bash
cd ~/MyFile/workspace/chatgpt-clone
bash infra/setup-docker-proxy.sh 7890
```

然后 **完全退出并重启 Docker Desktop**，再测：

```bash
docker pull hello-world
make pull-deps
make up-deps
```

---

## 方法二：手动写 ~/.docker/config.json

```bash
mkdir -p ~/.docker
cat > ~/.docker/config.json <<'EOF'
{
  "proxies": {
    "default": {
      "httpProxy": "http://host.docker.internal:7890",
      "httpsProxy": "http://host.docker.internal:7890",
      "noProxy": "localhost,127.0.0.1,host.docker.internal,*.local"
    }
  }
}
EOF
```

**重启 Docker Desktop** 后执行 `docker pull hello-world`。

---

## 方法三：Docker Engine 镜像加速（不配代理时用）

Docker Desktop → **Settings** → **Docker Engine**，在 JSON 里加：

```json
{
  "registry-mirrors": [
    "https://docker.1ms.run",
    "https://docker.rainbond.cc"
  ]
}
```

点 **Apply & restart**。然后：

```bash
make pull-deps
make up-deps
```

---

## 验证清单

```bash
# 1. 终端走代理能访问外网
curl -x http://127.0.0.1:7890 -I https://www.google.com

# 2. Docker 能拉镜像
docker pull hello-world
docker pull postgres:16-alpine

# 3. 启动项目依赖
cd ~/MyFile/workspace/chatgpt-clone
make up-deps
docker compose --env-file .env -f infra/docker-compose.yml ps
```

---

## 方案 C：不用 Docker（Phase 0~1 完全够用）

Docker 搞不定也不阻塞开发：

```bash
# 前端 Mock 对话（已实现 Phase 1.A）
cd ~/MyFile/workspace/chatgpt-clone/frontend
npm install
npm run dev
# 浏览器 http://localhost:3000
# 登录 admin@test.local / Admin@123456
```

本地数据库（可选，Phase 1.B 联调时用）：

```bash
brew install postgresql@16 redis
brew services start postgresql@16
brew services start redis
createdb chatgpt 2>/dev/null || true
# .env 保持 DATABASE_URL=...@localhost:5432/chatgpt
```

---

## 当前 compose 镜像

| 服务 | 镜像 |
|---|---|
| postgres | `postgres:16-alpine` |
| redis | `redis:7-alpine` |
| minio | `minio/minio:latest` |

Phase 3 RAG 再换 `pgvector/pgvector:pg16`。

---

## 容器 healthcheck 与代理

Colima / Docker Desktop 若配置了 `HTTP_PROXY`，**healthcheck 里的 localhost 请求也会走代理**，导致 Grafana/Jaeger 等显示 `unhealthy`（502）。

compose 里已处理：

- Grafana / Jaeger：`NO_PROXY=127.0.0.1,localhost`，healthcheck 用 BusyBox `wget -Y off`
- MinIO：用 `curl`（镜像无 wget）
- ClamAV：`echo PING | nc localhost 3310 | grep PONG`
- Langfuse web：Next.js 绑定容器 IP，用 `wget http://$(hostname -i):3000/api/public/health`

若自行加 healthcheck，本地探测务必绕过代理。
