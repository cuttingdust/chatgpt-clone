"""Knowledge base list/create/get tests."""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Document, KnowledgeBase  # noqa: F401
from app.services import storage_service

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


async def _token(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Pass@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


class TestKnowledgeBases:
    async def test_requires_auth(self, client: AsyncClient):
        r = await client.get("/api/v1/knowledge-bases")
        assert r.status_code in (401, 403)

    async def test_create_list_get(self, client: AsyncClient):
        token = await _token(client, "kb-user@example.com")
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            "/api/v1/knowledge-bases",
            json={"name": "My KB", "description": "test"},
            headers=h,
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["name"] == "My KB"
        assert body["status"] == "empty"
        assert body["document_count"] == 0
        kb_id = body["id"]

        r = await client.get("/api/v1/knowledge-bases", headers=h)
        assert r.status_code == 200
        assert len(r.json()) == 1

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.status_code == 200
        assert r.json()["id"] == kb_id

    async def test_get_other_user_404(self, client: AsyncClient):
        t1 = await _token(client, "kb-a@example.com")
        t2 = await _token(client, "kb-b@example.com")
        r = await client.post(
            "/api/v1/knowledge-bases",
            json={"name": "private"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        kb_id = r.json()["id"]
        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}",
            headers={"Authorization": f"Bearer {t2}"},
        )
        assert r.status_code == 404

    async def test_delete_kb(self, client: AsyncClient, monkeypatch):
        deleted_keys: list[str] = []
        monkeypatch.setattr(
            storage_service,
            "delete_object",
            lambda key: deleted_keys.append(key),
        )

        token = await _token(client, "kb-del@example.com")
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            "/api/v1/knowledge-bases",
            json={"name": "to delete"},
            headers=h,
        )
        kb_id = r.json()["id"]

        r = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.status_code == 204

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.status_code == 404

        r = await client.get("/api/v1/knowledge-bases", headers=h)
        assert r.json() == []

    async def test_delete_kb_with_documents(self, client: AsyncClient, monkeypatch):
        from app.services import document_service, storage_service

        async def noop_ingest(_document_id: str) -> None:
            return None

        monkeypatch.setattr(storage_service, "delete_object", lambda _key: None)
        monkeypatch.setattr(document_service, "simulate_document_ingest", noop_ingest)
        monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
        monkeypatch.setattr(
            storage_service,
            "presign_put_url",
            lambda key: f"http://test/{key}",
        )
        monkeypatch.setattr(storage_service, "object_exists", lambda _key: True)
        monkeypatch.setattr(
            storage_service,
            "read_object",
            lambda _key: (b"# test document", "text/markdown"),
        )

        token = await _token(client, "kb-del-docs@example.com")
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            "/api/v1/knowledge-bases",
            json={"name": "kb with docs"},
            headers=h,
        )
        kb_id = r.json()["id"]

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "a.md", "content_type": "text/markdown", "size_bytes": 100},
            headers=h,
        )
        presign = r.json()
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
        assert r.status_code == 201, r.text

        r = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.status_code == 204

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.status_code == 404
