# Import all models here so Alembic can discover them via Base.metadata
from app.models.api_key import ApiKey  # noqa: F401
from app.models.attachment import Attachment, MessageAttachment  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.billing import BillingRecord, Plan, Subscription  # noqa: F401
from app.models.usage_log import UsageLog  # noqa: F401
from app.models.user import User, UserRole  # noqa: F401
from app.models.conversation import (  # noqa: F401
    Conversation,
    Message,
    MessageRole,
    MessageStatus,
)
from app.models.knowledge import (  # noqa: F401
    Chunk,
    Document,
    DocumentStatus,
    KnowledgeBase,
    KnowledgeBaseStatus,
)
