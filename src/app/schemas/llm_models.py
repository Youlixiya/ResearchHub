from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class LlmChatModelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model_id: str
    sort_order: int = 0
