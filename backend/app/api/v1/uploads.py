"""Avatar upload (presigned PUT to MinIO).

Flow:
  1) Frontend → POST /api/v1/uploads/avatar/presign
       body: { filename, content_type, size_bytes }
       resp: { object_key, upload_url, public_url, expires_in }
  2) Frontend → PUT <upload_url>  with the raw file bytes
       (direct browser → MinIO, bypasses the API for the actual bytes)
  3) Frontend → POST /api/v1/uploads/avatar/confirm
       body: { object_key }
       resp: { avatar_url }
       side-effect: persists users.avatar_url
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.config import get_settings
from app.models.user import User
from app.schemas.upload import (
    AttachmentConfirmRequest,
    AttachmentDownloadResponse,
    AttachmentPresignRequest,
    AttachmentPresignResponse,
    AttachmentPublic,
    AvatarConfirmRequest,
    AvatarConfirmResponse,
    AvatarPresignRequest,
    AvatarPresignResponse,
)
from app.services import attachment_service, storage_service

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post(
    "/avatar/presign",
    response_model=AvatarPresignResponse,
    summary="Issue a presigned PUT URL for direct avatar upload",
)
async def presign_avatar(
    payload: AvatarPresignRequest,
    user: User = Depends(get_current_user),
):
    try:
        storage_service.validate_avatar_upload(
            payload.content_type, payload.size_bytes
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e

    object_key = storage_service.avatar_object_key(user.id, payload.filename)
    try:
        # Ensure bucket exists on first upload; cheap if already present.
        storage_service.ensure_bucket()
        upload_url = storage_service.presign_put_url(object_key)
    except Exception as e:  # noqa: BLE001 — surface as 502 for ops
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Object storage unavailable: {e}",
        ) from e

    settings = get_settings()
    return AvatarPresignResponse(
        object_key=object_key,
        upload_url=upload_url,
        method="PUT",
        expires_in=settings.MINIO_PRESIGN_EXPIRES,
        public_url=storage_service.public_url(object_key),
    )


@router.post(
    "/avatar/confirm",
    response_model=AvatarConfirmResponse,
    summary="Persist the avatar URL after the browser finishes the PUT",
)
async def confirm_avatar(
    payload: AvatarConfirmRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Ownership guard: key must live under this user's avatar prefix.
    expected_prefix = f"avatars/{user.id}/"
    if not payload.object_key.startswith(expected_prefix):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="object_key does not belong to current user",
        )

    if not storage_service.object_exists(payload.object_key):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload not found on storage; did the PUT succeed?",
        )

    avatar_url = storage_service.public_url(payload.object_key)
    user.avatar_url = avatar_url
    await db.commit()
    await db.refresh(user)
    return AvatarConfirmResponse(avatar_url=avatar_url)


@router.post(
    "/attachments/presign",
    response_model=AttachmentPresignResponse,
    summary="Issue presigned PUT URL for chat attachment",
)
async def presign_attachment(
    payload: AttachmentPresignRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        row, object_key = await attachment_service.create_presign_row(
            db,
            user,
            filename=payload.filename,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
        )
        await db.commit()
        storage_service.ensure_bucket()
        upload_url = storage_service.presign_put_url(object_key)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Object storage unavailable: {e}",
        ) from e

    settings = get_settings()
    return AttachmentPresignResponse(
        attachment_id=row.id,
        object_key=object_key,
        upload_url=upload_url,
        expires_in=settings.MINIO_PRESIGN_EXPIRES,
    )


@router.post(
    "/attachments/confirm",
    response_model=AttachmentPublic,
    summary="Confirm chat attachment after browser PUT",
)
async def confirm_attachment(
    payload: AttachmentConfirmRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        row = await attachment_service.confirm_upload(
            db, user, payload.attachment_id, payload.object_key
        )
        await db.commit()
        await db.refresh(row)
    except ValueError as e:
        await db.rollback()
        msg = str(e)
        code = status.HTTP_403_FORBIDDEN if "belong" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=msg) from e
    return AttachmentPublic.model_validate(row)


@router.get(
    "/attachments/{attachment_id}/download",
    response_model=AttachmentDownloadResponse,
    summary="Presigned download URL for chat attachment",
)
async def download_attachment(
    attachment_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.attachment import Attachment

    row = await db.get(Attachment, attachment_id)
    if not row or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    settings = get_settings()
    return AttachmentDownloadResponse(
        download_url=storage_service.presign_get_url(row.object_key),
        filename=row.filename,
        content_type=row.content_type,
        expires_in=settings.MINIO_PRESIGN_EXPIRES,
    )
