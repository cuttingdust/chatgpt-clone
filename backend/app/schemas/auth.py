from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.user import UserRole

# Lightweight email check — strict enough to catch typos but allows .local / .test
# domains commonly used in dev/test environments.
_EMAIL_RE = r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$"


def _validate_email(v: str) -> str:
    import re
    if not re.match(_EMAIL_RE, v):
        raise ValueError("Invalid email format")
    return v.lower()


class UserPublic(BaseModel):
    id: str
    email: str
    role: UserRole
    is_active: bool
    avatar_url: str | None = None
    created_at: datetime
    last_login_at: datetime | None = None

    model_config = {"from_attributes": True}


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str) -> str:
        return _validate_email(v)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _check_email(cls, v: str) -> str:
        return _validate_email(v)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserPublic


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
