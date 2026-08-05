"""
Model registry tests.
"""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def client(test_engine):
    SessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with SessionLocal() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "modelpicker@example.com", "password": "Picker@123456"},
    )
    return r.json()["access_token"]


class TestModelsApi:
    async def test_list_models_requires_auth(self, client: AsyncClient):
        r = await client.get("/api/v1/models")
        assert r.status_code in (401, 403)

    async def test_list_models_shape(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.get("/api/v1/models", headers=h)
        assert r.status_code == 200
        body = r.json()
        assert "default" in body
        assert "models" in body
        assert isinstance(body["models"], list)
        assert len(body["models"]) >= 4
        ids = {m["id"] for m in body["models"]}
        assert "deepseek/deepseek-v4-flash" in ids
        assert "deepseek/deepseek-v4-pro" in ids
        assert "mimo/mimo-v2.5" in ids
        assert "openai/gpt-4o-mini" in ids
        mimo = next(m for m in body["models"] if m["id"] == "mimo/mimo-v2.5")
        assert mimo["supports_reasoning"] is True
        assert mimo["supports_vision"] is True
        first = body["models"][0]
        for key in ("id", "label", "provider", "supports_reasoning", "available", "mock"):
            assert key in first
        # default model must be one of the listed
        assert body["default"] in ids

    async def test_create_with_unknown_model_400(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/conversations",
            json={"title": "x", "model": "fake/whatever"},
            headers=h,
        )
        assert r.status_code == 400
        assert "Unknown model" in r.json()["detail"]

    async def test_update_to_unknown_model_400(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post("/api/v1/conversations", json={"title": "x"}, headers=h)
        cid = r.json()["id"]
        r = await client.patch(
            f"/api/v1/conversations/{cid}", json={"model": "nope/none"}, headers=h
        )
        assert r.status_code == 400

    async def test_update_to_known_model_ok(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post("/api/v1/conversations", json={"title": "x"}, headers=h)
        cid = r.json()["id"]
        r = await client.patch(
            f"/api/v1/conversations/{cid}",
            json={"model": "openai/gpt-4o-mini"},
            headers=h,
        )
        assert r.status_code == 200
        assert r.json()["model"] == "openai/gpt-4o-mini"
