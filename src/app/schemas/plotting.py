from pydantic import BaseModel, Field


class PlotGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1)
    style: str = "paper"


class PlotGenerateResponse(BaseModel):
    image_url: str
    provider: str = "gemini"
