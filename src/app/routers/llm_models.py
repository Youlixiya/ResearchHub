from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user_id
from app.schemas.llm_models import LlmChatModelOut
from app.services.llm_model_catalog_service import LlmModelCatalogService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/llm", tags=["llm-models"])


@router.get("/chat-models", response_model=list[LlmChatModelOut])
async def list_chat_models(
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> list[LlmChatModelOut]:
    rows = await LlmModelCatalogService.list_chat_models(db)
    return [LlmChatModelOut.model_validate(r) for r in rows]


@router.post("/chat-models/sync", response_model=dict)
async def sync_chat_models(
    db: AsyncSession = Depends(get_db),
    _user_id: int = Depends(get_current_user_id),
) -> dict:
    """手动触发从硅基流动拉取并更新对话模型表。"""
    n = await LlmModelCatalogService.sync_siliconflow_chat_models(db)
    if n < 0:
        return {"ok": False, "synced": 0, "message": "拉取失败，未修改数据库"}
    return {"ok": True, "synced": n}
