# 文生图 (Phase 5.B)

通过 LiteLLM 调用 DALL·E，生成 PNG 并上传到 MinIO；无 API Key 时自动 mock。

## 快速验收

```bash
make image-gen-smoke
curl -fsS http://localhost:8000/health/tools/image_gen | jq
```

## 对话里调用

```text
/draw a cute cat
/image a red apple on white background
生成图片：赛博朋克城市夜景
```

## REST API

```bash
curl -X POST http://localhost:8000/api/v1/images/generate \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prompt":"a cute cat"}'
```

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `IMAGE_GEN_ENABLED` | `auto` | `never` 关闭文生图 |
| `IMAGE_GEN_MOCK_MODE` | `auto` | 无 `OPENAI_API_KEY` 时用 1×1 mock PNG |
| `IMAGE_GEN_MODEL` | `dall-e-3` | LiteLLM 模型名 |
| `IMAGE_GEN_SIZE` | `1024x1024` | 输出尺寸 |
| `IMAGE_GEN_MAX_PROMPT_CHARS` | `1000` | 提示词上限 |
| `IMAGE_GEN_TIMEOUT_SECONDS` | `120` | 生成超时 |

真实 DALL·E：

```env
OPENAI_API_KEY=sk-...
IMAGE_GEN_MOCK_MODE=never
```

## 健康检查

- `GET /health/tools/image_gen`
- `/health/summary` → `tools:image_gen`
