from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)


class WebSearchService:
    """Thin async wrapper around duckduckgo-search."""

    @staticmethod
    async def search(query: str, max_results: int = 5) -> list[dict[str, Any]]:
        try:
            results = await asyncio.to_thread(WebSearchService._search_sync, query, max_results)
            return results
        except Exception as exc:
            logger.warning("Web search failed: %s", exc)
            return [{"title": "搜索失败", "url": "", "snippet": str(exc)}]

    @staticmethod
    def _search_sync(query: str, max_results: int) -> list[dict[str, Any]]:
        from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            raw = ddgs.text(query, max_results=max_results)
        out: list[dict[str, Any]] = []
        for item in raw:
            out.append({
                "title": item.get("title", ""),
                "url": item.get("href", ""),
                "snippet": item.get("body", ""),
            })
        return out

    @staticmethod
    def format_results(results: list[dict[str, Any]]) -> str:
        if not results:
            return "未找到相关结果。"
        parts: list[str] = []
        for i, r in enumerate(results, 1):
            parts.append(f"[{i}] {r['title']}\n    {r['url']}\n    {r['snippet']}")
        return "\n\n".join(parts)
