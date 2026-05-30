from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import AdminUserUpdateRequest
from app.schemas.auth import UserPublic
from app.services import admin_user_service, audit_service

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


@router.get("", response_model=list[UserPublic], summary="List users (admin)")
async def list_users(
    q: str | None = Query(None, max_length=255),
    role: UserRole | None = None,
    is_active: bool | None = None,
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[UserPublic]:
    users, _total = await admin_user_service.list_users(
        db, q=q, role=role, is_active=is_active, limit=limit, offset=offset
    )
    return [UserPublic.model_validate(u) for u in users]


@router.patch("/{user_id}", response_model=UserPublic, summary="Update user role/status")
async def update_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    request: Request,
    actor: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserPublic:
    try:
        user = await admin_user_service.update_user(
            db,
            actor,
            user_id,
            role=payload.role,
            is_active=payload.is_active,
        )
    except admin_user_service.AdminUserError as exc:
        msg = str(exc)
        code = status.HTTP_404_NOT_FOUND if msg == "User not found" else status.HTTP_403_FORBIDDEN
        raise HTTPException(status_code=code, detail=msg) from exc
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="user.update",
        resource_type="user",
        resource_id=user_id,
        details={"role": payload.role.value if payload.role else None, "is_active": payload.is_active},
        ip_address=client_ip(request),
    )
    return UserPublic.model_validate(user)
