from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.core.metrics import record_compliance_action
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services import admin_user_service, audit_service, compliance_service

router = APIRouter(prefix="/admin/users", tags=["admin-compliance"])


@router.get("/{user_id}/export", summary="Export user data (admin)")
async def export_user_data_admin(
    user_id: str,
    actor: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    target = await db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if not admin_user_service._can_manage_target(actor, target):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    try:
        payload = await compliance_service.export_user_data(db, target)
    except compliance_service.ComplianceError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    record_compliance_action("export", source="admin")
    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action="user.export.admin",
        resource_type="user",
        resource_id=user_id,
    )
    filename = f"chatgpt-clone-export-{user_id[:8]}.json"
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete user (admin)")
async def delete_user_admin(
    user_id: str,
    request: Request,
    actor: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    target = await db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use DELETE /api/v1/me/account to delete your own account",
        )

    try:
        await compliance_service.delete_user_account(
            db,
            actor,
            target,
            purge_objects=True,
            audit_action="user.delete.admin",
            ip_address=client_ip(request),
        )
    except compliance_service.ComplianceError as exc:
        msg = str(exc)
        if msg == "User not found":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg) from exc
        code = (
            status.HTTP_403_FORBIDDEN
            if "permission" in msg.lower() or "super_admin" in msg
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        raise HTTPException(status_code=code, detail=msg) from exc

    record_compliance_action("delete", source="admin")
