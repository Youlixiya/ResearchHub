from pydantic import BaseModel, Field


class AssistantMessageRequest(BaseModel):
    query: str = Field(min_length=1)
    project_id: int = Field(ge=1)
    conversation_id: int | None = None
    conversation_title: str | None = None
    context_ids: list[int] = []
    stream: bool = False
    llm_model: str | None = None
    abstract_threshold: float = Field(default=0.0, ge=0.0, le=1.0)
    chunk_threshold: float = Field(default=0.0, ge=0.0, le=1.0)
    abstract_top_k: int = Field(default=40, ge=1, le=200)
    chunk_top_k: int = Field(default=50, ge=1, le=200)
    rerank_top_n: int = Field(default=20, ge=1, le=100)
    max_context_chunks: int = Field(default=8, ge=1, le=30)
    max_selected_literature: int = Field(default=6, ge=1, le=20)


class RetrievedLiteratureItem(BaseModel):
    literature_id: int
    title: str
    score: float
    abstract_preview: str = ""


class RetrievedChunkItem(BaseModel):
    literature_id: int
    score: float
    text: str


class RetrievalTrace(BaseModel):
    query: str
    abstract_candidates: list[RetrievedLiteratureItem] = []
    selected_literature_ids: list[int] = []
    chunk_candidates: list[RetrievedChunkItem] = []
    used_context_chunks: list[RetrievedChunkItem] = []


class AssistantMessageResponse(BaseModel):
    answer: str
    model: str
    conversation_id: int
    conversation_title: str
    retrieval: RetrievalTrace


# ── Conversation CRUD schemas ──

class ConversationCreate(BaseModel):
    project_id: int = Field(ge=1)
    title: str = Field(default="新对话", max_length=512)


class ConversationUpdate(BaseModel):
    title: str = Field(max_length=512)


class ConversationMessageOut(BaseModel):
    id: int
    role: str
    query: str
    answer: str
    model: str
    retrieval_json: str
    created_at: str

    class Config:
        from_attributes = True


class ConversationOut(BaseModel):
    id: int
    user_id: int
    project_id: int
    project_name: str
    title: str
    message_count: int = 0
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ConversationDetail(ConversationOut):
    messages: list[ConversationMessageOut] = []
