from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import AdminModelInfo, AdminModelUpdateRequest
from app.services import admin_model_service, audit_service

router = APIRouter(prefix="/admin/models", tags=["admin-models"])


@router.get("", response_model=list[AdminModelInfo], summary="List models (admin)")
async def list_models(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
) -> list[AdminModelInfo]:
    return [AdminModelInfo.model_validate(m) for m in await admin_model_service.list_admin_models()]


@router.patch("/{model_id:path}", response_model=AdminModelInfo, summary="Enable/disable model")
async def update_model(
    model_id: str,
    payload: AdminModelUpdateRequest,
    request: Request,
    actor: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AdminModelInfo:
    try:
        await admin_model_service.set_model_enabled(model_id, payload.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="model.enable" if payload.enabled else "model.disable",
        resource_type="model",
        resource_id=model_id,
        details={"enabled": payload.enabled},
        ip_address=client_ip(request),
    )
    models = await admin_model_service.list_admin_models()
    match = next((m for m in models if m["id"] == model_id), None)
    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    return AdminModelInfo.model_validate(match)
