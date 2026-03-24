"""Celery：定时从硅基流动同步对话模型列表。"""

from __future__ import annotations

import asyncio
import logging

from app.core.database import SessionLocal
from app.services.llm_model_catalog_service import LlmModelCatalogService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _async_sync() -> int:
    async with SessionLocal() as db:
        return await LlmModelCatalogService.sync_siliconflow_chat_models(db)


@celery_app.task(name="tasks.sync_siliconflow_chat_models")
def sync_siliconflow_chat_models() -> dict:
    try:
        n = asyncio.run(_async_sync())
    except Exception:
        logger.exception("Celery: SiliconFlow chat models sync failed")
        raise
    return {"synced": n}
