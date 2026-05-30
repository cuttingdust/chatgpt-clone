"""
Admin user management tests.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def admin_client(test_engine):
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
                    id="admin-1",
                    email="admin@test.local",
                    password_hash=hash_password("Admin@123456"),
                    role=UserRole.ADMIN,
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
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


async def _login(client: AsyncClient, email: str, password: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


class TestAdminUsers:
    async def test_list_requires_admin(self, admin_client: AsyncClient):
        token = await _login(admin_client, "alice@example.com", "Alice@123456")
        r = await admin_client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 403

    async def test_super_admin_lists_users(self, admin_client: AsyncClient):
        token = await _login(admin_client, "super@test.local", "Super@123456")
        r = await admin_client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        emails = {u["email"] for u in r.json()}
        assert "alice@example.com" in emails

    async def test_admin_can_deactivate_user(self, admin_client: AsyncClient):
        token = await _login(admin_client, "admin@test.local", "Admin@123456")
        r = await admin_client.patch(
            "/api/v1/admin/users/user-1",
            headers={"Authorization": f"Bearer {token}"},
            json={"is_active": False},
        )
        assert r.status_code == 200
        assert r.json()["is_active"] is False

    async def test_admin_cannot_change_super_admin(self, admin_client: AsyncClient):
        token = await _login(admin_client, "admin@test.local", "Admin@123456")
        r = await admin_client.patch(
            "/api/v1/admin/users/super-1",
            headers={"Authorization": f"Bearer {token}"},
            json={"is_active": False},
        )
        assert r.status_code == 403

    async def test_super_admin_can_promote_user(self, admin_client: AsyncClient):
        token = await _login(admin_client, "super@test.local", "Super@123456")
        r = await admin_client.patch(
            "/api/v1/admin/users/user-1",
            headers={"Authorization": f"Bearer {token}"},
            json={"role": "admin"},
        )
        assert r.status_code == 200
        assert r.json()["role"] == "admin"

    async def test_cannot_deactivate_self(self, admin_client: AsyncClient):
        token = await _login(admin_client, "super@test.local", "Super@123456")
        r = await admin_client.patch(
            "/api/v1/admin/users/super-1",
            headers={"Authorization": f"Bearer {token}"},
            json={"is_active": False},
        )
        assert r.status_code == 403
