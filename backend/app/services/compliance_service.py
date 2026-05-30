"""User data export and account deletion (Phase 6.4)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.api_key import ApiKey
from app.models.attachment import Attachment
from app.models.conversation import Conversation, Message
from app.models.knowledge import Document, KnowledgeBase
from app.models.usage_log import UsageLog
from app.models.user import User, UserRole
from app.services import admin_user_service, storage_service

EXPORT_SCHEMA_VERSION = "1.0"


class ComplianceError(ValueError):
    """Business rule violation for export/delete operations."""


def account_export_enabled() -> bool:
    mode = get_settings().ACCOUNT_EXPORT_ENABLED
    if mode == "always":
        return True
    if mode == "never":
        return False
    return True


def account_delete_enabled() -> bool:
    mode = get_settings().ACCOUNT_DELETE_ENABLED
    if mode == "always":
        return True
    if mode == "never":
        return False
    return True


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.isoformat()


def _object_key_from_avatar_url(avatar_url: str | None) -> str | None:
    if not avatar_url:
        return None
    bucket = get_settings().MINIO_BUCKET
    marker = f"/{bucket}/"
    idx = avatar_url.find(marker)
    if idx >= 0:
        return avatar_url[idx + len(marker) :]
    return None


async def collect_user_object_keys(db: AsyncSession, user: User) -> list[str]:
    keys: set[str] = set()

    att_rows = await db.execute(
        select(Attachment.object_key).where(Attachment.user_id == user.id)
    )
    keys.update(att_rows.scalars().all())

    kb_rows = await db.execute(
        select(KnowledgeBase.id).where(KnowledgeBase.user_id == user.id)
    )
    kb_ids = list(kb_rows.scalars().all())
    if kb_ids:
        doc_rows = await db.execute(
            select(Document.object_key).where(Document.knowledge_base_id.in_(kb_ids))
        )
        keys.update(doc_rows.scalars().all())

    avatar_key = _object_key_from_avatar_url(user.avatar_url)
    if avatar_key:
        keys.add(avatar_key)

    return sorted(keys)


async def purge_user_storage(db: AsyncSession, user: User) -> int:
    keys = await collect_user_object_keys(db, user)
    for key in keys:
        storage_service.delete_object(key)
    return len(keys)


async def export_user_data(db: AsyncSession, user: User) -> dict[str, Any]:
    if not account_export_enabled():
        raise ComplianceError("Account export is disabled")

    conv_rows = await db.execute(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.created_at)
    )
    conversations = list(conv_rows.scalars().all())
    conv_ids = [c.id for c in conversations]

    messages_by_conv: dict[str, list[dict[str, Any]]] = {cid: [] for cid in conv_ids}
    if conv_ids:
        msg_rows = await db.execute(
            select(Message)
            .where(Message.conversation_id.in_(conv_ids))
            .order_by(Message.created_at)
        )
        for msg in msg_rows.scalars().all():
            messages_by_conv[msg.conversation_id].append(
                {
                    "id": msg.id,
                    "parent_id": msg.parent_id,
                    "role": msg.role.value,
                    "content": msg.content,
                    "reasoning_content": msg.reasoning_content,
                    "model": msg.model,
                    "status": msg.status.value,
                    "citations": msg.citations,
                    "tool_calls": msg.tool_calls,
                    "prompt_tokens": msg.prompt_tokens,
                    "completion_tokens": msg.completion_tokens,
                    "total_tokens": msg.total_tokens,
                    "created_at": _iso(msg.created_at),
                }
            )

    att_rows = await db.execute(
        select(Attachment).where(Attachment.user_id == user.id).order_by(Attachment.created_at)
    )
    attachments = [
        {
            "id": a.id,
            "filename": a.filename,
            "content_type": a.content_type,
            "size_bytes": a.size_bytes,
            "object_key": a.object_key,
            "parsed_text": a.parsed_text,
            "status": a.status,
            "created_at": _iso(a.created_at),
        }
        for a in att_rows.scalars().all()
    ]

    kb_rows = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.user_id == user.id).order_by(KnowledgeBase.created_at)
    )
    knowledge_bases: list[dict[str, Any]] = []
    for kb in kb_rows.scalars().all():
        doc_rows = await db.execute(
            select(Document).where(Document.knowledge_base_id == kb.id).order_by(Document.created_at)
        )
        documents = [
            {
                "id": d.id,
                "filename": d.filename,
                "content_type": d.content_type,
                "size_bytes": d.size_bytes,
                "object_key": d.object_key,
                "chunk_count": d.chunk_count,
                "status": d.status.value if hasattr(d.status, "value") else d.status,
                "created_at": _iso(d.created_at),
            }
            for d in doc_rows.scalars().all()
        ]
        knowledge_bases.append(
            {
                "id": kb.id,
                "name": kb.name,
                "description": kb.description,
                "document_count": kb.document_count,
                "chunk_count": kb.chunk_count,
                "status": kb.status.value,
                "documents": documents,
                "created_at": _iso(kb.created_at),
                "updated_at": _iso(kb.updated_at),
            }
        )

    key_rows = await db.execute(
        select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at)
    )
    api_keys = [
        {
            "id": k.id,
            "name": k.name,
            "key_prefix": k.key_prefix,
            "is_active": k.is_active,
            "created_at": _iso(k.created_at),
            "last_used_at": _iso(k.last_used_at),
        }
        for k in key_rows.scalars().all()
    ]

    limit = get_settings().COMPLIANCE_USAGE_EXPORT_LIMIT
    usage_rows = await db.execute(
        select(UsageLog)
        .where(UsageLog.user_id == user.id)
        .order_by(UsageLog.created_at.desc())
        .limit(limit)
    )
    usage_logs = [
        {
            "id": u.id,
            "conversation_id": u.conversation_id,
            "message_id": u.message_id,
            "model": u.model,
            "prompt_tokens": u.prompt_tokens,
            "completion_tokens": u.completion_tokens,
            "total_tokens": u.total_tokens,
            "cost_usd": u.cost_usd,
            "latency_ms": u.latency_ms,
            "created_at": _iso(u.created_at),
        }
        for u in usage_rows.scalars().all()
    ]

    return {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "exported_at": datetime.now(UTC).isoformat(),
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role.value,
            "is_active": user.is_active,
            "avatar_url": user.avatar_url,
            "created_at": _iso(user.created_at),
            "last_login_at": _iso(user.last_login_at),
        },
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "model": c.model,
                "system_prompt": c.system_prompt,
                "knowledge_base_id": c.knowledge_base_id,
                "messages": messages_by_conv.get(c.id, []),
                "created_at": _iso(c.created_at),
                "updated_at": _iso(c.updated_at),
            }
            for c in conversations
        ],
        "attachments": attachments,
        "knowledge_bases": knowledge_bases,
        "api_keys": api_keys,
        "usage_logs": usage_logs,
    }


async def _ensure_can_delete(db: AsyncSession, actor: User, target: User) -> None:
    if not account_delete_enabled():
        raise ComplianceError("Account deletion is disabled")

    if actor.id != target.id and not admin_user_service._can_manage_target(actor, target):
        raise ComplianceError("Insufficient permissions to delete this user")

    if target.role == UserRole.SUPER_ADMIN and target.is_active:
        remaining = await admin_user_service._count_active_super_admins(
            db, exclude_id=target.id
        )
        if remaining == 0:
            raise ComplianceError("Cannot delete the last active super_admin")


async def delete_user_account(
    db: AsyncSession,
    actor: User,
    target: User,
    *,
    purge_objects: bool = True,
    audit_action: str,
    ip_address: str | None = None,
) -> int:
    await _ensure_can_delete(db, actor, target)

    deleted_objects = 0
    if purge_objects:
        deleted_objects = await purge_user_storage(db, target)

    from app.services import audit_service

    await audit_service.record_audit(
        db,
        actor_id=actor.id,
        action=audit_action,
        resource_type="user",
        resource_id=target.id,
        details={"objects_purged": deleted_objects},
        ip_address=ip_address,
    )

    await db.delete(target)
    await db.flush()
    return deleted_objects
