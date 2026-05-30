"""
Avatar upload tests — uses a fake MinIO client so we never need a real
object store running. Verifies:
- presign validates content-type and size
- presign returns a signed PUT URL + the eventual public URL
- confirm rejects keys not owned by the caller
- confirm persists users.avatar_url and is reflected in /auth/me
"""

from __future__ import annotations

import datetime as dt
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Conversation, Message  # noqa: F401 — register tables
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


@pytest.fixture(autouse=True)
def patch_minio(monkeypatch):
    """Replace MinIO calls with deterministic fakes."""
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
    monkeypatch.setattr(
        storage_service,
        "_client",
        lambda: (fake, "chatgpt-files"),
    )
    monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
    yield {"client": fake, "uploaded": existing_keys}


async def _register(client: AsyncClient, email: str) -> tuple[str, dict]:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Pass@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"], r.json()["user"]


class TestAvatarPresign:
    async def test_requires_auth(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={"filename": "a.png", "content_type": "image/png", "size_bytes": 1000},
        )
        assert r.status_code in (401, 403)

    async def test_rejects_bad_content_type(self, client: AsyncClient):
        token, _ = await _register(client, "u1@example.com")
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={"filename": "a.svg", "content_type": "image/svg+xml", "size_bytes": 1000},
            headers=h,
        )
        assert r.status_code == 400
        assert "content_type" in r.text.lower()

    async def test_rejects_oversize(self, client: AsyncClient):
        token, _ = await _register(client, "u2@example.com")
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={
                "filename": "huge.png",
                "content_type": "image/png",
                "size_bytes": 10 * 1024 * 1024,
            },
            headers=h,
        )
        assert r.status_code == 400
        assert "size" in r.text.lower()

    async def test_returns_signed_url_and_key(self, client: AsyncClient):
        token, user = await _register(client, "u3@example.com")
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={
                "filename": "me.png",
                "content_type": "image/png",
                "size_bytes": 50_000,
            },
            headers=h,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["upload_url"].startswith("http")
        assert body["object_key"].startswith(f"avatars/{user['id']}/")
        assert body["object_key"].endswith("_me.png")
        assert body["method"] == "PUT"
        assert body["public_url"].endswith(body["object_key"])
        assert body["expires_in"] > 0


class TestAvatarConfirm:
    async def test_rejects_foreign_key(self, client: AsyncClient):
        token, _ = await _register(client, "u4@example.com")
        h = {"Authorization": f"Bearer {token}"}
        r = await client.post(
            "/api/v1/uploads/avatar/confirm",
            json={"object_key": "avatars/somebody-else/x.png"},
            headers=h,
        )
        assert r.status_code == 403

    async def test_rejects_when_object_missing(self, client: AsyncClient):
        token, user = await _register(client, "u5@example.com")
        h = {"Authorization": f"Bearer {token}"}
        # Get a real key but never "upload" — fake stat_object will raise
        presign = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={
                "filename": "me.png",
                "content_type": "image/png",
                "size_bytes": 1000,
            },
            headers=h,
        )
        key = presign.json()["object_key"]
        assert key.startswith(f"avatars/{user['id']}/")
        r = await client.post(
            "/api/v1/uploads/avatar/confirm",
            json={"object_key": key},
            headers=h,
        )
        assert r.status_code == 400

    async def test_full_flow_persists_avatar_url(
        self, client: AsyncClient, patch_minio
    ):
        token, user = await _register(client, "u6@example.com")
        h = {"Authorization": f"Bearer {token}"}
        presign = await client.post(
            "/api/v1/uploads/avatar/presign",
            json={
                "filename": "me.jpg",
                "content_type": "image/jpeg",
                "size_bytes": 12345,
            },
            headers=h,
        )
        body = presign.json()
        key = body["object_key"]
        # Simulate the browser PUT having succeeded
        patch_minio["uploaded"].add(key)

        confirm = await client.post(
            "/api/v1/uploads/avatar/confirm",
            json={"object_key": key},
            headers=h,
        )
        assert confirm.status_code == 200, confirm.text
        avatar_url = confirm.json()["avatar_url"]
        assert avatar_url == body["public_url"]

        # /auth/me reflects the change
        me = await client.get("/api/v1/auth/me", headers=h)
        assert me.json()["avatar_url"] == avatar_url
