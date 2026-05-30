# Backend — ChatGPT Clone

Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic + Celery + Pydantic v2。

## 本地启动

```bash
# 安装依赖 (推荐 uv)
uv sync --extra dev
# 或 pip
pip install -e ".[dev]"

# 启动后端
uvicorn app.main:app --reload --port 8000
```

## 主要端点

| 路径 | 说明 |
|---|---|
| `GET /`                    | 服务元信息 |
| `GET /docs`                | Swagger UI |
| `GET /health/live`         | K8s liveness 探针 |
| `GET /health/ready`        | K8s readiness 探针 |
| `GET /health/summary`      | 全组件健康汇总 |
| `GET /health/db`           | PostgreSQL 状态 |
| `GET /health/redis`        | Redis 状态 |
| `GET /health/llm`          | LLM 供应商状态(缓存 30s) |

## 目录结构

```text
backend/
├── app/
│   ├── api/v1/          # 路由层
│   │   ├── health.py    # 健康检查端点
│   │   └── router.py    # 主 API 路由聚合
│   ├── core/
│   │   ├── config.py    # Pydantic Settings
│   │   └── logging.py   # structlog 初始化
│   ├── db/
│   │   ├── base.py      # DeclarativeBase
│   │   └── session.py   # async engine + session
│   ├── models/          # SQLAlchemy ORM 模型
│   ├── services/        # 业务逻辑
│   └── main.py          # FastAPI 应用入口
├── migrations/          # Alembic 迁移
│   ├── env.py
│   └── versions/
├── scripts/             # 种子脚本等
├── tests/
│   ├── conftest.py
│   ├── test_health.py
│   └── test_root.py
├── alembic.ini
└── pyproject.toml
```

## 测试

```bash
uv run pytest
# 或
pytest
```
