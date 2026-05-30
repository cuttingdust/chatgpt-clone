from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.openai_compat import router as openai_compat_router
from app.api.v1.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.metrics import PrometheusMiddleware, metrics_response, set_app_info
from app.core.telemetry import setup_telemetry, shutdown_telemetry, traces_enabled
from app.core.langfuse_tracing import langfuse_enabled, shutdown_langfuse
from app.services.moderation_service import (
    input_moderation_enabled,
    prompt_injection_enabled,
    security_input_checks_enabled,
)
from app.services.compliance_service import (
    account_delete_enabled,
    account_export_enabled,
)
from app.services.scan_service import clamav_enabled

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.BACKEND_LOG_LEVEL)
    set_app_info(version=settings.APP_VERSION, env=settings.ENV)
    setup_telemetry(app)
    yield
    shutdown_telemetry()
    shutdown_langfuse()


app = FastAPI(
    title="ChatGPT Clone API",
    description="类 ChatGPT 多模型对话问答系统后端 API",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ---------- CORS ----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.add_middleware(PrometheusMiddleware)

# ---------- Routers ----------
# Health checks at root level (not under /api/v1) for K8s probes
app.include_router(health_router)
app.include_router(openai_compat_router)
# Versioned API router
app.include_router(api_router)


@app.get("/metrics", tags=["observability"], include_in_schema=False)
async def prometheus_metrics():
    """Prometheus scrape endpoint (Phase 6.2)."""
    return metrics_response()


@app.get("/", tags=["root"])
async def root():
    return {
        "name": "ChatGPT Clone API",
        "version": settings.APP_VERSION,
        "env": settings.ENV,
        "docs": "/docs",
        "health": "/health/summary",
        "tracing": "enabled" if traces_enabled() else "disabled",
        "langfuse": "enabled" if langfuse_enabled() else "disabled",
        "security": {
            "input_checks": "enabled" if security_input_checks_enabled() else "disabled",
            "prompt_injection": "enabled" if prompt_injection_enabled() else "disabled",
            "content_moderation": "enabled" if input_moderation_enabled() else "disabled",
            "clamav": "enabled" if clamav_enabled() else "disabled",
        },
        "compliance": {
            "export": "enabled" if account_export_enabled() else "disabled",
            "delete": "enabled" if account_delete_enabled() else "disabled",
        },
    }
