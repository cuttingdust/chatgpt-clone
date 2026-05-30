"""Chunk list + mock ingest tests."""

from __future__ import annotations

import asyncio

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db import session as db_session
from app.db.session import get_db
from app.main import app
from app.models import Chunk, Document, KnowledgeBase  # noqa: F401
from app.services import document_service, storage_service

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


@pytest.fixture(autouse=True)
def patch_ingest_session(test_engine, monkeypatch):
    """Point ingest AsyncSessionLocal at the in-memory test DB; skip background dispatch."""
    SessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    monkeypatch.setattr(db_session, "AsyncSessionLocal", SessionLocal)
    monkeypatch.setattr(document_service, "dispatch_document_ingest", lambda _doc_id: None)


@pytest.fixture(autouse=True)
def patch_minio(monkeypatch):
    fake_uploaded: set[str] = set()
    fake_content = b"# Title\n\nThis is a markdown document for chunk testing.\n" * 5

    monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
    monkeypatch.setattr(
        storage_service,
        "presign_put_url",
        lambda key: f"http://test/{key}",
    )
    monkeypatch.setattr(
        storage_service,
        "object_exists",
        lambda key: key in fake_uploaded,
    )
    monkeypatch.setattr(
        storage_service,
        "read_object",
        lambda key: (fake_content, "text/markdown"),
    )
    yield fake_uploaded


async def _token(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Pass@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


async def _create_kb(client: AsyncClient, token: str) -> str:
    r = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": "Chunks KB"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return r.json()["id"]


class TestChunks:
    async def test_list_chunks_after_ingest(
        self, client: AsyncClient, patch_minio, monkeypatch
    ):
        async def run_ingest(document_id: str) -> None:
            real_sleep = asyncio.sleep

            async def no_sleep(_s: float) -> None:
                return None

            monkeypatch.setattr(asyncio, "sleep", no_sleep)
            await document_service.simulate_document_ingest(document_id)
            monkeypatch.setattr(asyncio, "sleep", real_sleep)

        token = await _token(client, "chunks@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "notes.md", "content_type": "text/markdown", "size_bytes": 1200},
            headers=h,
        )
        presign = r.json()
        patch_minio.add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "notes.md",
                "content_type": "text/markdown",
                "size_bytes": 1200,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        await run_ingest(doc_id)

        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/chunks",
            headers=h,
        )
        assert r.status_code == 200, r.text
        chunks = r.json()
        assert len(chunks) >= 1
        assert chunks[0]["chunk_index"] == 0
        assert chunks[0]["content"]
        assert chunks[0]["token_count"] > 0

    async def test_list_chunks_empty_while_processing(
        self, client: AsyncClient, patch_minio, monkeypatch
    ):
        async def noop(_document_id: str) -> None:
            return None

        monkeypatch.setattr(document_service, "simulate_document_ingest", noop)

        token = await _token(client, "chunks-pending@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "a.md", "content_type": "text/markdown", "size_bytes": 100},
            headers=h,
        )
        presign = r.json()
        patch_minio.add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "a.md",
                "content_type": "text/markdown",
                "size_bytes": 100,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/chunks",
            headers=h,
        )
        assert r.status_code == 200
        assert r.json() == []
