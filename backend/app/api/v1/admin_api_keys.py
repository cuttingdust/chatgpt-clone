from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import ApiKeyCreatedResponse, ApiKeyCreateRequest, ApiKeyPublic
from app.services import api_key_service, audit_service

router = APIRouter(prefix="/admin/api-keys", tags=["admin-api-keys"])


@router.get("", response_model=list[ApiKeyPublic], summary="List platform API keys")
async def list_api_keys(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[ApiKeyPublic]:
    keys = await api_key_service.list_api_keys(db)
    return [ApiKeyPublic.model_validate(k) for k in keys]


@router.post("", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    request: Request,
    actor: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyCreatedResponse:
    try:
        row, secret = await api_key_service.create_api_key(db, actor, payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="api_key.create",
        resource_type="api_key",
        resource_id=row.id,
        details={"name": row.name, "key_prefix": row.key_prefix},
        ip_address=client_ip(request),
    )
    return ApiKeyCreatedResponse(key=ApiKeyPublic.model_validate(row), secret=secret)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Revoke API key")
async def revoke_api_key(
    key_id: str,
    request: Request,
    actor: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> None:
    try:
        await api_key_service.revoke_api_key(db, key_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="api_key.revoke",
        resource_type="api_key",
        resource_id=key_id,
        ip_address=client_ip(request),
    )
