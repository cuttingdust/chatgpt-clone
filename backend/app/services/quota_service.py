"""Per-user rate limiting (Redis sliding window) and daily token quotas (Phase 4.B.2)."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import redis.asyncio as aioredis
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.usage_log import UsageLog
from app.models.user import User
from app.services import billing_service

_RATE_WINDOW_SECONDS = 60


async def _resolve_limits(db: AsyncSession, user: User) -> tuple[int, int]:
    """Return (daily_token_quota, rate_limit_per_minute). 0 daily = unlimited."""
    settings = get_settings()
    daily = settings.USER_DAILY_TOKEN_QUOTA
    rate = settings.RATE_LIMIT_REQUESTS_PER_MINUTE

    plan = await billing_service.get_active_plan_for_user(db, user.id)
    if plan:
        if plan.daily_token_quota > 0:
            daily = plan.daily_token_quota
        if plan.rate_limit_per_minute > 0:
            rate = plan.rate_limit_per_minute
    return daily, rate


async def _redis() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.REDIS_URL, decode_responses=True)


def _is_quota_exempt(user: User) -> bool:
    exempt_roles = get_settings().QUOTA_EXEMPT_ROLES
    if not exempt_roles:
        return False
    return user.role.value in exempt_roles


async def get_user_tokens_today(db: AsyncSession, user_id: str) -> int:
    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    result = await db.execute(
        select(func.coalesce(func.sum(UsageLog.total_tokens), 0)).where(
            UsageLog.user_id == user_id,
            UsageLog.created_at >= today_start,
        )
    )
    return int(result.scalar_one())


async def get_quota_status(db: AsyncSession, user: User) -> dict:
    tokens_used = await get_user_tokens_today(db, user.id)
    daily_limit, rate_limit = await _resolve_limits(db, user)
    exempt = _is_quota_exempt(user)
    plan = await billing_service.get_active_plan_for_user(db, user.id)

    return {
        "exempt": exempt,
        "plan_slug": plan.slug if plan else None,
        "plan_name": plan.name if plan else None,
        "daily_token_limit": daily_limit if daily_limit > 0 and not exempt else None,
        "daily_tokens_used": tokens_used,
        "daily_tokens_remaining": (
            max(daily_limit - tokens_used, 0) if daily_limit > 0 and not exempt else None
        ),
        "rate_limit_per_minute": rate_limit if rate_limit > 0 else None,
    }


async def _consume_rate_limit(db: AsyncSession, user: User) -> None:
    daily_limit, limit = await _resolve_limits(db, user)
    _ = daily_limit  # resolved together; rate limit uses `limit`
    if limit <= 0:
        return

    r = await _redis()
    key = f"rate_limit:{user.id}"
    now = time.time()
    window_start = now - _RATE_WINDOW_SECONDS

    try:
        await r.zremrangebyscore(key, "-inf", window_start)
        count = await r.zcard(key)
        if count >= limit:
            oldest = await r.zrange(key, 0, 0, withscores=True)
            retry_after = 60
            if oldest:
                retry_after = max(int(oldest[0][1] + _RATE_WINDOW_SECONDS - now) + 1, 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"请求过于频繁，请 {retry_after} 秒后再试",
                headers={"Retry-After": str(retry_after)},
            )

        await r.zadd(key, {str(now): now})
        await r.expire(key, _RATE_WINDOW_SECONDS * 2)
    except HTTPException:
        raise
    except Exception:
        # Redis unavailable — fail open so chat still works in degraded mode.
        return


async def _check_daily_token_quota(db: AsyncSession, user: User) -> None:
    limit, _ = await _resolve_limits(db, user)
    if limit <= 0 or _is_quota_exempt(user):
        return

    used = await get_user_tokens_today(db, user.id)
    if used >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"今日 Token 配额已用尽（{used}/{limit}），请明天再试或联系管理员",
        )


async def enforce_quota(db: AsyncSession, user: User) -> None:
    """Raise HTTP 429 when rate limit or daily token quota is exceeded."""
    if _is_quota_exempt(user):
        return
    await _check_daily_token_quota(db, user)
    await _consume_rate_limit(db, user)
