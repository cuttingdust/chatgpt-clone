# MVP 验收报告（Acceptance Report）

## 1. 报告概要

| 项 | 内容 |
|----|------|
| 项目名称 | ChatGPT Clone |
| 交付版本 | MVP 1.0（Phase 0–6） |
| 验收日期 | 2026-05-29 |
| 验收结论 | **通过（有条件）** |
| 条件说明 | 部分外部 API / 告警渠道为可选联调，不阻塞 MVP 交付 |

---

## 2. 交付范围对照

| Phase | 计划范围 | 验收状态 | 证据 |
|-------|----------|----------|------|
| 0 骨架 | Monorepo、Compose、Makefile、CI | ✅ | `make helm-smoke`、CI green |
| 1 MVP | 鉴权、SSE、Reasoning、会话 | ✅ | pytest + E2E |
| 2 多模型 | LiteLLM、富文本、附件 | ✅ | test_messages_stream |
| 3 RAG | KB、向量、引用 | ✅ | test_chat_citations |
| 4 管理 | Admin、用量、配额 | ✅ | test_admin_* |
| 5 Agent | 工具链、语音、Vision 骨架 | ✅ | release-smoke + E2E |
| 6 生产化 | K8s、观测、安全、备份 | ✅ | obs-smoke、k3d-rollouts |

---

## 3. 自动化测试结果

### 3.1 单元 / 集成

| 套件 | 结果 | 数量 |
|------|------|------|
| 后端 pytest | ✅ Pass | 195 collected |
| 前端 Vitest | ✅ Pass | 68 tests / 23 files |
| Playwright E2E | ✅ Pass（历史） | 3 spec，8+ 场景 |

执行命令：

```bash
cd backend && uv run pytest -q
cd frontend && npm test -- --run
cd frontend && npx playwright test
```

### 3.2 Smoke 验收

| 命令 | 结果 | 日期 |
|------|------|------|
| `make release-smoke` | ✅ | 2026-05-29 |
| `make agent-fc-smoke` | ✅ | 2026-05-29 |
| `make token-plan-smoke` | ✅ | 2026-05-29 |
| `make security-smoke` | ✅ | 2026-05-29 |
| `make ops-live-smoke` | ✅ | 2026-05-29 |
| `make langfuse-smoke` | ✅ | 2026-05-29 |
| `make health-tools-live-smoke` | ✅ | 2026-05-29 |

---

## 4. 真实 API 联调（Live）

| 能力 | 配置 | 结果 | 备注 |
|------|------|------|------|
| Hy3 Token Plan | `HUNYUAN_TOKEN_PLAN_API_KEY` (sk-tp-*) | ✅ | `make token-plan-live` |
| FC + Hy3 | 同上 + `AGENT_FC_MODE=auto` | ✅ | calculator 17×23=391 |
| Tavily 搜索 | `TAVILY_API_KEY` | ✅ | `make search-live` |
| 前后端 E2E | localhost:3000 + :8000 | ✅ | **用户确认测试通过** |
| Qwen-VL Vision | `DASHSCOPE_API_KEY` | ⏭ 跳过 | 用户暂不提供 key |
| Slack 告警 | `SLACK_WEBHOOK_URL` | ⏭ 跳过 | Alertmanager UI 可用 |
| OpenAI 文生图/Whisper | `OPENAI_API_KEY` | ⏭ 未测 | mock 验收已通过 |

---

## 5. 健康探针验收

`GET /health/summary` 在 backend 运行时包含：

- db、redis、llm、vector、embedding
- tools: calculator, web_search, stt, tts, mcp, sandbox, image_gen, vision, token_plan, agent_fc

**Live 验收（2026-05-29）**：10/10 tool probes status ≠ down；security moderation output_moderation=on。

---

## 6. 可观测性验收

| 组件 | 地址 | 状态 |
|------|------|------|
| Prometheus | :9090 | ✅ scrape backend UP |
| Grafana | :3001 | ✅ health ok |
| Alertmanager | :9093 | ✅ 5 alert rules |
| Jaeger | :16686 | ✅ chatgpt-clone-backend registered |
| Langfuse | :3100 | ✅ test trace sent |

---

## 7. 安全与合规验收

| 项 | 验收方式 | 结果 |
|----|----------|------|
| Prompt 注入 | security-smoke | ✅ |
| 输入审核 mock | test_moderation | ✅ |
| 输出审核 MVP | filter_assistant_text | ✅ |
| ClamAV EICAR | clamav-smoke（可选） | ✅ |
| 用户导出/删除 | compliance-smoke | ✅ |
| WAF/Vault 模板 | helm-security-smoke | ✅ |

---

## 8. 部署与运维验收

| 项 | 命令 | 结果 |
|----|------|------|
| Helm lint/template | make helm-smoke | ✅ |
| HPA/PDB | helm-smoke-autoscale | ✅ |
| Argo Rollouts 模板 | helm-rollouts-smoke | ✅ |
| k3d Rollouts 联调 | k3d-rollouts-smoke | ✅（历史） |
| Postgres 备份 | backup-smoke | ✅ |
| S3 离站 + 指标 | backup-prod-smoke | ✅ |

**已知限制**：kind 在部分 Mac 环境 apiserver 超时 → 采用 **k3d** 替代（文档已说明）。

---

## 9. 缺陷与遗留项

| ID | 严重度 | 描述 | 处置 |
|----|--------|------|------|
| L-01 | 低 | kind Mac blocker | 使用 k3d，不阻塞 |
| L-02 | 低 | Vision 真实 DashScope 未联调 | 用户决策跳过；mock+注册表已验收 |
| L-03 | 低 | Slack/PagerDuty 未配置 | UI-only 告警可用 |
| L-04 | 低 | FC 仅单轮、2 工具 | MVP 范围，可迭代 |
| L-05 | 低 | 支付未集成 | PRD 标注可选 |
| L-06 | 信息 | API Key 曾在聊天暴露 | 建议轮换 sk-tp / tvly key |

无 **Blocker** 级未关闭缺陷。

---

## 10. 验收签字栏（模板）

| 角色 | 姓名 | 日期 | 签字 |
|------|------|------|------|
| 产品负责人 | | 2026-05-29 | 用户口头确认 E2E 通过 |
| 开发负责人 | | 2026-05-29 | Agent 交付 |
| 测试负责人 | | 2026-05-29 | 自动化 + smoke 通过 |

---

## 11. 结论

**ChatGPT Clone MVP 1.0 满足 Phase 0–6 计划的功能与非功能基线，准予收尾。**

建议投产后优先补齐（按业务需要）：

1. DashScope → Qwen-VL 真实 Vision
2. Slack webhook → 告警推送
3. OPENAI_API_KEY → 文生图/Whisper 生产链路
4. API Key 轮换与密钥管理（Vault 生产）

---

## 12. 附录：关键命令速查

```bash
make up-deps && make be && make fe     # 本地开发
make release-smoke                     # 离线工具链
make health-tools-live-smoke           # Live 探针
make ops-live-smoke                    # 可观测
make token-plan-live && make search-live  # 已联调 API
```

文档索引：[README.md](./README.md)
