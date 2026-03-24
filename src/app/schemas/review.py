from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    paper_title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    rubric: str = "default"


class ReviewResponse(BaseModel):
    score_overall: int
    summary: str
    suggestions: str
