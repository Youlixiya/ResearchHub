from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import ComputeProject
from app.models.user_paper_agent_prefs import UserPaperAgentPrefs


class UserPaperAgentPrefsService:
    @staticmethod
    async def get_default_literature_project_id(db: AsyncSession, user_id: int) -> int | None:
        row = await db.get(UserPaperAgentPrefs, user_id)
        return row.default_literature_project_id if row else None

    @staticmethod
    async def set_default_literature_project_id(
        db: AsyncSession,
        user_id: int,
        literature_project_id: int | None,
    ) -> UserPaperAgentPrefs:
        if literature_project_id is not None:
            proj = (
                await db.execute(
                    select(ComputeProject).where(
                        ComputeProject.id == literature_project_id,
                        ComputeProject.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if proj is None:
                raise ValueError("文献项目不存在或不属于当前用户")

        row = await db.get(UserPaperAgentPrefs, user_id)
        if row is None:
            row = UserPaperAgentPrefs(
                user_id=user_id,
                default_literature_project_id=literature_project_id,
            )
            db.add(row)
        else:
            row.default_literature_project_id = literature_project_id
        await db.commit()
        await db.refresh(row)
        return row
