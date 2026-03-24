from __future__ import annotations

from typing import Any

from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.services.web_search_service import WebSearchService


async def run_web_search(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    query = args.get("query", args.get("raw", ""))
    if not query:
        return ToolResult(text="缺少 query 参数")
    results = await WebSearchService.search(query, max_results=5)
    return ToolResult(text=WebSearchService.format_results(results))


WEB_SEARCH_TOOL = RegisteredTool(
    name="web_search",
    description="联网搜索资料。",
    parameters={
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
    run=run_web_search,
)
