from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.paper_agent_memory import PaperAgentMemory
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

VALID_CATEGORIES = frozenset({"preference", "context", "knowledge", "decision", "summary"})

MEMORY_EXTRACT_PROMPT = """\
你是一个信息提取器。请从下面的对话中提取重要的、值得长期记住的信息。

提取规则:
1. 只提取对未来对话有帮助的信息，忽略临时性/一次性内容
2. 每条记忆用简洁的一两句话表述
3. 返回 0~5 条，没有值得记住的信息就返回空数组
4. category 必须是: preference(用户偏好), context(项目上下文), knowledge(领域知识), decision(设计决策)
5. importance 范围 0.0~1.0，越重要越高

严格输出 JSON 数组，不要输出任何其他内容:
[{"category": "...", "content": "...", "importance": 0.8}]

对话内容:
{conversation}
"""

MEMORY_CONSOLIDATE_PROMPT = """\
你是一个信息整合器。请将以下记忆条目合并精炼为更少的摘要条目。

要求:
1. 合并重复或高度相关的内容
2. 保留最重要的信息，丢弃低价值的细节
3. 每条摘要用简洁的一两句话表述
4. 输出条目数应为输入的 1/3 到 1/2
5. category 统一为 "summary"
6. importance 范围 0.3~1.0

严格输出 JSON 数组:
[{"content": "...", "importance": 0.7}]

待整合的记忆条目:
{memories}
"""


def _recency_score(last_accessed: datetime) -> float:
    """Time-decay score: 1.0 for just accessed, decays to 0.1 over 30 days."""
    now = datetime.now(timezone.utc)
    if last_accessed.tzinfo is None:
        last_accessed = last_accessed.replace(tzinfo=timezone.utc)
    days = (now - last_accessed).total_seconds() / 86400
    return max(0.1, math.exp(-0.05 * days))


def _rank_score(mem: PaperAgentMemory) -> float:
    recency = _recency_score(mem.last_accessed_at)
    count_score = min(mem.access_count / 20.0, 1.0)
    return mem.importance * 0.5 + recency * 0.3 + count_score * 0.2


class MemoryService:

    # ── CRUD ───────────────────────────────────────────────────

    @staticmethod
    async def save(
        db: AsyncSession,
        user_id: int,
        paper_project_id: int | None,
        content: str,
        category: str,
        source: str = "agent_tool",
        importance: float = 0.5,
        source_conversation_id: int | None = None,
    ) -> PaperAgentMemory:
        if category not in VALID_CATEGORIES:
            category = "knowledge"
        mem = PaperAgentMemory(
            user_id=user_id,
            paper_project_id=paper_project_id,
            content=content,
            category=category,
            source=source,
            importance=max(0.0, min(1.0, importance)),
            source_conversation_id=source_conversation_id,
        )
        db.add(mem)
        await db.commit()
        await db.refresh(mem)
        return mem

    @staticmethod
    async def list_memories(
        db: AsyncSession,
        user_id: int,
        paper_project_id: int | None = None,
        category: str | None = None,
    ) -> list[PaperAgentMemory]:
        """写作 Agent 记忆按用户全局隔离，不再按 paper_project_id 过滤。"""
        _ = paper_project_id  # 保留签名兼容旧调用
        stmt = select(PaperAgentMemory).where(PaperAgentMemory.user_id == user_id)
        if category:
            stmt = stmt.where(PaperAgentMemory.category == category)
        stmt = stmt.order_by(PaperAgentMemory.updated_at.desc()).limit(200)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def delete(db: AsyncSession, memory_id: int, user_id: int) -> bool:
        mem = await db.get(PaperAgentMemory, memory_id)
        if not mem or mem.user_id != user_id:
            return False
        await db.delete(mem)
        await db.commit()
        return True

    @staticmethod
    async def update_memory(
        db: AsyncSession,
        memory_id: int,
        user_id: int,
        content: str | None = None,
        importance: float | None = None,
    ) -> PaperAgentMemory | None:
        mem = await db.get(PaperAgentMemory, memory_id)
        if not mem or mem.user_id != user_id:
            return None
        if content is not None:
            mem.content = content
        if importance is not None:
            mem.importance = max(0.0, min(1.0, importance))
        await db.commit()
        await db.refresh(mem)
        return mem

    # ── Retrieval ──────────────────────────────────────────────

    @staticmethod
    async def search(
        db: AsyncSession,
        user_id: int,
        paper_project_id: int | None,
        query: str,
        limit: int | None = None,
    ) -> list[PaperAgentMemory]:
        """Retrieve relevant memories ranked by composite score."""
        max_inject = limit or settings.memory_max_inject
        stmt = select(PaperAgentMemory).where(PaperAgentMemory.user_id == user_id).limit(200)
        result = await db.execute(stmt)
        all_memories = list(result.scalars().all())

        query_lower = query.lower()
        scored: list[tuple[float, PaperAgentMemory]] = []
        for mem in all_memories:
            base = _rank_score(mem)
            if query_lower in mem.content.lower():
                base += 0.3
            scored.append((base, mem))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [mem for _, mem in scored[:max_inject]]

        if top:
            ids = [m.id for m in top]
            await db.execute(
                update(PaperAgentMemory)
                .where(PaperAgentMemory.id.in_(ids))
                .values(
                    access_count=PaperAgentMemory.access_count + 1,
                    last_accessed_at=func.now(),
                )
            )
            await db.commit()

        return top

    @staticmethod
    def format_memories(memories: list[PaperAgentMemory]) -> str:
        if not memories:
            return ""
        parts: list[str] = []
        for m in memories:
            parts.append(f"[{m.category}] {m.content}")
        return "\n".join(parts)

    # ── Auto-extract after conversation ────────────────────────

    @staticmethod
    async def extract_from_conversation(
        db: AsyncSession,
        user_id: int,
        paper_project_id: int | None,
        conversation_id: int,
        messages: list[dict[str, str]],
    ) -> int:
        """Extract structured memories from a finished conversation.

        Returns number of memories created.
        """
        conv_text_parts: list[str] = []
        for msg in messages[-20:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if content:
                conv_text_parts.append(f"{role}: {content[:800]}")
        conv_text = "\n".join(conv_text_parts)
        if len(conv_text) < 50:
            return 0

        prompt = MEMORY_EXTRACT_PROMPT.replace("{conversation}", conv_text)
        llm = LLMService()
        try:
            raw = await llm.chat(prompt, system_prompt="你是一个精确的信息提取器。只输出 JSON。")
        except Exception:
            logger.exception("Memory extraction LLM call failed")
            return 0

        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Memory extraction returned invalid JSON: %s", raw[:200])
            return 0

        if not isinstance(items, list):
            return 0

        count = 0
        for item in items[:5]:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            if not content:
                continue
            category = str(item.get("category", "knowledge"))
            importance = float(item.get("importance", 0.5))

            existing = await MemoryService._find_similar(db, user_id, content)
            if existing:
                existing.content = content
                existing.importance = max(existing.importance, importance)
                existing.source = "auto_extract"
                existing.source_conversation_id = conversation_id
            else:
                await MemoryService.save(
                    db,
                    user_id=user_id,
                    paper_project_id=None,
                    content=content,
                    category=category,
                    source="auto_extract",
                    importance=importance,
                    source_conversation_id=conversation_id,
                )
            count += 1

        await db.commit()
        return count

    @staticmethod
    async def _find_similar(
        db: AsyncSession,
        user_id: int,
        content: str,
    ) -> PaperAgentMemory | None:
        """Naive deduplication: look for memories with significant text overlap."""
        stmt = select(PaperAgentMemory).where(PaperAgentMemory.user_id == user_id)
        result = await db.execute(stmt.limit(200))
        all_mems = result.scalars().all()

        content_lower = content.lower()
        for mem in all_mems:
            existing_lower = mem.content.lower()
            shorter = min(len(content_lower), len(existing_lower))
            if shorter < 10:
                continue
            overlap = sum(
                1
                for w in content_lower.split()
                if w in existing_lower
            )
            total = max(len(content_lower.split()), 1)
            if overlap / total > 0.6:
                return mem
        return None

    # ── Periodic consolidation ─────────────────────────────────

    @staticmethod
    async def consolidate_if_needed(
        db: AsyncSession,
        user_id: int,
        paper_project_id: int | None,
    ) -> int:
        """Consolidate old low-importance memories when count exceeds threshold.

        Returns number of new summary memories created (0 if no consolidation).
        """
        threshold = settings.memory_consolidation_threshold
        stmt = select(func.count()).select_from(PaperAgentMemory).where(
            PaperAgentMemory.user_id == user_id
        )
        total = await db.scalar(stmt) or 0
        if total < threshold:
            return 0

        fetch_stmt = (
            select(PaperAgentMemory)
            .where(
                PaperAgentMemory.user_id == user_id,
                PaperAgentMemory.category != "summary",
            )
        )
        fetch_stmt = fetch_stmt.order_by(PaperAgentMemory.importance.asc()).limit(30)
        result = await db.execute(fetch_stmt)
        candidates = list(result.scalars().all())
        if len(candidates) < 6:
            return 0

        mem_texts = []
        candidate_ids = []
        for m in candidates:
            mem_texts.append(f"[{m.category}, importance={m.importance:.1f}] {m.content}")
            candidate_ids.append(m.id)

        prompt = MEMORY_CONSOLIDATE_PROMPT.replace("{memories}", "\n".join(mem_texts))
        llm = LLMService()
        try:
            raw = await llm.chat(prompt, system_prompt="你是一个精确的信息整合器。只输出 JSON。")
        except Exception:
            logger.exception("Memory consolidation LLM call failed")
            return 0

        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Memory consolidation returned invalid JSON: %s", raw[:200])
            return 0

        if not isinstance(items, list) or not items:
            return 0

        await db.execute(
            delete(PaperAgentMemory).where(PaperAgentMemory.id.in_(candidate_ids))
        )

        count = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            content = str(item.get("content", "")).strip()
            if not content:
                continue
            importance = float(item.get("importance", 0.6))
            db.add(PaperAgentMemory(
                user_id=user_id,
                paper_project_id=None,
                content=content,
                category="summary",
                source="consolidation",
                importance=max(0.3, min(1.0, importance)),
            ))
            count += 1

        await db.commit()
        logger.info(
            "Consolidated %d memories into %d summaries for user=%d",
            len(candidate_ids), count, user_id,
        )
        return count
