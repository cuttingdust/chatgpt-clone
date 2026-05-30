# 测试用例（Test Cases）

## 1. 测试策略

| 层级 | 工具 | 范围 |
|------|------|------|
| 单元/集成 | pytest + httpx | 后端 service、API、health |
| 前端单元 | Vitest | 组件、lib |
| E2E | Playwright | 关键用户路径 |
| Smoke | Makefile + curl + Bruno | 部署后探针 |
| 压测 | k6 | `/health/summary` |
| CI | GitHub Actions | lint + test + health-smoke + helm-smoke |

**当前规模（2026-05-29）**：后端 **195** pytest · 前端 **68** Vitest · E2E **3** spec 文件 · Bruno **60–72**

---

## 2. 后端 pytest 用例矩阵

### 2.1 鉴权与会话

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-AUTH-01 | test_auth.py | 注册成功 | 201 + tokens |
| BE-AUTH-02 | test_auth.py | 错误密码登录 | 401 |
| BE-CONV-01 | test_conversations.py | 创建会话 | 201 |
| BE-MSG-01 | test_messages_stream.py | SSE 流式消息 | event: content/done |

### 2.2 LLM 与 OpenAI 兼容

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-LLM-01 | test_messages_stream.py | mock LLM 流 | reasoning + content |
| BE-OAI-01 | test_openai_compat.py | chat/completions | 200 stream/non-stream |
| BE-MOD-01 | test_models.py | 模型列表 | 含 capability 字段 |

### 2.3 RAG

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-RAG-01 | test_knowledge_bases.py | KB CRUD | 200/201 |
| BE-RAG-02 | test_documents.py | 文档上传确认 | processing |
| BE-RAG-03 | test_chunks.py | 切片检索 | chunks 非空 |
| BE-RAG-04 | test_chat_citations.py | citation SSE | event: citation |

### 2.4 Agent 工具

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-TOOL-01 | test_tools.py | safe_calculate | 7 for 1+2*3 |
| BE-AGT-01 | test_agent_calculator.py | 计算 SSE | tool_call + 300 |
| BE-AGT-02 | test_agent_search.py | 搜索 SSE | web_search |
| BE-AGT-03 | test_agent_sandbox.py | Python 沙箱 | code_sandbox |
| BE-AGT-04 | test_agent_mcp.py | MCP 调用 | mcp:mock/echo |
| BE-AGT-05 | test_agent_image_gen.py | 文生图 | image_gen |
| BE-FC-01 | test_agent_fc.py | FC registry | 2 schemas |
| BE-FC-02 | test_agent_fc.py | match_intent | calculator/search |
| BE-TP-01 | test_hunyuan_token_plan.py | Token Plan 路由 | hy3-preview |
| BE-SEARCH-01 | test_search_service.py | mock search | Mock 百科 |

### 2.5 多模态与语音

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-VIS-01 | test_qwen_vl.py | Qwen-VL 注册 | supports_vision |
| BE-VIS-02 | test_vision_attachments.py | 多模态 content | image_url block |
| BE-STT-01 | test_stt_service.py | mock 转写 | 文本非空 |
| BE-TTS-01 | test_tts_service.py | Edge-TTS/mock | audio bytes |
| BE-SPEECH-01 | test_speech_api.py | HTTP API | 200 |

### 2.6 管理与合规

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-ADM-01 | test_admin_users.py | 用户列表 | admin only |
| BE-ADM-02 | test_admin_usage.py | 用量报表 | 200 |
| BE-QUOTA-01 | test_quota.py | 超限 | 429 |
| BE-CMP-01 | test_compliance.py | 导出/删除 | 200/204 |

### 2.7 安全

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-SEC-01 | test_moderation.py | 注入拦截 | ModerationBlockedError |
| BE-SEC-02 | test_moderation.py | 输出审核 | filter 替换 |
| BE-SEC-03 | test_scan_service.py | EICAR | ScanBlockedError |
| BE-SEC-04 | test_moderation_providers.py | Azure/Aliyun mock | provider 分支 |

### 2.8 健康与运维

| 用例 ID | 文件 | 描述 | 预期 |
|---------|------|------|------|
| BE-HLT-01 | test_health.py | live/ready/summary | status ok/degraded |
| BE-HLT-02 | test_phase5_health_tools.py | tools/* 10 项 | != down |
| BE-MET-01 | test_metrics.py | /metrics | http_requests_total |
| BE-TEL-01 | test_telemetry.py | OTEL 初始化 | 不抛错 |
| BE-LF-01 | test_langfuse_tracing.py | trace 记录 | mock 通过 |

---

## 3. 前端 Vitest

| 用例 ID | 模块 | 描述 |
|---------|------|------|
| FE-UI-01 | chat components | 消息渲染、Markdown |
| FE-UI-02 | ToolCallBlock | 工具步骤展示 |
| FE-UI-03 | ReasoningBlock | 折叠思考 |
| FE-LIB-01 | sse / api-client | 事件解析 |
| FE-LIB-02 | telemetry | OTEL 初始化 |

（共 23 文件 / 68 用例，详见 `frontend/src/**/*.test.ts(x)`）

---

## 4. E2E（Playwright）

| 用例 ID | 文件 | 步骤 | 预期 |
|---------|------|------|------|
| E2E-01 | home.spec.ts | 打开首页 | 标题/布局可见 |
| E2E-02 | chat-flow.spec.ts | 登录发消息 | 回复出现 |
| E2E-03 | phase5.spec.ts | Agent/附件场景 | Phase5 交互通过 |

运行：`cd frontend && npx playwright test`

---

## 5. Smoke / Live 用例

| 用例 ID | 命令 | 前置 | 预期 |
|---------|------|------|------|
| SMK-01 | `make release-smoke` | 无 | Phase5 工具链 pytest+script |
| SMK-02 | `make health-tools-live-smoke` | backend :8000 | 10 tools + security |
| SMK-03 | `make ops-live-smoke` | up-obs + be | Prometheus + Jaeger |
| SMK-04 | `make token-plan-live` | sk-tp- key | Hy3 真实回复 |
| SMK-05 | `make agent-fc-live` | Token Plan key | FC calculator 391 |
| SMK-06 | `make search-live` | TAVILY_API_KEY | 非 mock 结果 |
| SMK-07 | `make security-smoke` | — | 注入+输出拦截 |
| SMK-08 | `make backup-prod-smoke` | MinIO S3 | 离站备份指标 |
| SMK-09 | `make compliance-smoke` | be | 导出删除 |
| SMK-10 | `make helm-smoke` | helm | lint+template |
| SMK-11 | `make k3d-rollouts-smoke` | k3d 集群 | Rollout Healthy |
| SMK-12 | `make langfuse-smoke` | langfuse-up | trace sent |

Bruno 集合：`infra/health-smoke/` seq 60–72

---

## 6. CI 用例（`.github/workflows/ci.yml`）

| Job | 内容 |
|-----|------|
| backend-lint | ruff check/format |
| backend-test | pytest（Postgres/Redis services） |
| frontend-lint | eslint + tsc |
| frontend-test | vitest |
| docker-build | backend/frontend 镜像 |
| health-smoke | live/ready/summary + 10 tools + security + metrics |
| helm-smoke | chart lint |

---

## 7. 手工验收清单（UAT）

| ID | 场景 | 操作 | 通过标准 |
|----|------|------|----------|
| UAT-01 | 登录聊天 | admin 登录发「你好」 | 流式回复 |
| UAT-02 | Hy3 | 选 Hy3 Preview | 真实混元回复 |
| UAT-03 | 搜索 | 「搜索 LiteLLM」 | Tavily 结果 |
| UAT-04 | 计算 | 「计算 100+200」 | tool_call + 300 |
| UAT-05 | 知识库 | 上传 PDF 提问 | 引用角标 |
| UAT-06 | Admin | /admin/health | 组件状态 |
| UAT-07 | 合规 | 导出 JSON | 含会话数据 |

---

## 8. 未覆盖 / 已知缺口

| 项 | 说明 |
|----|------|
| Qwen-VL 真实 Vision | 需 DASHSCOPE_API_KEY，无 `vision-live` 自动化 |
| Slack/PagerDuty | 无 webhook 时不测真实推送 |
| 支付 | 无集成测试 |
| kind Mac | 环境 blocker，用 k3d 替代 |

详见 [ACCEPTANCE_REPORT.md](./ACCEPTANCE_REPORT.md)。
