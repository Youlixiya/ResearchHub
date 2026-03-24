from __future__ import annotations

import logging
import re
import textwrap
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.types import RegisteredTool, ToolResult
from app.schemas.paper import FileCreateRequest, FileUpdateRequest
from app.services.paper_service import PaperService

logger = logging.getLogger(__name__)


def _clean_filename(name: str) -> str:
    return (name or "").strip().lstrip("./").replace("\\", "/")


def _find_file(files: list[Any], filename: str) -> Any | None:
    want = _clean_filename(str(filename))
    if not want:
        return None
    for f in files:
        if f.filename == want:
            return f
    base = want.split("/")[-1]
    for f in files:
        if f.filename == base:
            return f
    return None


async def run_read_file(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    filename = args.get("filename", args.get("raw", ""))
    files = await PaperService.list_files(ctx.db, ctx.project_id)
    target = _find_file(files, str(filename))
    if not target:
        return ToolResult(
            text=f"文件不存在: {filename}。可用文件: {', '.join(f.filename for f in files)}"
        )
    content = target.content
    if content.startswith("\ufeff"):
        content = content[1:]

    start_line = args.get("start_line")
    end_line = args.get("end_line")
    if start_line is not None or end_line is not None:
        try:
            s = max(1, int(start_line or 1))
            e = int(end_line) if end_line is not None else None
        except (TypeError, ValueError):
            return ToolResult(text="start_line / end_line 必须是正整数")
        lines = content.splitlines(keepends=True)
        if e is None:
            e = len(lines)
        else:
            e = min(e, len(lines))
        s = min(s, len(lines) + 1)
        if s > len(lines):
            return ToolResult(text=f"start_line={s} 超出文件行数 {len(lines)}")
        chunk = "".join(lines[s - 1 : e])
        header = f"<<<FILE {target.filename} 行 {s}-{e} / 共 {len(lines)} 行>>>\n"
        return ToolResult(text=header + chunk)

    max_chars = settings.agent_read_file_max_chars
    header = f"<<<FILE {target.filename} 共 {len(content)} 字符>>>\n"
    if len(content) > max_chars:
        return ToolResult(
            text=(
                header
                + content[:max_chars]
                + f"\n... (已截断，仅显示前 {max_chars} 字符；请用 read_file 的 start_line、end_line 分段读取)\n"
            )
        )
    return ToolResult(text=header + content)


async def run_write_file(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    filename = args.get("filename", "")
    content = args.get("content", "")
    if not filename:
        return ToolResult(text="缺少 filename 参数")

    files = await PaperService.list_files(ctx.db, ctx.project_id)
    existing = _find_file(files, str(filename))

    if existing:
        await PaperService.update_file(ctx.db, existing.id, FileUpdateRequest(content=content))
        return ToolResult(
            text=f"已更新文件: {filename} ({len(content)} 字符)",
            file_changed={"filename": str(filename), "action": "update"},
        )
    await PaperService.create_file(ctx.db, ctx.project_id, FileCreateRequest(filename=filename, content=content))
    return ToolResult(
        text=f"已创建文件: {filename} ({len(content)} 字符)",
        file_changed={"filename": str(filename), "action": "create"},
    )


async def run_edit_file(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    filename = args.get("filename", "")
    old_text = args.get("old_text", "")
    new_text = args.get("new_text", "")
    if not filename or not old_text:
        return ToolResult(text="缺少 filename 或 old_text 参数")

    files = await PaperService.list_files(ctx.db, ctx.project_id)
    target = _find_file(files, str(filename))
    if not target:
        return ToolResult(text=f"文件不存在: {filename}")

    raw = target.content
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    ol, nw = str(old_text), str(new_text)

    def _norm_eol(s: str) -> str:
        return s.replace("\r\n", "\n").replace("\r", "\n")

    def _strip_read_banner(s: str) -> str:
        return re.sub(r"^<<<FILE\b[^>]*>>>\s*", "", s.strip(), flags=re.MULTILINE)

    def _variants(s: str) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for cand in (
            s,
            s.strip(),
            _strip_read_banner(s),
            textwrap.dedent(s),
            textwrap.dedent(s).strip(),
            textwrap.dedent(_strip_read_banner(s)).strip(),
        ):
            if cand and cand not in seen:
                seen.add(cand)
                out.append(cand)
        return out

    updated_content: str | None = None
    for ol_c in _variants(ol):
        nw_c = nw
        if ol_c in raw:
            updated_content = raw.replace(ol_c, nw_c, 1)
            break
        raw_n = _norm_eol(raw)
        ol_n = _norm_eol(ol_c)
        nw_n = _norm_eol(nw_c)
        if ol_n in raw_n:
            updated_content = raw_n.replace(ol_n, nw_n, 1)
            break

    if updated_content is None:
        snippet = raw[:500]
        return ToolResult(
            text=(
                f"在 {filename} 中未找到要替换的文本（请用 read_file 重新复制一段连续原文作为 old_text，"
                f"或缩小 old_text 范围）。文件开头:\n{snippet}"
            )
        )
    await PaperService.update_file(ctx.db, target.id, FileUpdateRequest(content=updated_content))
    return ToolResult(
        text=f"已替换 {filename} 中的文本 ({len(old_text)} -> {len(new_text)} 字符)",
        file_changed={"filename": str(filename), "action": "update"},
    )


async def run_list_files(ctx: PaperToolContext, args: dict[str, Any]) -> ToolResult:
    files = await PaperService.list_files(ctx.db, ctx.project_id)
    if not files:
        return ToolResult(text="项目中暂无文件。")
    lines = []
    for f in files:
        size = len(f.content)
        main_tag = " [main]" if f.is_main else ""
        lines.append(f"- {f.filename} ({size} chars){main_tag}")
    return ToolResult(text="\n".join(lines))


READ_FILE_TOOL = RegisteredTool(
    name="read_file",
    description="读取项目中的文件。可选 start_line/end_line（从 1 起的行号，含首尾）分段读取大文件。",
    parameters={
        "type": "object",
        "properties": {
            "filename": {"type": "string", "description": "项目内文件名，如 main.tex"},
            "start_line": {"type": "integer", "description": "起始行号（可选）"},
            "end_line": {"type": "integer", "description": "结束行号（可选）"},
        },
        "required": ["filename"],
    },
    run=run_read_file,
)

WRITE_FILE_TOOL = RegisteredTool(
    name="write_file",
    description="覆盖写入整个文件；仅在你已有完整新全文时使用。",
    parameters={
        "type": "object",
        "properties": {
            "filename": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["filename", "content"],
    },
    run=run_write_file,
)

EDIT_FILE_TOOL = RegisteredTool(
    name="edit_file",
    description="将文件中第一次出现的 old_text 整段替换为 new_text；old_text 须来自最近一次 read_file 的原文。",
    parameters={
        "type": "object",
        "properties": {
            "filename": {"type": "string"},
            "old_text": {"type": "string"},
            "new_text": {"type": "string"},
        },
        "required": ["filename", "old_text", "new_text"],
    },
    run=run_edit_file,
)

LIST_FILES_TOOL = RegisteredTool(
    name="list_files",
    description="列出当前论文项目中的所有文件。",
    parameters={"type": "object", "properties": {}},
    run=run_list_files,
)


# 供集成测试直接调用（与 PaperAgentService._tool_* 行为一致）
async def tool_list_files(db: AsyncSession, project_id: int) -> str:
    ctx = PaperToolContext(db=db, user_id=0, project_id=project_id, conv_id=0)
    return (await run_list_files(ctx, {})).text


async def tool_read_file(db: AsyncSession, project_id: int, args: dict) -> str:
    ctx = PaperToolContext(db=db, user_id=0, project_id=project_id, conv_id=0)
    return (await run_read_file(ctx, args)).text


async def tool_edit_file(db: AsyncSession, project_id: int, user_id: int, args: dict) -> tuple[str, dict[str, str] | None]:
    ctx = PaperToolContext(db=db, user_id=user_id, project_id=project_id, conv_id=0)
    r = await run_edit_file(ctx, args)
    return r.text, r.file_changed
