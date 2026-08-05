"""
Health check endpoints.

/health/live    — liveness probe  (K8s: always fast, no deps)
/health/ready   — readiness probe (checks DB + Redis)
/health/db      — PostgreSQL connectivity + latency
/health/redis   — Redis PING + latency
/health/llm     — LLM provider ping (cached 30s to avoid token burn)
/health/summary — aggregated view of all checks
"""

import asyncio
import time
from collections.abc import Awaitable
from datetime import UTC, datetime
from typing import Literal, cast

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.search_service import check_search_tool
from app.services.stt_service import check_stt_tool
from app.services.tool_service import safe_calculate
from app.services.tts_service import check_tts_tool

router = APIRouter(prefix="/health", tags=["health"])
logger = get_logger(__name__)
settings = get_settings()


# ---------- Schemas ----------

CheckStatus = Literal["ok", "degraded", "down"]


class CheckResult(BaseModel):
    status: CheckStatus
    latency_ms: float | None = None
    detail: str | None = None


class HealthSummary(BaseModel):
    status: CheckStatus
    version: str
    env: str
    checked_at: str
    checks: dict[str, CheckResult]


def _tool_check_result(result: tuple[str, str | None]) -> CheckResult:
    status, detail = result
    return CheckResult(status=cast(CheckStatus, status), detail=detail)


async def _await_tool_check(check: Awaitable[tuple[str, str]]) -> CheckResult:
    return _tool_check_result(await check)


# ---------- Individual checkers ----------

async def check_db() -> CheckResult:
    try:
        from sqlalchemy import text

        from app.db.session import engine

        t0 = time.monotonic()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        latency = round((time.monotonic() - t0) * 1000, 2)
        return CheckResult(status="ok", latency_ms=latency)
    except Exception as exc:
        logger.warning("db health check failed", error=str(exc))
        return CheckResult(status="down", detail=str(exc))


async def _redis_ping_once(timeout_seconds: float) -> float:
    """Open a fresh redis connection, ping, close — return latency in ms.

    Each call uses its own connection (not a shared pool) so concurrent
    /summary requests don't queue behind a single ping.
    """
    import redis.asyncio as aioredis

    t0 = time.monotonic()
    r = aioredis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=timeout_seconds,
        socket_timeout=timeout_seconds,
    )
    try:
        await asyncio.wait_for(cast(Awaitable[bool], r.ping()), timeout=timeout_seconds)
    finally:
        await r.aclose()
    return round((time.monotonic() - t0) * 1000, 2)


async def check_redis() -> CheckResult:
    """Ping redis with one retry — when /summary runs the LLM probe in
    parallel via to_thread, the event loop briefly contends with the
    blocking HTTP call and a tight 2s timeout can flap. A short retry
    eliminates the flake without inflating perceived latency.
    """
    try:
        latency = await _redis_ping_once(timeout_seconds=2.0)
        return CheckResult(status="ok", latency_ms=latency)
    except Exception as first:
        try:
            latency = await _redis_ping_once(timeout_seconds=5.0)
            return CheckResult(status="ok", latency_ms=latency)
        except Exception as second:
            logger.warning(
                "redis health check failed",
                first_error=str(first),
                second_error=str(second),
            )
            return CheckResult(status="down", detail=str(second))


# Simple LLM ping cache (avoid burning tokens on every health poll)
_llm_cache: dict[str, tuple[float, CheckResult]] = {}
LLM_CACHE_TTL = 30.0


async def check_llm(model: str = "deepseek/deepseek-v4-flash") -> CheckResult:
    now = time.monotonic()
    if model in _llm_cache:
        cached_at, result = _llm_cache[model]
        if now - cached_at < LLM_CACHE_TTL:
            return result

    if not settings.DEEPSEEK_API_KEY and not settings.OPENAI_API_KEY:
        result = CheckResult(status="degraded", detail="No LLM API key configured")
        _llm_cache[model] = (now, result)
        return result

    try:
        import litellm

        from app.services.llm_service import _api_base_for, _api_key_for, _litellm_model_id

        t0 = time.monotonic()
        await asyncio.to_thread(
            litellm.completion,
            model=_litellm_model_id(model),
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=8,
            timeout=10,
            api_key=_api_key_for(model) or None,
            api_base=_api_base_for(model),
        )
        latency = round((time.monotonic() - t0) * 1000, 2)
        result = CheckResult(status="ok", latency_ms=latency)
    except Exception as exc:
        result = CheckResult(status="down", detail=str(exc)[:200])

    _llm_cache[model] = (time.monotonic(), result)
    return result


# ---------- Routes ----------

@router.get("/live", summary="Liveness probe")
async def liveness() -> dict:
    return {"status": "ok", "checked_at": datetime.now(UTC).isoformat()}


@router.get("/ready", summary="Readiness probe")
async def readiness() -> HealthSummary:
    db_result, redis_result = await asyncio.gather(check_db(), check_redis())
    checks = {"db": db_result, "redis": redis_result}
    overall = _overall_status(checks)
    return HealthSummary(
        status=overall,
        version=settings.APP_VERSION,
        env=settings.ENV,
        checked_at=datetime.now(UTC).isoformat(),
        checks=checks,
    )


@router.get("/db", summary="Database health")
async def db_health() -> CheckResult:
    return await check_db()


@router.get("/redis", summary="Redis health")
async def redis_health() -> CheckResult:
    return await check_redis()


def _llm_probe_model() -> str:
    """Pick a low-cost model for the provider liveness probe."""
    default = settings.DEFAULT_LLM_MODEL
    if default.startswith("deepseek/"):
        return "deepseek/deepseek-v4-flash"
    if default.startswith("openai/") and "o1" in default:
        return "openai/gpt-4o-mini"
    return default


@router.get("/llm", summary="LLM provider health (cached 30s)")
async def llm_health() -> CheckResult:
    return await check_llm(_llm_probe_model())


async def check_vector() -> CheckResult:
    """Verify pgvector extension is installed and queryable."""
    try:
        from sqlalchemy import text

        from app.db.session import engine

        t0 = time.monotonic()
        async with engine.connect() as conn:
            ext = await conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector' LIMIT 1")
            )
            if ext.scalar_one_or_none() is None:
                return CheckResult(
                    status="degraded",
                    detail="pgvector extension not installed",
                )
            dim_row = await conn.execute(
                text(
                    "SELECT atttypmod FROM pg_attribute "
                    "WHERE attrelid = 'chunks'::regclass AND attname = 'embedding'"
                )
            )
            if dim_row.scalar_one_or_none() is None:
                return CheckResult(
                    status="degraded",
                    detail="chunks.embedding column missing (run migrations)",
                )
            await conn.execute(text("SELECT '[0.1,0.2]'::vector(2) <=> '[0.2,0.1]'::vector(2)"))
        latency = round((time.monotonic() - t0) * 1000, 2)
        return CheckResult(status="ok", latency_ms=latency)
    except Exception as exc:
        logger.warning("vector health check failed", error=str(exc))
        return CheckResult(status="down", detail=str(exc)[:200])


async def check_embedding() -> CheckResult:
    """Ping embedding provider (or report mock mode)."""
    from app.services import embedding_service

    if embedding_service.should_use_mock_embedding():
        status: CheckStatus = "ok" if settings.ENV in {"dev", "test"} else "degraded"
        return CheckResult(
            status=status,
            detail=f"Using mock embeddings in {settings.ENV} (no provider key)",
        )

    try:
        t0 = time.monotonic()
        await asyncio.to_thread(embedding_service.embed_text, "health ping")
        latency = round((time.monotonic() - t0) * 1000, 2)
        return CheckResult(status="ok", latency_ms=latency)
    except Exception as exc:
        return CheckResult(status="down", detail=str(exc)[:200])


async def check_celery() -> CheckResult:
    """Ping Celery worker via inspect (non-fatal if no worker)."""
    try:
        from app.workers.celery_app import celery_app

        t0 = time.monotonic()
        inspect = celery_app.control.inspect(timeout=2.0)
        ping = await asyncio.to_thread(inspect.ping)
        latency = round((time.monotonic() - t0) * 1000, 2)
        if not ping:
            return CheckResult(
                status="degraded",
                latency_ms=latency,
                detail="No Celery workers responded",
            )
        return CheckResult(status="ok", latency_ms=latency, detail=f"{len(ping)} worker(s)")
    except Exception as exc:
        return CheckResult(status="degraded", detail=str(exc)[:200])


@router.get("/vector", summary="pgvector health")
async def vector_health() -> CheckResult:
    return await check_vector()


@router.get("/embedding", summary="Embedding provider health")
async def embedding_health() -> CheckResult:
    return await check_embedding()


@router.get("/celery", summary="Celery worker health")
async def celery_health() -> CheckResult:
    return await check_celery()


async def check_calculator_tool() -> CheckResult:
    try:
        result = safe_calculate("1+2*3")
        if result != "7":
            return CheckResult(status="down", detail=f"unexpected result: {result}")
        return CheckResult(status="ok", detail="1+2*3=7")
    except Exception as exc:
        return CheckResult(status="down", detail=str(exc)[:200])


@router.get("/tools/calculator", summary="Calculator tool health")
async def calculator_tool_health() -> CheckResult:
    return await check_calculator_tool()


@router.get("/tools/web_search", summary="Web search tool health")
async def web_search_tool_health() -> CheckResult:
    return _tool_check_result(await check_search_tool())


@router.get("/tools/stt", summary="Speech-to-text (Whisper) tool health")
async def stt_tool_health() -> CheckResult:
    return _tool_check_result(await check_stt_tool())


@router.get("/tools/tts", summary="Text-to-speech (Edge TTS) tool health")
async def tts_tool_health() -> CheckResult:
    return _tool_check_result(await check_tts_tool())


@router.get("/tools/mcp", summary="MCP client health")
async def mcp_tool_health() -> CheckResult:
    return _tool_check_result(await _check_mcp_tool())


async def _check_mcp_tool() -> tuple[str, str]:
    from app.services.mcp_service import check_mcp_tool

    return await check_mcp_tool()


async def _check_sandbox_tool() -> tuple[str, str]:
    from app.services.sandbox_service import check_sandbox_tool

    return await check_sandbox_tool()


@router.get("/tools/sandbox", summary="Docker code sandbox health")
async def sandbox_tool_health() -> CheckResult:
    return _tool_check_result(await _check_sandbox_tool())


async def _check_image_gen_tool() -> tuple[str, str]:
    from app.services.image_gen_service import check_image_gen_tool

    return await check_image_gen_tool()


@router.get("/tools/image_gen", summary="Text-to-image (DALL·E) tool health")
async def image_gen_tool_health() -> CheckResult:
    return _tool_check_result(await _check_image_gen_tool())


async def _check_vision_tool() -> tuple[str, str]:
    from app.services.vision_service import check_vision_tool

    return await check_vision_tool()


@router.get("/tools/vision", summary="Qwen-VL / multimodal vision health")
async def vision_tool_health() -> CheckResult:
    return _tool_check_result(await _check_vision_tool())


async def _check_token_plan_tool() -> tuple[str, str]:
    from app.services.hunyuan_token_plan_service import check_token_plan_tool

    return await check_token_plan_tool()


@router.get("/tools/token_plan", summary="Hy Token Plan (TokenHub sk-tp-*) health")
async def token_plan_tool_health() -> CheckResult:
    return _tool_check_result(await _check_token_plan_tool())


async def _check_agent_fc_tool() -> tuple[str, str]:
    from app.services.fc_service import check_fc_tool

    return await check_fc_tool()


@router.get("/tools/agent_fc", summary="Agent function-calling registry health")
async def agent_fc_tool_health() -> CheckResult:
    return _tool_check_result(await _check_agent_fc_tool())


@router.get("/security", summary="Security layer health (Phase 6.3)")
async def security_health() -> HealthSummary:
    from app.services.moderation_service import check_moderation_health
    from app.services.scan_service import check_clamav_health

    moderation_status, moderation_detail = await check_moderation_health()
    clamav_status, clamav_detail = await check_clamav_health()
    checks = {
        "moderation": _tool_check_result((moderation_status, moderation_detail)),
        "clamav": _tool_check_result((clamav_status, clamav_detail)),
    }
    overall = _overall_status(checks)
    return HealthSummary(
        status=overall,
        version=settings.APP_VERSION,
        env=settings.ENV,
        checked_at=datetime.now(UTC).isoformat(),
        checks=checks,
    )


@router.get("/summary", summary="Aggregated health summary")
async def health_summary() -> HealthSummary:
    probe_model = _llm_probe_model()
    db_result, redis_result, llm_result, vector_result, embedding_result, calc_result, search_result, stt_result, tts_result, mcp_result, sandbox_result, image_gen_result, vision_result, token_plan_result, agent_fc_result = (
        await asyncio.gather(
            check_db(),
            check_redis(),
            check_llm(probe_model),
            check_vector(),
            check_embedding(),
            check_calculator_tool(),
            _await_tool_check(check_search_tool()),
            _await_tool_check(check_stt_tool()),
            _await_tool_check(check_tts_tool()),
            _await_tool_check(_check_mcp_tool()),
            _await_tool_check(_check_sandbox_tool()),
            _await_tool_check(_check_image_gen_tool()),
            _await_tool_check(_check_vision_tool()),
            _await_tool_check(_check_token_plan_tool()),
            _await_tool_check(_check_agent_fc_tool()),
        )
    )
    checks: dict[str, CheckResult] = {
        "db": db_result,
        "redis": redis_result,
        f"llm:{probe_model.split('/')[0]}": llm_result,
        "vector": vector_result,
        "embedding": embedding_result,
        "tools:calculator": calc_result,
        "tools:web_search": search_result,
        "tools:stt": stt_result,
        "tools:tts": tts_result,
        "tools:mcp": mcp_result,
        "tools:sandbox": sandbox_result,
        "tools:image_gen": image_gen_result,
        "tools:vision": vision_result,
        "tools:token_plan": token_plan_result,
        "tools:agent_fc": agent_fc_result,
    }
    # Essential checks (without these the service cannot serve any request).
    # LLM is intentionally NOT essential — if it goes down, users can still
    # log in, browse history, switch models, etc., so the service is
    # `degraded`, not `down`.
    essential = {"db", "redis"}
    overall = _overall_status(checks, essential=essential)
    return HealthSummary(
        status=overall,
        version=settings.APP_VERSION,
        env=settings.ENV,
        checked_at=datetime.now(UTC).isoformat(),
        checks=checks,
    )


def _overall_status(
    checks: dict[str, CheckResult],
    essential: set[str] | None = None,
) -> CheckStatus:
    """Aggregate status.

    - Any essential check `down` ⇒ overall `down`
    - Any non-essential `down`   ⇒ overall `degraded`
    - Any `degraded`             ⇒ overall `degraded`
    - Otherwise                  ⇒ `ok`
    """
    if essential is None:
        # Default: all checks are essential (used by /ready)
        essential = set(checks.keys())

    has_essential_down = any(
        r.status == "down" for k, r in checks.items() if k in essential
    )
    if has_essential_down:
        return "down"
    has_any_down_or_degraded = any(
        r.status in ("down", "degraded") for r in checks.values()
    )
    if has_any_down_or_degraded:
        return "degraded"
    return "ok"
