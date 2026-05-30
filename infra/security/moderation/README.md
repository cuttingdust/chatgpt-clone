# Azure / Aliyun 内容审核（Phase 6.3）

`MODERATION_PROVIDER` 支持 `mock`（默认）、`azure`、`aliyun`。Prompt 注入检测始终走本地启发式规则；内容审核在 cloud provider 下调用对应 API。

## 快速验收

```bash
# 默认 mock + 注入检测
make security-smoke

# Azure / Aliyun provider 单测（httpx mock，无需真实密钥）
make moderation-providers-smoke
```

## Azure AI Content Safety

```bash
MODERATION_PROVIDER=azure
MODERATION_MOCK_MODE=never
AZURE_CONTENT_SAFETY_ENDPOINT=https://<resource>.cognitiveservices.azure.com
AZURE_CONTENT_SAFETY_KEY=<subscription-key>
# 可选：0-7，默认 4
AZURE_CONTENT_SAFETY_SEVERITY_THRESHOLD=4
```

未配置密钥时 `MODERATION_MOCK_MODE=auto` 会回退到 mock 正则规则（dev 友好）。

## 阿里云 Green TextModeration

```bash
MODERATION_PROVIDER=aliyun
MODERATION_MOCK_MODE=never
ALIYUN_ACCESS_KEY_ID=...
ALIYUN_ACCESS_KEY_SECRET=...
ALIYUN_GREEN_REGION=cn-shanghai
# UGC 评论场景；可按业务换 chat_detection / nickname_detection 等
ALIYUN_GREEN_SERVICE=comment_detection
```

`RiskLevel` 为 `high` / `medium` 时拦截。

## 开关说明

| 变量 | 说明 |
|------|------|
| `CONTENT_MODERATION_ENABLED` | `auto` / `always` / `never` |
| `PROMPT_INJECTION_ENABLED` | 注入检测（与 provider 无关） |
| `MODERATION_MOCK_MODE` | cloud provider 无密钥时的回退策略 |
| `MODERATION_TIMEOUT_SECONDS` | 上游 HTTP 超时（默认 10s） |

## 健康检查

`GET /health/security` → `checks.moderation` 会报告当前 provider 与 mock 回退状态。

## 实现位置

- `backend/app/services/moderation_providers/azure.py`
- `backend/app/services/moderation_providers/aliyun.py`
- `backend/app/services/moderation_providers/aliyun_rpc.py` — RPC 签名
