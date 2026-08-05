"""Quota and rate-limit tests (Phase 4.B.2)."""

from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import quota_service, usage_service

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def quota_engine():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def quota_client(quota_engine):
    SessionLocal = async_sessionmaker(quota_engine, class_=AsyncSession, expire_on_commit=False)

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
                id="user-1",
                email="quota@example.com",
                password_hash=hash_password("Quota@123456"),
                role=UserRole.USER,
                is_active=True,
            )
        )
        session.add(
            User(
                id="admin-1",
                email="admin-quota@example.com",
                password_hash=hash_password("Admin@123456"),
                role=UserRole.ADMIN,
                is_active=True,
            )
        )
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, SessionLocal
    app.dependency_overrides.clear()


async def _login(client: AsyncClient, email: str, password: str) -> str:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return r.json()["access_token"]


class TestQuotaService:
    async def test_daily_token_quota_blocks_user(self, quota_client):
        _, SessionLocal = quota_client
        get_settings.cache_clear()

        with patch.object(get_settings(), "USER_DAILY_TOKEN_QUOTA", 100):
            async with SessionLocal() as db:
                user = await db.get(User, "user-1")
                assert user is not None
                await usage_service.record_usage(
                    db,
                    user_id=user.id,
                    model="deepseek/deepseek-v4-flash",
                    prompt_tokens=60,
                    completion_tokens=50,
                    total_tokens=110,
                )
                await db.commit()

                with pytest.raises(HTTPException) as exc:
                    await quota_service.enforce_quota(db, user)
                assert exc.value.status_code == 429

    async def test_admin_exempt_from_quota(self, quota_client):
        _, SessionLocal = quota_client
        get_settings.cache_clear()

        with patch.object(get_settings(), "USER_DAILY_TOKEN_QUOTA", 1):
            async with SessionLocal() as db:
                admin = await db.get(User, "admin-1")
                assert admin is not None
                await quota_service.enforce_quota(db, admin)

    async def test_rate_limit_returns_429(self, quota_client):
        get_settings.cache_clear()

        mock_redis = AsyncMock()
        mock_redis.zremrangebyscore = AsyncMock()
        mock_redis.zcard = AsyncMock(return_value=60)
        mock_redis.zrange = AsyncMock(return_value=[("1700000000.0", 1700000000.0)])

        with (
            patch.object(get_settings(), "RATE_LIMIT_REQUESTS_PER_MINUTE", 60),
            patch.object(quota_service, "_redis", AsyncMock(return_value=mock_redis)),
        ):
            _, SessionLocal = quota_client
            async with SessionLocal() as db:
                user = await db.get(User, "user-1")
                assert user is not None
                with pytest.raises(HTTPException) as exc:
                    await quota_service._consume_rate_limit(db, user)
                assert exc.value.status_code == 429
                assert "Retry-After" in exc.value.headers


class TestQuotaEndpoints:
    async def test_me_quota(self, quota_client):
        client, _ = quota_client
        token = await _login(client, "quota@example.com", "Quota@123456")
        r = await client.get("/api/v1/me/quota", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        body = r.json()
        assert body["exempt"] is False
        assert "daily_tokens_used" in body

    async def test_send_message_429_when_quota_enforced(self, quota_client):
        client, _ = quota_client
        token = await _login(client, "quota@example.com", "Quota@123456")
        h = {"Authorization": f"Bearer {token}"}

        r = await client.post("/api/v1/conversations", json={"title": "quota test"}, headers=h)
        cid = r.json()["id"]

        with patch.object(
            quota_service,
            "enforce_quota",
            AsyncMock(
                side_effect=HTTPException(
                    status_code=429,
                    detail="今日 Token 配额已用尽",
                )
            ),
        ):
            r = await client.post(
                f"/api/v1/conversations/{cid}/messages",
                json={"content": "hello"},
                headers=h,
            )
            assert r.status_code == 429
            assert "配额" in r.json()["detail"]
