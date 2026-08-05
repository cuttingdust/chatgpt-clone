# 新人开发环境与依赖安装

> 适用于 Windows + WSL2 本地开发。项目目前采用“WSL 运行应用，Docker 运行基础设施”的混合模式。

## 1. 依赖分布

| 组件 | 运行位置 | 默认端口 | 安装方式 |
|---|---|---:|---|
| Next.js 前端 | WSL | 3000 | Node.js + npm |
| FastAPI 后端 | WSL | 8000 | Python + uv |
| Celery Worker | WSL | 无 | Python + uv |
| PostgreSQL + pgvector | Docker | 5432 | Docker Compose |
| Redis | Docker | 6379 | Docker Compose |
| MinIO | Docker | 9000/9001 | Docker Compose |
| ClamAV | Docker | 3310 | Docker Compose security profile |

Celery 不建议直接运行在 Windows 上，前端、后端和 Worker 请统一在 WSL 终端中启动。本机不需要另外安装 PostgreSQL、Redis、MinIO 或 ClamAV。

## 2. Windows 端前置条件

### 2.1 安装 WSL2

在管理员 PowerShell 中执行：

```powershell
wsl --install -d Ubuntu
wsl --set-default-version 2
```

重启 Windows 后打开 Ubuntu，完成 Linux 用户初始化。

### 2.2 安装 Docker Desktop

1. 安装 Docker Desktop for Windows。
2. 在 Docker Desktop 中启用 **Use the WSL 2 based engine**。
3. 在 **Settings → Resources → WSL Integration** 中启用 Ubuntu。
4. 在 Ubuntu 终端执行下列命令确认 WSL 可以访问 Docker：

```bash
docker version
docker compose version
```

## 3. 安装 WSL 基础工具

以下命令均在 Ubuntu/WSL 终端中执行：

```bash
sudo apt update
sudo apt install -y git make curl ca-certificates build-essential lsof jq
```

建议把代码放在 WSL 的 Linux 文件系统中，例如：

```text
/home/<your-user>/code/chatgpt-clone
```

不建议放在 `/mnt/c` 或 `/mnt/e` 下，否则 npm 安装、Next.js 热更新和 Python 文件扫描可能明显变慢。Windows 可通过以下路径访问 WSL 中的项目：

```text
\\wsl.localhost\Ubuntu\home\<your-user>\code\chatgpt-clone
```

## 4. 安装 Node.js

前端要求 Node.js 20 或更高版本。建议用 nvm 管理 Node.js：

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
source ~/.bashrc
nvm install 20
nvm use 20
node --version
npm --version
```

当前已验证的 Node.js 版本为 `v20.20.2`。

## 5. 安装 Python 和 uv

后端要求 Python 3.11 或更高版本，项目使用 uv 管理 Python 虚拟环境和依赖：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.local/bin/env
uv python install 3.11
uv --version
```

不要把项目依赖安装到系统 Python，也不需要手动创建 `venv`；`uv sync` 会维护 `backend/.venv`。

## 6. 获取代码与环境变量

```bash
mkdir -p ~/code
cd ~/code
REPOSITORY_URL='请替换为团队仓库地址'
git clone "$REPOSITORY_URL" chatgpt-clone
cd chatgpt-clone
cp .env.example .env
```

然后编辑根目录的 `.env`。

- 本地离线开发可保持 `LLM_MOCK_MODE=auto`，没有 API key 时会使用 mock。
- 需要真实 DeepSeek 时，填写 `DEEPSEEK_API_KEY` 和 `DEEPSEEK_BASE_URL`。
- 不要将 `.env` 提交到 Git，不要在群聊、截图或日志中暴露 API key。
- `.env.example` 只保留可公开的样例值。

## 7. 安装项目依赖

### 7.1 前端依赖

`npm ci` 会严格按 `package-lock.json` 安装，是新人首次安装和 CI 的推荐方式：

```bash
cd ~/code/chatgpt-clone/frontend
npm ci
```

依赖安装在 `frontend/node_modules`。

### 7.2 后端依赖

```bash
cd ~/code/chatgpt-clone/backend
uv sync --extra dev
```

`--extra dev` 会同时安装 pytest、Ruff 和 Mypy 等开发工具。依赖安装在 `backend/.venv`。后续运行 Python 命令时优先使用 `uv run`，例如 `uv run pytest`。

## 8. 启动 Docker 依赖

回到项目根目录：

```bash
cd ~/code/chatgpt-clone
make up-deps
```

该命令会启动 PostgreSQL/pgvector、Redis 和 MinIO。如果需要上传文件的病毒扫描和完整安全健康检查，再启动 ClamAV：

```bash
docker compose --env-file .env -f infra/docker-compose.yml \
  --profile security up -d clamav
```

检查容器状态：

```bash
docker compose --env-file .env -f infra/docker-compose.yml \
  --profile security ps
```

首次启动 ClamAV 时需要加载病毒库，可能需要数分钟才会变为 `healthy`。

## 9. 初始化数据库

```bash
cd ~/code/chatgpt-clone
make migrate
make seed
```

`make migrate` 会把 Alembic 迁移执行到最新版本；`make seed` 会创建开发用的初始数据和管理员账号。种子账号以 `.env` 配置为准。

## 10. 启动开发服务

需要三个 WSL 终端。

终端一：后端

```bash
cd ~/code/chatgpt-clone
make be
```

终端二：Celery Worker

```bash
cd ~/code/chatgpt-clone
make worker
```

终端三：前端

```bash
cd ~/code/chatgpt-clone
make fe
```

启动后可访问：

- 前端：<http://localhost:3000>
- 后端 API：<http://localhost:8000>
- Swagger API 文档：<http://localhost:8000/docs>
- 健康总览：<http://localhost:8000/health/summary>
- MinIO 控制台：<http://localhost:9001>

## 11. 验证安装

完整的启动验收步骤、预期状态和 WSL 代理 `502` 排障见 [本地开发启动与健康验收 Runbook](./runbooks/local-development.md)。

先检查健康状态：

```bash
make health
make live-smoke
```

再执行代码质量和测试：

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

需要浏览器 E2E 时，推荐使用 Docker Playwright，无需在 WSL 安装 Chromium 系统库：

```bash
cd ~/code/chatgpt-clone
make e2e-docker
```

测试聊天流程时建议以 `LLM_MOCK_MODE=always` 启动后端，避免消耗真实 API 额度。

快速确认本地 HTTP 时建议显式绕过代理：

```bash
curl --noproxy '*' -sS -o /dev/null -w 'frontend=%{http_code}\n' \
  http://localhost:3000/login
curl --noproxy '*' -sS -o /dev/null -w 'backend=%{http_code}\n' \
  http://localhost:8000/
curl --noproxy '*' -fsS http://localhost:8000/health/summary
```

如果普通 `curl` 返回 `502`，但以上命令成功，通常是 WSL 代理环境干扰本地请求，服务本身没有异常。

## 12. 日常更新依赖

拉取新代码后，如果锁文件发生变化，执行：

```bash
cd ~/code/chatgpt-clone/frontend
npm ci

cd ../backend
uv sync --extra dev
```

不要随意删除或手工编辑 `package-lock.json` / `uv.lock`。升级依赖后应执行第 11 节的验证命令。

## 13. 常见问题

### `docker: command not found`

确认 Docker Desktop 已启动，并在 Docker Desktop 的 WSL Integration 中启用当前 Ubuntu。重新打开 WSL 终端后再执行 `docker version`。

### `node: command not found`

重新打开终端，或执行：

```bash
source ~/.bashrc
nvm use 20
```

### `uv: command not found`

```bash
source ~/.local/bin/env
```

### 3000 或 8000 端口被占用

```bash
make dev-stop
lsof -i :3000
lsof -i :8000
```

### Docker 拉取镜像或 npm 下载缓慢

先检查 WSL 网络和公司代理要求。只有当 Windows 上确实在 `7890` 端口运行代理时，才执行：

```bash
make setup-docker-proxy
```

不要在未确认代理端口时盲目写入 Docker 代理配置。

### Celery 启动失败

确认命令是在 WSL 中执行，并检查 Redis：

```bash
docker compose --env-file .env -f infra/docker-compose.yml ps redis
cd backend
uv run celery -A app.workers.celery_app inspect ping
```
