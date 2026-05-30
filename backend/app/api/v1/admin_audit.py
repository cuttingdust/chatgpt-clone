from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.client_ip import client_ip
from app.api.deps import require_role
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import AuditLogRow
from app.services import audit_service

router = APIRouter(prefix="/admin/audit-logs", tags=["admin-audit"])


@router.get("", response_model=list[AuditLogRow], summary="List audit logs")
async def list_audit_logs(
    action: str | None = Query(None, max_length=64),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogRow]:
    rows = await audit_service.list_audit_logs(db, action=action, limit=limit, offset=offset)
    return [AuditLogRow.model_validate(r) for r in rows]
