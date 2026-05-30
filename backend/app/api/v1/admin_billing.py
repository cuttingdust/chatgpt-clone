from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import (
    BillingGenerateRequest,
    BillingRecordPublic,
    PlanPublic,
    SubscriptionAssignRequest,
    SubscriptionPublic,
)
from app.services import audit_service, billing_service

router = APIRouter(prefix="/admin/billing", tags=["admin-billing"])


@router.get("/plans", response_model=list[PlanPublic], summary="List subscription plans")
async def list_plans(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[PlanPublic]:
    await billing_service.ensure_default_plans(db)
    plans = await billing_service.list_plans(db)
    return [PlanPublic.model_validate(p) for p in plans]


@router.get("/subscriptions", response_model=list[SubscriptionPublic], summary="List subscriptions")
async def list_subscriptions(
    limit: int = 100,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[SubscriptionPublic]:
    rows = await billing_service.list_subscriptions(db, limit=limit)
    return [SubscriptionPublic.model_validate(r) for r in rows]


@router.post("/subscriptions", response_model=SubscriptionPublic, status_code=status.HTTP_201_CREATED)
async def assign_subscription(
    payload: SubscriptionAssignRequest,
    request: Request,
    actor: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionPublic:
    await billing_service.ensure_default_plans(db)
    try:
        sub = await billing_service.assign_subscription(db, user_id=payload.user_id, plan_id=payload.plan_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="subscription.assign",
        resource_type="subscription",
        resource_id=sub.id,
        details={"user_id": payload.user_id, "plan_id": payload.plan_id},
        ip_address=client_ip(request),
    )
    rows = await billing_service.list_subscriptions(db, limit=200)
    match = next((r for r in rows if r["id"] == sub.id), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Subscription not found")
    return SubscriptionPublic.model_validate(match)


@router.get("/records", response_model=list[BillingRecordPublic], summary="List billing records")
async def list_billing_records(
    limit: int = 50,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[BillingRecordPublic]:
    rows = await billing_service.list_billing_records(db, limit=limit)
    return [BillingRecordPublic.model_validate(r) for r in rows]


@router.post("/records/generate", response_model=BillingRecordPublic, status_code=status.HTTP_201_CREATED)
async def generate_billing_record(
    payload: BillingGenerateRequest,
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> BillingRecordPublic:
    try:
        row = await billing_service.generate_billing_record(
            db,
            user_id=payload.user_id,
            year=payload.year,
            month=payload.month,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    rows = await billing_service.list_billing_records(db, limit=20)
    match = next((r for r in rows if r["id"] == row.id), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Record not found")
    return BillingRecordPublic.model_validate(match)
