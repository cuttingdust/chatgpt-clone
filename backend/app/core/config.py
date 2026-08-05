from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Search order: repo root .env (when running uvicorn from backend/) → backend/.env (compose)
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            str(_REPO_ROOT / ".env"),
            str(_BACKEND_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- General ----------
    ENV: Literal["dev", "test", "staging", "prod"] = "dev"
    APP_VERSION: str = "0.0.1"
    TZ: str = "Asia/Shanghai"

    # ---------- Backend ----------
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    BACKEND_CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    BACKEND_LOG_LEVEL: str = "INFO"
    BACKEND_SECRET_KEY: str = "please-change-me-in-prod"
    BACKEND_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    BACKEND_REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # ---------- PostgreSQL ----------
    DATABASE_URL: str = (
        "postgresql+psycopg://chatgpt:chatgpt_pw@localhost:5432/chatgpt"
    )

    # ---------- Redis ----------
    REDIS_URL: str = "redis://localhost:6379/0"

    # ---------- MinIO ----------
    # Endpoint the *backend* uses to talk to MinIO (server-to-server)
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ROOT_USER: str = "minioadmin"
    MINIO_ROOT_PASSWORD: str = "minioadmin"
    MINIO_BUCKET: str = "chatgpt-files"
    MINIO_USE_SSL: bool = False
    # Public base URL the *browser* uses for direct upload/download.
    # In dev this is the same as MINIO_ENDPOINT (localhost:9000) but in prod
    # it is typically a CDN / public S3 hostname.
    MINIO_PUBLIC_URL: str = "http://localhost:9000"
    MINIO_PRESIGN_EXPIRES: int = 600  # seconds

    # ---------- LLM ----------
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    # Optional upstream model override for OpenAI-compatible DeepSeek gateways.
    # Keep empty when the model selected in the UI should be sent unchanged.
    DEEPSEEK_MODEL: str = ""
    DEEPSEEK_THINKING_MODE: Literal["enabled", "disabled"] = "enabled"
    DEEPSEEK_REASONING_EFFORT: Literal["high", "max"] = "high"
    MIMO_API_KEY: str = ""
    MIMO_BASE_URL: str = "https://api.xiaomimimo.com/v1"
    MIMO_MODEL: str = "mimo-v2.5"
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    ANTHROPIC_API_KEY: str = ""
    DASHSCOPE_API_KEY: str = ""
    DASHSCOPE_API_BASE: str = ""
    HUNYUAN_API_KEY: str = ""
    HUNYUAN_BASE_URL: str = "https://api.hunyuan.cloud.tencent.com/v1"
    HUNYUAN_TOKEN_PLAN_ENABLED: Literal["auto", "always", "never"] = "auto"
    HUNYUAN_TOKEN_PLAN_API_KEY: str = ""
    HUNYUAN_TOKEN_PLAN_BASE_URL: str = "https://api.lkeap.cloud.tencent.com/plan/v3"
    HUNYUAN_TOKEN_PLAN_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    TAVILY_API_KEY: str = ""
    # Speech-to-text (Whisper via OpenAI-compatible API)
    WHISPER_MODEL: str = "whisper-1"
    STT_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    STT_MAX_BYTES: int = 10 * 1024 * 1024
    # Text-to-speech (Edge TTS)
    EDGE_TTS_VOICE: str = "zh-CN-XiaoxiaoNeural"
    TTS_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    TTS_MAX_CHARS: int = 4000
    DEFAULT_LLM_MODEL: str = "deepseek/deepseek-v4-flash"
    # auto: real if provider key present else mock; always: force mock; never: force real
    LLM_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    LLM_TIMEOUT_SECONDS: float = 60.0
    # Agent function-calling (calculator + web_search via LiteLLM tools)
    AGENT_FC_MODE: Literal["auto", "always", "never"] = "auto"

    # ---------- RAG / Embedding (Phase 3.B) ----------
    CELERY_BROKER_URL: str = ""  # defaults to REDIS_URL when empty
    CELERY_RESULT_BACKEND: str = ""
    EMBEDDING_MODEL: str = "openai/text-embedding-3-small"
    EMBEDDING_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    EMBEDDING_DIMENSION: int = 1024
    EMBEDDING_TIMEOUT_SECONDS: float = 30.0
    RAG_TOP_K: int = 8
    RAG_CITATION_LIMIT: int = 3
    INGEST_USE_CELERY: bool = True

    # ---------- Quota / rate limiting (Phase 4.B.2) ----------
    # 0 = unlimited / disabled
    USER_DAILY_TOKEN_QUOTA: int = 0
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 60
    # Comma-separated roles exempt from quota/rate-limit (empty = nobody exempt)
    QUOTA_EXEMPT_ROLES: Annotated[list[str], NoDecode] = ["admin", "super_admin"]

    # ---------- Seed ----------
    SEED_ADMIN_EMAIL: str = "admin@test.local"
    SEED_ADMIN_PASSWORD: str = "Admin@123456"
    SEED_ADMIN_ROLE: str = "super_admin"

    # ---------- OpenTelemetry (Phase 6.2) ----------
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""
    OTEL_SERVICE_NAME: str = "chatgpt-clone-backend"
    OTEL_TRACES_ENABLED: Literal["auto", "always", "never"] = "auto"

    # ---------- Langfuse (Phase 6.2) ----------
    LANGFUSE_HOST: str = ""
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_TRACES_ENABLED: Literal["auto", "always", "never"] = "auto"

    # ---------- Security (Phase 6.3) ----------
    CONTENT_MODERATION_ENABLED: Literal["auto", "always", "never"] = "auto"
    CONTENT_MODERATION_OUTPUT_ENABLED: Literal["auto", "always", "never"] = "auto"
    PROMPT_INJECTION_ENABLED: Literal["auto", "always", "never"] = "auto"
    MODERATION_PROVIDER: Literal["mock", "azure", "aliyun"] = "mock"
    MODERATION_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    MODERATION_TIMEOUT_SECONDS: float = 10.0
    AZURE_CONTENT_SAFETY_ENDPOINT: str = ""
    AZURE_CONTENT_SAFETY_KEY: str = ""
    AZURE_CONTENT_SAFETY_SEVERITY_THRESHOLD: int = 4
    ALIYUN_ACCESS_KEY_ID: str = ""
    ALIYUN_ACCESS_KEY_SECRET: str = ""
    ALIYUN_GREEN_REGION: str = "cn-shanghai"
    ALIYUN_GREEN_SERVICE: str = "comment_detection"
    CLAMAV_ENABLED: Literal["auto", "always", "never"] = "auto"
    CLAMAV_HOST: str = "localhost"
    CLAMAV_PORT: int = 3310
    CLAMAV_TIMEOUT_SECONDS: float = 10.0

    # ---------- MCP (Phase 5.B) ----------
    MCP_ENABLED: Literal["auto", "always", "never"] = "auto"
    MCP_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    # JSON array: [{"name":"demo","command":"npx","args":["-y","@modelcontextprotocol/server-everything"]}]
    MCP_SERVERS: str = "[]"
    MCP_CALL_TIMEOUT_SECONDS: float = 45.0

    # ---------- Code sandbox (Phase 5.B) ----------
    SANDBOX_ENABLED: Literal["auto", "always", "never"] = "auto"
    SANDBOX_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    SANDBOX_DOCKER_IMAGE: str = "python:3.12-alpine"
    SANDBOX_TIMEOUT_SECONDS: float = 10.0
    SANDBOX_MEMORY: str = "128m"
    SANDBOX_CPUS: float = 0.5
    SANDBOX_MAX_CODE_CHARS: int = 4000

    # ---------- Text-to-image (Phase 5.B) ----------
    IMAGE_GEN_ENABLED: Literal["auto", "always", "never"] = "auto"
    IMAGE_GEN_MOCK_MODE: Literal["auto", "always", "never"] = "auto"
    IMAGE_GEN_MODEL: str = "dall-e-3"
    IMAGE_GEN_SIZE: str = "1024x1024"
    IMAGE_GEN_MAX_PROMPT_CHARS: int = 1000
    IMAGE_GEN_TIMEOUT_SECONDS: float = 120.0

    # ---------- Compliance (Phase 6.4) ----------
    ACCOUNT_EXPORT_ENABLED: Literal["auto", "always", "never"] = "auto"
    ACCOUNT_DELETE_ENABLED: Literal["auto", "always", "never"] = "auto"
    COMPLIANCE_USAGE_EXPORT_LIMIT: int = 500

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("QUOTA_EXEMPT_ROLES", mode="before")
    @classmethod
    def parse_quota_exempt_roles(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            if not v.strip():
                return []
            return [role.strip() for role in v.split(",") if role.strip()]
        return v

    @property
    def is_dev(self) -> bool:
        return self.ENV in ("dev", "test")

    @property
    def celery_broker_url(self) -> str:
        return self.CELERY_BROKER_URL or self.REDIS_URL

    @property
    def celery_result_backend(self) -> str:
        return self.CELERY_RESULT_BACKEND or self.REDIS_URL

    def otlp_traces_endpoint(self) -> str:
        base = self.OTEL_EXPORTER_OTLP_ENDPOINT.strip().rstrip("/")
        if not base:
            return ""
        if base.endswith("/v1/traces"):
            return base
        return f"{base}/v1/traces"


@lru_cache
def get_settings() -> Settings:
    return Settings()
