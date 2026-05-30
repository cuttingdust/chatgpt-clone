"""
Conversation CRUD tests — covers ownership isolation and RBAC.

Uses the same SQLite-in-memory fixture as test_auth.
"""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Conversation, Message  # noqa: F401  ensure registered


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


async def _register_and_token(client: AsyncClient, email: str) -> str:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Pass@123456"},
    )
    assert r.status_code == 201, r.text
    return r.json()["access_token"]


class TestConversationCRUD:
    async def test_full_crud(self, client: AsyncClient):
        token = await _register_and_token(client, "alice@example.com")
        h = {"Authorization": f"Bearer {token}"}

        # list empty
        r = await client.get("/api/v1/conversations", headers=h)
        assert r.status_code == 200
        assert r.json() == []

        # create
        r = await client.post(
            "/api/v1/conversations",
            json={"title": "Test", "model": "deepseek/deepseek-reasoner"},
            headers=h,
        )
        assert r.status_code == 201, r.text
        conv = r.json()
        assert conv["title"] == "Test"
        cid = conv["id"]

        # get
        r = await client.get(f"/api/v1/conversations/{cid}", headers=h)
        assert r.status_code == 200
        assert r.json()["id"] == cid

        # patch
        r = await client.patch(
            f"/api/v1/conversations/{cid}", json={"title": "Renamed"}, headers=h
        )
        assert r.status_code == 200
        assert r.json()["title"] == "Renamed"

        # messages empty
        r = await client.get(f"/api/v1/conversations/{cid}/messages", headers=h)
        assert r.status_code == 200
        assert r.json() == []

        # delete
        r = await client.delete(f"/api/v1/conversations/{cid}", headers=h)
        assert r.status_code == 204

        # 404 after delete
        r = await client.get(f"/api/v1/conversations/{cid}", headers=h)
        assert r.status_code == 404

    async def test_ownership_isolation(self, client: AsyncClient):
        token_a = await _register_and_token(client, "user-a@example.com")
        token_b = await _register_and_token(client, "user-b@example.com")
        ha = {"Authorization": f"Bearer {token_a}"}
        hb = {"Authorization": f"Bearer {token_b}"}

        r = await client.post("/api/v1/conversations", json={"title": "A's"}, headers=ha)
        cid = r.json()["id"]

        # user B cannot see / read / patch / delete A's conversation
        r = await client.get("/api/v1/conversations", headers=hb)
        assert r.json() == []

        r = await client.get(f"/api/v1/conversations/{cid}", headers=hb)
        assert r.status_code == 404

        r = await client.patch(
            f"/api/v1/conversations/{cid}", json={"title": "hijack"}, headers=hb
        )
        assert r.status_code == 404

        r = await client.delete(f"/api/v1/conversations/{cid}", headers=hb)
        assert r.status_code == 404

    async def test_requires_auth(self, client: AsyncClient):
        r = await client.get("/api/v1/conversations")
        assert r.status_code in (401, 403)
        r = await client.post("/api/v1/conversations", json={"title": "x"})
        assert r.status_code in (401, 403)
