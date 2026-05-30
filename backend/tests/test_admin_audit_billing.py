"""Admin audit + billing tests."""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import billing_service

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def billing_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def admin_billing_client(billing_engine):
    SessionLocal = async_sessionmaker(billing_engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async with SessionLocal() as session:
        session.add_all(
            [
                User(
                    id="super-1",
                    email="super@test.local",
                    password_hash=hash_password("Super@123456"),
                    role=UserRole.SUPER_ADMIN,
                    is_active=True,
                ),
                User(
                    id="user-1",
                    email="alice@example.com",
                    password_hash=hash_password("Alice@123456"),
                    role=UserRole.USER,
                    is_active=True,
                ),
            ]
        )
        await billing_service.ensure_default_plans(session)
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, SessionLocal
    app.dependency_overrides.clear()


async def _login(client: AsyncClient, email: str, password: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


class TestAdminAuditBilling:
    async def test_list_plans(self, admin_billing_client):
        client, _ = admin_billing_client
        token = await _login(client, "super@test.local", "Super@123456")
        r = await client.get("/api/v1/admin/billing/plans", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        plans = r.json()
        assert len(plans) >= 3
        slugs = {p["slug"] for p in plans}
        assert "free" in slugs and "pro" in slugs

    async def test_audit_log_after_user_update(self, admin_billing_client):
        client, _ = admin_billing_client
        token = await _login(client, "super@test.local", "Super@123456")
        h = {"Authorization": f"Bearer {token}"}

        r = await client.patch(
            "/api/v1/admin/users/user-1",
            json={"role": "user", "is_active": True},
            headers=h,
        )
        assert r.status_code == 200

        r = await client.get("/api/v1/admin/audit-logs", headers=h)
        assert r.status_code == 200
        logs = r.json()
        assert any(row["action"] == "user.update" for row in logs)

    async def test_assign_subscription_and_generate_billing(self, admin_billing_client):
        client, SessionLocal = admin_billing_client
        token = await _login(client, "super@test.local", "Super@123456")
        h = {"Authorization": f"Bearer {token}"}

        plans = (await client.get("/api/v1/admin/billing/plans", headers=h)).json()
        pro = next(p for p in plans if p["slug"] == "pro")

        r = await client.post(
            "/api/v1/admin/billing/subscriptions",
            json={"user_id": "user-1", "plan_id": pro["id"]},
            headers=h,
        )
        assert r.status_code == 201
        assert r.json()["plan_slug"] == "pro"

        r = await client.post(
            "/api/v1/admin/billing/records/generate",
            json={"user_id": "user-1"},
            headers=h,
        )
        assert r.status_code == 201
        assert r.json()["user_email"] == "alice@example.com"

        async with SessionLocal() as db:
            plan = await billing_service.get_active_plan_for_user(db, "user-1")
            assert plan is not None
            assert plan.slug == "pro"
