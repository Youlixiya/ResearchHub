from __future__ import annotations

import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionLocal, get_db
from app.core.deps import get_current_user_id
from app.models.paper_agent_memory import PaperAgentMemory
from app.models.paper_conversation import PaperConversation, PaperConversationMessage
from app.models.project import ComputeProject
from app.models.user_paper_agent_prefs import UserPaperAgentPrefs
from app.schemas.paper_agent import (
    AgentChatRequest,
    AgentConversationDetail,
    AgentConversationOut,
    AgentMessageOut,
    MemoryOut,
    MemoryUpdateRequest,
    PaperAgentPreferencesOut,
    PaperAgentPreferencesUpdate,
)
from app.services.memory_service import MemoryService
from app.services.paper_agent_service import PaperAgentService
from app.services.paper_service import PaperService
from app.services.user_paper_agent_prefs_service import UserPaperAgentPrefsService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/paper", tags=["paper-agent"])
agent_service = PaperAgentService()


async def _paper_agent_preferences_out(
    db: AsyncSession, user_id: int
) -> PaperAgentPreferencesOut:
    row = await db.get(UserPaperAgentPrefs, user_id)
    lit_id = row.default_literature_project_id if row else None
    name: str | None = None
    if lit_id is not None:
        proj = (
            await db.execute(
                select(ComputeProject).where(
                    ComputeProject.id == lit_id,
                    ComputeProject.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if proj is None:
            lit_id = None
        else:
            name = proj.name
    return PaperAgentPreferencesOut(
        default_literature_project_id=lit_id,
        default_literature_project_name=name,
    )


# ── Agent Chat (SSE) ──────────────────────────────────────────


@router.post("/projects/{project_id}/agent/chat/stream")
async def agent_chat_stream(
    project_id: int,
    payload: AgentChatRequest,
    user_id: int = Depends(get_current_user_id),
) -> StreamingResponse:
    async def event_gen():
        t0 = time.time()
        token_count = 0
        async with SessionLocal() as db:
            try:
                await PaperService.get_project(db, project_id, user_id)
            except HTTPException as exc:
                yield _sse({"type": "error", "message": str(exc.detail)})
                return

            try:
                async for event in agent_service.chat_stream(
                    db=db,
                    user_id=user_id,
                    paper_project_id=project_id,
                    query=payload.query,
                    conversation_id=payload.conversation_id,
                    llm_model=payload.llm_model or None,
                    literature_project_id=payload.literature_project_id,
                ):
                    evt_type = event.get("type")
                    if evt_type == "token":
                        token_count += 1
                    yield _sse(event)
            except Exception as exc:
                logger.exception("Agent stream error")
                yield _sse({"type": "error", "message": f"内部错误: {exc}"})

        logger.info(
            "[Agent SSE] finished total=%.1fs tokens=%d", time.time() - t0, token_count
        )

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── Agent preferences ─────────────────────────────────────────


@router.get("/agent/preferences", response_model=PaperAgentPreferencesOut)
async def get_paper_agent_preferences(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    return await _paper_agent_preferences_out(db, user_id)


@router.patch("/agent/preferences", response_model=PaperAgentPreferencesOut)
async def patch_paper_agent_preferences(
    payload: PaperAgentPreferencesUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    data = payload.model_dump(exclude_unset=True)
    if "default_literature_project_id" in data:
        try:
            await UserPaperAgentPrefsService.set_default_literature_project_id(
                db, user_id, data["default_literature_project_id"]
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await _paper_agent_preferences_out(db, user_id)


# ── Conversations CRUD ────────────────────────────────────────


@router.get(
    "/projects/{project_id}/agent/conversations",
    response_model=list[AgentConversationOut],
)
async def list_conversations(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)

    msg_count = (
        select(
            PaperConversationMessage.conversation_id,
            func.count(PaperConversationMessage.id).label("cnt"),
        )
        .group_by(PaperConversationMessage.conversation_id)
        .subquery()
    )
    stmt = (
        select(PaperConversation, func.coalesce(msg_count.c.cnt, 0).label("message_count"))
        .outerjoin(msg_count, PaperConversation.id == msg_count.c.conversation_id)
        .where(
            PaperConversation.user_id == user_id,
            PaperConversation.paper_project_id == project_id,
        )
        .order_by(PaperConversation.updated_at.desc())
        .limit(50)
    )
    rows = (await db.execute(stmt)).all()
    return [
        AgentConversationOut(
            id=conv.id,
            user_id=conv.user_id,
            paper_project_id=conv.paper_project_id,
            title=conv.title,
            message_count=cnt,
            created_at=conv.created_at.isoformat(),
            updated_at=conv.updated_at.isoformat(),
        )
        for conv, cnt in rows
    ]


@router.get(
    "/projects/{project_id}/agent/conversations/{conv_id}",
    response_model=AgentConversationDetail,
)
async def get_conversation(
    project_id: int,
    conv_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)
    conv = (
        await db.execute(
            select(PaperConversation).where(
                PaperConversation.id == conv_id,
                PaperConversation.user_id == user_id,
                PaperConversation.paper_project_id == project_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs = (
        await db.execute(
            select(PaperConversationMessage)
            .where(PaperConversationMessage.conversation_id == conv_id)
            .order_by(PaperConversationMessage.id.asc())
        )
    ).scalars().all()

    return AgentConversationDetail(
        id=conv.id,
        user_id=conv.user_id,
        paper_project_id=conv.paper_project_id,
        title=conv.title,
        message_count=len(msgs),
        created_at=conv.created_at.isoformat(),
        updated_at=conv.updated_at.isoformat(),
        messages=[
            AgentMessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                tool_calls_json=m.tool_calls_json,
                created_at=m.created_at.isoformat(),
            )
            for m in msgs
        ],
    )


@router.delete("/projects/{project_id}/agent/conversations/{conv_id}")
async def delete_conversation(
    project_id: int,
    conv_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)
    conv = (
        await db.execute(
            select(PaperConversation).where(
                PaperConversation.id == conv_id,
                PaperConversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(conv)
    await db.commit()
    return {"ok": True}


# ── Memories CRUD ─────────────────────────────────────────────


@router.get(
    "/projects/{project_id}/agent/memories",
    response_model=list[MemoryOut],
)
async def list_memories(
    project_id: int,
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)
    mems = await MemoryService.list_memories(db, user_id, project_id, category)
    return [
        MemoryOut(
            id=m.id,
            user_id=m.user_id,
            paper_project_id=m.paper_project_id,
            category=m.category,
            content=m.content,
            source=m.source,
            importance=m.importance,
            access_count=m.access_count,
            created_at=m.created_at.isoformat(),
            updated_at=m.updated_at.isoformat(),
        )
        for m in mems
    ]


@router.patch(
    "/projects/{project_id}/agent/memories/{memory_id}",
    response_model=MemoryOut,
)
async def update_memory(
    project_id: int,
    memory_id: int,
    payload: MemoryUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)
    mem = await MemoryService.update_memory(
        db, memory_id, user_id, content=payload.content, importance=payload.importance
    )
    if mem is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return MemoryOut(
        id=mem.id,
        user_id=mem.user_id,
        paper_project_id=mem.paper_project_id,
        category=mem.category,
        content=mem.content,
        source=mem.source,
        importance=mem.importance,
        access_count=mem.access_count,
        created_at=mem.created_at.isoformat(),
        updated_at=mem.updated_at.isoformat(),
    )


@router.delete("/projects/{project_id}/agent/memories/{memory_id}")
async def delete_memory(
    project_id: int,
    memory_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await PaperService.get_project(db, project_id, user_id)
    ok = await MemoryService.delete(db, memory_id, user_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True}


# ── Helpers ────────────────────────────────────────────────────


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
