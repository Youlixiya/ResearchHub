from __future__ import annotations

import logging

import httpx
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.llm_chat_model import LlmChatModel

logger = logging.getLogger(__name__)

PROVIDER_SILICONFLOW = "siliconflow"


class LlmModelCatalogService:
    """从硅基流动拉取 `sub_type=chat` 模型并写入数据库。"""

    @staticmethod
    async def fetch_siliconflow_chat_model_ids() -> list[str]:
        if not settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY 未配置，无法拉取模型列表")

        base = settings.llm_base_url.rstrip("/")
        url = f"{base}/models"
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
        params: dict[str, str] = {"sub_type": "chat"}

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(url, headers=headers, params=params)
            resp.raise_for_status()
            data = resp.json()

        items = data.get("data") or []
        if not isinstance(items, list):
            return []

        ids: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            mid = item.get("id")
            if isinstance(mid, str) and mid.strip():
                ids.append(mid.strip())

        seen: set[str] = set()
        out: list[str] = []
        for x in ids:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    @staticmethod
    async def sync_siliconflow_chat_models(db: AsyncSession) -> int:
        """全量替换当前 provider 下的对话模型。拉取失败或非空校验失败时不改库。"""
        try:
            ids = await LlmModelCatalogService.fetch_siliconflow_chat_model_ids()
        except Exception:
            logger.exception("SiliconFlow 模型列表拉取失败，保留数据库原数据")
            return -1

        if not ids:
            logger.warning("SiliconFlow 返回的对话模型列表为空，不更新数据库")
            return 0

        await db.execute(delete(LlmChatModel).where(LlmChatModel.provider == PROVIDER_SILICONFLOW))
        for i, mid in enumerate(ids):
            db.add(
                LlmChatModel(
                    provider=PROVIDER_SILICONFLOW,
                    model_id=mid,
                    sort_order=i,
                )
            )
        await db.commit()
        logger.info("已同步 %d 个硅基流动对话模型", len(ids))
        return len(ids)

    @staticmethod
    async def list_chat_models(
        db: AsyncSession,
        *,
        provider: str = PROVIDER_SILICONFLOW,
    ) -> list[LlmChatModel]:
        stmt = (
            select(LlmChatModel)
            .where(LlmChatModel.provider == provider)
            .order_by(LlmChatModel.sort_order.asc(), LlmChatModel.model_id.asc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())
