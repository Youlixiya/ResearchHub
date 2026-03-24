from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LlmChatModel(Base):
    """硅基流动等平台同步的「对话」模型列表（非 embedding/rerank 等）。"""

    __tablename__ = "llm_chat_models"
    __table_args__ = (UniqueConstraint("provider", "model_id", name="uq_llm_chat_models_provider_model"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True, default="siliconflow")
    model_id: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
