# Qwen-VL Vision（Phase 5.B）

通义千问视觉模型通过 LiteLLM + DashScope 接入，与现有附件 / 圈选提问链路共用 `build_user_llm_content`。

## 模型

| Registry ID | 说明 |
|-------------|------|
| `dashscope/qwen-vl-max` | 视觉旗舰 |
| `dashscope/qwen2.5-vl-72b-instruct` | Qwen2.5 多模态 |

## 配置

```bash
DASHSCOPE_API_KEY=sk-...
# 国际区（可选）
DASHSCOPE_API_BASE=https://dashscope-intl.aliyuncs.com/compatible-mode/v1
LLM_MOCK_MODE=auto   # 无 key 时 mock Vision 回复
```

## 验收

```bash
make vision-smoke
# backend 运行时额外校验 GET /health/tools/vision
```

Bruno：`infra/health-smoke/70-tools-vision.bru`

## 使用

1. 模型选择器选 **Qwen-VL Max** 或 **Qwen2.5-VL 72B**
2. 上传图片或圈选区域发送
3. 非视觉模型附图为提示切换（含 Qwen-VL 名称）

实现：`backend/app/services/vision_service.py`、`model_registry.py`、`attachment_service.py`
