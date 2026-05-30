"""
Auth flow tests — register, login, /me, refresh.

Uses a SQLite-in-memory DB via dependency override to keep the test hermetic.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import bearer_scheme  # noqa: F401  (ensure routes import OK)
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole  # noqa: F401


TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def test_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def auth_client(test_engine):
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


class TestAuthFlow:
    async def test_register_then_login(self, auth_client: AsyncClient):
        r = await auth_client.post(
            "/api/v1/auth/register",
            json={"email": "alice@example.com", "password": "Alice@123456"},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["user"]["email"] == "alice@example.com"
        assert body["user"]["role"] == "user"
        assert body["access_token"]
        assert body["refresh_token"]

        # duplicate email
        r2 = await auth_client.post(
            "/api/v1/auth/register",
            json={"email": "alice@example.com", "password": "Other@1234567"},
        )
        assert r2.status_code == 409

        # login
        r3 = await auth_client.post(
            "/api/v1/auth/login",
            json={"email": "alice@example.com", "password": "Alice@123456"},
        )
        assert r3.status_code == 200
        token = r3.json()["access_token"]

        # /me with bearer
        me = await auth_client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert me.status_code == 200
        assert me.json()["email"] == "alice@example.com"

    async def test_login_wrong_password(self, auth_client: AsyncClient):
        await auth_client.post(
            "/api/v1/auth/register",
            json={"email": "bob@example.com", "password": "Bob@12345678"},
        )
        r = await auth_client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "wrong-password"},
        )
        assert r.status_code == 401

    async def test_me_requires_token(self, auth_client: AsyncClient):
        r = await auth_client.get("/api/v1/auth/me")
        # HTTPBearer(auto_error=True) returns 403 historically;
        # some FastAPI versions return 401. Either is acceptable as "unauthenticated".
        assert r.status_code in (401, 403)

    async def test_refresh_token_flow(self, auth_client: AsyncClient):
        reg = await auth_client.post(
            "/api/v1/auth/register",
            json={"email": "carol@example.com", "password": "Carol@1234567"},
        )
        assert reg.status_code == 201, reg.text
        refresh = reg.json()["refresh_token"]
        r = await auth_client.post(
            "/api/v1/auth/refresh", json={"refresh_token": refresh}
        )
        assert r.status_code == 200
        assert r.json()["access_token"]
