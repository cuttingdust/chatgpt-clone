from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import (
    UsageByModel,
    UsageDailyPoint,
    UsageRecentRow,
    UsageSummary,
)
from app.services import usage_service

router = APIRouter(prefix="/admin/usage", tags=["admin-usage"])


@router.get("/summary", response_model=UsageSummary, summary="Usage summary")
async def usage_summary(
    days: int = Query(7, ge=1, le=90),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UsageSummary:
    return UsageSummary.model_validate(await usage_service.get_summary(db, days=days))


@router.get("/by-model", response_model=list[UsageByModel], summary="Usage grouped by model")
async def usage_by_model(
    days: int = Query(7, ge=1, le=90),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[UsageByModel]:
    rows = await usage_service.get_by_model(db, days=days)
    return [UsageByModel.model_validate(r) for r in rows]


@router.get("/daily", response_model=list[UsageDailyPoint], summary="Daily usage trend")
async def usage_daily(
    days: int = Query(7, ge=1, le=90),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[UsageDailyPoint]:
    rows = await usage_service.get_daily(db, days=days)
    return [UsageDailyPoint.model_validate(r) for r in rows]


@router.get("/recent", response_model=list[UsageRecentRow], summary="Recent usage events")
async def usage_recent(
    limit: int = Query(20, ge=1, le=100),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[UsageRecentRow]:
    rows = await usage_service.get_recent(db, limit=limit)
    return [UsageRecentRow.model_validate(r) for r in rows]
