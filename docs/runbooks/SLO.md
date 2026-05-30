# SLO — ChatGPT Clone (dev baseline)

Phase 6.4 开发环境 SLO，基于现有 Prometheus 指标（`http_requests_total`、`http_request_duration_seconds`）。

## 目标

| 端点 | 可用性 | 延迟 (p95) |
|------|--------|------------|
| `GET /health/live` | 99.9% | &lt; 50ms |
| `GET /health/summary` | 99% | &lt; 500ms |
| `GET /health/ready` | 99.9% | &lt; 200ms |
| `POST /api/v1/conversations/{id}/messages` (mock LLM) | 99% | &lt; 5s（首字节前） |

## PromQL 示例

**错误率（5m）**

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

**p95 延迟**

```promql
histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, path))
```

**合规操作**

```promql
sum(rate(compliance_actions_total[1h])) by (action, source)
```

## 验收

```bash
command make loadtest-smoke          # k6 health-summary
LLM_MOCK_MODE=always make be         # 另开终端
k6 run infra/loadtest/k6/auth-chat-mock.js
```

Grafana：`infra/grafana/dashboards/backend-http.json`（Phase 6.2）。
