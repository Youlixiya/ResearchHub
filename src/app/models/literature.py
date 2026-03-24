from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.project import ComputeProject


class Literature(Base):
    __tablename__ = "literatures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    authors: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(64), default="manual")
    source_id: Mapped[str] = mapped_column(String(255), default="")
    pdf_url: Mapped[str] = mapped_column(String(1024), default="")
    thumbnail_url: Mapped[str] = mapped_column(String(1024), default="")
    tags: Mapped[str] = mapped_column(String(512), default="")
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    project: Mapped["ComputeProject | None"] = relationship(back_populates="literatures")
