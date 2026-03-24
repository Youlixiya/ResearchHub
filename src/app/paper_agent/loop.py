from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.paper_agent.context import build_system_prompt
from app.paper_agent.skill_loader import PaperSkillLoader
from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.registry import PaperToolRegistry, normalize_tool_name, tool_calls_to_trace_entries
from app.paper_agent.tools.skill_tools import LIST_SKILLS_TOOL, LOAD_SKILL_TOOL
from app.paper_agent.tools.types import ToolResult
from app.services.llm_service import LLMService, ToolChatResult

logger = logging.getLogger(__name__)


def _default_skill_loader() -> PaperSkillLoader:
    return PaperSkillLoader()


def build_paper_registry(skill_loader: PaperSkillLoader | None) -> PaperToolRegistry:
    from app.paper_agent.tools.registry import build_default_paper_tool_registry

    extra = [LIST_SKILLS_TOOL, LOAD_SKILL_TOOL] if skill_loader is not None else []
    return build_default_paper_tool_registry(skill_tools=extra or None)


def _assistant_message_for_history(tool_result: ToolChatResult) -> dict[str, Any]:
    msg: dict[str, Any] = {"role": "assistant", "content": tool_result.content}
    if tool_result.tool_calls:
        msg["tool_calls"] = tool_result.tool_calls
    return msg


async def run_paper_agent_loop(
    *,
    db: AsyncSession,
    user_id: int,
    project_id: int,
    conv_id: int,
    conversation_title: str | None,
    query: str,
    history: list[dict[str, str]],
    file_list_text: str,
    memories_text: str,
    llm: LLMService,
    skill_loader: PaperSkillLoader | None = None,
    literature_project_id: int | None = None,
    ref_library_note: str | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """非流式工具轮 + 最终将完整回答按块产出 token 事件（兼容现有 SSE UI）。"""
    loader = skill_loader if skill_loader is not None else _default_skill_loader()
    catalog = loader.format_catalog()
    if ref_library_note is not None:
        system = build_system_prompt(file_list_text, memories_text, catalog, ref_library_note=ref_library_note)
    else:
        system = build_system_prompt(file_list_text, memories_text, catalog)
    registry = build_paper_registry(loader)

    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for h in history:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": query})

    ctx = PaperToolContext(
        db=db,
        user_id=user_id,
        project_id=project_id,
        conv_id=conv_id,
        skill_loader=loader,
        literature_project_id=literature_project_id,
    )

    tool_trace: list[dict[str, Any]] = []
    max_iter = settings.agent_max_iterations

    for step in range(1, max_iter + 1):
        yield {"type": "step", "step": step, "message": f"思考中 (第 {step} 步)..."}

        try:
            tcr = await llm.chat_messages_with_tools(
                messages,
                tools=registry.get_definitions(),
                temperature=0.15,
            )
        except Exception as exc:
            logger.exception("Agent LLM call failed at step %d", step)
            yield {"type": "error", "message": f"LLM 调用失败: {exc}"}
            return

        if tcr.tool_calls:
            messages.append(_assistant_message_for_history(tcr))
            results = await asyncio.gather(*(
                _run_one_tool(registry, ctx, tc, llm) for tc in tcr.tool_calls
            ))

            for tc, tres in zip(tcr.tool_calls, results, strict=True):
                fn = tc.get("function") or {}
                name = fn.get("name", "")
                args_raw = fn.get("arguments", "{}")
                yield {
                    "type": "tool_call",
                    "tool": normalize_tool_name(str(name)),
                    "args": args_raw if isinstance(args_raw, str) else json.dumps(args_raw, ensure_ascii=False),
                    "step": step,
                }
                yield {
                    "type": "tool_result",
                    "tool": normalize_tool_name(str(name)),
                    "result": tres.text[:2000],
                    "step": step,
                }
                if tres.file_changed:
                    yield {
                        "type": "file_changed",
                        "filename": tres.file_changed["filename"],
                        "action": tres.file_changed["action"],
                    }
                if normalize_tool_name(str(name)) == "save_memory":
                    args_parsed = LLMService.parse_tool_arguments(
                        args_raw if isinstance(args_raw, str) else json.dumps(args_raw, ensure_ascii=False)
                    )
                    yield {
                        "type": "memory_saved",
                        "category": str(args_parsed.get("category", "knowledge")),
                        "content": str(args_parsed.get("content", ""))[:200],
                    }
                nrm = normalize_tool_name(str(name))
                if nrm == "compile_project":
                    ok = "编译成功" in tres.text or "PDF 已生成" in tres.text
                    yield {"type": "compile_done", "success": ok, "step": step}
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", ""),
                    "name": normalize_tool_name(str(name)),
                    "content": tres.text,
                })

            tool_trace.extend(tool_calls_to_trace_entries(step, tcr.tool_calls, list(results)))
            continue

        answer = (tcr.content or "").strip()
        if not answer:
            messages.append({"role": "assistant", "content": tcr.content or ""})
            messages.append({
                "role": "user",
                "content": "请给出对用户的最终自然语言回答，或在需要时调用可用工具（read_file、edit_file 等）。",
            })
            continue

        messages.append({"role": "assistant", "content": tcr.content or answer})
        for i in range(0, len(answer), 20):
            yield {"type": "token", "content": answer[i : i + 20]}

        yield {
            "type": "done",
            "answer": answer,
            "conversation_id": conv_id,
            "conversation_title": conversation_title,
            "tool_trace": tool_trace,
        }
        return

    yield {"type": "error", "message": f"Agent 达到最大迭代次数 ({max_iter})，请简化请求后重试。"}


async def _run_one_tool(
    registry: PaperToolRegistry,
    ctx: PaperToolContext,
    tc: dict[str, Any],
    llm: LLMService,
) -> ToolResult:
    fn = tc.get("function") or {}
    name = str(fn.get("name", ""))
    raw_args = fn.get("arguments", "{}")
    if not isinstance(raw_args, str):
        raw_args = json.dumps(raw_args, ensure_ascii=False)
    args = llm.parse_tool_arguments(raw_args)
    return await registry.execute(ctx, name, args)
