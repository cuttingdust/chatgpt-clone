# ChatGPT Clone — 类 ChatGPT 对话问答系统

一套支持多模型、流式输出、**思考过程展示(reasoning)**、RAG 知识库、Agent 工具调用、管理后台与计费的全功能对话问答系统。

**当前状态**：MVP 1.0（Phase 0–6）已交付验收。

## 文档导航

| 文档 | 说明 |
|------|------|
| [docs/README.md](docs/README.md) | 文档总索引 |
| [docs/PRODUCT_DESIGN.md](docs/PRODUCT_DESIGN.md) | 产品设计（用户旅程、功能模块、UX 决策） |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | 需求规格（FR/NFR、环境变量、约束） |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 代码与架构设计（分层、API、部署） |
| [docs/TEST_CASES.md](docs/TEST_CASES.md) | 测试用例（pytest / Vitest / E2E / Smoke） |
| [docs/ACCEPTANCE_REPORT.md](docs/ACCEPTANCE_REPORT.md) | MVP 验收报告 |
| [docs/PLAN.md](docs/PLAN.md) | 分 Phase 实施计划与进度 |
| [docs/runbooks/SLO.md](docs/runbooks/SLO.md) | SLO 与可用性 |
| [docs/runbooks/alerts.md](docs/runbooks/alerts.md) | 告警 Runbook |

## 技术栈

| 层级 | 技术 |
|---|---|
| 前端 | Next.js 14 (App Router) + TypeScript + Tailwind CSS + shadcn/ui + Zustand + TanStack Query + MSW |
| 后端 | Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic + Celery + Pydantic v2 |
| 存储 | PostgreSQL 16 (+ pgvector)、Redis 7、MinIO |
| AI   | LiteLLM(统一适配)+ LlamaIndex(RAG)+ LangChain(Agent) |
| 测试 | Pytest + httpx(后端)、Vitest + Playwright(前端)、Bruno(API 健康度) |
| 观测 | Prometheus + Grafana + Loki + OpenTelemetry + Langfuse |
| 部署 | Docker Compose(开发)→ Kubernetes(生产) |

## 项目结构(Monorepo)

```text
chatgpt-clone/
├── frontend/        # Next.js 应用
├── backend/         # FastAPI 应用
├── infra/           # docker-compose、nginx、k8s manifests、Bruno 健康度集合
├── docs/            # 架构、API、运行手册
├── scripts/         # 开发与运维脚本
├── .github/         # CI / PR 模板
├── Makefile         # 一键命令入口
├── .env.example     # 环境变量样板
└── README.md
```

## 快速开始

### 准备

- Docker Desktop ≥ 4.30(已开启 Compose v2)
- Node.js ≥ 20、pnpm ≥ 9(前端本地开发)
- Python ≥ 3.11、uv 或 poetry(后端本地开发)

### 第一次启动

```bash
# 1. 复制环境变量
cp .env.example .env

# 2. 启动全部依赖与服务
make up

# 3. 初始化数据库(创建表 + 注入种子超管账号)
make seed

# 4. 健康度一键检查
make health
```

启动完成后:

- 前端:<http://localhost:3000>
- 后端 API:<http://localhost:8000>
- API 文档:<http://localhost:8000/docs>
- 健康总览:<http://localhost:8000/health/summary>
- MinIO 控制台:<http://localhost:9001>(账号见 `.env`)

### 默认测试账号(种子超管)

| 字段 | 默认值 |
|---|---|
| 邮箱 | `admin@test.local` |
| 密码 | `Admin@123456` |
| 角色 | `super_admin` |

> 默认值仅在 `ENV=dev` 或 `ENV=test` 时自动注入。可通过 `.env` 中的 `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` 覆盖。生产环境若启用,首次登录强制改密。

## 常用命令(Makefile)

| 命令 | 作用 |
|---|---|
| `make up-deps`      | 启动依赖容器 (Postgres + Redis + MinIO) |
| `make up`           | 启动全部 docker-compose 服务 |
| `make down`         | 停止全部服务 |
| `make logs`         | 查看所有服务日志(实时跟随) |
| `make migrate`      | 跑 Alembic 迁移到 head |
| `make migration m="..."` | 生成新迁移 (autogenerate) |
| `make db-reset`     | 危险: 重置开发数据库 (drop + migrate + seed) |
| `make seed`         | 注入数据库种子(含超管账号) |
| `make health`       | 调用后端 `/health/summary` 一次性体检 |
| `make smoke`        | 跑 Bruno 健康度 + 接口 smoke 集合 |
| `make release-smoke` | Phase 5 工具链聚合 smoke |
| `make health-tools-live-smoke` | Live 后端 10 项 `/health/tools/*` |
| `make ops-live-smoke` | Prometheus + Jaeger 可观测验收 |
| `make token-plan-live` | Hy3 Token Plan 真实 API（需 sk-tp- key） |
| `make search-live` | Tavily 联网搜索真实 API |
| `make fe`           | 进入前端 dev 模式 |
| `make be`           | 进入后端 dev 模式 |
| `make test`         | 同时跑前后端单测 |
| `make e2e`          | 跑 Playwright E2E (需后端开着,推荐 `LLM_MOCK_MODE=always`) |
| `make e2e-install`  | 首次安装 Playwright Chromium |
| `make lint`         | 同时跑前后端 lint |

### 联调模式 (Phase 1.C 起)

前端默认接真实后端 (`NEXT_PUBLIC_USE_MOCK=false`)。如需离线 mock 走 MSW,把 `.env` 里改为 `true`。

后端在没有 LLM API key 时会自动回落到 mock 流式应答 (`LLM_MOCK_MODE=auto`);也可手动强制:

```bash
LLM_MOCK_MODE=always uvicorn app.main:app --reload --port 8000
```

### 文件上传 (Phase 2.D 起)

头像上传走 **预签名 URL 直传 MinIO**:

```
浏览器 → POST /api/v1/uploads/avatar/presign  → 拿到 PUT URL
浏览器 → PUT <upload_url> (raw bytes)         → 直接打 MinIO,绕过 API
浏览器 → POST /api/v1/uploads/avatar/confirm  → 后端写 users.avatar_url
```

- 限制: JPG/PNG/WebP,≤ 2 MiB
- 桶 `chatgpt-files` 的 `avatars/*` 前缀对外公开读(其它前缀保持私有)
- 本地: 需 `make up-deps` 起 MinIO,并 `make migrate` 应用 `0002_user_avatar`
- 控制台 URL: <http://localhost:9001>  账号: `minioadmin / minioadmin`

## 开发流程约定

1. **先前端后后端**:每个 Phase 先用 MSW Mock 把前端跑通,再实现后端,最后切换 `NEXT_PUBLIC_USE_MOCK=false` 联调。
2. **健康度优先**:每个新组件接入,必须同步实现 `/health/<组件>` 探针并加入 Bruno smoke 集合。
3. **思考过程一等公民**:`messages` 表预留 `reasoning_content` / `reasoning_tokens` / `reasoning_duration_ms` 字段;SSE 流分 `reasoning` / `content` 事件类型。
4. **子 Phase 即一个 PR**:每个子 Phase 单独 PR,绑定 Issue 编号,通过 CI 后合入。

## 路线图

| Phase | 目标 | 状态 |
|---|---|---|
| 0 | 项目骨架与基础设施 | ✅ |
| 1 | MVP 对话(含 reasoning + SSE) | ✅ |
| 2 | 多模型、富文本、文件上传 | ✅ |
| 3 | 知识库 / RAG | ✅ |
| 4 | 管理后台与计费 | ✅ |
| 5 | Agent / 多模态 / 移动端 | ✅ |
| 6 | K8s、可观测性、安全、备份 | ✅ |

详见 [docs/PLAN.md](docs/PLAN.md) 与 [docs/ACCEPTANCE_REPORT.md](docs/ACCEPTANCE_REPORT.md)。

## 协议

MIT(待补)
