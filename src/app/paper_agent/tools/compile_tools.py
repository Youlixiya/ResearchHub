from __future__ import annotations

import logging
from typing import Any

from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.services.paper_service import PaperService

logger = logging.getLogger(__name__)


async def run_compile_project(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    try:
        pdf_bytes, log_text = await PaperService.compile_project(ctx.db, ctx.project_id, ctx.user_id)
        if pdf_bytes:
            return ToolResult(
                text=f"编译成功！PDF 已生成。\n编译日志 (最后 500 字符):\n{log_text[-500:]}"
            )
        return ToolResult(text=f"编译失败。日志:\n{log_text[-2000:]}")
    except Exception as exc:
        logger.exception("compile_project tool")
        return ToolResult(text=f"编译出错: {exc}")


COMPILE_PROJECT_TOOL = RegisteredTool(
    name="compile_project",
    description="编译当前 LaTeX 项目并生成 PDF。",
    parameters={"type": "object", "properties": {}},
    run=run_compile_project,
)
