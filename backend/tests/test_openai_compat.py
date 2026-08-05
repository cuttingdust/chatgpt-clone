"""
OpenAI-compatible API tests — force mock LLM mode.
"""

import os

os.environ["LLM_MOCK_MODE"] = "always"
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
from app.core.security import hash_password  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ApiKey  # noqa: F401,E402
from app.models.user import User, UserRole  # noqa: E402
from app.services import api_key_service  # noqa: E402

get_settings.cache_clear()  # type: ignore[attr-defined]
assert get_settings().LLM_MOCK_MODE == "always"

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def openai_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def openai_client(openai_engine):
    SessionLocal = async_sessionmaker(openai_engine, class_=AsyncSession, expire_on_commit=False)
    original_session_local = db_session.AsyncSessionLocal
    db_session.AsyncSessionLocal = SessionLocal

    async def override_get_db():
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async with SessionLocal() as session:
        user = User(
            id="api-user-1",
            email="api@example.com",
            password_hash=hash_password("Api@123456"),
            role=UserRole.USER,
            is_active=True,
        )
        session.add(user)
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, SessionLocal
    app.dependency_overrides.clear()
    db_session.AsyncSessionLocal = original_session_local


async def _create_key(SessionLocal) -> str:
    async with SessionLocal() as db:
        user = await db.get(User, "api-user-1")
        assert user is not None
        _, raw = await api_key_service.create_api_key(db, user, "test-key")
        await db.commit()
        return raw


class TestOpenAICompat:
    async def test_invalid_api_key_401(self, openai_client):
        client, _ = openai_client
        r = await client.post(
            "/v1/chat/completions",
            json={"model": "deepseek/deepseek-v4-flash", "messages": [{"role": "user", "content": "hi"}]},
            headers={"Authorization": "Bearer cgpt_invalid"},
        )
        assert r.status_code == 401

    async def test_chat_completion_non_stream(self, openai_client):
        client, SessionLocal = openai_client
        raw = await _create_key(SessionLocal)
        r = await client.post(
            "/v1/chat/completions",
            json={
                "model": "deepseek/deepseek-v4-flash",
                "messages": [{"role": "user", "content": "hello openai compat"}],
                "stream": False,
            },
            headers={"Authorization": f"Bearer {raw}"},
            timeout=30.0,
        )
        assert r.status_code == 200
        body = r.json()
        assert body["object"] == "chat.completion"
        assert body["choices"][0]["message"]["role"] == "assistant"
        assert body["choices"][0]["message"]["content"]
        assert body["usage"]["total_tokens"] >= 0

    async def test_chat_completion_stream(self, openai_client):
        client, SessionLocal = openai_client
        raw = await _create_key(SessionLocal)
        async with client.stream(
            "POST",
            "/v1/chat/completions",
            json={
                "model": "deepseek/deepseek-v4-flash",
                "messages": [{"role": "user", "content": "stream please"}],
                "stream": True,
            },
            headers={"Authorization": f"Bearer {raw}"},
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            raw_body = b""
            async for chunk in resp.aiter_bytes():
                raw_body += chunk
        text = raw_body.decode("utf-8", errors="replace")
        assert "chat.completion.chunk" in text
        assert "[DONE]" in text

    async def test_jwt_token_rejected(self, openai_client):
        client, _ = openai_client
        r = await client.post(
            "/api/v1/auth/login",
            json={"email": "api@example.com", "password": "Api@123456"},
        )
        token = r.json()["access_token"]
        r = await client.post(
            "/v1/chat/completions",
            json={"model": "deepseek/deepseek-v4-flash", "messages": [{"role": "user", "content": "hi"}]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 401
