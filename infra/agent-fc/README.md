# Agent Function Calling（Phase 5.B）

内置工具 **计算器** 与 **联网搜索** 的统一注册表 + LiteLLM `tools` 调用骨架。

## 模式

| 路径 | 说明 |
|------|------|
| **Regex 意图** | `计算 1+2`、`搜索 xxx` — 无需 LLM，直接走工具（mock/联调友好） |
| **Function Calling** | 无明确意图时，若配置了真实 LLM key 且 `AGENT_FC_MODE≠never`，走 LiteLLM `tools` |

## 配置

```bash
AGENT_FC_MODE=auto   # auto | always | never
# auto: mock LLM 时关闭 FC；有 key 时对 calculator/web_search 启用
```

## 验收

```bash
make agent-fc-smoke
curl http://localhost:8000/health/tools/agent_fc
```

Bruno：`infra/health-smoke/72-tools-agent-fc.bru`

## 实现

- `backend/app/services/tool_registry.py` — 工具注册、意图匹配、`dispatch_tool`
- `backend/app/services/fc_service.py` — LiteLLM 单轮 FC + fallback chat
- `backend/app/services/agent_service.py` — 意图 → FC → 普通 chat

## 范围

MVP 仅覆盖 **calculator** + **web_search**。沙箱 / 文生图 / MCP 仍走专用 regex 意图，未纳入 FC schema。
