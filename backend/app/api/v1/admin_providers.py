from fastapi import APIRouter, Depends

from app.api.deps import require_role
from app.models.user import User, UserRole
from app.schemas.admin import ProviderStatus
from app.services import admin_model_service

router = APIRouter(prefix="/admin/providers", tags=["admin-providers"])


@router.get("", response_model=list[ProviderStatus], summary="LLM provider key status")
async def list_providers(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
) -> list[ProviderStatus]:
    return [ProviderStatus.model_validate(p) for p in admin_model_service.list_providers()]
