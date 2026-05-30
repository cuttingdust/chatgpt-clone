"""Compliance export and account deletion tests."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.conversation import Conversation
from app.models.user import User, UserRole
from app.services import compliance_service

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest_asyncio.fixture
async def compliance_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def compliance_client(compliance_engine):
    SessionLocal = async_sessionmaker(
        compliance_engine, class_=AsyncSession, expire_on_commit=False
    )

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
        session.add(
            Conversation(
                id="conv-1",
                user_id="user-1",
                title="Test chat",
                model="mock",
            )
        )
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, SessionLocal
    app.dependency_overrides.clear()
    _clear_settings()


async def _login(client: AsyncClient, email: str, password: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_user_export(compliance_client):
    client, _ = compliance_client
    token = await _login(client, "alice@example.com", "Alice@123456")
    r = await client.get("/api/v1/me/export", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.json()
    assert body["schema_version"] == compliance_service.EXPORT_SCHEMA_VERSION
    assert body["user"]["email"] == "alice@example.com"
    assert len(body["conversations"]) == 1
    assert "password_hash" not in body["user"]


@pytest.mark.asyncio
async def test_user_self_delete(compliance_client, monkeypatch):
    monkeypatch.setenv("ACCOUNT_DELETE_ENABLED", "always")
    _clear_settings()
    client, SessionLocal = compliance_client
    token = await _login(client, "alice@example.com", "Alice@123456")
    r = await client.request(
        "DELETE",
        "/api/v1/me/account",
        headers={"Authorization": f"Bearer {token}"},
        json={"confirm": True},
    )
    assert r.status_code == 204

    async with SessionLocal() as session:
        user = await session.get(User, "user-1")
        assert user is None


@pytest.mark.asyncio
async def test_admin_export_user(compliance_client):
    client, _ = compliance_client
    token = await _login(client, "super@test.local", "Super@123456")
    r = await client.get(
        "/api/v1/admin/users/user-1/export",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 200
    assert r.json()["user"]["id"] == "user-1"


@pytest.mark.asyncio
async def test_cannot_delete_last_super_admin(compliance_client, monkeypatch):
    monkeypatch.setenv("ACCOUNT_DELETE_ENABLED", "always")
    _clear_settings()
    client, _ = compliance_client
    token = await _login(client, "super@test.local", "Super@123456")
    r = await client.request(
        "DELETE",
        "/api/v1/me/account",
        headers={"Authorization": f"Bearer {token}"},
        json={"confirm": True},
    )
    assert r.status_code == 403
