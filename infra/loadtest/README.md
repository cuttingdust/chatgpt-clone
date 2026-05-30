# Phase 6.4 — k6 load tests

需安装 [k6](https://k6.io/docs/get-started/installation/)（`brew install k6`）。

## 快速 smoke

```bash
# backend 已运行 :8000
command make loadtest-smoke
```

Smoke 只验证 **0% 错误** 且 `status !== down`；本地 dev 的 `/health/summary` 含 LLM/DB 探测，p95 常 >500ms 属正常。

完整 SLO 压测（p95<500ms）：

```bash
K6_SLO=1 k6 run infra/loadtest/k6/health-summary.js
```

## 脚本

| 文件 | 说明 |
|------|------|
| `k6/health-summary.js` | 5 VU × 30s，`GET /health/summary` |
| `k6/auth-chat-mock.js` | 登录 → 建会话 → SSE 发消息（需 `LLM_MOCK_MODE=always`） |

## 手动运行

```bash
k6 run infra/loadtest/k6/health-summary.js
BASE_URL=http://localhost:8000 k6 run infra/loadtest/k6/auth-chat-mock.js
```

SLO 与告警见 `docs/runbooks/SLO.md`、`docs/runbooks/alerts.md`。
