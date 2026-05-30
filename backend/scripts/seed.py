"""
Database seed script — idempotent.

Creates a super_admin test account if it does not exist.
Configurable via env: SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD / SEED_ADMIN_ROLE.

Usage:
    python -m scripts.seed
"""

import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, engine
from app.db.base import Base
from app.models.user import User, UserRole


async def ensure_tables() -> None:
    """Create tables if not exist (dev convenience; production should use Alembic)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_admin() -> None:
    settings = get_settings()
    email = settings.SEED_ADMIN_EMAIL
    password = settings.SEED_ADMIN_PASSWORD
    role_value = settings.SEED_ADMIN_ROLE

    try:
        role = UserRole(role_value)
    except ValueError:
        print(f"[seed] invalid role {role_value!r}, falling back to super_admin")
        role = UserRole.SUPER_ADMIN

    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == email))
        user = existing.scalar_one_or_none()
        if user:
            print(f"[seed] user already exists: {email} (role={user.role.value})")
            return
        user = User(
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        await db.commit()
        print(f"[seed] created {role.value}: {email}")


async def main() -> None:
    await ensure_tables()
    await seed_admin()
    async with AsyncSessionLocal() as db:
        from app.services import billing_service

        await billing_service.ensure_default_plans(db)
        await db.commit()
        print("[seed] default plans ensured")


if __name__ == "__main__":
    asyncio.run(main())
