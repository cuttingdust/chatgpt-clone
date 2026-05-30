# Alerts runbook — Phase 6.4

Prometheus 告警规则 + Alertmanager 已接入 compose 可观测栈；可选 **Slack** 与 **PagerDuty** 通知。

## 快速验收

```bash
make up-obs                    # 含 alertmanager（读 .env 里 SLACK_* / PAGERDUTY_*）
make obs-smoke                 # 规则 + scrape
make alertmanager-config-smoke # 模板渲染 + amtool 校验
make alerts-notify-smoke       # warning 测试告警
make alerts-pagerduty-smoke    # PagerDuty 专项（含 critical 告警）
```

- **Prometheus**: http://localhost:9090/alerts
- **Alertmanager**: http://localhost:9093

## Slack 配置

1. 在 Slack 创建 **Incoming Webhook**（App → Incoming Webhooks → Add to workspace）
2. 写入项目根 `.env`：

```env
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T.../B.../xxx
SLACK_CHANNEL=#alerts
SLACK_USERNAME=Alertmanager
```

3. 重启可观测栈（entrypoint 在启动时渲染配置）：

```bash
make up-obs
make alerts-notify-smoke
```

Slack 里应出现 `AlertsNotifySmoke` 测试消息。模板：`infra/prometheus/alertmanager.slack.yml.template`。

## PagerDuty 配置

1. PagerDuty → **Services** → 你的服务 → **Integrations** → **Add integration**
2. 选择 **Prometheus**（或 Events API v2），复制 **Integration Key**（Routing Key）
3. 写入 `.env`：

```env
PAGERDUTY_ROUTING_KEY=your-integration-key
```

4. 重启并验收：

```bash
make up-obs
make alerts-pagerduty-smoke
```

`PagerDutySmoke` **critical** 告警应出现在 PagerDuty Incidents。模板：`infra/prometheus/alertmanager.pagerduty.yml.template`。

### Slack + PagerDuty 同时使用

两者都配置时，使用 `alertmanager.combined.yml.template`：

- 所有告警 → Slack
- `severity=critical` 额外 → PagerDuty（`continue: true`）

## 未配置通知渠道

未设置 `SLACK_WEBHOOK_URL` 且未设置 `PAGERDUTY_ROUTING_KEY` 时为 **UI-only**（`alertmanager.dev.yml`）。

## 已启用规则

| 告警 | 条件 | 严重度 |
|------|------|--------|
| `BackendHighErrorRate` | 5xx 率 > 5%（5m） | warning |
| `BackendHighLatencyP95` | p95 延迟 > 2s（10m） | warning |
| `BackendScrapeDown` | 无 backend scrape target UP（3m） | critical |
| `BackupStale` | 超过 25h 未成功备份 | warning |
| `BackupComponentFailed` | 备份组件失败 | warning |

配置：`infra/prometheus/alert_rules.yml`

## 响应步骤

1. 打开 Alertmanager UI，确认 firing / silenced 状态
2. 检查 Slack / PagerDuty 或 `GET /health/summary` 哪个子项异常
3. `docker compose ps` / `make logs` 查看 postgres、redis、backend
4. 可观测：`make obs-smoke`、`make trace-smoke`
5. 备份：`make backup-prod-smoke` / 检查 `backups/`

## 合规事件

`compliance_actions_total` 突增时检查 audit logs：

`GET /api/v1/admin/audit-logs?action=user.delete.admin`

PromQL：

```promql
sum(rate(compliance_actions_total[1h])) by (action, source)
```

## 备份失败

```bash
docker compose --profile backup logs backup-cron
make backup-prod-smoke
```

Pushgateway 指标：`backup_last_success_timestamp`（见 `make backup-prod-smoke`）。
