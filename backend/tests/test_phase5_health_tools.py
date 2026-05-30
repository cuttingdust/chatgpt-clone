"""Phase 5.C — /health/tools/* endpoint tests."""

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

from app.api.v1 import health as health_module
from app.api.v1.health import CheckResult


@pytest.fixture(autouse=True)
def mock_external_deps(monkeypatch):
    """Keep summary tests isolated from DB/Redis."""
    monkeypatch.setattr(
        health_module,
        "check_db",
        AsyncMock(return_value=CheckResult(status="ok", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        health_module,
        "check_redis",
        AsyncMock(return_value=CheckResult(status="ok", latency_ms=0.5)),
    )


class TestToolHealthEndpoints:
    async def test_calculator_tool(self, client: AsyncClient):
        resp = await client.get("/health/tools/calculator")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "7" in (data.get("detail") or "")

    async def test_web_search_tool(self, client: AsyncClient):
        resp = await client.get("/health/tools/web_search")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")

    async def test_stt_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("STT_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/stt")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "mock" in (data.get("detail") or "").lower()
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_tts_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("TTS_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/tts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "mock" in (data.get("detail") or "").lower()
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_mcp_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("MCP_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/mcp")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "mock" in (data.get("detail") or "").lower()
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_sandbox_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("SANDBOX_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/sandbox")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "42" in (data.get("detail") or "") or "mock" in (data.get("detail") or "").lower()
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_image_gen_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("IMAGE_GEN_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/image_gen")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "mock" in (data.get("detail") or "").lower()
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_vision_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("LLM_MOCK_MODE", "always")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/vision")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")
        assert "Qwen" in (data.get("detail") or "")
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_token_plan_tool(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_MOCK_MODE", "auto")
        from app.core.config import get_settings

        get_settings.cache_clear()  # type: ignore[attr-defined]
        resp = await client.get("/health/tools/token_plan")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("ok", "degraded")
        assert "hy3-preview" in (data.get("detail") or "")
        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_agent_fc_tool(self, client: AsyncClient):
        resp = await client.get("/health/tools/agent_fc")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "calculator" in (data.get("detail") or "")
        assert "web_search" in (data.get("detail") or "")

    async def test_summary_includes_tool_checks(self, client: AsyncClient, monkeypatch):
        monkeypatch.setattr(
            health_module,
            "check_llm",
            AsyncMock(return_value=CheckResult(status="degraded", detail="mock")),
        )
        monkeypatch.setattr(
            health_module,
            "check_vector",
            AsyncMock(return_value=CheckResult(status="ok")),
        )
        monkeypatch.setattr(
            health_module,
            "check_embedding",
            AsyncMock(return_value=CheckResult(status="degraded", detail="mock")),
        )
        resp = await client.get("/health/summary")
        assert resp.status_code == 200
        checks = resp.json()["checks"]
        for key in ("tools:calculator", "tools:web_search", "tools:stt", "tools:tts", "tools:mcp", "tools:sandbox", "tools:image_gen", "tools:vision", "tools:token_plan", "tools:agent_fc"):
            assert key in checks
            assert checks[key]["status"] in ("ok", "degraded", "down")
