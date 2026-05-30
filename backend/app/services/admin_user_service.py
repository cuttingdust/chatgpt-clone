"""Admin user management (Phase 4.A.2 / 4.B)."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole


class AdminUserError(ValueError):
    """Business rule violation for admin user operations."""


async def list_users(
    db: AsyncSession,
    *,
    q: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[User], int]:
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)

    if q:
        pattern = f"%{q.strip().lower()}%"
        filt = func.lower(User.email).like(pattern)
        stmt = stmt.where(filt)
        count_stmt = count_stmt.where(filt)
    if role is not None:
        stmt = stmt.where(User.role == role)
        count_stmt = count_stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
        count_stmt = count_stmt.where(User.is_active == is_active)

    total = int((await db.execute(count_stmt)).scalar_one())
    result = await db.execute(
        stmt.order_by(User.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all()), total


def _can_manage_target(actor: User, target: User) -> bool:
    if actor.role == UserRole.SUPER_ADMIN:
        return True
    if actor.role == UserRole.ADMIN:
        return target.role == UserRole.USER
    return False


async def _count_active_super_admins(db: AsyncSession, exclude_id: str | None = None) -> int:
    stmt = select(func.count()).select_from(User).where(
        User.role == UserRole.SUPER_ADMIN,
        User.is_active.is_(True),
    )
    if exclude_id:
        stmt = stmt.where(User.id != exclude_id)
    return int((await db.execute(stmt)).scalar_one())


async def update_user(
    db: AsyncSession,
    actor: User,
    user_id: str,
    *,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> User:
    if role is None and is_active is None:
        raise AdminUserError("No fields to update")

    target = await db.get(User, user_id)
    if not target:
        raise AdminUserError("User not found")

    if not _can_manage_target(actor, target):
        raise AdminUserError("Insufficient permissions for this user")

    if role is not None:
        if actor.role != UserRole.SUPER_ADMIN and role != UserRole.USER:
            raise AdminUserError("Only super_admin can assign admin roles")
        if actor.role == UserRole.ADMIN and target.role != UserRole.USER:
            raise AdminUserError("Cannot change role for admin accounts")
        target.role = role

    if is_active is not None:
        if target.id == actor.id and not is_active:
            raise AdminUserError("Cannot deactivate your own account")
        if target.role == UserRole.SUPER_ADMIN and not is_active:
            remaining = await _count_active_super_admins(db, exclude_id=target.id)
            if remaining == 0:
                raise AdminUserError("Cannot deactivate the last active super_admin")
        target.is_active = is_active

    await db.flush()
    return target
