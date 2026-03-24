import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user_id
from app.models.conversation import Conversation, ConversationMessage
from app.models.project import ComputeProject
from app.schemas.assistant import (
    ConversationCreate,
    ConversationDetail,
    ConversationMessageOut,
    ConversationOut,
    ConversationUpdate,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    project_id: int | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    msg_count = (
        select(
            ConversationMessage.conversation_id,
            func.count(ConversationMessage.id).label("cnt"),
        )
        .group_by(ConversationMessage.conversation_id)
        .subquery()
    )

    stmt = (
        select(Conversation, func.coalesce(msg_count.c.cnt, 0).label("message_count"))
        .outerjoin(msg_count, Conversation.id == msg_count.c.conversation_id)
        .where(Conversation.user_id == user_id)
    )
    if project_id is not None:
        stmt = stmt.where(Conversation.project_id == project_id)
    stmt = stmt.order_by(Conversation.updated_at.desc()).limit(100)

    rows = (await db.execute(stmt)).all()
    return [
        ConversationOut(
            id=conv.id,
            user_id=conv.user_id,
            project_id=conv.project_id,
            project_name=conv.project_name,
            title=conv.title,
            message_count=cnt,
            created_at=conv.created_at.isoformat(),
            updated_at=conv.updated_at.isoformat(),
        )
        for conv, cnt in rows
    ]


@router.post("", response_model=ConversationOut)
async def create_conversation(
    payload: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    project = (
        await db.execute(
            select(ComputeProject).where(
                ComputeProject.id == payload.project_id,
                ComputeProject.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    conv = Conversation(
        user_id=user_id,
        project_id=payload.project_id,
        project_name=project.name,
        title=payload.title,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationOut(
        id=conv.id,
        user_id=conv.user_id,
        project_id=conv.project_id,
        project_name=conv.project_name,
        title=conv.title,
        message_count=0,
        created_at=conv.created_at.isoformat(),
        updated_at=conv.updated_at.isoformat(),
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs = (
        await db.execute(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.id.asc())
        )
    ).scalars().all()

    return ConversationDetail(
        id=conv.id,
        user_id=conv.user_id,
        project_id=conv.project_id,
        project_name=conv.project_name,
        title=conv.title,
        message_count=len(msgs),
        created_at=conv.created_at.isoformat(),
        updated_at=conv.updated_at.isoformat(),
        messages=[
            ConversationMessageOut(
                id=m.id,
                role=m.role,
                query=m.query,
                answer=m.answer,
                model=m.model,
                retrieval_json=m.retrieval_json,
                created_at=m.created_at.isoformat(),
            )
            for m in msgs
        ],
    )


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def update_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.title = payload.title
    await db.commit()
    await db.refresh(conv)
    msg_count = (
        await db.execute(
            select(func.count(ConversationMessage.id)).where(
                ConversationMessage.conversation_id == conversation_id
            )
        )
    ).scalar() or 0
    return ConversationOut(
        id=conv.id,
        user_id=conv.user_id,
        project_id=conv.project_id,
        project_name=conv.project_name,
        title=conv.title,
        message_count=msg_count,
        created_at=conv.created_at.isoformat(),
        updated_at=conv.updated_at.isoformat(),
    )


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    conv = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    await db.delete(conv)
    await db.commit()
    return {"ok": True}
