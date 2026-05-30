"""Platform API keys for external OpenAI-compatible access (Phase 4.A.3)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.api_key import ApiKey
from app.models.user import User

KEY_PREFIX = "cgpt_"


def _hash_key(raw: str) -> str:
    settings = get_settings()
    payload = f"{settings.BACKEND_SECRET_KEY}:{raw}".encode()
    return hashlib.sha256(payload).hexdigest()


def _generate_raw_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(24)


async def list_api_keys(db: AsyncSession) -> list[ApiKey]:
    result = await db.execute(select(ApiKey).order_by(ApiKey.created_at.desc()))
    return list(result.scalars().all())


async def create_api_key(db: AsyncSession, owner: User, name: str) -> tuple[ApiKey, str]:
    name = name.strip()
    if not name:
        raise ValueError("Name is required")
    if len(name) > 100:
        raise ValueError("Name too long")

    raw = _generate_raw_key()
    row = ApiKey(
        user_id=owner.id,
        name=name,
        key_prefix=raw[:12],
        key_hash=_hash_key(raw),
        is_active=True,
    )
    db.add(row)
    await db.flush()
    return row, raw


async def revoke_api_key(db: AsyncSession, key_id: str) -> None:
    row = await db.get(ApiKey, key_id)
    if not row:
        raise ValueError("API key not found")
    row.is_active = False
    await db.flush()


async def verify_api_key(db: AsyncSession, raw: str) -> User | None:
    """Resolve a raw `cgpt_*` key to its owner. Updates last_used_at on success."""
    if not raw.startswith(KEY_PREFIX):
        return None

    key_hash = _hash_key(raw)
    result = await db.execute(
        select(ApiKey, User)
        .join(User, ApiKey.user_id == User.id)
        .where(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True))
    )
    row = result.one_or_none()
    if not row:
        return None

    api_key, user = row
    if not user.is_active:
        return None

    api_key.last_used_at = datetime.now(timezone.utc)
    await db.flush()
    return user
