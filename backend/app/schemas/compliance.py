from pydantic import BaseModel, Field


class AccountDeleteRequest(BaseModel):
    confirm: bool = Field(..., description="Must be true to confirm irreversible deletion")
