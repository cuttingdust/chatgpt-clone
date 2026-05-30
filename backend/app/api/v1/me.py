from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services import quota_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/quota")
async def get_my_quota(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """Return current user's rate-limit and daily token quota status."""
    return await quota_service.get_quota_status(db, user)
