from __future__ import annotations

import json
import logging
from typing import Any

from app.paper_agent.tools.compile_tools import COMPILE_PROJECT_TOOL
from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.file_tools import (
    EDIT_FILE_TOOL,
    LIST_FILES_TOOL,
    READ_FILE_TOOL,
    WRITE_FILE_TOOL,
)
from app.paper_agent.tools.literature_corpus_tools import SEARCH_REFERENCE_LIBRARY_TOOL
from app.paper_agent.tools.memory_tools import SAVE_MEMORY_TOOL, SEARCH_MEMORY_TOOL
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.paper_agent.tools.web_tools import WEB_SEARCH_TOOL

logger = logging.getLogger(__name__)

_TOOL_ALIASES: dict[str, str] = {
    "replace_text": "edit_file",
    "modify_file": "edit_file",
    "patch_file": "edit_file",
    "read": "read_file",
    "write": "write_file",
    "list": "list_files",
}


def normalize_tool_name(name: str) -> str:
    n = (name or "").strip().strip("`").strip("*").strip()
    for prefix in ("functions.", "tool."):
        if n.startswith(prefix):
            n = n[len(prefix) :]
    n = n.strip().replace("-", "_").replace(" ", "_")
    return _TOOL_ALIASES.get(n, n)


class PaperToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        self._tools[tool.name] = tool

    def get_definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in self._tools.values()
        ]

    def has(self, name: str) -> bool:
        return normalize_tool_name(name) in self._tools

    async def execute(self, ctx: PaperToolContext, name: str, arguments: dict[str, Any]) -> ToolResult:
        key = normalize_tool_name(name)
        tool = self._tools.get(key)
        if tool is None:
            return ToolResult(text=f"未知工具: {name}")
        try:
            return await tool.run(ctx, arguments)
        except Exception as exc:
            logger.exception("Paper tool execution failed: %s", key)
            return ToolResult(text=f"工具执行出错: {exc}")


def build_default_paper_tool_registry(
    *,
    skill_tools: list[RegisteredTool] | None = None,
) -> PaperToolRegistry:
    reg = PaperToolRegistry()
    for t in (
        READ_FILE_TOOL,
        WRITE_FILE_TOOL,
        EDIT_FILE_TOOL,
        LIST_FILES_TOOL,
        WEB_SEARCH_TOOL,
        COMPILE_PROJECT_TOOL,
        SAVE_MEMORY_TOOL,
        SEARCH_MEMORY_TOOL,
        SEARCH_REFERENCE_LIBRARY_TOOL,
    ):
        reg.register(t)
    if skill_tools:
        for t in skill_tools:
            reg.register(t)
    return reg


def tool_calls_to_trace_entries(
    step: int,
    tool_calls: list[dict[str, Any]],
    results: list[ToolResult],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for tc, res in zip(tool_calls, results, strict=True):
        fn = (tc.get("function") or {}) if isinstance(tc.get("function"), dict) else {}
        name = fn.get("name", "")
        args_raw = fn.get("arguments", "") or "{}"
        out.append({
            "step": step,
            "action": name,
            "action_input": args_raw if isinstance(args_raw, str) else json.dumps(args_raw, ensure_ascii=False),
            "result": res.text[:1000],
        })
    return out
