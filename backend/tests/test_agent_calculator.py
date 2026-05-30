"""SSE tool_call events for calculator agent."""

import os

os.environ["LLM_MOCK_MODE"] = "always"
os.environ["DEEPSEEK_API_KEY"] = ""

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


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "calc@example.com", "password": "Calc@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


class TestCalculatorAgentStream:
    async def test_calculator_emits_tool_call(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post("/api/v1/conversations", json={"title": "calc"}, headers=h)
        cid = r.json()["id"]

        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "计算 100+200"},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            raw = b""
            async for chunk in resp.aiter_bytes():
                raw += chunk

        body = raw.decode()
        assert "event: tool_call" in body
        assert "calculator" in body
        assert "event: content" in body
        assert "300" in body
        assert "event: done" in body

        msgs = (await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)).json()
        assert msgs[1]["content"]
        assert "300" in msgs[1]["content"]
        assert msgs[1].get("tool_calls")
        assert msgs[1]["tool_calls"][0]["name"] == "calculator"
