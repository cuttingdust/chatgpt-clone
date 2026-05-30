# Tavily 联网搜索（Phase 5.B）

Agent 工具 `web_search` 的后端实现，无 key 时走 mock。

## 需要什么

1. [Tavily](https://tavily.com) 注册并创建 API Key（`tvly-...`）
2. `.env`：

```bash
TAVILY_API_KEY=tvly-xxxxxxxx
```

无需改 base URL；走 `https://api.tavily.com/search`。

## 验收

```bash
make search-live          # 真实 API（需 key）
make agent-fc-smoke       # 含 registry 单测
curl http://localhost:8000/health/tools/web_search
```

聊天触发：`搜索 今天上海天气` 或 `search: LiteLLM`

Bruno：`infra/health-smoke/61-tools-web-search.bru`（若存在）

## 实现

- `backend/app/services/search_service.py`
- `backend/app/services/tool_registry.py`（FC schema `web_search`）
