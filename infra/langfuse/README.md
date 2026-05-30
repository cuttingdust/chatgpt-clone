# Langfuse — LLM tracing & prompt eval (Phase 6.2)

backend 在配置了 `LANGFUSE_*` 后会记录每次 assistant SSE 回复（prompt / output / usage / session）。

## 方式 A：一键本地自建（推荐 dev）

与 chatgpt-clone 的 Postgres/Redis/MinIO **端口隔离**（Langfuse MinIO 不映射宿主机端口，避免与 Prometheus `:9090` 冲突）。

```bash
command make langfuse-setup
# 等待 OK 后重启 backend：
LLM_MOCK_MODE=always make be
# 另开终端验收：
command make langfuse-seed
command make langfuse-smoke
```

| 项 | 值 |
|---|---|
| UI | http://localhost:3100 |
| 登录 | `admin@langfuse.local` / `Langfuse@123456` |
| API keys | `pk-lf-chatgpt-clone-dev` / `sk-lf-chatgpt-clone-dev`（headless init，已 sync 到 `.env`） |

停止：`command make langfuse-down`

若 MinIO/ClickHouse unhealthy（旧 compose 残留），先重置再 setup：

```bash
command make langfuse-reset
command make langfuse-setup
```

## 方式 B：Langfuse Cloud

1. 注册 https://cloud.langfuse.com
2. Project → 复制 Public / Secret Key
3. 写入项目根 `.env`：

```bash
LANGFUSE_HOST=https://cloud.langfuse.com
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_TRACES_ENABLED=auto
```

4. 重启 backend → `make langfuse-seed` / `make langfuse-smoke`

## Make 目标

| 命令 | 说明 |
|------|------|
| `make langfuse-up` | 启动自建栈 |
| `make langfuse-setup` | up + 等 healthy + sync `.env` |
| `make langfuse-sync-env` | 仅写入 `.env` keys |
| `make langfuse-seed` | 创建 `chatgpt-clone/chat-default` Prompt |
| `make langfuse-smoke` | health + backend test trace |
| `curl localhost:8000/` | `"langfuse": "enabled"` |

## 浏览器验收

1. `make langfuse-setup` + 重启 `make be`
2. 浏览器发一条聊天
3. Langfuse UI → Traces / Generations 应出现 `llm-stream`

## 文件

- `infra/langfuse/docker-compose.yml` — Langfuse v3 栈
- `infra/langfuse/.env.example` — headless init 与密钥模板
- `backend/app/core/langfuse_tracing.py` — SDK v4 集成
