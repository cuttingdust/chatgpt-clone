# Phase 6.3 Security

本地开发默认启用 **mock 内容审核** 与 **Prompt 注入检测**（`CONTENT_MODERATION_ENABLED=auto`、`PROMPT_INJECTION_ENABLED=auto`）。ClamAV 与 **Vault dev** 为可选组件。

## 快速验收

```bash
# backend 已运行 (make be)
command make security-smoke

# WAF + Vault Helm 模板
command make helm-security-smoke

# Azure / Aliyun 内容审核 provider 单测
command make moderation-providers-smoke

# 本地 Vault dev + KV
command make vault-smoke

# 可选：ClamAV EICAR 扫描
command make clamav-smoke
```

## Prompt 注入 / 内容审核

- 实现：`backend/app/services/moderation_service.py`
- 钩子：发消息 `prepare_send`、OpenAI 兼容 API `chat/completions`
- 拦截返回 **HTTP 400**，中文提示
- `MODERATION_PROVIDER=mock`（默认）；`azure` / `aliyun` 已接入（见 [`moderation/README.md`](moderation/README.md)）

关闭检测：

```bash
CONTENT_MODERATION_ENABLED=never
PROMPT_INJECTION_ENABLED=never
```

## ClamAV 文件扫描

- 实现：`backend/app/services/scan_service.py`
- 钩子：附件 `confirm_upload`、知识库文档 `confirm_upload`
- `CLAMAV_ENABLED=auto`：ClamAV 不可达时跳过（dev 友好）
- `CLAMAV_ENABLED=always`：不可达则拒绝上传

```bash
command make up-security   # docker compose profile security (arm64: clamav-debian)
```

## 健康检查

- `GET /health/security` — moderation + clamav 子检查
- 根路径 `/` JSON 含 `security` 开关状态

## 生产化（Phase 6.3 骨架）

| 能力 | 状态 | 文档 |
|------|------|------|
| WAF (ModSecurity / Ingress) | ✅ Helm 骨架 | [`waf/README.md`](waf/README.md) |
| Vault + External Secrets | ✅ dev Vault + Helm ESO 骨架 | [`vault/README.md`](vault/README.md) |
| Azure / 阿里云内容审核 | ✅ `MODERATION_PROVIDER=azure|aliyun` | [`moderation/README.md`](moderation/README.md) |
| 输出侧审核 | ✅ MVP | `CONTENT_MODERATION_OUTPUT_ENABLED` + 持久化前 `filter_assistant_text` |

```bash
make helm-security-smoke   # Ingress WAF annotations + ExternalSecret
make up-vault && make vault-smoke
```

Prometheus：`security_blocks_total{reason,source}`
