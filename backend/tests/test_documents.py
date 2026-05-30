"""Knowledge base document upload tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Document, KnowledgeBase  # noqa: F401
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
def patch_minio(monkeypatch):
    fake = MagicMock()
    fake.bucket_exists.return_value = True
    fake.presigned_put_object.return_value = "http://localhost:9000/signed-put-url"
    existing_keys: set[str] = set()

    def fake_stat(bucket, key):  # noqa: ARG001
        if key in existing_keys:
            return MagicMock()
        from minio.error import S3Error
        raise S3Error("NoSuchKey", "x", "x", "x", "x", "x")

    fake.stat_object.side_effect = fake_stat
    monkeypatch.setattr(storage_service, "_client", lambda: (fake, "chatgpt-files"))
    monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
    yield {"uploaded": existing_keys}


@pytest.fixture(autouse=True)
def skip_background_ingest(monkeypatch):
    async def noop(_document_id: str) -> None:
        return None

    monkeypatch.setattr(document_service, "simulate_document_ingest", noop)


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
        json={"name": "Docs KB"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


class TestDocuments:
    async def test_presign_requires_auth(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/knowledge-bases/kb-1/documents/presign",
            json={"filename": "a.md", "content_type": "text/markdown", "size_bytes": 100},
        )
        assert r.status_code in (401, 403)

    async def test_presign_rejects_bad_type(self, client: AsyncClient):
        token = await _token(client, "doc-bad@example.com")
        kb_id = await _create_kb(client, token)
        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "x.exe", "content_type": "application/x-msdownload", "size_bytes": 100},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 400

    async def test_presign_confirm_list(self, client: AsyncClient, patch_minio):
        token = await _token(client, "doc-ok@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "notes.md", "content_type": "text/markdown", "size_bytes": 2400},
            headers=h,
        )
        assert r.status_code == 200, r.text
        presign = r.json()
        assert presign["object_key"].startswith(f"knowledge/{kb_id}/")
        patch_minio["uploaded"].add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "notes.md",
                "content_type": "text/markdown",
                "size_bytes": 2400,
            },
            headers=h,
        )
        assert r.status_code == 201, r.text
        doc = r.json()
        assert doc["status"] == "processing"
        assert doc["filename"] == "notes.md"

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}/documents", headers=h)
        assert r.status_code == 200
        assert len(r.json()) == 1
        assert r.json()[0]["id"] == doc["id"]

    async def test_confirm_missing_upload(self, client: AsyncClient):
        token = await _token(client, "doc-miss@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "a.txt", "content_type": "text/plain", "size_bytes": 10},
            headers=h,
        )
        presign = r.json()

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "a.txt",
                "content_type": "text/plain",
                "size_bytes": 10,
            },
            headers=h,
        )
        assert r.status_code == 400

    async def test_other_user_cannot_list(self, client: AsyncClient):
        t1 = await _token(client, "doc-a@example.com")
        t2 = await _token(client, "doc-b@example.com")
        kb_id = await _create_kb(client, t1)
        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers={"Authorization": f"Bearer {t2}"},
        )
        assert r.status_code == 404

    async def test_delete_document(self, client: AsyncClient, patch_minio, monkeypatch):
        deleted_keys: list[str] = []
        monkeypatch.setattr(
            storage_service,
            "delete_object",
            lambda key: deleted_keys.append(key),
        )

        token = await _token(client, "doc-del@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "drop.md", "content_type": "text/markdown", "size_bytes": 800},
            headers=h,
        )
        presign = r.json()
        patch_minio["uploaded"].add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "drop.md",
                "content_type": "text/markdown",
                "size_bytes": 800,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        r = await client.delete(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=h,
        )
        assert r.status_code == 204

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}/documents", headers=h)
        assert r.json() == []

        r = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=h)
        assert r.json()["document_count"] == 0
        assert r.json()["status"] == "empty"
        assert presign["object_key"] in deleted_keys

    async def test_download_url(self, client: AsyncClient, patch_minio, monkeypatch):
        monkeypatch.setattr(
            storage_service,
            "presign_get_url",
            lambda key: f"http://localhost:9000/download/{key}",
        )

        token = await _token(client, "doc-dl@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "readme.md", "content_type": "text/markdown", "size_bytes": 500},
            headers=h,
        )
        presign = r.json()
        patch_minio["uploaded"].add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "readme.md",
                "content_type": "text/markdown",
                "size_bytes": 500,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/download",
            headers=h,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["filename"] == "readme.md"
        assert body["viewable"] is True
        assert "download/" in body["download_url"]

    async def test_download_content(self, client: AsyncClient, patch_minio, monkeypatch):
        monkeypatch.setattr(
            storage_service,
            "read_object",
            lambda key: (b"# hello\n\ncontent", "text/markdown"),
        )

        token = await _token(client, "doc-content@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={"filename": "readme.md", "content_type": "text/markdown", "size_bytes": 500},
            headers=h,
        )
        presign = r.json()
        patch_minio["uploaded"].add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "readme.md",
                "content_type": "text/markdown",
                "size_bytes": 500,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/content",
            headers=h,
        )
        assert r.status_code == 200, r.text
        assert r.content == b"# hello\n\ncontent"
        assert "attachment" in r.headers.get("content-disposition", "")
        assert "readme.md" in r.headers.get("content-disposition", "")

    async def test_download_content_unicode_filename(
        self, client: AsyncClient, patch_minio, monkeypatch
    ):
        monkeypatch.setattr(
            storage_service,
            "read_object",
            lambda key: (b"%PDF-1.4", "application/pdf"),
        )

        token = await _token(client, "doc-unicode@example.com")
        kb_id = await _create_kb(client, token)
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/presign",
            json={
                "filename": "35_应急响应.pdf",
                "content_type": "application/pdf",
                "size_bytes": 500,
            },
            headers=h,
        )
        presign = r.json()
        patch_minio["uploaded"].add(presign["object_key"])

        r = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/confirm",
            json={
                "document_id": presign["document_id"],
                "object_key": presign["object_key"],
                "filename": "35_应急响应.pdf",
                "content_type": "application/pdf",
                "size_bytes": 500,
            },
            headers=h,
        )
        doc_id = r.json()["id"]

        r = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/content",
            headers=h,
        )
        assert r.status_code == 200, r.text
        cd = r.headers.get("content-disposition", "")
        assert "filename*=" in cd
        cd.encode("latin-1")
