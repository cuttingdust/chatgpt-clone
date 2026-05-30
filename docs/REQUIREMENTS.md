# 需求规格说明书（Requirements）

## 1. 文档信息

| 项 | 内容 |
|----|------|
| 产品名 | ChatGPT Clone |
| 版本 | MVP 1.0 |
| 状态 | 已验收（Phase 0–6） |

## 2. 功能需求

### FR-1 用户与鉴权

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-1.1 | 邮箱注册、登录、JWT 访问/刷新令牌 | P0 | ✅ |
| FR-1.2 | RBAC：user / admin / super_admin | P0 | ✅ |
| FR-1.3 | 种子超管（env 可配置） | P1 | ✅ |
| FR-1.4 | 用户头像上传 | P2 | ✅ |

### FR-2 对话与流式

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-2.1 | 会话 CRUD、消息列表 | P0 | ✅ |
| FR-2.2 | SSE 流式 assistant 回复 | P0 | ✅ |
| FR-2.3 | reasoning 字段流式与持久化 | P0 | ✅ |
| FR-2.4 | tool_call / citation SSE 事件 | P0 | ✅ |
| FR-2.5 | 消息错误态与 done 汇总 usage | P0 | ✅ |
| FR-2.6 | OpenAI 兼容 `/v1/chat/completions` | P1 | ✅ |

### FR-3 多模型

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-3.1 | 模型列表与能力标记（vision/reasoning） | P0 | ✅ |
| FR-3.2 | LiteLLM 多 Provider 路由 | P0 | ✅ |
| FR-3.3 | 无 Key 时 LLM mock 模式 | P0 | ✅ |
| FR-3.4 | Hy Token Plan（sk-tp-* / hy3-preview） | P1 | ✅ |
| FR-3.5 | Prompt 模板（Phase 2） | P1 | ✅ |

### FR-4 RAG

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-4.1 | 知识库 CRUD | P0 | ✅ |
| FR-4.2 | 文档上传、解析、切片（Celery） | P0 | ✅ |
| FR-4.3 | 向量检索 + 引用 citations | P0 | ✅ |
| FR-4.4 | 前端 KbPicker、角标溯源 | P1 | ✅ |

### FR-5 管理后台

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-5.1 | 用户管理 | P0 | ✅ |
| FR-5.2 | 用量计量 usage_logs | P0 | ✅ |
| FR-5.3 | 配额与 Redis 限流 | P0 | ✅ |
| FR-5.4 | API Key 管理 | P1 | ✅ |
| FR-5.5 | 审计、套餐、账单记录 | P1 | ✅ |
| FR-5.6 | Admin 健康看板 | P1 | ✅ |

### FR-6 Agent / 工具

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-6.1 | 计算器工具 | P0 | ✅ |
| FR-6.2 | Tavily 联网搜索（mock fallback） | P0 | ✅ |
| FR-6.3 | Docker Python 沙箱 | P1 | ✅ |
| FR-6.4 | DALL·E 文生图 + MinIO | P1 | ✅ |
| FR-6.5 | MCP Client（stdio/mock） | P1 | ✅ |
| FR-6.6 | Function Calling 框架（calculator + web_search） | P1 | ✅ |
| FR-6.7 | ToolCallBlock UI + DB 持久化 | P0 | ✅ |

### FR-7 多模态与语音

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-7.1 | 图片附件与 Vision 模型 | P0 | ✅ |
| FR-7.2 | 圈选提问（裁剪上传） | P1 | ✅ |
| FR-7.3 | Whisper STT API | P1 | ✅ |
| FR-7.4 | Edge-TTS + 流式 MSE 播放 | P1 | ✅ |
| FR-7.5 | PWA / 移动端布局 | P2 | ✅ |
| FR-7.6 | Qwen-VL 注册与健康探针 | P1 | ✅（真实 key 联调可选） |

### FR-8 安全与合规

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-8.1 | Prompt 注入检测 | P0 | ✅ |
| FR-8.2 | 输入内容审核（mock/Azure/Aliyun） | P0 | ✅ |
| FR-8.3 | 输出内容审核 MVP | P1 | ✅ |
| FR-8.4 | ClamAV 附件扫描 | P1 | ✅ |
| FR-8.5 | 用户数据导出 / 账号删除 | P1 | ✅ |
| FR-8.6 | WAF / Vault Helm 骨架 | P2 | ✅ |

### FR-9 运维与可观测

| ID | 需求 | 优先级 | 状态 |
|----|------|--------|------|
| FR-9.1 | `/health/*` 分层探针 | P0 | ✅ |
| FR-9.2 | Prometheus metrics | P0 | ✅ |
| FR-9.3 | Grafana / Alertmanager compose 栈 | P1 | ✅ |
| FR-9.4 | OpenTelemetry → Jaeger | P1 | ✅ |
| FR-9.5 | Langfuse LLM tracing | P1 | ✅ |
| FR-9.6 | Helm + HPA + PDB | P1 | ✅ |
| FR-9.7 | k3d + Argo Rollouts | P1 | ✅ |
| FR-9.8 | Postgres/MinIO 备份 + S3 离站 | P1 | ✅ |

## 3. 非功能需求

### NFR-1 性能

| ID | 指标 | 目标 |
|----|------|------|
| NFR-1.1 | `/health/live` | P99 < 50ms |
| NFR-1.2 | SSE 首 token（mock） | < 500ms |
| NFR-1.3 | k6 smoke `/health/summary` | 见 `docs/runbooks/SLO.md` |

### NFR-2 可用性

- 单组件 LLM 不可用 → 整体 `degraded`，非 `down`
- essential checks：`db`、`redis`

### NFR-3 安全

- 生产必须修改 `BACKEND_SECRET_KEY`
- API Key / `.env` 不入库
- 附件可选病毒扫描

### NFR-4 可维护性

- Monorepo + Makefile 统一命令
- Phase 粒度 PR；Bruno 60–72 + CI health-smoke
- Alembic 数据库迁移

### NFR-5 兼容性

- 浏览器：Chrome / Safari 近期版本
- Python 3.11+；Node 20+
- Docker Compose 本地；Helm/K8s 生产

## 4. 环境变量需求（摘要）

见仓库根目录 `.env.example`。关键项：

| 变量 | 用途 | 必填 |
|------|------|------|
| `DATABASE_URL` | Postgres | 是 |
| `REDIS_URL` | 缓存/限流/Celery | 是 |
| `BACKEND_SECRET_KEY` | JWT | 是（生产） |
| `DEEPSEEK_API_KEY` 等 | LLM Provider | 否（mock） |
| `HUNYUAN_TOKEN_PLAN_API_KEY` | Hy3 Token Plan | 否 |
| `TAVILY_API_KEY` | 联网搜索 | 否 |
| `DASHSCOPE_API_KEY` | Qwen-VL | 否 |
| `SLACK_WEBHOOK_URL` | 告警推送 | 否 |

## 5. 约束与假设

- 用户具备 Docker 运行本地依赖
- 外网 API 受防火墙/代理影响时需配置 `infra/DOCKER_PROXY.md`
- kind 在部分 Mac 环境不可用，采用 k3d

## 6. 追溯

| 需求域 | 主要代码路径 |
|--------|--------------|
| 对话 | `backend/app/services/message_service.py` |
| LLM | `backend/app/services/llm_service.py` |
| Agent | `backend/app/services/agent_service.py` |
| RAG | `backend/app/services/rag_service.py` |
| 前端 | `frontend/src/components/chat/` |

详见 [ARCHITECTURE.md](./ARCHITECTURE.md)。
