# 产品设计文档（Product Design）

## 1. 产品定位

**ChatGPT Clone** 是一套类 ChatGPT 的**多用户对话问答系统**，面向团队内网或 SaaS 私有化部署。核心体验：流式对话、思考过程展示、多模型切换、知识库 RAG、Agent 工具链、管理后台与生产级可观测/安全/备份。

**目标用户**

| 角色 | 诉求 |
|------|------|
| 普通用户 | 对话、附件、语音、知识库问答 |
| 管理员 | 用户/模型/用量/审计/健康看板 |
| 运维 | Helm/K8s、监控告警、备份合规 |
| 开发者 | OpenAI 兼容 API、健康探针、Smoke 验收 |

## 2. 用户旅程

```mermaid
flowchart TD
    A[注册/登录] --> B[选择模型]
    B --> C{交互方式}
    C --> D[文本对话 SSE]
    C --> E[上传图片/圈选]
    C --> F[语音输入 STT]
    C --> G[绑定知识库 RAG]
    D --> H[查看 Reasoning / ToolCall]
    E --> I[Vision 模型回答]
    F --> D
    G --> J[引用角标溯源]
    H --> K[TTS 朗读]
    D --> L[会话历史持久化]
```

## 3. 功能模块

### 3.1 对话核心

- 多会话 CRUD、标题、软删除
- **SSE 流式**：`reasoning` → `content` → `tool_call` → `citation` → `done` / `error`
- **ReasoningBlock**：DeepSeek-R1 / Claude thinking 等思考过程折叠展示
- 消息持久化：`content`、`reasoning_content`、`tool_calls`、`citations`、token 用量

### 3.2 多模型

- LiteLLM 统一适配：DeepSeek、OpenAI、Anthropic、DashScope、混元、**Hy Token Plan**
- 模型注册表：能力标记（reasoning / vision）、可用性（API Key 探测）
- 管理后台：Provider 配置、模型启用、API Key 管理

### 3.3 RAG 知识库

- 知识库 / 文档上传（MinIO）→ Celery 解析切片 → pgvector 向量检索
- 对话绑定 KB → Top-K 注入 → **引用角标**与 snippet 溯源
- 健康：`/health/vector`、`/health/embedding`

### 3.4 Agent 与工具

| 工具 | 触发方式 | 说明 |
|------|----------|------|
| 计算器 | `计算 1+2` / FC | 安全 AST 求值 |
| 联网搜索 | `搜索 xxx` / FC | Tavily，mock fallback |
| 代码沙箱 | `/run python` | Docker 隔离 |
| 文生图 | 文生图 prompt | DALL·E + MinIO |
| MCP | `/mcp server tool` | stdio + mock |
| FC 框架 | 无 regex 时 LiteLLM tools | calculator + web_search |

**ToolCallBlock**：前端展示工具步骤（start / result / error）。

### 3.5 多模态与语音

- **Vision**：图片附件、圈选裁剪（ImageRegionLightbox）；Qwen-VL / GPT-4o 等
- **STT**：Web Speech 或后端 Whisper
- **TTS**：浏览器优先 + Edge-TTS 流式 fallback（MSE）
- **PWA**：manifest、移动端抽屉、safe-area

### 3.6 管理后台（/admin）

- 用户管理、RBAC（user / admin / super_admin）
- 用量报表、配额限流、套餐与账单记录（支付集成可选）
- 审计日志、API Key、模型 Provider
- 健康看板（组件红/黄/绿）

### 3.7 安全与合规

- Prompt 注入检测、输入/输出内容审核（mock / Azure / 阿里云）
- ClamAV 附件扫描（可选）
- 用户数据导出 / 账号删除（GDPR 风格）
- WAF / Vault / External Secrets（Helm 骨架）

### 3.8 生产化

- Helm Chart、HPA、PDB、Ingress
- k3d + Argo Rollouts 金丝雀
- Prometheus / Grafana / Jaeger / Langfuse
- Postgres + MinIO 备份、S3 离站、Alertmanager 规则

## 4. 信息架构

```
/                     聊天主页
/login, /register     鉴权
/admin                管理子站
  /admin/users
  /admin/models
  /admin/usage
  /admin/health
/settings             用户设置
```

## 5. 关键 UX 决策

1. **思考过程一等公民**：从 Phase 1 预留 reasoning UI，非事后补丁。
2. **STT / TTS 解耦**：输入可走 Whisper，朗读仍可用浏览器，避免全链路变慢。
3. **Mock 友好**：无 API Key 时 LLM / 搜索 / 文生图等可 mock，前端 `NEXT_PUBLIC_USE_MOCK` 控制 MSW。
4. **健康度可见**：`/health/summary` + Admin 看板 + Makefile smoke 贯穿交付。

## 6. 不在 MVP 范围（已知）

- 支付网关真实对接
- GPT-4o Vision 深度验（Qwen-VL 已适配）
- kind on Mac（k3d 替代）
- Slack/PagerDuty 真实 webhook（Alertmanager UI-only 可用）
- FC 多轮 / 沙箱·文生图纳入 LiteLLM tools schema
- Velero 卷级备份

## 7. 相关文档

- 需求细节：[REQUIREMENTS.md](./REQUIREMENTS.md)
- 技术实现：[ARCHITECTURE.md](./ARCHITECTURE.md)
- 验收结论：[ACCEPTANCE_REPORT.md](./ACCEPTANCE_REPORT.md)
