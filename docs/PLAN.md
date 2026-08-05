---
name: ChatGPT-like Q&A System Plan
overview: 类 ChatGPT 多用户对话问答系统的完整规划。按 Phase 拆分,每个 Phase 内再细分子 Phase,采用「先前端(含 Mock)→ 再后端 → 再联调与健康度测试」的节奏推进。支持流式输出、思考过程展示、RAG、Agent、管理后台等。
todos:
  - id: phase0_bootstrap
    content: "Phase 0: 项目骨架、Monorepo、Docker Compose、CI/CD、健康检查框架"
    status: completed
  - id: phase1_mvp
    content: "Phase 1 MVP: 前端 UI(Mock)→ 后端鉴权 + RBAC + 种子超管 → SSE 流式对话 + 思考过程展示 → 联调与健康度测试"
    status: completed
  - id: phase2_multi_model
    content: "Phase 2: 多模型适配、富文本渲染、Prompt 模板、文件上传"
    status: completed
  - id: phase3_rag
    content: "Phase 3 RAG: 知识库管理、文档解析、向量检索、引用溯源"
    status: completed
  - id: phase4_admin
    content: "Phase 4: 管理后台、用量计量、配额限流、计费、审计"
    status: completed
  - id: phase5_advanced
    content: "Phase 5: Agent 工具调用、多模态(Vision/语音)、移动端 PWA"
    status: completed
  - id: phase6_ops
    content: "Phase 6: K8s 化、可观测性、安全加固、灰度发布"
    status: completed
  - id: phase6_metrics
    content: "Phase 6.2: Prometheus /metrics + HTTP 中间件"
    status: completed
  - id: phase6_obs_stack
    content: "Phase 6.2: docker-compose Prometheus + Grafana 栈"
    status: completed
  - id: phase6_otel
    content: "Phase 6.2: OpenTelemetry 后端 + Jaeger"
    status: completed
  - id: phase6_otel_fe
    content: "Phase 6.2: OpenTelemetry 前端贯穿 (browser → Jaeger, traceparent → backend)"
    status: completed
  - id: phase6_langfuse
    content: "Phase 6.2: Langfuse LLM tracing + default prompt seed"
    status: completed
  - id: phase6_helm
    content: "Phase 6.1: Helm Chart MVP (backend + frontend)"
    status: completed
  - id: phase6_security
    content: "Phase 6.3: Prompt 注入 + mock 内容审核 + ClamAV 扫描 MVP"
    status: completed
  - id: phase6_compliance
    content: "Phase 6.4: Postgres 备份 + 用户导出/删除 + k6 smoke + SLO runbook"
    status: completed
  - id: phase6_hpa_pdb
    content: "Phase 6.1: Helm HPA + PDB（values-kind 示例）"
    status: completed
  - id: phase5_backlog_tts_hybrid
    content: "Phase 5: TTS 混合策略（浏览器优先 + 后端 fallback）"
    status: completed
  - id: phase5_backlog_tts_stream
    content: "Phase 5: TTS 流式播放（Edge-TTS chunk + 边收边播）"
    status: completed
isProject: false
---

## 设计原则

1. **先前端后后端**:每个 Phase 内先用 Mock 数据把前端跑通(确认 UI/UX),再实现后端真实接口,最后联调。前端不会被后端阻塞,UI 决策更早暴露。
2. **健康度测试贯穿全程**:每个 Phase 都要交付对应的 `/health/*` 探针与自动化 smoke test。
3. **子 Phase 1~3 天可交付**:每个子 Phase 都是一个独立 PR 的粒度,便于评审与回滚。
4. **思考过程一等公民**:从 Phase 1 开始就预留 reasoning 字段与展示组件,避免后期改造。

---

## 维护阶段快照（截至 2026-08-05）

> 计划来源：home 机器 Cursor 原始计划 `~/.cursor/plans/chatgpt-like_q&a_system_plan_85b36854.plan.md`。仓库中的本文档是持续维护版本，也是当前开发计划的唯一基线。

Phase 0–6 已全部完成，项目进入兼容性升级、体验修复和运行手册完善阶段。最近完成：

| 维护项 | 状态 | 结果 |
|--------|------|------|
| DeepSeek 模型升级 | ✅ | 默认模型同步到 DeepSeek V4 Flash / Pro，并兼容 reasoning、正文和工具调用流 |
| 小米 MiMo V2.5 | ✅ | 新增独立多模态模型入口，支持图片理解并使用专属 Key/Base URL 配置 |
| 前端工具链升级 | ✅ | Next.js 16.3、React 19.2，生产构建和 Docker Playwright E2E 可用 |
| 流式等待反馈 | ✅ | 发送后立即显示“正在等待模型…”，首段 reasoning/content/tool_call 到达后切换状态 |
| 开发环境文档 | ✅ | 新增 WSL 依赖安装、本地启动验收和代理 `502` 排障说明 |
| 回归基线 | ✅ | 后端 pytest 202 项、前端 Vitest 69 项通过；Ruff、Mypy、ESLint、TypeScript、Alembic 检查通过 |

后续任务继续遵循原 Cursor 计划的四条原则：先前端 Mock 后后端、健康检查贯穿、子阶段可独立交付、推理过程作为一等数据流。每项改动完成时同步更新本文档和相应测试/Runbook。

## MVP 收尾快照（截至 2026-05-29）

> **收尾文档**：[docs/README.md](./README.md)（产品设计 / 需求 / 架构 / 测试用例 / 验收报告）

> 说明:✅ 已完成并手动测试通过 · 🟡 部分完成 / MVP · ⬜ 未开始 · 📋 已列入后期 Backlog

| Phase | 状态 | 摘要 |
|-------|------|------|
| **0** 骨架 | ✅ | Monorepo、docker-compose、Makefile、health 框架、CI 雏形 |
| **1** MVP | ✅ | 鉴权/RBAC、SSE 流式、ReasoningBlock、会话 CRUD、联调 Live |
| **2** 多模型 | ✅ | LiteLLM 多模型、富文本(Markdown/KaTeX/代码高亮)、附件上传 |
| **3** RAG | ✅ | 知识库、文档解析/切片、向量检索、引用角标、KbPicker |
| **4** 管理/计费 | ✅ | Admin 子站、用量/配额/限流、API Key、审计/套餐、健康看板 |
| **5** Agent/多模态 | ✅ | Phase 5 完成（MCP/沙箱/文生图/圈选/TTS/FC/Token Plan） |
| **6** 生产化 | ✅ | Helm/k3d/Rollouts、可观测、安全、备份告警 MVP 完成 |

**测试概况（最近一次）**: 后端 pytest ~100+ · 前端 Vitest ~51 · Playwright E2E 8 项通过 · smoke 可用

### Phase 5 明细

| 子项 | 状态 | 备注 |
|------|------|------|
| **5.A** Agent 工具链 UI | ✅ | `tool_call` SSE、`ToolCallBlock`、DB 持久化 `messages.tool_calls` |
| **5.A** 计算器 Agent | ✅ | `tool_service` + `agent_service` + `/health/tools/calculator` |
| **5.A** 联网搜索 Agent | ✅ | Tavily + mock fallback + `/health/tools/web_search` |
| **5.A** Vision 图片附件 | ✅ | 多模态消息、缩略图、GPT-4o 等模型标记 |
| **5.A** Vision 圈选提问 | ✅ | `ImageRegionLightbox` 框选 → 裁剪上传 → 多模态提问 |
| **5.A** 语音输入 | ✅ | Web Speech API + **Whisper 后端 STT**（`NEXT_PUBLIC_USE_BACKEND_STT`） |
| **5.A** TTS 朗读 | ✅ | 浏览器优先 + 混合 fallback + **流式播放**（MSE MP3） |
| **5.A** PWA + 移动端 | ✅ | `manifest.ts`、侧边栏抽屉、safe-area、Dropdown Portal 修复 |
| **5.B** Whisper STT | ✅ | `POST /api/v1/speech/transcribe`、`/health/tools/stt` |
| **5.B** Edge-TTS | ✅ | `POST /speech/synthesize` + **`/synthesize/stream`**、MSE 边收边播、内存缓存 |
| **5.B** 混元直连 API | ✅ | `HUNYUAN_API_KEY`（非 Token Plan） |
| **5.B** MCP Client | ✅ | stdio 接入 + mock `echo`/`time` + `/health/tools/mcp` |
| **5.B** Docker 代码沙箱 | ✅ | `/run python` + Docker 隔离 + mock fallback |
| **5.B** 文生图 | ✅ | DALL·E + mock + MinIO + `/draw` + `/health/tools/image_gen` |
| **5.B** Hy Token Plan 网关 | ✅ | TokenHub `sk-tp-*` + `tokenplan/hy3-preview` + `make token-plan-smoke` |
| **5.B** Function Calling 框架 | ✅ | `tool_registry` + `fc_service` + `make agent-fc-smoke` |
| **5.C** E2E 联调 | ✅ | Playwright `e2e/phase5.spec.ts` + `chat-flow.spec.ts`（8 项通过） |
| **5.C** `/health/tools:*` | ✅ | calculator … token_plan / agent_fc（Bruno 60–72）+ CI curl |

### 语音相关 env 约定（当前）

```env
# 语音输入: true=后端 Whisper（国内推荐）; false=浏览器 Web Speech
NEXT_PUBLIC_USE_BACKEND_STT=false

# 朗读: false=仅浏览器 | true=仅后端 Edge-TTS | auto/unset=混合（浏览器优先，失败 fallback 后端）
NEXT_PUBLIC_USE_BACKEND_TTS=auto

STT_MOCK_MODE=auto          # 无 OPENAI_API_KEY 时 mock 转写
TTS_MOCK_MODE=auto          # test 环境 mock；dev 默认走 Edge-TTS
EDGE_TTS_VOICE=zh-CN-XiaoxiaoNeural
```

**设计决策**: 语音输入(STT)与朗读(TTS)**已解耦**——可 STT 走后端、TTS 仍用浏览器,避免朗读变慢。

---

## 后期待办（Backlog）

> Phase 0–6 MVP 已验收，详见 [ACCEPTANCE_REPORT.md](./ACCEPTANCE_REPORT.md)。以下为可选增强，不阻塞收尾。

| 优先级 | 项 | 说明 |
|--------|-----|------|
| ~~P2~~ | ~~**TTS 流式播放**~~ | ✅ `/speech/synthesize/stream` + MediaSource 边收边播 |
| ~~P2~~ | ~~**TTS 混合策略**~~ | ✅ 浏览器 `speechSynthesis` 优先; 失败时 fallback Edge-TTS（`use-read-aloud` + `getTtsMode()`） |
| ~~P3~~ | ~~Vision 圈选提问~~ | ✅ 图片预览框选 + 裁剪附件 + 问题输入（pending / 历史消息） |
| P3 | ~~Hy Token Plan 网关~~ | ✅ TokenHub `sk-tp-*` + `make token-plan-smoke` |
| ~~P3~~ | ~~MCP Client~~ | ✅ mock + `MCP_SERVERS` stdio；聊天 `/mcp echo {...}` |
| P3 | Docker 沙箱 | ✅ `/run python` + Docker 隔离 + mock fallback |
| P3 | 文生图 | ✅ DALL·E + mock + `make image-gen-smoke` |

---

## 总体架构

```mermaid
flowchart LR
    User[Browser] --> Nginx
    Nginx --> FE[Next.js]
    FE -->|SSE / REST| Gateway[FastAPI Gateway]
    Gateway --> Auth
    Gateway --> ChatSvc
    Gateway --> RagSvc
    Gateway --> AdminSvc
    Gateway --> HealthSvc[Health Checks]

    ChatSvc --> Adapter[LiteLLM Adapter]
    Adapter --> R1[DeepSeek-R1 reasoning]
    Adapter --> Claude[Claude thinking]
    Adapter --> Others[GPT-4o / Qwen / GLM ...]

    ChatSvc --> PG[(Postgres + pgvector)]
    ChatSvc --> Redis[(Redis)]
    RagSvc --> PG
    Gateway --> Celery[Celery Workers] --> MinIO[(MinIO)]

    HealthSvc -.探针.-> PG
    HealthSvc -.探针.-> Redis
    HealthSvc -.探针.-> Adapter
    HealthSvc -.探针.-> MinIO
```

### 全局技术栈

- **前端**:Next.js 14 (App Router) + TS + Tailwind + shadcn/ui + Zustand + TanStack Query + MSW(Mock)
- **后端**:Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic + Celery + Pydantic v2
- **存储**:PostgreSQL 16 + pgvector,Redis 7,MinIO
- **AI**:LiteLLM(统一适配)+ LlamaIndex(RAG)+ LangChain(Agent)
- **测试**:Pytest + httpx(后端)、Vitest + Playwright(前端)、k6(压测)、Newman(API 健康)
- **观测**:Prometheus + Grafana + Loki + OpenTelemetry + Langfuse

### 全局路线图

```mermaid
gantt
    title 整体推进(约 12 周)
    dateFormat YYYY-MM-DD
    section Phase 0
    项目骨架与基础设施 :p0, 2026-05-20, 5d
    section Phase 1
    MVP 对话(含思考过程) :p1, after p0, 12d
    section Phase 2
    多模型与富文本体验  :p2, after p1, 10d
    section Phase 3
    知识库 / RAG        :p3, after p2, 15d
    section Phase 4
    管理后台与计费      :p4, after p3, 10d
    section Phase 5
    Agent 与多模态      :p5, after p4, 14d
    section Phase 6
    生产化运维(并行)  :p6, after p2, 30d
```

---

## 接口健康度测试体系(贯穿所有 Phase)

### 健康检查端点

- `GET /health/live` — 存活探针(立即返回,K8s liveness 用)
- `GET /health/ready` — 就绪探针(检查依赖,K8s readiness 用)
- `GET /health/db` — Postgres 连通 + 简单查询耗时
- `GET /health/redis` — Redis PING + 读写延迟
- `GET /health/llm` — 各模型供应商 ping(可缓存 30s,避免烧钱)
- `GET /health/vector` — pgvector / 向量库可用性
- `GET /health/storage` — MinIO/S3 可用性
- `GET /health/celery` — Celery worker 心跳
- `GET /health/summary` — 汇总所有子项,带各项 latency / status / lastCheckedAt

### 输出契约(统一格式)

```json
{
  "status": "ok | degraded | down",
  "checks": {
    "db": { "status": "ok", "latencyMs": 5 },
    "redis": { "status": "ok", "latencyMs": 1 },
    "llm:deepseek": { "status": "ok", "latencyMs": 320 }
  },
  "version": "1.0.0",
  "checkedAt": "2026-05-19T13:00:00Z"
}
```

### 自动化测试三层

1. **单元测试**:每个 health 检查器有独立单测(mock 依赖)
2. **集成测试**:`pytest` 起真实容器(testcontainers),验证端到端连通
3. **Smoke 测试**:`Newman / Bruno` 在 CI 中跑健康集合,部署后立即跑一次

### 前端健康看板(管理后台)

- `/admin/health` 页面实时刷新各组件状态
- 红/黄/绿三色 + 延迟趋势小折线
- 异常时邮件 / Webhook 告警

### 持续监控

- Prometheus 抓 `/metrics`,Grafana 展示
- 探针失败超过阈值触发 PagerDuty / 钉钉机器人

---

## 思考过程展示(Reasoning / Thinking)

### 适配的模型类型

- **DeepSeek-R1 系列**:`reasoning_content` 字段
- **Claude 3.5+ 扩展思考**:`thinking` content blocks
- **OpenAI o1 / o3**:`reasoning_summary`(API 暴露的部分)
- **自定义 CoT 提示**:其他模型可通过 `<think>...</think>` 标签自封装

### 数据流

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as ChatService
    participant LLM as LiteLLM
    FE->>BE: POST /messages (stream=true)
    BE->>LLM: chat.completions.create
    LLM-->>BE: chunk { reasoning_delta }
    BE-->>FE: SSE event=reasoning, data=...
    LLM-->>BE: chunk { content_delta }
    BE-->>FE: SSE event=content, data=...
    LLM-->>BE: chunk { finish, usage }
    BE-->>FE: SSE event=done, data={ tokens, cost }
    BE->>DB: persist reasoning_content + content
```

### 前端组件

- `<ReasoningBlock>` 折叠区:
  - 默认折叠,显示「思考中… / 已思考 12s」
  - 展开后显示推理过程文本(灰色、等宽字体、可复制)
  - 推理结束折叠按钮变为「查看思考过程」
- 推理与正文不同的视觉层次,移动端默认隐藏

### 后端

- SSE 多事件类型:`reasoning` / `content` / `tool_call` / `done` / `error`
- `messages` 表新增 `reasoning_content TEXT`、`reasoning_tokens INT`、`reasoning_duration_ms INT`
- 用户可在「设置」里全局关闭「显示思考过程」

---

## Phase 0 — 项目骨架与基础设施(1 周)

### 0.1 仓库与目录(0.5 天)
- Monorepo:`frontend/` `backend/` `infra/` `docs/`
- 根 `Makefile`、`.env.example`、`README.md`、PR 模板

### 0.2 前端骨架(1 天)
- `pnpm create next-app` + TS + Tailwind + shadcn/ui
- 接入 `MSW`(Mock Service Worker),配置 mock 开关 `NEXT_PUBLIC_USE_MOCK=true`
- 路径别名、ESLint + Prettier、Vitest + Playwright 雏形

### 0.3 后端骨架(1 天)
- FastAPI 应用结构:`app/{api,core,models,services,workers,health}`
- SQLAlchemy 2.0 + Alembic 初始化
- Pytest + httpx + testcontainers 雏形
- 实现 `/health/live`、`/health/ready` 基础端点

### 0.4 基础设施 docker-compose(1 天)
- Postgres 16(开启 pgvector)、Redis 7、MinIO
- 前端 + 后端 Dockerfile
- `make up` 一键起所有服务

### 0.5 CI/CD 与健康度集成(1 天)
- GitHub Actions:lint / test / build / image push
- Bruno 集合 `infra/health-smoke.bru`(健康端点 smoke test),CI 部署后自动运行
- 分支保护

### 验收
- `make up` 后:前端 3000 可访问、后端 `/health/summary` 全绿、CI 全绿

---

## Phase 1 — MVP:可用的对话(含思考过程)(约 2.5 周)

> 节奏:**前端 Mock → 后端实现 → 联调 → 健康度补全**

### 1.A 前端 Mock 阶段(约 5 天)

#### 1.A.1 设计语言与布局骨架(0.5 天)
- 选定品牌色、字体、间距
- 主布局:左侧抽屉(会话列表)+ 右侧对话区 + 顶部模型选择占位

#### 1.A.2 登录 / 注册页 + Mock(1 天)
- 表单(react-hook-form + zod)
- MSW mock `/auth/login`、`/auth/register`、`/auth/me`,内置 `admin@test.local` mock 用户(role=`super_admin`)
- 登录态用 Zustand 持久化(localStorage)

#### 1.A.3 会话列表与对话窗体(1 天)
- 列表、空状态、新建/重命名/删除(全部走 mock)
- 消息气泡:user / assistant 两种样式,Markdown 基础渲染

#### 1.A.4 流式渲染 + 思考过程组件(1.5 天)
- MSW 模拟 SSE:逐字推送 `reasoning` 与 `content` 事件
- `<ReasoningBlock>` 折叠组件(显示「思考中… 12s」→ 展开推理 → 折叠)
- 打字机光标、停止按钮、重新生成

#### 1.A.5 角色与导航守卫(0.5 天)
- 路由守卫:未登录跳 `/login`
- 根据 `role` 显示「管理后台」入口占位
- 「设置」面板:显示/隐藏思考过程开关(本地存储)

#### 1.A.6 前端单元 + E2E 测试(0.5 天)
- Vitest 覆盖关键 hooks
- Playwright 覆盖「登录 → 发消息 → 看到思考与回答 → 停止」核心链路(走 mock)

**验收**:前端独立可演示,即使后端没好,也能完整跑通主流程。

---

### 1.B 后端实现阶段(约 5 天)

#### 1.B.1 用户与 RBAC(1 天)
- `users(id, email, password_hash, role, is_active, last_login_at, ...)`
- 角色枚举 `super_admin / admin / user`
- `bcrypt` 密码哈希、JWT(access + refresh)
- 依赖注入 `get_current_user`、`require_role(...)` 装饰器
- 接口:`/auth/register`、`/auth/login`、`/auth/refresh`、`/auth/me`

#### 1.B.2 种子超管账号(0.5 天)
- `backend/scripts/seed.py`,幂等创建 `admin@test.local` / `Admin@123456`
- `.env`:`SEED_ADMIN_EMAIL`、`SEED_ADMIN_PASSWORD` 可覆盖
- `make seed` 命令;后端启动时若 `ENV in {dev,test}` 自动 seed
- 生产环境若启用,首次登录强制改密

#### 1.B.3 会话与消息模型(0.5 天)
- `conversations(id, user_id, title, model, system_prompt, created_at, updated_at)`
- `messages(id, conversation_id, parent_id, role, content, reasoning_content, reasoning_tokens, tokens, status, created_at)`
- Alembic migration

#### 1.B.4 会话 CRUD 接口(0.5 天)
- `POST /conversations`、`GET /conversations`、`PATCH /conversations/{id}`、`DELETE /conversations/{id}`
- `GET /conversations/{id}/messages`

#### 1.B.5 SSE 流式对话(含 reasoning 分流)(1.5 天)
- LiteLLM 接入首个模型(推荐 DeepSeek-R1,既有 reasoning 又便宜)
- `POST /conversations/{id}/messages` 返回 `text/event-stream`
- 事件类型:`reasoning` / `content` / `done` / `error`
- 入库:在 `done` 时落盘 reasoning + content + token 统计
- 中断:客户端断连即停止生成
- Nginx 配置 `proxy_buffering off`

#### 1.B.6 健康检查扩充(0.5 天)
- `/health/db`、`/health/redis`、`/health/llm`(带 30s 缓存)
- `/health/summary` 汇总
- 给 Prometheus 暴露 `/metrics`

#### 1.B.7 后端单元 + 集成测试(0.5 天)
- Pytest:auth、RBAC、SSE 流转(用 mock LLM)
- testcontainers 跑真实 Postgres + Redis 的集成测试

**验收**:`curl` 健康端点全绿;`pytest` 全过;`/conversations/{id}/messages` 用 curl 能看到流式输出。

---

### 1.C 联调与健康度阶段(约 2 天)

#### 1.C.1 切换 MSW 为真实接口(0.5 天)
- 关掉 `NEXT_PUBLIC_USE_MOCK`
- 修正类型与字段不匹配
- 浏览器 EventSource / fetch ReadableStream 验证

#### 1.C.2 端到端 E2E(0.5 天)
- Playwright 跑「用 `admin@test.local` 登录 → 新建会话 → 提问 → 看到思考 → 看到回答 → 历史持久化」

#### 1.C.3 健康度 Smoke 集合(0.5 天)
- Bruno/Newman 集合:`/health/*` + 「登录 → 发一条消息」端到端
- CI 部署后自动跑,失败回滚

#### 1.C.4 错误处理与边界(0.5 天)
- LLM 超时 / 429 / 余额不足提示
- Token 超长截断
- SSE 断连自动重连(可选)

**Phase 1 验收**
- `admin@test.local` 登录后可见管理入口
- 普通用户注册 / 登录 / 发消息全流程通畅
- 思考过程可看可隐藏
- 所有健康端点绿色;CI smoke 全绿

---

## Phase 2 — 多模型 + 富文本 + 文件上传(约 2 周)

### 2.A 前端 Mock(约 4 天)

#### 2.A.1 模型选择与参数面板(1 天)
- 顶部下拉:DeepSeek-R1 / GPT-4o / Claude / Qwen / GLM 等
- 抽屉式参数面板:Temperature、Max Tokens、Top-p、System Prompt
- Mock 返回不同模型不同回答风格

#### 2.A.2 富文本渲染升级(1.5 天)
- `shiki` 代码高亮 + 复制 + 折叠
- `rehype-katex` 数学公式
- `mermaid` 图表
- 表格、引用、任务列表、脚注

#### 2.A.3 Prompt 模板库(0.5 天)
- 模板列表、搜索、一键应用、收藏
- 内置 10+ 通用模板

#### 2.A.4 文件上传 UI(1 天)
- 拖拽 / 点击 / 粘贴
- 上传进度、缩略图、PDF 首页预览
- 附件气泡

### 2.B 后端实现(约 4 天)

#### 2.B.1 LiteLLM 适配层(1 天)
- 统一 `chat.completions` 接口
- `model_providers(id, name, base_url, api_key_enc, enabled, default_params)`
- 失败 fallback 路由

#### 2.B.2 Token 计量与上下文裁剪(0.5 天)
- `tiktoken` + 各家计算
- 「system + 最近 N 轮 + 摘要」策略

#### 2.B.3 Prompt 模板 CRUD(0.5 天)
- `prompt_templates(id, user_id, name, content, visibility)`

#### 2.B.4 文件上传与解析(1.5 天)
- `POST /files` → MinIO
- Celery 任务:文本提取、缩略图、OCR
- `attachments(id, user_id, filename, mime, object_key, parsed_text, status)`

#### 2.B.5 健康度补充(0.5 天)
- `/health/llm:*`(每家模型一项)
- `/health/storage`、`/health/celery`

### 2.C 联调与健康度(约 2 天)

- 切真接口、E2E 多模型对话
- Bruno 集合:多模型 ping、文件上传、解析任务
- 「主模型故障 → fallback 备用」演练

**验收**
- 切换模型不丢上下文
- 公式 / 代码 / 图表 渲染漂亮
- PDF 上传后可被模型读取并回答

---

## Phase 3 — 知识库 / RAG(约 3 周)

### 3.A 前端 Mock(约 5 天)

#### 3.A.1 知识库列表与创建(1 天)
#### 3.A.2 文档管理与上传进度(1.5 天)
#### 3.A.3 切片预览(1 天)
#### 3.A.4 对话中选择知识库 + 引用角标(1.5 天)

### 3.B 后端实现(约 8 天)

#### 3.B.1 数据模型(0.5 天)
- `knowledge_bases`、`documents`、`chunks(embedding vector(1024))`

#### 3.B.2 文档解析(2 天)
- `Unstructured` / `MinerU` / `PaddleOCR`
- Celery 任务流:解析 → 切片 → 入库

#### 3.B.3 Embedding 与向量化(1.5 天)
- `bge-m3` 本地 或 `text-embedding-3-large`
- pgvector 索引(ivfflat / hnsw)

#### 3.B.4 混合检索 + Rerank(2 天)
- BM25(`pg_trgm` / `ts_vector`)+ 向量 cosine
- `bge-reranker-v2-m3`

#### 3.B.5 RAG 拼装与溯源(1.5 天)
- Top-K 注入 prompt,返回 `citations: [{chunk_id, document_id, page, snippet}]`

#### 3.B.6 健康度(0.5 天)
- `/health/vector`、`/health/embedding`

### 3.C 联调与健康度(约 3 天)
- E2E:上传 PDF → 等待解析 → 提问 → 看到引用角标 → 点击溯源
- 召回质量评测(小数据集)

---

## Phase 4 — 管理后台 + 计费配额(约 2 周)

### 4.A 前端 Mock(约 4 天)

#### 4.A.1 Admin 子站布局(0.5 天)
#### 4.A.2 用户管理(1 天)
#### 4.A.3 模型管理 + API Key(1 天)
#### 4.A.4 用量报表 + 图表(1 天)
#### 4.A.5 健康看板页面 `/admin/health`(0.5 天)

### 4.B 后端实现(约 4 天)

#### 4.B.1 用量计量(1 天)
- `usage_logs(user_id, model, prompt_tokens, completion_tokens, reasoning_tokens, cost, latency)`

#### 4.B.2 配额与限流(1 天)
- Redis 滑动窗口 + 用户级 Token 配额

#### 4.B.3 API Key 与外部调用(1 天)
- `api_keys` 表 + OpenAI 兼容接口

#### 4.B.4 审计日志 + 计费(1 天)
- `audit_logs`、`plans`、`subscriptions`、`billing_records`(支付集成可选)

### 4.C 联调与健康度(约 2 天)
- 跑满配额 → 前端正确提示
- 健康看板实时反映组件状态

---

## Phase 5 — Agent + 多模态 + 移动端(约 2~3 周) ✅ 完成

### 5.A 前端 Mock(约 5 天)
- ✅ Agent 调用链可视化(展开/折叠工具步骤)
- ✅ Vision 图片预览 + **圈选提问**（拖拽框选 → 裁剪 PNG → 附加发送）
- ✅ 语音输入(Web Speech + 可选后端 STT)
- ✅ TTS 朗读(浏览器 + Edge-TTS 混合 fallback + **流式播放**)
- ✅ PWA + 移动端响应式(抽屉侧边栏、manifest、Dropdown Portal)

### 5.B 后端实现(约 6 天)
- ✅ Function Calling / Tool Use 框架（`tool_registry` + `fc_service`；calculator + web_search MVP + `make agent-fc-smoke`）
- ✅ 内置工具:✅ 计算器、✅ 联网搜索(Tavily)、✅ **代码沙箱(Docker)**
- ✅ MCP Client 接入（mock + stdio、`make mcp-smoke`）
- 🟡 Vision(GPT-4o 等 multimodal MVP); ✅ Qwen-VL 深度适配（`dashscope/qwen-vl-max` + `make vision-smoke`）
- ✅ Whisper STT(`POST /speech/transcribe`)
- ✅ Edge-TTS(`POST /speech/synthesize` + **`/synthesize/stream`**; MSE 边收边播)
- ✅ 文生图(DALL·E + mock + MinIO、`make image-gen-smoke`)
- ✅ Hy Token Plan 网关（`HUNYUAN_TOKEN_PLAN_*` + `tokenplan/hy3-preview` + `make token-plan-smoke`）

### 5.C 联调与健康度(约 3 天)
- ✅ E2E: `frontend/e2e/phase5.spec.ts` + `chat-flow.spec.ts`
- ✅ `/health/tools:*`: calculator、web_search、stt、tts、mcp、sandbox、image_gen、vision、token_plan、**agent_fc**（Bruno 60–72）
- ✅ 聚合验收：`make release-smoke`

---

## Phase 6 — 生产化运维(并行,贯穿后期,约 4 周) ✅ MVP 完成

### 6.1 K8s 化(1 周)
- ✅ Helm Chart MVP（`infra/helm/chatgpt-clone`：backend + frontend + probes + Ingress 可选）
- ✅ HPA + PDB（`backend/frontend-hpa.yaml`、`backend/frontend-pdb.yaml`；`make helm-smoke-autoscale` + `values-kind.yaml`）
- 🟡 kind 本地集群 — Mac blocker；**k3d 替代**（`make k3d-up`）
- ✅ 蓝绿/金丝雀（Argo Rollouts 可选、`values-rollouts.yaml`、`make helm-rollouts-smoke`）
- ✅ k3d + Argo Rollouts 联调（`values-k3d-rollouts.yaml`、`make k3d-rollouts-up` / `k3d-rollouts-smoke`）

### 6.2 可观测性(1 周)
- ✅ Prometheus `/metrics`（HTTP 计数/延迟 + `app_info`）
- ✅ docker-compose Prometheus + Grafana + Jaeger（`make up-obs` / `make obs-smoke`）
- ✅ OpenTelemetry 后端 → Jaeger OTLP（Live 验收：`make trace-smoke` 通过）
- ✅ OpenTelemetry 前端贯穿（`frontend/src/lib/telemetry.ts` + `/api/otel` proxy → Jaeger，`traceparent` 注入 `api-client`/`sse`）
- ✅ Langfuse 沉淀 Prompt 评测（`langfuse_tracing` + `make langfuse-setup` 本地自建 / Cloud + `langfuse-seed` / `langfuse-smoke`）

### 6.3 安全加固(1 周)
- ✅ Prompt 注入检测 + mock 内容审核（`moderation_service` → `prepare_send` / OpenAI API；`make security-smoke`）
- ✅ ClamAV 文件扫描（`scan_service` → 附件/知识库 confirm；`make up-security` / `clamav-smoke`）
- ✅ Azure/阿里云内容审核（`MODERATION_PROVIDER=azure|aliyun` + `make moderation-providers-smoke`）
- ✅ 输出侧内容审核 MVP（`CONTENT_MODERATION_OUTPUT_ENABLED` + `filter_assistant_text`）
- ✅ WAF 骨架（Ingress ModSecurity + `values-security.yaml`、`make helm-security-smoke`）
- ✅ Vault 骨架（dev Vault + External Secrets、`make vault-smoke`）

### 6.4 备份与合规(1 周)
- ✅ Postgres 逻辑备份（`infra/backup/pg-backup.sh` + `make backup-pg` / `backup-smoke`；含 pgvector）
- ✅ 用户数据导出与删除（`GET /me/export`、`DELETE /me/account`、admin 导出/删除；`make compliance-smoke`）
- ✅ k6 smoke + SLO/告警 Runbook（`infra/loadtest/k6/`、`docs/runbooks/SLO.md`）
- ✅ 定时 CronJob（compose profile `backup` + Helm `backup.*`）、MinIO 对象镜像（`make backup-minio`）、Alertmanager（`make up-obs` / `obs-smoke`）、Slack 通知（`SLACK_WEBHOOK_URL` + `make alerts-notify-smoke`）、PagerDuty（`PAGERDUTY_ROUTING_KEY` + `make alerts-pagerduty-smoke`）
- ✅ S3 离站备份 + Pushgateway 指标 + 备份告警（`make backup-prod-smoke`）

---

## 数据模型最终态

- 账户:`users`、`api_keys`、`audit_logs`
- 对话:`conversations`、`messages`(含 `reasoning_content`)、`attachments`、`message_attachments`
- 模型:`model_providers`、`prompt_templates`
- 知识库:`knowledge_bases`、`documents`、`chunks`
- 计费:`plans`、`subscriptions`、`usage_logs`、`billing_records`

---

## 关键约定汇总

- **SSE 事件类型**:`reasoning`、`content`、`tool_call`、`citation`、`done`、`error`
- **健康检查统一返回**:`{ status, checks: {...}, version, checkedAt }`
- **种子超管账号**:`admin@test.local` / `Admin@123456`(可 env 覆盖)
- **Mock 开关**:`NEXT_PUBLIC_USE_MOCK=true|false`
- **语音 STT**:`NEXT_PUBLIC_USE_BACKEND_STT` + `STT_MOCK_MODE` + `OPENAI_API_KEY`(Whisper)
- **朗读 TTS**:`NEXT_PUBLIC_USE_BACKEND_TTS` — `false` 仅浏览器 / `true` 仅 Edge-TTS / `auto` 混合 fallback（推荐）
- **环境矩阵**:`dev` / `test` / `staging` / `prod`,seed 仅在前两者自动
