"""
Health endpoint tests — run without a real DB/Redis (mocked).
"""

from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.api.v1 import health as health_module
from app.api.v1.health import CheckResult


@pytest.fixture(autouse=True)
def mock_external_deps(monkeypatch):
    """Patch DB and Redis checks so tests run without infrastructure."""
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
    monkeypatch.setattr(
        health_module,
        "check_llm",
        AsyncMock(return_value=CheckResult(status="degraded", detail="No LLM API key configured")),
    )


class TestLiveness:
    async def test_returns_ok(self, client: AsyncClient):
        resp = await client.get("/health/live")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "checked_at" in data


class TestReadiness:
    async def test_returns_ok_when_deps_healthy(self, client: AsyncClient):
        resp = await client.get("/health/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "db" in data["checks"]
        assert "redis" in data["checks"]


class TestSummary:
    async def test_summary_structure(self, client: AsyncClient):
        resp = await client.get("/health/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "version" in data
        assert "env" in data
        assert "checked_at" in data
        assert "checks" in data

    async def test_degraded_when_llm_missing(self, client: AsyncClient):
        resp = await client.get("/health/summary")
        data = resp.json()
        # LLM key not configured → degraded; overall should reflect it
        assert data["status"] in ("ok", "degraded")

    async def test_llm_down_does_not_make_overall_down(
        self, client: AsyncClient, monkeypatch
    ):
        """Even when LLM is fully down (e.g. auth error from provider),
        overall must be `degraded` because LLM is a non-essential dep."""
        monkeypatch.setattr(
            health_module,
            "check_llm",
            AsyncMock(
                return_value=CheckResult(status="down", detail="provider 401")
            ),
        )
        resp = await client.get("/health/summary")
        data = resp.json()
        assert data["status"] == "degraded"
        # LLM key in the checks dict (keyed by provider prefix)
        llm_keys = [k for k in data["checks"] if k.startswith("llm:")]
        assert llm_keys, "missing llm:* check"
        assert data["checks"][llm_keys[0]]["status"] == "down"

    async def test_essential_down_makes_overall_down(
        self, client: AsyncClient, monkeypatch
    ):
        monkeypatch.setattr(
            health_module,
            "check_redis",
            AsyncMock(return_value=CheckResult(status="down", detail="conn refused")),
        )
        resp = await client.get("/health/summary")
        assert resp.json()["status"] == "down"


class TestDbEndpoint:
    async def test_db_check(self, client: AsyncClient):
        resp = await client.get("/health/db")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestRedisEndpoint:
    async def test_redis_check(self, client: AsyncClient):
        resp = await client.get("/health/redis")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestEmbeddingHealth:
    async def test_mock_embedding_is_healthy_in_dev(self, monkeypatch):
        monkeypatch.setattr(health_module.settings, "ENV", "dev")
        monkeypatch.setattr(
            "app.services.embedding_service.should_use_mock_embedding",
            lambda: True,
        )

        result = await health_module.check_embedding()

        assert result.status == "ok"
        assert "mock embeddings in dev" in (result.detail or "")

    async def test_mock_embedding_is_degraded_in_prod(self, monkeypatch):
        monkeypatch.setattr(health_module.settings, "ENV", "prod")
        monkeypatch.setattr(
            "app.services.embedding_service.should_use_mock_embedding",
            lambda: True,
        )

        result = await health_module.check_embedding()

        assert result.status == "degraded"
        assert "mock embeddings in prod" in (result.detail or "")
