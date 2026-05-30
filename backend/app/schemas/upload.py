from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AvatarPresignRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    content_type: str = Field(min_length=3, max_length=80)
    size_bytes: int = Field(gt=0)


class AvatarPresignResponse(BaseModel):
    object_key: str
    upload_url: str
    method: str = "PUT"
    expires_in: int
    public_url: str  # the eventual GET URL once upload succeeds


class AvatarConfirmRequest(BaseModel):
    object_key: str = Field(min_length=1)


class AvatarConfirmResponse(BaseModel):
    avatar_url: str


class AttachmentPresignRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(gt=0)


class AttachmentPresignResponse(BaseModel):
    attachment_id: str
    object_key: str
    upload_url: str
    method: str = "PUT"
    expires_in: int


class AttachmentConfirmRequest(BaseModel):
    attachment_id: str = Field(min_length=1)
    object_key: str = Field(min_length=1)


class AttachmentPublic(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AttachmentDownloadResponse(BaseModel):
    download_url: str
    filename: str
    content_type: str
    expires_in: int
