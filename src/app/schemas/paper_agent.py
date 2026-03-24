from __future__ import annotations

from pydantic import BaseModel, Field


# ── Agent Chat ─────────────────────────────────────────────────

class AgentChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=10000)
    conversation_id: int | None = None
    llm_model: str | None = None
    literature_project_id: int | None = Field(
        default=None,
        description="本次对话临时指定文献库；不传则使用用户在偏好中保存的默认。",
    )


class PaperAgentPreferencesOut(BaseModel):
    default_literature_project_id: int | None
    default_literature_project_name: str | None = None


class PaperAgentPreferencesUpdate(BaseModel):
    default_literature_project_id: int | None = None


class AgentConversationCreate(BaseModel):
    title: str = Field(default="新对话", max_length=512)


class AgentConversationOut(BaseModel):
    id: int
    user_id: int
    paper_project_id: int | None
    title: str
    message_count: int = 0
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class AgentMessageOut(BaseModel):
    id: int
    role: str
    content: str
    tool_calls_json: str
    created_at: str

    class Config:
        from_attributes = True


class AgentConversationDetail(AgentConversationOut):
    messages: list[AgentMessageOut] = []


# ── Memory ─────────────────────────────────────────────────────

class MemoryOut(BaseModel):
    id: int
    user_id: int
    paper_project_id: int | None
    category: str
    content: str
    source: str
    importance: float
    access_count: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class MemoryUpdateRequest(BaseModel):
    content: str | None = None
    importance: float | None = Field(default=None, ge=0.0, le=1.0)
