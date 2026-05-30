from pydantic import BaseModel, Field


class ImageGenerateRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=1000)


class ImageGenerateResponse(BaseModel):
    url: str
    prompt: str
    mock: bool = False
    object_key: str | None = None
