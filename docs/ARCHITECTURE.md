# 代码与架构设计文档（Architecture & Code Design）

## 1. 仓库结构

```
chatgpt-clone/
├── frontend/          Next.js 14 App Router
├── backend/           FastAPI + SQLAlchemy
├── infra/             docker-compose, helm, smoke, backup
├── docs/              产品与验收文档
├── Makefile           统一命令入口
└── .github/workflows  CI
```

## 2. 逻辑架构

```mermaid
flowchart TB
    subgraph Client
        FE[Next.js]
    end
    subgraph Gateway
        API[FastAPI app.main]
        OAI[openai_compat.py]
    end
    subgraph Services
        MSG[message_service]
        LLM[llm_service]
        AGT[agent_service]
        RAG[rag / ingest / embedding]
        MOD[moderation_service]
    end
    subgraph Data
        PG[(Postgres + pgvector)]
        RD[(Redis)]
        S3[(MinIO)]
    end
    subgraph Workers
        CEL[Celery]
    end
    subgraph External
        LIT[LiteLLM → LLM APIs]
        TAV[Tavily]
        OTEL[Jaeger / Langfuse]
    end
    FE -->|REST SSE| API
    FE -->|/api/otel| OTEL
    API --> MSG
    MSG --> AGT
    AGT --> LLM
    AGT --> tool_registry
    MSG --> RAG
    API --> MOD
    LLM --> LIT
    AGT --> TAV
    API --> PG
    API --> RD
    CEL --> PG
    CEL --> S3
    API --> OTEL
```

## 3. 后端分层

| 层 | 路径 | 职责 |
|----|------|------|
| API | `app/api/v1/*.py` | 路由、鉴权依赖、HTTP 模型 |
| Service | `app/services/*.py` | 业务逻辑 |
| Model | `app/models/*.py` | SQLAlchemy ORM |
| Schema | `app/schemas/*.py` | Pydantic DTO |
| Core | `app/core/` | config、metrics、security |
| DB | `app/db/` | session、Base |
| Migrations | `migrations/versions/` | Alembic |

### 3.1 核心服务

| 服务 | 文件 | 说明 |
|------|------|------|
| 流式对话 | `message_service.py` | SSE 编码、持久化、Langfuse |
| LLM | `llm_service.py` | mock / LiteLLM stream |
| Agent | `agent_service.py` | 意图 → FC → chat |
| Tool Registry | `tool_registry.py` | calculator / web_search |
| FC | `fc_service.py` | LiteLLM tools 单轮 |
| Token Plan | `hunyuan_token_plan_service.py` | sk-tp-* 路由 |
| Search | `search_service.py` | Tavily |
| Vision | `vision_service.py` + `attachment_service.py` | 多模态 content |
| Moderation | `moderation_service.py` | 输入/输出审核 |
| Usage/Quota | `usage_service.py`, `quota_service.py` | 计量限流 |

### 3.2 API 路由（`/api/v1`）

| 模块 | 前缀 | 要点 |
|------|------|------|
| auth | `/auth` | register, login, refresh |
| conversations | `/conversations` | CRUD + `POST .../messages` SSE |
| knowledge_bases | `/knowledge-bases` | RAG |
| uploads | `/uploads` | MinIO 预签名 |
| speech | `/speech` | STT/TTS/stream |
| images | `/images` | 文生图 |
| models | `/models` | 列表 |
| me | `/me` |  profile、合规导出删除 |
| admin/* | `/admin` | 管理子 API |

**OpenAI 兼容**：`POST /v1/chat/completions`（`openai_compat.py`）

**健康**：`GET /health/*`（`health.py`，非 v1 前缀）

## 4. 前端架构

| 层 | 路径 | 说明 |
|----|------|------|
| App Router | `src/app/` | 页面、layout |
| Components | `src/components/chat/` | ChatShell、ReasoningBlock、ToolCallBlock |
| Lib | `src/lib/` | api-client、sse、telemetry |
| Stores | `src/stores/` | Zustand |
| MSW | `src/mocks/` | `NEXT_PUBLIC_USE_MOCK` |
| E2E | `e2e/*.spec.ts` | Playwright |

### 4.1 SSE 客户端

`src/lib/sse.ts` 解析事件类型：`reasoning` | `content` | `tool_call` | `citation` | `done` | `error`，并注入 `traceparent`。

## 5. 数据模型（核心表）

| 表 | 用途 |
|----|------|
| users | 账户、role |
| conversations, messages | 对话；含 reasoning、tool_calls、citations |
| attachments, message_attachments | 文件 |
| knowledge_bases, documents, chunks | RAG |
| usage_logs | 用量 |
| api_keys | 外部 API |
| audit_logs, plans, subscriptions, billing_records | 管理与计费 |

## 6. LLM 路由设计

```text
model_registry id  →  llm_service._litellm_model_id()
                    →  _api_key_for() / _api_base_for()
                    →  should_use_mock()
```

特殊路由：

- `tokenplan/*` → Token Plan base + sk-tp- key
- `hunyuan/*` → 混元 OpenAI 兼容 base
- `dashscope/*` → DashScope（Qwen-VL）

## 7. Agent 决策链

```text
last_user_message
  → match_intent (calculator / web_search)
  → sandbox / image_gen / mcp regex
  → should_use_fc ? stream_with_tools : stream_chat
```

## 8. 可观测性

| 信号 | 实现 |
|------|------|
| Metrics | `app/core/metrics.py` → `/metrics` |
| Traces | OpenTelemetry OTLP → Jaeger :4318 |
| LLM | Langfuse SDK in `langfuse_tracing.py` |
| Alerts | Prometheus rules → Alertmanager |

## 9. 部署架构

### 9.1 本地开发

```text
docker compose: postgres, redis, minio
uvicorn :8000 + next dev :3000
optional: up-obs, up-security, langfuse-up
```

### 9.2 Kubernetes

- Chart：`infra/helm/chatgpt-clone`
- values：`values.yaml`, `values-kind.yaml`, `values-k3d-rollouts.yaml`, `values-security.yaml`
- Rollouts：Argo Rollouts canary（可选）

## 10. 安全设计

| 点 | 实现 |
|----|------|
| 认证 | JWT Bearer |
| 输入 | `prepare_send` → moderation + injection |
| 输出 | `filter_assistant_text` 持久化前 |
| 文件 | ClamAV on confirm |
| 密钥 | Vault + ESO 骨架（Helm） |

## 11. 测试挂钩

- 单测 mock DB：sqlite memory / pytest fixtures
- `ENV=test` 强制部分 mock
- Health 探针与 smoke 脚本见 [TEST_CASES.md](./TEST_CASES.md)

## 12. 扩展点

1. 新工具：注册 `tool_registry.RegisteredTool` + agent 意图或 FC schema
2. 新模型：`model_registry._MODELS` + Provider env 映射
3. 新探针：`health.py` + Bruno + Makefile smoke
