from datetime import datetime

from pydantic import BaseModel, Field

from app.models.user import UserRole


class AdminUserUpdateRequest(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class AdminModelUpdateRequest(BaseModel):
    enabled: bool


class ProviderStatus(BaseModel):
    id: str
    label: str
    key_configured: bool
    key_hint: str | None = None
    base_url: str | None = None


class AdminModelInfo(BaseModel):
    id: str
    label: str
    provider: str
    supports_reasoning: bool
    context_window: int
    description: str
    available: bool
    mock: bool
    enabled: bool


class ApiKeyPublic(BaseModel):
    id: str
    user_id: str
    name: str
    key_prefix: str
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None = None

    model_config = {"from_attributes": True}


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ApiKeyCreatedResponse(BaseModel):
    key: ApiKeyPublic
    secret: str


class UsageSummary(BaseModel):
    days: int
    total_requests: int
    total_tokens: int
    total_cost_usd: float
    active_users: int
    tokens_today: int


class UsageByModel(BaseModel):
    model: str
    requests: int
    tokens: int
    cost_usd: float


class UsageDailyPoint(BaseModel):
    date: str
    requests: int
    tokens: int
    cost_usd: float


class UsageRecentRow(BaseModel):
    id: str
    user_email: str
    model: str
    total_tokens: int
    cost_usd: float
    latency_ms: int | None = None
    created_at: str


class AuditLogRow(BaseModel):
    id: str
    actor_id: str | None = None
    actor_email: str | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    details: dict | None = None
    ip_address: str | None = None
    created_at: str


class PlanPublic(BaseModel):
    id: str
    slug: str
    name: str
    daily_token_quota: int
    rate_limit_per_minute: int
    price_usd_monthly: float
    is_active: bool

    model_config = {"from_attributes": True}


class SubscriptionPublic(BaseModel):
    id: str
    user_id: str
    user_email: str
    plan_id: str
    plan_name: str
    plan_slug: str
    status: str
    started_at: str
    ends_at: str | None = None
    created_at: str


class SubscriptionAssignRequest(BaseModel):
    user_id: str
    plan_id: str


class BillingRecordPublic(BaseModel):
    id: str
    user_id: str
    user_email: str
    subscription_id: str | None = None
    period_start: str
    period_end: str
    amount_usd: float
    tokens_used: int
    status: str
    created_at: str


class BillingGenerateRequest(BaseModel):
    user_id: str
    year: int | None = None
    month: int | None = Field(default=None, ge=1, le=12)
