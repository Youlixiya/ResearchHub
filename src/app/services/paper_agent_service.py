from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.paper_conversation import PaperConversation, PaperConversationMessage
from app.paper_agent.context import DEFAULT_REF_LIBRARY_NOTE
from app.paper_agent.loop import run_paper_agent_loop
from app.paper_agent.skill_loader import PaperSkillLoader
from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.registry import build_default_paper_tool_registry
from app.paper_agent_parser import PaperAgentParser
from app.models.project import ComputeProject
from app.services.llm_service import LLMService
from app.services.memory_service import MemoryService
from app.services.paper_service import PaperService
from app.services.user_paper_agent_prefs_service import UserPaperAgentPrefsService

logger = logging.getLogger(__name__)

REACT_SYSTEM_PROMPT_TEMPLATE = """\
你是一位专业的 LaTeX 论文写作助手。你能够读写项目文件、搜索网络资料、管理长期记忆来帮助用户编写和修改学术论文。

## 文件在哪里（必读）

项目里的 .tex/.bib 等**不是用户电脑上的路径**：正文存在服务端数据库里，由工具按**文件名**访问。你**不需要、也无法**使用 `/home/...` 或 `C:\\...` 这类绝对路径；只要用下方「当前项目文件」列表中的 **filename**（如 `main.tex`、`refs.bib`）作为 read_file / edit_file / write_file 的参数即可。list_files 会列出全部可用文件名。

## 可用工具（Action Input 必须是可以 json.loads 的单个 JSON 对象，不要用 markdown 代码块包裹整段 Action Input，除非 JSON 内需要转义引号）

- read_file(filename, start_line?, end_line?): 读取文件。start_line/end_line 为可选的正整数行号（从 1 起，含首尾）；大文件若 Observation 提示已截断，请分段带行号再读。
- write_file(filename, content): 覆盖整个文件；仅在你已有完整新全文时使用。
- edit_file(filename, old_text, new_text): 将文件中**第一次出现**的 old_text 整段替换为 new_text。old_text 必须从最近一次 read_file 返回的正文中复制，尽量选连续几行、足够长的唯一片段以免误替换。
- list_files(): 列出项目所有文件
- web_search(query): 联网搜索
- compile_project(): 编译 LaTeX
- save_memory(content, category): 长期记忆，category 为 preference/context/knowledge/decision
- search_memory(query): 搜索记忆
- search_reference_library(query, max_chunks?): 从用户绑定的参考文献库检索片段（需用户已在设置中绑定文献项目）

## 参考文献库
{ref_library_note}

## 工作方式（修改正文时务必遵守）

1. 先 list_files 或根据列表确认 filename（与列表一致，含 .tex）。
2. 再 read_file；若内容很长，用 start_line/end_line 分段读取需要修改的段落。
3. 用 edit_file 做小范围精确替换；不要编造 old_text。
4. 工具执行成功后用 Answer 向用户说明修改结果；在给出 Answer 之前不要声称已完成修改。

## 输出格式（每次只选一种）

**调用工具时（不要在同一轮里写 Answer:）：**
Thought: <简短思考>
Action: <工具名>
Action Input: {"filename":"xxx.tex","old_text":"...","new_text":"..."}

**全部完成后：**
Thought: <总结>
Answer: <对用户说明，Markdown>

## 当前项目文件
{file_list}

## 长期记忆
{memories}
"""


class PaperAgentService:

    def __init__(self) -> None:
        self._parser = PaperAgentParser()
        self._react_registry = build_default_paper_tool_registry()

    @staticmethod
    async def _resolve_effective_literature_project(
        db: AsyncSession,
        user_id: int,
        literature_project_id: int | None,
    ) -> int | None:
        default_lit = await UserPaperAgentPrefsService.get_default_literature_project_id(db, user_id)
        if literature_project_id is not None:
            proj = (
                await db.execute(
                    select(ComputeProject).where(
                        ComputeProject.id == literature_project_id,
                        ComputeProject.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if proj is None:
                raise ValueError("文献项目不存在或不属于当前用户")
            return literature_project_id
        if default_lit is None:
            return None
        proj = (
            await db.execute(
                select(ComputeProject).where(
                    ComputeProject.id == default_lit,
                    ComputeProject.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        return default_lit if proj is not None else None

    @staticmethod
    async def _ref_library_note_for_effective(
        db: AsyncSession,
        user_id: int,
        effective_literature_project_id: int | None,
    ) -> str:
        if effective_literature_project_id is None:
            return DEFAULT_REF_LIBRARY_NOTE
        proj = (
            await db.execute(
                select(ComputeProject).where(
                    ComputeProject.id == effective_literature_project_id,
                    ComputeProject.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if proj is None:
            return "保存的默认文献项目已失效，请在设置中重新选择。"
        return (
            f"已绑定参考文献库：**{proj.name}**（科研助手项目 id {proj.id}）。"
            "撰写时可调用 `search_reference_library` 检索相关片段。"
        )

    async def chat_stream(
        self,
        db: AsyncSession,
        user_id: int,
        paper_project_id: int,
        query: str,
        conversation_id: int | None = None,
        llm_model: str | None = None,
        literature_project_id: int | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        if settings.agent_use_native_tools:
            async for evt in self._chat_stream_native(
                db,
                user_id,
                paper_project_id,
                query,
                conversation_id,
                llm_model,
                literature_project_id=literature_project_id,
            ):
                yield evt
            return
        async for evt in self._chat_stream_react(
            db,
            user_id,
            paper_project_id,
            query,
            conversation_id,
            llm_model,
            literature_project_id=literature_project_id,
        ):
            yield evt

    async def _chat_stream_native(
        self,
        db: AsyncSession,
        user_id: int,
        paper_project_id: int,
        query: str,
        conversation_id: int | None,
        llm_model: str | None,
        literature_project_id: int | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        llm = LLMService(model=llm_model) if llm_model else LLMService()
        await PaperService.get_project(db, paper_project_id, user_id)

        try:
            effective_lit = await self._resolve_effective_literature_project(
                db, user_id, literature_project_id
            )
        except ValueError as exc:
            yield {"type": "error", "message": str(exc)}
            return

        ref_note = await self._ref_library_note_for_effective(db, user_id, effective_lit)

        conv = await self._ensure_conversation(db, user_id, paper_project_id, conversation_id, query)
        conv_id = conv.id

        yield {"type": "meta", "conversation_id": conv_id, "conversation_title": conv.title}

        files = await PaperService.list_files(db, paper_project_id)
        file_list_text = "\n".join(
            f"- {f.filename}{' (main)' if f.is_main else ''}" for f in files
        ) or "(空项目)"

        memories = await MemoryService.search(db, user_id, None, query)
        memories_text = MemoryService.format_memories(memories) or "(暂无记忆)"

        history = await self._load_history(db, conv_id, limit=20)

        db.add(PaperConversationMessage(conversation_id=conv_id, role="user", content=query))
        await db.commit()

        full_messages_for_memory: list[dict[str, str]] = []

        skill_loader = PaperSkillLoader()

        async for event in run_paper_agent_loop(
            db=db,
            user_id=user_id,
            project_id=paper_project_id,
            conv_id=conv_id,
            conversation_title=conv.title,
            query=query,
            history=history,
            file_list_text=file_list_text,
            memories_text=memories_text,
            llm=llm,
            skill_loader=skill_loader,
            literature_project_id=effective_lit,
            ref_library_note=ref_note,
        ):
            et = event.get("type")
            if et == "done":
                answer = event.get("answer") or ""
                trace = event.get("tool_trace") or []
                db.add(
                    PaperConversationMessage(
                        conversation_id=conv_id,
                        role="assistant",
                        content=answer,
                        tool_calls_json=json.dumps(trace, ensure_ascii=False),
                    )
                )
                await db.commit()
                full_messages_for_memory = [
                    {"role": "system", "content": ""},
                    *history,
                    {"role": "user", "content": query},
                    {"role": "assistant", "content": answer},
                ]
                yield {
                    "type": "done",
                    "answer": answer,
                    "conversation_id": conv_id,
                    "conversation_title": conv.title,
                }
                extracted = await self._post_conversation_memory(
                    db, user_id, paper_project_id, conv_id, full_messages_for_memory
                )
                if extracted > 0:
                    yield {"type": "memory_updated", "extracted_count": extracted}
            else:
                yield event

    async def _chat_stream_react(
        self,
        db: AsyncSession,
        user_id: int,
        paper_project_id: int,
        query: str,
        conversation_id: int | None,
        llm_model: str | None,
        literature_project_id: int | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        llm = LLMService(model=llm_model) if llm_model else LLMService()
        await PaperService.get_project(db, paper_project_id, user_id)

        try:
            effective_lit = await self._resolve_effective_literature_project(
                db, user_id, literature_project_id
            )
        except ValueError as exc:
            yield {"type": "error", "message": str(exc)}
            return

        ref_note = await self._ref_library_note_for_effective(db, user_id, effective_lit)

        conv = await self._ensure_conversation(db, user_id, paper_project_id, conversation_id, query)
        conv_id = conv.id

        yield {"type": "meta", "conversation_id": conv_id, "conversation_title": conv.title}

        files = await PaperService.list_files(db, paper_project_id)
        file_list_text = "\n".join(
            f"- {f.filename}{' (main)' if f.is_main else ''}" for f in files
        ) or "(空项目)"

        memories = await MemoryService.search(db, user_id, None, query)
        memories_text = MemoryService.format_memories(memories) or "(暂无记忆)"

        system_prompt = (
            REACT_SYSTEM_PROMPT_TEMPLATE.replace("{file_list}", file_list_text)
            .replace("{memories}", memories_text)
            .replace("{ref_library_note}", ref_note)
        )

        history = await self._load_history(db, conv_id, limit=20)
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        messages.extend(history)
        messages.append({"role": "user", "content": query})

        db.add(PaperConversationMessage(conversation_id=conv_id, role="user", content=query))
        await db.commit()

        max_iter = settings.agent_max_iterations
        tool_trace: list[dict[str, Any]] = []

        for step in range(1, max_iter + 1):
            yield {"type": "step", "step": step, "message": f"思考中 (第 {step} 步)..."}

            try:
                raw_response = ""
                streamed_answer = False
                async for token in llm.chat_messages_stream(messages, temperature=0.15):
                    raw_response += token
                    if streamed_answer:
                        yield {"type": "token", "content": token}
                    else:
                        m_ans = self._parser.answer_start_pattern.search(raw_response)
                        if m_ans:
                            streamed_answer = True
                            tail = raw_response[m_ans.end() :].lstrip()
                            if tail:
                                yield {"type": "token", "content": tail}
            except Exception as exc:
                logger.exception("Agent LLM call failed at step %d", step)
                yield {"type": "error", "message": f"LLM 调用失败: {exc}"}
                return

            thought, action_name, action_input_str, answer = self._parser.parse_response(
                PaperAgentParser.normalize_agent_text(raw_response)
            )

            if thought:
                yield {"type": "thought", "thought": thought, "step": step}

            if answer is not None:
                if not streamed_answer:
                    for chunk in self._chunk_text(answer, 20):
                        yield {"type": "token", "content": chunk}

                db.add(
                    PaperConversationMessage(
                        conversation_id=conv_id,
                        role="assistant",
                        content=answer,
                        tool_calls_json=json.dumps(tool_trace, ensure_ascii=False),
                    )
                )
                await db.commit()

                yield {
                    "type": "done",
                    "answer": answer,
                    "conversation_id": conv_id,
                    "conversation_title": conv.title,
                }

                extracted = await self._post_conversation_memory(
                    db, user_id, paper_project_id, conv_id, messages
                )
                if extracted > 0:
                    yield {"type": "memory_updated", "extracted_count": extracted}

                return

            if action_name:
                yield {"type": "tool_call", "tool": action_name, "args": action_input_str, "step": step}

                tool_result, file_changed = await self._execute_tool(
                    db,
                    user_id,
                    paper_project_id,
                    conv_id,
                    action_name,
                    action_input_str,
                    literature_project_id=effective_lit,
                )

                yield {"type": "tool_result", "tool": action_name, "result": tool_result[:2000], "step": step}

                if action_name == "compile_project":
                    ok = "编译成功" in tool_result or "PDF 已生成" in tool_result
                    yield {"type": "compile_done", "success": ok, "step": step}

                if file_changed:
                    yield {
                        "type": "file_changed",
                        "filename": file_changed["filename"],
                        "action": file_changed["action"],
                    }

                if action_name == "save_memory":
                    mem_args = self._parser.parse_tool_json(action_input_str)
                    yield {
                        "type": "memory_saved",
                        "category": str(mem_args.get("category", "knowledge")),
                        "content": str(mem_args.get("content", ""))[:200],
                    }

                tool_trace.append({
                    "step": step,
                    "thought": thought,
                    "action": action_name,
                    "action_input": action_input_str,
                    "result": tool_result[:1000],
                })

                messages.append({"role": "assistant", "content": raw_response})
                messages.append({"role": "user", "content": f"Observation: {tool_result}"})
            else:
                messages.append({"role": "assistant", "content": raw_response})
                messages.append({
                    "role": "user",
                    "content": "你的回复格式不正确。请严格使用 Thought/Action/Action Input 或 Thought/Answer 格式。",
                })

        yield {"type": "error", "message": f"Agent 达到最大迭代次数 ({max_iter})，请简化请求后重试。"}

    async def _execute_tool(
        self,
        db: AsyncSession,
        user_id: int,
        project_id: int,
        conv_id: int,
        tool_name: str,
        args_str: str,
        *,
        literature_project_id: int | None = None,
    ) -> tuple[str, dict[str, str] | None]:
        args = self._parser.parse_tool_json(args_str)
        ctx = PaperToolContext(
            db=db,
            user_id=user_id,
            project_id=project_id,
            conv_id=conv_id,
            skill_loader=None,
            literature_project_id=literature_project_id,
        )
        res = await self._react_registry.execute(ctx, tool_name, args)
        return res.text, res.file_changed

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 20) -> list[str]:
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    async def _ensure_conversation(
        self,
        db: AsyncSession,
        user_id: int,
        paper_project_id: int,
        conversation_id: int | None,
        query: str,
    ) -> PaperConversation:
        if conversation_id:
            conv = (
                await db.execute(
                    select(PaperConversation).where(
                        PaperConversation.id == conversation_id,
                        PaperConversation.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if conv:
                return conv

        conv = PaperConversation(
            user_id=user_id,
            paper_project_id=paper_project_id,
            title=query[:60].strip() or "新对话",
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)
        return conv

    async def _load_history(
        self, db: AsyncSession, conv_id: int, limit: int = 20
    ) -> list[dict[str, str]]:
        stmt = (
            select(PaperConversationMessage)
            .where(PaperConversationMessage.conversation_id == conv_id)
            .order_by(PaperConversationMessage.id.desc())
            .limit(limit)
        )
        result = await db.execute(stmt)
        msgs = list(reversed(result.scalars().all()))
        history: list[dict[str, str]] = []
        for msg in msgs:
            if msg.role == "user":
                history.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                history.append({"role": "assistant", "content": msg.content})
        return history

    async def _post_conversation_memory(
        self,
        db: AsyncSession,
        user_id: int,
        paper_project_id: int,
        conv_id: int,
        messages: list[dict[str, str]],
    ) -> int:
        try:
            extracted = await MemoryService.extract_from_conversation(
                db, user_id, None, conv_id, messages
            )
            await MemoryService.consolidate_if_needed(db, user_id, None)
            return extracted
        except Exception:
            logger.exception("Post-conversation memory processing failed")
            return 0
