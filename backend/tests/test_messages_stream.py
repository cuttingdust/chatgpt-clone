"""
SSE streaming tests — force mock LLM mode so no API key is needed.

Verifies:
- POST /conversations/{cid}/messages emits reasoning + content + done events
- assistant message is persisted with reasoning_content + content
"""

import os

# Must be set BEFORE any app import so pydantic-settings reads it.
os.environ["LLM_MOCK_MODE"] = "always"
# Defang any local DeepSeek key so .env can't pull us out of mock mode.
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["DASHSCOPE_API_KEY"] = ""

import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Conversation, Message  # noqa: F401,E402

# refresh cached settings in case it was imported elsewhere first
get_settings.cache_clear()  # type: ignore[attr-defined]
assert get_settings().LLM_MOCK_MODE == "always"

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

    # Critical: also override AsyncSessionLocal used by message_service for assistant persistence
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
        json={"email": "stream@example.com", "password": "Stream@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


class TestSSEStream:
    async def test_send_message_streams_and_persists(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}

        # Create conversation
        r = await client.post(
            "/api/v1/conversations", json={"title": "stream test"}, headers=h
        )
        cid = r.json()["id"]

        # POST stream (consume body fully)
        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "Hello, who are you?"},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")
            raw = b""
            async for chunk in resp.aiter_bytes():
                raw += chunk

        body = raw.decode("utf-8", errors="replace")

        # All three event types appeared
        assert "event: reasoning" in body
        assert "event: content" in body
        assert "event: done" in body

        # Verify persisted messages
        r = await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)
        assert r.status_code == 200
        msgs = r.json()
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert msgs[0]["content"] == "Hello, who are you?"
        assert msgs[1]["role"] == "assistant"
        assert msgs[1]["content"]
        assert msgs[1]["reasoning_content"]
        assert msgs[1]["status"] == "completed"
        assert msgs[1]["total_tokens"] is not None

    async def test_send_message_requires_auth(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/conversations/anything/messages", json={"content": "hi"}
        )
        assert r.status_code in (401, 403)

    async def test_regenerate_replaces_last_assistant(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            "/api/v1/conversations", json={"title": "regen test"}, headers=h
        )
        cid = r.json()["id"]

        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "first prompt"},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            async for _ in resp.aiter_bytes():
                pass

        # We should have 2 messages now
        msgs = (await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)).json()
        assert len(msgs) == 2
        assert msgs[1]["role"] == "assistant"
        first_assistant_id = msgs[1]["id"]

        # Regenerate
        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/regenerate",
            json={},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            body = b""
            async for chunk in resp.aiter_bytes():
                body += chunk
        assert b"event: done" in body

        # Still 2 messages, but assistant id changed
        msgs2 = (await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)).json()
        assert len(msgs2) == 2
        assert msgs2[1]["role"] == "assistant"
        assert msgs2[1]["id"] != first_assistant_id

    async def test_regenerate_on_empty_400(self, client: AsyncClient):
        token = await _login(client)
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/conversations", json={"title": "empty"}, headers=h
        )
        cid = r.json()["id"]
        r = await client.post(
            f"/api/v1/conversations/{cid}/regenerate", json={}, headers=h
        )
        assert r.status_code == 400
