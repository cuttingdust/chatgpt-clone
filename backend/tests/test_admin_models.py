"""
Admin models + API keys tests.
"""

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import admin_model_service

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def admin_client(test_engine, monkeypatch):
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

    disabled: set[str] = set()

    async def fake_get_disabled():
        return set(disabled)

    async def fake_set_enabled(model_id: str, enabled: bool):
        if enabled:
            disabled.discard(model_id)
        else:
            disabled.add(model_id)

    monkeypatch.setattr(admin_model_service, "get_disabled_model_ids", fake_get_disabled)
    monkeypatch.setattr(admin_model_service, "set_model_enabled", fake_set_enabled)

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


async def _login(client: AsyncClient) -> str:
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "super@test.local", "password": "Super@123456"},
    )
    assert r.status_code == 200
    return r.json()["access_token"]


class TestAdminModelsAndKeys:
    async def test_list_models(self, admin_client: AsyncClient):
        token = await _login(admin_client)
        r = await admin_client.get(
            "/api/v1/admin/models",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        assert len(r.json()) >= 1
        assert "enabled" in r.json()[0]

    async def test_list_providers(self, admin_client: AsyncClient):
        token = await _login(admin_client)
        r = await admin_client.get(
            "/api/v1/admin/providers",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        assert any(p["id"] == "deepseek" for p in r.json())
        assert any(p["id"] == "mimo" for p in r.json())

    async def test_disable_model(self, admin_client: AsyncClient):
        token = await _login(admin_client)
        model_id = "deepseek/deepseek-v4-flash"
        r = await admin_client.patch(
            f"/api/v1/admin/models/{model_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={"enabled": False},
        )
        assert r.status_code == 200
        assert r.json()["enabled"] is False

    async def test_create_and_revoke_api_key(self, admin_client: AsyncClient):
        token = await _login(admin_client)
        create = await admin_client.post(
            "/api/v1/admin/api-keys",
            headers={"Authorization": f"Bearer {token}"},
            json={"name": "smoke key"},
        )
        assert create.status_code == 201, create.text
        body = create.json()
        assert body["secret"].startswith("cgpt_")
        key_id = body["key"]["id"]

        listing = await admin_client.get(
            "/api/v1/admin/api-keys",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert listing.status_code == 200
        assert any(k["id"] == key_id for k in listing.json())

        revoke = await admin_client.delete(
            f"/api/v1/admin/api-keys/{key_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert revoke.status_code == 204
