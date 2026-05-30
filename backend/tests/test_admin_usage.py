"""Admin usage reporting tests."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import usage_service

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def usage_client(test_engine):
    SessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async with SessionLocal() as session:
        session.add(
            User(
                id="super-1",
                email="super@test.local",
                password_hash=hash_password("Super@123456"),
                role=UserRole.SUPER_ADMIN,
                is_active=True,
            )
        )
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, SessionLocal
    app.dependency_overrides.clear()


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "super@test.local", "password": "Super@123456"},
    )
    assert r.status_code == 200
    return r.json()["access_token"]


class TestAdminUsage:
    async def test_summary_empty(self, usage_client):
        client, _ = usage_client
        token = await _login(client)
        r = await client.get(
            "/api/v1/admin/usage/summary",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["total_requests"] == 0
        assert body["days"] == 7

    async def test_summary_with_logs(self, usage_client):
        client, SessionLocal = usage_client
        async with SessionLocal() as db:
            await usage_service.record_usage(
                db,
                user_id="super-1",
                model="deepseek/deepseek-chat",
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                latency_ms=800,
            )
            await db.commit()

        token = await _login(client)
        r = await client.get(
            "/api/v1/admin/usage/summary",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        assert r.json()["total_requests"] == 1
        assert r.json()["total_tokens"] == 150

    async def test_by_model_and_daily(self, usage_client):
        client, SessionLocal = usage_client
        async with SessionLocal() as db:
            await usage_service.record_usage(
                db,
                user_id="super-1",
                model="openai/gpt-4o-mini",
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
            )
            await db.commit()

        token = await _login(client)
        by_model = await client.get(
            "/api/v1/admin/usage/by-model?days=7",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert by_model.status_code == 200
        assert len(by_model.json()) == 1

        daily = await client.get(
            "/api/v1/admin/usage/daily?days=7",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert daily.status_code == 200
        assert len(daily.json()) >= 1

    def test_estimate_cost(self):
        cost = usage_service.estimate_cost_usd("deepseek/deepseek-chat", 1_000_000, 1_000_000)
        assert cost > 0
