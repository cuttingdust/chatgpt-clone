"""Chat attachment upload, parse, and message linking."""

from __future__ import annotations

import base64
import logging
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attachment import Attachment, AttachmentStatus, MessageAttachment
from app.models.user import User
from app.services import model_registry, parse_service, storage_service
from app.services.scan_service import ScanBlockedError, scan_bytes_async

logger = logging.getLogger(__name__)

_MAX_PARSED_CHARS = 80_000
_IMAGE_CONTENT_TYPES = frozenset(
    {"image/jpeg", "image/png", "image/gif", "image/webp", "image/jpg"}
)


def _join_parsed(segments: list[tuple[str, int | None]]) -> str:
    parts: list[str] = []
    for text, page in segments:
        if page is not None:
            parts.append(f"[第 {page} 页]\n{text}")
        else:
            parts.append(text)
    joined = "\n\n".join(parts).strip()
    if len(joined) > _MAX_PARSED_CHARS:
        return joined[:_MAX_PARSED_CHARS] + "\n\n…(内容已截断)"
    return joined


def is_image_content_type(content_type: str) -> bool:
    base = (content_type or "").split(";", 1)[0].strip().lower()
    return base in _IMAGE_CONTENT_TYPES


def is_image_attachment(att: Attachment) -> bool:
    return is_image_content_type(att.content_type)


def image_to_data_url(raw: bytes, content_type: str) -> str:
    ct = (content_type or "image/png").split(";", 1)[0].strip().lower()
    encoded = base64.standard_b64encode(raw).decode("ascii")
    return f"data:{ct};base64,{encoded}"


async def create_presign_row(
    db: AsyncSession,
    user: User,
    *,
    filename: str,
    content_type: str,
    size_bytes: int,
) -> tuple[Attachment, str]:
    storage_service.validate_chat_attachment(content_type, size_bytes, filename)
    attachment_id = str(uuid4())
    object_key = storage_service.attachment_object_key(user.id, attachment_id, filename)
    row = Attachment(
        id=attachment_id,
        user_id=user.id,
        filename=filename,
        content_type=content_type or "application/octet-stream",
        size_bytes=size_bytes,
        object_key=object_key,
        status=AttachmentStatus.PENDING.value,
    )
    db.add(row)
    await db.flush()
    return row, object_key


async def confirm_upload(db: AsyncSession, user: User, attachment_id: str, object_key: str) -> Attachment:
    row = await db.get(Attachment, attachment_id)
    if not row or row.user_id != user.id:
        raise ValueError("Attachment not found")
    if row.object_key != object_key:
        raise ValueError("object_key mismatch")
    expected_prefix = f"attachments/{user.id}/"
    if not object_key.startswith(expected_prefix):
        raise ValueError("object_key does not belong to current user")

    if not storage_service.object_exists(object_key):
        row.status = AttachmentStatus.ERROR.value
        row.error_message = "Upload not found on storage"
        await db.flush()
        raise ValueError("Upload not found on storage; did the PUT succeed?")

    row.status = AttachmentStatus.PROCESSING.value
    await db.flush()

    try:
        raw, stored_ct = storage_service.read_object(object_key)
        try:
            await scan_bytes_async(raw, filename=row.filename, source="attachment")
        except ScanBlockedError as exc:
            row.status = AttachmentStatus.ERROR.value
            row.error_message = exc.detail[:500]
            await db.flush()
            raise ValueError(exc.detail) from exc
        ct = stored_ct or row.content_type
        if is_image_content_type(ct):
            row.parsed_text = None
            row.status = AttachmentStatus.READY.value
            row.error_message = None
        else:
            segments = parse_service.extract_text_segments(raw, ct, row.filename)
            row.parsed_text = _join_parsed(segments)
            row.status = AttachmentStatus.READY.value
            row.error_message = None
    except Exception as e:  # noqa: BLE001
        logger.exception("attachment parse failed id=%s", attachment_id)
        row.status = AttachmentStatus.ERROR.value
        row.error_message = str(e)[:500]
        await db.flush()
        raise ValueError(f"Failed to parse attachment: {e}") from e

    await db.flush()
    return row


async def get_owned_ready_attachments(
    db: AsyncSession, user: User, attachment_ids: list[str]
) -> list[Attachment]:
    if not attachment_ids:
        return []
    result = await db.execute(
        select(Attachment).where(
            Attachment.id.in_(attachment_ids),
            Attachment.user_id == user.id,
            Attachment.status == AttachmentStatus.READY.value,
        )
    )
    rows = list(result.scalars().all())
    if len(rows) != len(set(attachment_ids)):
        raise ValueError("One or more attachments are missing or not ready")
    order = {aid: i for i, aid in enumerate(attachment_ids)}
    rows.sort(key=lambda a: order.get(a.id, 0))
    return rows


async def link_attachments_to_message(
    db: AsyncSession, message_id: str, attachments: list[Attachment]
) -> None:
    for att in attachments:
        db.add(MessageAttachment(message_id=message_id, attachment_id=att.id))
    await db.flush()


def build_attachment_context(attachments: list[Attachment]) -> str:
    blocks: list[str] = []
    for att in attachments:
        if is_image_attachment(att):
            blocks.append(f"### 附件: {att.filename}\n(图片文件)")
            continue
        body = (att.parsed_text or "").strip() or f"(文件 {att.filename} 无可用文本内容)"
        blocks.append(f"### 附件: {att.filename}\n{body}")
    return "\n\n".join(blocks)


def build_user_llm_content(
    text: str,
    attachments: list[Attachment],
    model_id: str,
) -> str | list[dict[str, Any]]:
    """Plain text or LiteLLM multimodal parts for user messages."""
    use_vision = model_registry.supports_vision(model_id)
    images = [a for a in attachments if is_image_attachment(a)]
    others = [a for a in attachments if not is_image_attachment(a)]

    text_body = text.strip()
    if others:
        ctx = build_attachment_context(others)
        text_body = f"{text_body}\n\n{ctx}".strip() if text_body else ctx

    if images and not use_vision:
        from app.services.vision_service import vision_capable_model_labels

        names = "、".join(vision_capable_model_labels()[:4]) or "GPT-4o、Qwen-VL Max"
        hint = "\n".join(
            f"[图片附件 {img.filename} — 当前模型不支持 Vision，请切换到 {names}]"
            for img in images
        )
        text_body = f"{text_body}\n\n{hint}".strip() if text_body else hint

    if not use_vision or not images:
        return text_body or "(无文本)"

    parts: list[dict[str, Any]] = []
    if text_body:
        parts.append({"type": "text", "text": text_body})
    for img in images:
        raw, ct = storage_service.read_object(img.object_key)
        parts.append(
            {
                "type": "image_url",
                "image_url": {"url": image_to_data_url(raw, ct or img.content_type)},
            }
        )
    return parts if parts else "(无文本)"


async def attachments_by_message_ids(
    db: AsyncSession, message_ids: list[str]
) -> dict[str, list[Attachment]]:
    if not message_ids:
        return {}
    result = await db.execute(
        select(MessageAttachment.message_id, Attachment)
        .join(Attachment, MessageAttachment.attachment_id == Attachment.id)
        .where(MessageAttachment.message_id.in_(message_ids))
    )
    out: dict[str, list[Attachment]] = {mid: [] for mid in message_ids}
    for message_id, attachment in result.all():
        out.setdefault(message_id, []).append(attachment)
    return out
