from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.models.conversation import MessageRole, MessageStatus


class CitationPublic(BaseModel):
    index: int
    chunk_id: str
    document_id: str
    knowledge_base_id: str
    page: int | None = None
    snippet: str
    document_filename: str | None = None


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    model: str | None = Field(default=None, max_length=128)
    system_prompt: str | None = None


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    model: str | None = Field(default=None, max_length=128)
    system_prompt: str | None = None
    knowledge_base_id: str | None = None


class ConversationPublic(BaseModel):
    id: str
    title: str
    model: str
    system_prompt: str | None = None
    knowledge_base_id: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AttachmentPublic(BaseModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ToolCallPublic(BaseModel):
    id: str
    name: str
    arguments: dict = Field(default_factory=dict)
    phase: str = "result"
    result: str | None = None
    error: str | None = None


class MessagePublic(BaseModel):
    id: str
    conversation_id: str
    parent_id: str | None = None
    role: MessageRole
    content: str
    reasoning_content: str | None = None
    reasoning_tokens: int | None = None
    reasoning_duration_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    model: str | None = None
    status: MessageStatus
    citations: list[CitationPublic] | None = None
    tool_calls: list[ToolCallPublic] | None = None
    attachments: list[AttachmentPublic] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SendMessageRequest(BaseModel):
    content: str = ""
    parent_id: str | None = None
    model: str | None = None
    knowledge_base_id: str | None = None
    attachment_ids: list[str] | None = None

    @model_validator(mode="after")
    def require_content_or_attachments(self) -> "SendMessageRequest":
        has_text = bool(self.content.strip())
        has_files = bool(self.attachment_ids)
        if not has_text and not has_files:
            raise ValueError("content or attachment_ids is required")
        return self


class RegenerateRequest(BaseModel):
    model: str | None = None
    knowledge_base_id: str | None = None
