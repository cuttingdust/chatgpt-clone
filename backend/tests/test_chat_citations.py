"""Chat + knowledge base citation SSE (Phase 3.A.4)."""

from __future__ import annotations

import asyncio
import os

os.environ["LLM_MOCK_MODE"] = "always"
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["DASHSCOPE_API_KEY"] = ""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Chunk, Document, KnowledgeBase  # noqa: F401
from app.services import document_service, storage_service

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
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    db_session.AsyncSessionLocal = original_session_local


@pytest.fixture(autouse=True)
def patch_ingest_session(test_engine, monkeypatch):
    SessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    original_session_local = db_session.AsyncSessionLocal
    db_session.AsyncSessionLocal = SessionLocal
    monkeypatch.setattr(document_service, "dispatch_document_ingest", lambda _doc_id: None)
    yield
    db_session.AsyncSessionLocal = original_session_local


@pytest.fixture(autouse=True)
def patch_minio(monkeypatch):
    fake_uploaded: set[str] = set()
    fake_content = b"RAG retrieval augments generation with knowledge base chunks.\n" * 4

    monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
    monkeypatch.setattr(storage_service, "presign_put_url", lambda key: f"http://test/{key}")
    monkeypatch.setattr(storage_service, "object_exists", lambda key: key in fake_uploaded)
    monkeypatch.setattr(
        storage_service,
        "read_object",
        lambda key: (fake_content, "text/plain"),
    )
    yield fake_uploaded


async def _token(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Pass@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


async def _kb_with_doc(client: AsyncClient, token: str, patch_minio: set[str], monkeypatch) -> str:
    h = {"Authorization": f"Bearer {token}"}
    kb_id = (
        await client.post(
            "/api/v1/knowledge-bases",
            json={"name": "RAG KB"},
            headers=h,
        )
    ).json()["id"]

    presign = (
        await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "rag.txt", "content_type": "text/plain", "size_bytes": 800},
            headers=h,
        )
    ).json()
    patch_minio.add(presign["object_key"])
    doc_id = presign["document_id"]

    await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
        json={
            "document_id": doc_id,
            "object_key": presign["object_key"],
            "filename": "rag.txt",
            "content_type": "text/plain",
            "size_bytes": 800,
        },
        headers=h,
    )

    async def run_ingest() -> None:
        real_sleep = asyncio.sleep

        async def no_sleep(_s: float) -> None:
            return None

        monkeypatch.setattr(asyncio, "sleep", no_sleep)
        await document_service.simulate_document_ingest(doc_id)
        monkeypatch.setattr(asyncio, "sleep", real_sleep)

    await run_ingest()
    return kb_id


class TestChatCitations:
    async def test_message_with_kb_emits_citations(
        self, client: AsyncClient, patch_minio, monkeypatch
    ):
        token = await _token(client, "citations@example.com")
        kb_id = await _kb_with_doc(client, token, patch_minio, monkeypatch)
        h = {"Authorization": f"Bearer {token}"}

        cid = (
            await client.post(
                "/api/v1/conversations",
                json={"title": "rag chat"},
                headers=h,
            )
        ).json()["id"]

        async with client.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "Explain RAG retrieval from knowledge base", "knowledge_base_id": kb_id},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            raw = b""
            async for chunk in resp.aiter_bytes():
                raw += chunk

        body = raw.decode("utf-8", errors="replace")
        assert "event: citation" in body
        assert "event: content" in body
        assert "event: done" in body

        msgs = (await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)).json()
        assistant = msgs[-1]
        assert assistant["role"] == "assistant"
        assert assistant.get("citations")
        assert assistant["citations"][0]["chunk_id"]
        assert assistant["citations"][0]["knowledge_base_id"] == kb_id

    async def test_patch_conversation_knowledge_base(
        self, client: AsyncClient, patch_minio, monkeypatch
    ):
        token = await _token(client, "kbpatch@example.com")
        kb_id = await _kb_with_doc(client, token, patch_minio, monkeypatch)
        h = {"Authorization": f"Bearer {token}"}

        cid = (
            await client.post(
                "/api/v1/conversations",
                json={"title": "kb bind"},
                headers=h,
            )
        ).json()["id"]

        r = await client.patch(
            f"/api/v1/conversations/{cid}",
            json={"knowledge_base_id": kb_id},
            headers=h,
        )
        assert r.status_code == 200
        assert r.json()["knowledge_base_id"] == kb_id

        r = await client.patch(
            f"/api/v1/conversations/{cid}",
            json={"knowledge_base_id": None},
            headers=h,
        )
        assert r.status_code == 200
        assert r.json()["knowledge_base_id"] is None
