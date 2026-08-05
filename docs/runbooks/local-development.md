# 本地开发启动与健康验收 Runbook

本文用于 Windows + WSL2 开发环境。每次启动前后端后，按同一套步骤确认 Web、API、依赖服务和 Celery Worker 都可用，并区分真实服务故障与 WSL 代理造成的假性 `502`。

## 1. 启动服务

先启动 Docker 依赖：

```bash
cd ~/code/chatgpt-clone
make up-deps

docker compose --env-file .env -f infra/docker-compose.yml \
  --profile security up -d clamav
```

再分别打开三个 WSL 终端：

```bash
# 终端 1：FastAPI，监听 8000
cd ~/code/chatgpt-clone
make be

# 终端 2：Celery Worker
cd ~/code/chatgpt-clone
make worker

# 终端 3：Next.js，监听 3000
cd ~/code/chatgpt-clone
make fe
```

如果提示 3000 或 8000 已被占用，先确认旧进程是否正是本项目。需要重启时执行：

```bash
make dev-stop
```

## 2. 浏览器入口

- 前端：<http://localhost:3000>
- 登录页：<http://localhost:3000/login>
- 后端：<http://localhost:8000>
- API 文档：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health/summary>

未登录时访问前端根路径可能返回 `307` 并跳转登录页，这是正常行为；登录页应返回 `200`。已有登录会话时，前端页面应能正常打开并进入聊天界面。

## 3. 快速验收

### 3.1 检查端口与 HTTP

```bash
ss -ltnp | grep -E ':(3000|8000)\b'

curl --noproxy '*' -sS -o /dev/null \
  -w 'frontend-login=%{http_code}\n' \
  http://localhost:3000/login

curl --noproxy '*' -sS -o /dev/null \
  -w 'backend=%{http_code}\n' \
  http://localhost:8000/
```

预期结果：

```text
frontend-login=200
backend=200
```

### 3.2 检查后端汇总健康

```bash
curl --noproxy '*' -fsS http://localhost:8000/health/summary
```

也可以运行项目命令：

```bash
make health
make live-smoke
```

健康总览顶层应为 `"status": "ok"`。核心检查至少应包括：

- PostgreSQL：`db.status = ok`
- Redis：`redis.status = ok`
- MinIO：`storage.status = ok`
- ClamAV / 安全检查：对应状态为 `ok`
- LLM：当前模型供应商状态为 `ok`

部分开发能力允许明确的 mock 状态。例如没有 Embedding Provider Key 时，`embedding` 可以显示使用 mock embeddings；这不等于核心服务故障。

### 3.3 检查 Docker 依赖

```bash
docker compose --env-file .env -f infra/docker-compose.yml \
  --profile security ps
```

PostgreSQL、Redis、MinIO 和 ClamAV 应处于运行状态；带健康检查的容器最终应显示 `healthy`。ClamAV 首次加载病毒库可能需要数分钟。

### 3.4 检查 Celery Worker

```bash
pgrep -af 'celery.*app.workers.celery_app'

cd backend
uv run celery -A app.workers.celery_app inspect ping
```

预期至少发现一个 Worker 主进程，并收到 Worker 的 `pong`。如果进程存在但没有 `pong`，继续检查 Redis 和 Worker 终端日志。

## 4. 验收结论模板

全部通过后，可以使用下面的统一结论：

```text
前后端已经正常运行：
- 前端：http://localhost:3000
- 登录页：http://localhost:3000/login
- 后端：http://localhost:8000
- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/health/summary

当前状态：
- 前端：HTTP 200（根路径在未登录时允许 307 跳转）
- 后端健康：ok
- PostgreSQL、Redis、MinIO、ClamAV：运行中
- Celery Worker：运行中
- 3000、8000 端口正常监听
```

## 5. WSL 代理导致本地 `curl` 返回 502

WSL 可能设置了 `HTTP_PROXY`、`HTTPS_PROXY` 或 `ALL_PROXY`。如果本地请求被错误地交给 Windows 代理，即使服务正常，也可能看到 `502`。

先查看代理环境：

```bash
env | grep -iE '^(http|https|all|no)_proxy='
```

然后绕过代理重新测试：

```bash
curl --noproxy '*' -v http://localhost:3000/login
curl --noproxy '*' -v http://localhost:8000/health/summary
```

如果仍怀疑环境变量被某个工具强制使用，可仅对当前命令临时清除代理：

```bash
env -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY \
    -u http_proxy -u https_proxy -u all_proxy \
    curl --noproxy '*' -v http://localhost:8000/health/summary
```

以下信号同时成立时，应优先判断为代理干扰，而不是服务故障：

1. `ss -ltnp` 显示 3000、8000 正在监听；
2. 使用 `--noproxy '*'` 后请求成功；
3. 浏览器可正常访问本地页面；
4. 后端日志没有对应的 `502` 请求记录。

不要为了修复一次本地测试而永久删除公司或系统代理配置。优先完善 `NO_PROXY=localhost,127.0.0.1,::1`，或在健康检查命令中显式使用 `--noproxy '*'`。

## 6. 改动后的完整回归

日常启动只需完成第 3 节。提交较大改动前，再运行：

```bash
make test
make lint

cd frontend
npm run typecheck
npm run build
npm audit

cd ../backend
uv run mypy app
uv run alembic check
```

需要验证真实浏览器流程时运行：

```bash
cd ~/code/chatgpt-clone
make e2e-docker
```

涉及真实大模型的测试可能消耗 API 额度。普通回归优先使用 `LLM_MOCK_MODE=always`，真实模型只做必要的最小联调。
