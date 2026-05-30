# Hy Token Plan 网关（Phase 5.B）

腾讯 **TokenHub Token Plan** 订阅网关，与混元开放平台直连 API（`HUNYUAN_API_KEY`）区分。

| 方式 | Key 格式 | Base URL |
|------|----------|----------|
| 混元开放平台 | `sk-...` | `https://api.hunyuan.cloud.tencent.com/v1` |
| **Hy Token Plan** | `sk-tp-*` | `https://api.lkeap.cloud.tencent.com/plan/v3` |

文档：[Token Plan 个人版快速入门](https://cloud.tencent.com/document/product/1823/130119)

## 配置

```bash
HUNYUAN_TOKEN_PLAN_API_KEY=sk-tp-xxxxxxxx
HUNYUAN_TOKEN_PLAN_BASE_URL=https://api.lkeap.cloud.tencent.com/plan/v3
HUNYUAN_TOKEN_PLAN_MOCK_MODE=auto   # 无 key 或 key 非 sk-tp- 时 mock
HUNYUAN_TOKEN_PLAN_ENABLED=auto
```

## 模型

| Registry ID | Token Plan Model ID | 说明 |
|-------------|---------------------|------|
| `tokenplan/hy3-preview` | `hy3-preview` | Hy Token Plan 专属 |

在 UI 模型选择器选 **Hy3 Preview (Token Plan)**。

## 验收

```bash
make token-plan-smoke
make token-plan-live    # 真实 sk-tp-* + hy3-preview 联调（需 .env）
make agent-fc-live      # FC + Hy3 preview（依赖 Token Plan key）
curl http://localhost:8000/health/tools/token_plan
```

Bruno：`infra/health-smoke/71-tools-token-plan.bru`

## 实现

- `backend/app/services/hunyuan_token_plan_service.py` — 路由、mock、健康检查
- `backend/app/services/llm_service.py` — LiteLLM `openai/{model_id}` + Token Plan base/key
- `backend/app/services/model_registry.py` — `tokenplan/*` 模型

## 注意

- Token Plan Key 与 Coding Plan（`sk-sp-*`）、后付费 API Key 不互通
- 官方文档要求 Model ID **全小写**
- 套餐额度按订阅月重置；429/20097 等错误见腾讯云文档
