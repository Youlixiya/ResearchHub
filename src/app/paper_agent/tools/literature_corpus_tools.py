from __future__ import annotations

import logging
from typing import Any

from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.services.assistant_service import AssistantService, RetrievalParams

logger = logging.getLogger(__name__)

_assistant = AssistantService()


async def run_search_reference_library(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    query = str(args.get("query", args.get("raw", ""))).strip()
    if not query:
        return ToolResult(text="缺少 query 参数")
    lit_id = ctx.literature_project_id
    if lit_id is None:
        return ToolResult(
            text="未配置参考文献库。请先在写作助手设置中选择「默认参考文献库」，或在请求中指定 literature_project_id。"
        )
    top_k = args.get("max_chunks")
    try:
        mc = int(top_k) if top_k is not None else 8
        mc = max(1, min(mc, 16))
    except (TypeError, ValueError):
        mc = 8
    params = RetrievalParams(max_context_chunks=mc)
    try:
        text = await _assistant.retrieve_passages_for_paper_agent(
            ctx.db,
            ctx.user_id,
            lit_id,
            query,
            params=params,
        )
        return ToolResult(text=text[:24000] + ("…" if len(text) > 24000 else ""))
    except ValueError as e:
        return ToolResult(text=str(e))
    except Exception as exc:
        logger.exception("search_reference_library")
        return ToolResult(text=f"文献检索失败: {exc}")


SEARCH_REFERENCE_LIBRARY_TOOL = RegisteredTool(
    name="search_reference_library",
    description=(
        "从用户配置的参考文献库中检索与 query 相关的摘要与正文片段，用于写作引用与 related work。"
        "需先在界面设置默认文献库。"
    ),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "检索查询（中英文均可）"},
            "max_chunks": {"type": "integer", "description": "最多返回片段数，默认 8，最大 16"},
        },
        "required": ["query"],
    },
    run=run_search_reference_library,
)
