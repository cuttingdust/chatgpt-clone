"""Web search agent SSE tests."""

import os

os.environ["LLM_MOCK_MODE"] = "always"
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["TAVILY_API_KEY"] = ""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Conversation, Message  # noqa: F401

get_settings.cache_clear()  # type: ignore[attr-defined]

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
    original_session_local = db_session.AsyncSessionLocal
    db_session.AsyncSessionLocal = SessionLocal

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
    db_session.AsyncSessionLocal = original_session_local


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "search@example.com", "password": "Search@123456"},
    )
    assert r.status_code == 201
    return r.json()["access_token"]


class TestWebSearchAgentStream:
    async def test_search_emits_tool_call(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        cid = (
            await client.post("/api/v1/conversations", json={"title": "search"}, headers=h)
        ).json()["id"]

        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "搜索 ChatGPT clone 架构"},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            raw = b""
            async for chunk in resp.aiter_bytes():
                raw += chunk

        body = raw.decode()
        assert "event: tool_call" in body
        assert "web_search" in body
        assert "Mock" in body or "搜索结果" in body or "搜索" in body
        assert "event: done" in body
