"""Plans, subscriptions, and billing records (Phase 4.B.4)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import BillingRecord, BillingStatus, Plan, Subscription, SubscriptionStatus
from app.models.usage_log import UsageLog
from app.models.user import User

DEFAULT_PLANS: list[dict] = [
    {
        "slug": "free",
        "name": "Free",
        "daily_token_quota": 10_000,
        "rate_limit_per_minute": 30,
        "price_usd_monthly": 0.0,
    },
    {
        "slug": "pro",
        "name": "Pro",
        "daily_token_quota": 500_000,
        "rate_limit_per_minute": 120,
        "price_usd_monthly": 29.99,
    },
    {
        "slug": "enterprise",
        "name": "Enterprise",
        "daily_token_quota": 0,
        "rate_limit_per_minute": 300,
        "price_usd_monthly": 99.0,
    },
]


async def ensure_default_plans(db: AsyncSession) -> None:
    for spec in DEFAULT_PLANS:
        existing = await db.execute(select(Plan).where(Plan.slug == spec["slug"]))
        if existing.scalar_one_or_none():
            continue
        db.add(Plan(**spec))
    await db.flush()


async def list_plans(db: AsyncSession) -> list[Plan]:
    result = await db.execute(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.price_usd_monthly))
    return list(result.scalars().all())


async def get_active_plan_for_user(db: AsyncSession, user_id: str) -> Plan | None:
    now = datetime.now(UTC)
    result = await db.execute(
        select(Plan)
        .join(Subscription, Subscription.plan_id == Plan.id)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
            Subscription.started_at <= now,
        )
        .order_by(Subscription.started_at.desc())
        .limit(1)
    )
    plan = result.scalar_one_or_none()
    if not plan:
        return None
    sub = await db.execute(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.plan_id == plan.id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
        )
        .order_by(Subscription.started_at.desc())
        .limit(1)
    )
    row = sub.scalar_one_or_none()
    if row and row.ends_at and row.ends_at < now:
        return None
    return plan


async def list_subscriptions(db: AsyncSession, *, limit: int = 100) -> list[dict]:
    result = await db.execute(
        select(Subscription, User.email, Plan.name, Plan.slug)
        .join(User, Subscription.user_id == User.id)
        .join(Plan, Subscription.plan_id == Plan.id)
        .order_by(Subscription.created_at.desc())
        .limit(limit)
    )
    rows: list[dict] = []
    for sub, email, plan_name, plan_slug in result.all():
        rows.append(
            {
                "id": sub.id,
                "user_id": sub.user_id,
                "user_email": email,
                "plan_id": sub.plan_id,
                "plan_name": plan_name,
                "plan_slug": plan_slug,
                "status": sub.status,
                "started_at": sub.started_at.isoformat(),
                "ends_at": sub.ends_at.isoformat() if sub.ends_at else None,
                "created_at": sub.created_at.isoformat(),
            }
        )
    return rows


async def assign_subscription(
    db: AsyncSession,
    *,
    user_id: str,
    plan_id: str,
) -> Subscription:
    user = await db.get(User, user_id)
    if not user:
        raise ValueError("User not found")
    plan = await db.get(Plan, plan_id)
    if not plan or not plan.is_active:
        raise ValueError("Plan not found")

    active = await db.execute(
        select(Subscription).where(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
        )
    )
    for sub in active.scalars().all():
        sub.status = SubscriptionStatus.CANCELLED.value

    row = Subscription(
        user_id=user_id,
        plan_id=plan_id,
        status=SubscriptionStatus.ACTIVE.value,
        started_at=datetime.now(UTC),
    )
    db.add(row)
    await db.flush()
    return row


def _month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1, tzinfo=UTC)
    if month == 12:
        end = datetime(year + 1, 1, 1, tzinfo=UTC)
    else:
        end = datetime(year, month + 1, 1, tzinfo=UTC)
    return start, end


async def generate_billing_record(
    db: AsyncSession,
    *,
    user_id: str,
    year: int | None = None,
    month: int | None = None,
) -> BillingRecord:
    now = datetime.now(UTC)
    year = year or now.year
    month = month or now.month
    period_start, period_end = _month_bounds(year, month)

    user = await db.get(User, user_id)
    if not user:
        raise ValueError("User not found")

    sub_result = await db.execute(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
        )
        .order_by(Subscription.started_at.desc())
        .limit(1)
    )
    subscription = sub_result.scalar_one_or_none()
    plan = await db.get(Plan, subscription.plan_id) if subscription else None

    usage = await db.execute(
        select(
            func.coalesce(func.sum(UsageLog.total_tokens), 0),
            func.coalesce(func.sum(UsageLog.cost_usd), 0.0),
        ).where(
            UsageLog.user_id == user_id,
            UsageLog.created_at >= period_start,
            UsageLog.created_at < period_end,
        )
    )
    tokens_used, usage_cost = usage.one()
    tokens_used = int(tokens_used)
    usage_cost = float(usage_cost)

    base_amount = plan.price_usd_monthly if plan else 0.0
    amount_usd = round(base_amount + usage_cost, 4)

    row = BillingRecord(
        user_id=user_id,
        subscription_id=subscription.id if subscription else None,
        period_start=period_start,
        period_end=period_end,
        amount_usd=amount_usd,
        tokens_used=tokens_used,
        status=BillingStatus.PENDING.value,
    )
    db.add(row)
    await db.flush()
    return row


async def list_billing_records(db: AsyncSession, *, limit: int = 50) -> list[dict]:
    result = await db.execute(
        select(BillingRecord, User.email)
        .join(User, BillingRecord.user_id == User.id)
        .order_by(BillingRecord.period_start.desc())
        .limit(limit)
    )
    rows: list[dict] = []
    for record, email in result.all():
        rows.append(
            {
                "id": record.id,
                "user_id": record.user_id,
                "user_email": email,
                "subscription_id": record.subscription_id,
                "period_start": record.period_start.date().isoformat(),
                "period_end": record.period_end.date().isoformat(),
                "amount_usd": record.amount_usd,
                "tokens_used": record.tokens_used,
                "status": record.status,
                "created_at": record.created_at.isoformat(),
            }
        )
    return rows
