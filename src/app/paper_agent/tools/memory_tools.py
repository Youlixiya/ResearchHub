from __future__ import annotations

from typing import Any

from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.services.memory_service import MemoryService


async def run_save_memory(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    content = args.get("content", "")
    category = args.get("category", "knowledge")
    if not content:
        return ToolResult(text="缺少 content 参数")
    mem = await MemoryService.save(
        ctx.db,
        user_id=ctx.user_id,
        paper_project_id=None,
        content=content,
        category=category,
        source="agent_tool",
        importance=float(args.get("importance", 0.7)),
        source_conversation_id=ctx.conv_id,
    )
    return ToolResult(text=f"已保存记忆 (id={mem.id}, category={category}): {content[:100]}")


async def run_search_memory(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    query = args.get("query", args.get("raw", ""))
    if not query:
        return ToolResult(text="缺少 query 参数")
    results = await MemoryService.search(ctx.db, ctx.user_id, None, query, limit=10)
    if not results:
        return ToolResult(text="未找到相关记忆。")
    lines = []
    for m in results:
        lines.append(f"[{m.category}, importance={m.importance:.1f}] {m.content}")
    return ToolResult(text="\n".join(lines))


SAVE_MEMORY_TOOL = RegisteredTool(
    name="save_memory",
    description="保存长期记忆。category: preference/context/knowledge/decision",
    parameters={
        "type": "object",
        "properties": {
            "content": {"type": "string"},
            "category": {"type": "string", "description": "preference | context | knowledge | decision"},
            "importance": {"type": "number", "description": "0–1，默认 0.7"},
        },
        "required": ["content"],
    },
    run=run_save_memory,
)

SEARCH_MEMORY_TOOL = RegisteredTool(
    name="search_memory",
    description="按语义搜索已保存的长期记忆。",
    parameters={
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
    run=run_search_memory,
)
