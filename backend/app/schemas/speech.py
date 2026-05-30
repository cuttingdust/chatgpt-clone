from pydantic import BaseModel, Field


class SpeechTranscribeResponse(BaseModel):
    text: str
    mock: bool = False
    language: str = Field(default="zh", description="BCP-47 language hint")


class SpeechSynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    voice: str | None = None
