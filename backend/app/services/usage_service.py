"""Usage metering and admin reporting (Phase 4.A.4 / 4.B.1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.usage_log import UsageLog
from app.models.user import User

# Rough USD per 1M tokens (prompt, completion) for cost estimates
_MODEL_RATES: dict[str, tuple[float, float]] = {
    "deepseek/deepseek-v4-flash": (0.14, 0.28),
    "deepseek/deepseek-v4-pro": (0.435, 0.87),
    # Historical estimates retained for already-recorded V3/R1 usage.
    "deepseek/deepseek-reasoner": (0.55, 2.19),
    "deepseek/deepseek-chat": (0.27, 1.10),
    "openai/gpt-4o-mini": (0.15, 0.60),
    "openai/gpt-4o": (2.50, 10.00),
    "anthropic/claude-3-5-sonnet-20241022": (3.00, 15.00),
    "dashscope/qwen-plus": (0.40, 1.20),
    "dashscope/qwen-vl-max": (2.00, 6.00),
    "dashscope/qwen2.5-vl-72b-instruct": (1.50, 4.50),
    "tokenplan/hy3-preview": (0.80, 2.40),
}

_DEFAULT_RATE = (1.0, 3.0)


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prompt_rate, completion_rate = _MODEL_RATES.get(model, _DEFAULT_RATE)
    return round(
        (prompt_tokens / 1_000_000) * prompt_rate + (completion_tokens / 1_000_000) * completion_rate,
        6,
    )


def _since(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=max(days, 1))


async def record_usage(
    db: AsyncSession,
    *,
    user_id: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    conversation_id: str | None = None,
    message_id: str | None = None,
    reasoning_tokens: int | None = None,
    latency_ms: int | None = None,
) -> UsageLog:
    row = UsageLog(
        user_id=user_id,
        conversation_id=conversation_id,
        message_id=message_id,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        reasoning_tokens=reasoning_tokens,
        total_tokens=total_tokens,
        cost_usd=estimate_cost_usd(model, prompt_tokens, completion_tokens),
        latency_ms=latency_ms,
    )
    db.add(row)
    await db.flush()
    return row


async def get_summary(db: AsyncSession, *, days: int = 7) -> dict:
    since = _since(days)

    totals = await db.execute(
        select(
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost_usd), 0.0),
            func.count(func.distinct(UsageLog.user_id)),
        ).where(UsageLog.created_at >= since)
    )
    requests, tokens, cost, users = totals.one()

    today_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    today = await db.execute(
        select(func.coalesce(func.sum(UsageLog.total_tokens), 0)).where(UsageLog.created_at >= today_start)
    )
    tokens_today = int(today.scalar_one())

    return {
        "days": days,
        "total_requests": int(requests or 0),
        "total_tokens": int(tokens or 0),
        "total_cost_usd": round(float(cost or 0.0), 4),
        "active_users": int(users or 0),
        "tokens_today": tokens_today,
    }


async def get_by_model(db: AsyncSession, *, days: int = 7) -> list[dict]:
    since = _since(days)
    result = await db.execute(
        select(
            UsageLog.model,
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost_usd), 0.0),
        )
        .where(UsageLog.created_at >= since)
        .group_by(UsageLog.model)
        .order_by(func.sum(UsageLog.total_tokens).desc())
    )
    return [
        {
            "model": row[0],
            "requests": int(row[1]),
            "tokens": int(row[2]),
            "cost_usd": round(float(row[3]), 4),
        }
        for row in result.all()
    ]


async def get_daily(db: AsyncSession, *, days: int = 7) -> list[dict]:
    since = _since(days)
    day_col = func.date(UsageLog.created_at)
    result = await db.execute(
        select(
            day_col,
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost_usd), 0.0),
        )
        .where(UsageLog.created_at >= since)
        .group_by(day_col)
        .order_by(day_col)
    )
    return [
        {
            "date": str(row[0]),
            "requests": int(row[1]),
            "tokens": int(row[2]),
            "cost_usd": round(float(row[3]), 4),
        }
        for row in result.all()
    ]


async def get_recent(db: AsyncSession, *, limit: int = 20) -> list[dict]:
    result = await db.execute(
        select(UsageLog, User.email)
        .join(User, UsageLog.user_id == User.id)
        .order_by(UsageLog.created_at.desc())
        .limit(limit)
    )
    rows: list[dict] = []
    for log, email in result.all():
        rows.append(
            {
                "id": log.id,
                "user_email": email,
                "model": log.model,
                "total_tokens": log.total_tokens,
                "cost_usd": log.cost_usd,
                "latency_ms": log.latency_ms,
                "created_at": log.created_at.isoformat(),
            }
        )
    return rows
