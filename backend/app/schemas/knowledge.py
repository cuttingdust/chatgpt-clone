from datetime import datetime

from pydantic import BaseModel, Field

from app.models.knowledge import DocumentStatus, KnowledgeBaseStatus


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)


class KnowledgeBasePublic(BaseModel):
    id: str
    name: str
    description: str | None
    document_count: int
    chunk_count: int
    status: KnowledgeBaseStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentPresignRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(gt=0)


class DocumentPresignResponse(BaseModel):
    document_id: str
    object_key: str
    upload_url: str
    method: str = "PUT"
    expires_in: int


class DocumentConfirmRequest(BaseModel):
    document_id: str = Field(min_length=1)
    object_key: str = Field(min_length=1)
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(gt=0)


class DocumentPublic(BaseModel):
    id: str
    knowledge_base_id: str
    filename: str
    content_type: str
    size_bytes: int
    chunk_count: int
    status: DocumentStatus
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DocumentDownloadResponse(BaseModel):
    download_url: str
    filename: str
    content_type: str
    expires_in: int
    viewable: bool


class ChunkPublic(BaseModel):
    id: str
    document_id: str
    knowledge_base_id: str
    chunk_index: int
    content: str
    token_count: int
    page_number: int | None
    created_at: datetime

    model_config = {"from_attributes": True}
