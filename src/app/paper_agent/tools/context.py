from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass
class PaperToolContext:
    db: AsyncSession
    user_id: int
    project_id: int
    conv_id: int
    skill_loader: Any = None
    literature_project_id: int | None = None
