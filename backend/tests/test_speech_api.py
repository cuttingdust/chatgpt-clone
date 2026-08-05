"""Speech STT/TTS API tests."""

import os

os.environ["STT_MOCK_MODE"] = "always"
os.environ["TTS_MOCK_MODE"] = "always"

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import User  # noqa: F401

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
        json={"email": "stt@example.com", "password": "Stt@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


class TestSpeechApi:
    async def test_transcribe_auth_required(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/speech/transcribe",
            files={"file": ("speech.webm", b"abc", "audio/webm")},
            data={"language": "zh"},
        )
        assert r.status_code == 401

    async def test_transcribe_mock(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("STT_MOCK_MODE", "always")
        get_settings.cache_clear()  # type: ignore[attr-defined]

        token = await _login(client)
        r = await client.post(
            "/api/v1/speech/transcribe",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("speech.webm", b"fake-webm-bytes", "audio/webm")},
            data={"language": "zh"},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["mock"] is True
        assert len(data["text"]) > 0

        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_synthesize_auth_required(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/speech/synthesize",
            json={"text": "你好"},
        )
        assert r.status_code == 401

    async def test_synthesize_mock(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("TTS_MOCK_MODE", "always")
        get_settings.cache_clear()  # type: ignore[attr-defined]

        token = await _login(client)
        r = await client.post(
            "/api/v1/speech/synthesize",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": "你好，朗读测试。"},
        )
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("audio/")
        assert r.headers.get("x-tts-mock") == "true"
        assert len(r.content) > 44

        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_synthesize_stream_mock(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("TTS_MOCK_MODE", "always")
        get_settings.cache_clear()  # type: ignore[attr-defined]

        token = await _login(client)
        r = await client.post(
            "/api/v1/speech/synthesize/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": "你好，流式朗读。"},
        )
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("audio/")
        assert r.headers.get("x-tts-mock") == "true"

        chunks: list[bytes] = []
        async for chunk in r.aiter_bytes():
            chunks.append(chunk)
        # ASGITransport may coalesce multiple StreamingResponse yields into one
        # client chunk; byte integrity is the transport-independent contract.
        assert len(chunks) >= 1
        assert len(b"".join(chunks)) > 44

        get_settings.cache_clear()  # type: ignore[attr-defined]

    async def test_synthesize_stream_rejects_empty(self, client: AsyncClient, monkeypatch):
        monkeypatch.setenv("TTS_MOCK_MODE", "always")
        get_settings.cache_clear()  # type: ignore[attr-defined]

        token = await _login(client)
        r = await client.post(
            "/api/v1/speech/synthesize/stream",
            headers={"Authorization": f"Bearer {token}"},
            json={"text": "   "},
        )
        assert r.status_code == 400
        assert r.json()["detail"] == "朗读文本为空"

        get_settings.cache_clear()  # type: ignore[attr-defined]
