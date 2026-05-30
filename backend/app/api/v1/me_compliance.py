from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import get_current_user
from app.core.metrics import record_compliance_action
from app.db.session import get_db
from app.models.user import User
from app.schemas.compliance import AccountDeleteRequest
from app.services import audit_service, compliance_service

router = APIRouter(prefix="/me", tags=["me-compliance"])


@router.get("/export", summary="Export my account data (JSON)")
async def export_my_data(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        payload = await compliance_service.export_user_data(db, user)
    except compliance_service.ComplianceError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    record_compliance_action("export", source="self")
    await audit_service.record_audit(
        db,
        actor_id=user.id,
        action="user.export.self",
        resource_type="user",
        resource_id=user.id,
    )
    filename = f"chatgpt-clone-export-{user.id[:8]}.json"
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT, summary="Delete my account")
async def delete_my_account(
    payload: AccountDeleteRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not payload.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="confirm must be true",
        )
    try:
        await compliance_service.delete_user_account(
            db,
            user,
            user,
            purge_objects=True,
            audit_action="user.delete.self",
            ip_address=client_ip(request),
        )
    except compliance_service.ComplianceError as exc:
        msg = str(exc)
        code = (
            status.HTTP_403_FORBIDDEN
            if "permission" in msg.lower() or "super_admin" in msg
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        raise HTTPException(status_code=code, detail=msg) from exc

    record_compliance_action("delete", source="self")
