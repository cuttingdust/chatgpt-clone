"""Chat attachment upload + send message tests."""

from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ["LLM_MOCK_MODE"] = "always"
os.environ["DEEPSEEK_API_KEY"] = ""

from app.core.config import get_settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Conversation, Message  # noqa: F401,E402
from app.services import storage_service  # noqa: E402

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
async def client(test_engine, monkeypatch):
    SessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    original_session_local = db_session.AsyncSessionLocal
    db_session.AsyncSessionLocal = SessionLocal

    fake = MagicMock()
    fake.bucket_exists.return_value = True
    fake.presigned_put_object.return_value = "http://localhost:9000/signed-put"
    existing: set[str] = set()

    def fake_stat(_bucket, key):
        if key in existing:
            return MagicMock()
        from minio.error import S3Error
        raise S3Error("NoSuchKey", "x", "x", "x", "x", "x")

    fake.stat_object.side_effect = fake_stat
    monkeypatch.setattr(storage_service, "_client", lambda: (fake, "chatgpt-files"))
    monkeypatch.setattr(storage_service, "ensure_bucket", lambda: None)
    monkeypatch.setattr(
        storage_service,
        "read_object",
        lambda key: (b"hello attachment text", "text/plain"),
    )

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
        yield ac, existing
    app.dependency_overrides.clear()
    db_session.AsyncSessionLocal = original_session_local


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "attach@example.com", "password": "Attach@123456"},
    )
    assert r.status_code == 201
    return r.json()["access_token"]


class TestChatAttachments:
    async def test_attachment_upload_and_send(self, client):
        ac, existing = client
        token = await _login(ac)
        h = {"Authorization": f"Bearer {token}"}

        presign = await ac.post(
            "/api/v1/uploads/attachments/presign",
            json={"filename": "notes.txt", "content_type": "text/plain", "size_bytes": 24},
            headers=h,
        )
        assert presign.status_code == 200
        body = presign.json()
        existing.add(body["object_key"])

        confirm = await ac.post(
            "/api/v1/uploads/attachments/confirm",
            json={"attachment_id": body["attachment_id"], "object_key": body["object_key"]},
            headers=h,
        )
        assert confirm.status_code == 200
        assert confirm.json()["status"] == "ready"
        att_id = confirm.json()["id"]

        conv = await ac.post("/api/v1/conversations", json={"title": "attach"}, headers=h)
        cid = conv.json()["id"]

        async with ac.stream(
            "POST",
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "请总结附件", "attachment_ids": [att_id]},
            headers=h,
            timeout=30.0,
        ) as resp:
            assert resp.status_code == 200
            async for _ in resp.aiter_bytes():
                pass

        msgs = await ac.get(f"/api/v1/conversations/{cid}/messages", headers=h)
        assert msgs.status_code == 200
        data = msgs.json()
        assert len(data) == 2
        assert data[0]["attachments"]
        assert data[0]["attachments"][0]["filename"] == "notes.txt"

    async def test_send_attachment_only(self, client):
        ac, existing = client
        token = await _login(ac)
        h = {"Authorization": f"Bearer {token}"}

        presign = await ac.post(
            "/api/v1/uploads/attachments/presign",
            json={"filename": "data.csv", "content_type": "text/csv", "size_bytes": 10},
            headers=h,
        )
        key = presign.json()["object_key"]
        existing.add(key)
        confirm = await ac.post(
            "/api/v1/uploads/attachments/confirm",
            json={
                "attachment_id": presign.json()["attachment_id"],
                "object_key": key,
            },
            headers=h,
        )
        att_id = confirm.json()["id"]
        cid = (await ac.post("/api/v1/conversations", json={"title": "x"}, headers=h)).json()["id"]

        r = await ac.post(
            f"/api/v1/conversations/{cid}/messages",
            json={"content": "", "attachment_ids": [att_id]},
            headers=h,
        )
        assert r.status_code == 200
