from __future__ import annotations

from typing import Any

from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult


async def run_list_skills(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    loader = ctx.skill_loader
    if loader is None:
        return ToolResult(text="技能模块未加载。")
    return ToolResult(text=loader.format_catalog())


async def run_load_skill(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    loader = ctx.skill_loader
    if loader is None:
        return ToolResult(text="技能模块未加载。")
    skill_id = str(args.get("skill_id", args.get("name", ""))).strip()
    if not skill_id:
        return ToolResult(text="缺少 skill_id。可先 list_skills。")
    body = loader.get_body(skill_id)
    if body is None:
        ids = ", ".join(loader.list_ids()) or "(无)"
        return ToolResult(text=f"未知技能: {skill_id}。已知: {ids}")
    return ToolResult(text=f"<<<SKILL {skill_id}>>>\n{body}")


LIST_SKILLS_TOOL = RegisteredTool(
    name="list_skills",
    description="列出当前可用的写作技能文档摘要；需要详细步骤时再用 load_skill。",
    parameters={"type": "object", "properties": {}},
    run=run_list_skills,
)

LOAD_SKILL_TOOL = RegisteredTool(
    name="load_skill",
    description="按 skill_id 加载完整 SKILL.md 正文（如 latex-workflow、memory-usage）。",
    parameters={
        "type": "object",
        "properties": {"skill_id": {"type": "string", "description": "技能 id，与 list_skills 中一致"}},
        "required": ["skill_id"],
    },
    run=run_load_skill,
)
