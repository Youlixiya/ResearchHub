import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from pymilvus import Collection
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.milvus import ensure_default_collection
from app.models.conversation import Conversation, ConversationMessage
from app.models.literature import Literature
from app.models.project import ComputeProject
from app.schemas.assistant import (
    RetrievedChunkItem,
    RetrievedLiteratureItem,
    RetrievalTrace,
)
from app.services.literature_vector_service import LiteratureVectorService
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)


@dataclass
class RetrievalParams:
    abstract_threshold: float = 0.0
    chunk_threshold: float = 0.0
    abstract_top_k: int = 40
    chunk_top_k: int = 50
    rerank_top_n: int = 20
    max_context_chunks: int = 8
    max_selected_literature: int = 6


class AssistantService:
    def __init__(self) -> None:
        self._doc_pattern = re.compile(r"^u(?P<uid>\d+):p(?P<pid>\d+):l(?P<lid>\d+):(?P<kind>chunk|abstract)$")

    def _parse_doc_id(self, doc_id: str) -> tuple[int, int, int, str] | None:
        match = self._doc_pattern.match(doc_id)
        if not match:
            return None
        return (
            int(match.group("uid")),
            int(match.group("pid")),
            int(match.group("lid")),
            match.group("kind"),
        )

    @staticmethod
    async def _rerank_api(query: str, documents: list[str], top_n: int = 20) -> list[dict[str, object]]:
        if not documents:
            return []
        base_url = settings.llm_base_url.rstrip("/")
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
        payload = {
            "model": settings.rerank_model,
            "query": query,
            "documents": documents,
            "top_n": min(top_n, len(documents)),
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{base_url}/rerank", json=payload, headers=headers)
            response.raise_for_status()
        data = response.json()
        return [
            {"index": r["index"], "relevance_score": r.get("relevance_score", 0.0)}
            for r in data.get("results", [])
        ]

    @staticmethod
    async def _rerank_items(
        query: str,
        items: list[dict[str, object]],
        top_n: int = 20,
        threshold: float = 0.0,
    ) -> list[dict[str, object]]:
        if not items:
            return []
        documents = [str(it.get("text", "")) for it in items]
        try:
            rerank_results = await AssistantService._rerank_api(query, documents, top_n=top_n)
        except Exception:
            items_sorted = sorted(items, key=lambda x: float(x.get("score", 0.0)), reverse=True)
            for _i, it in enumerate(items_sorted):
                it["rerank_score"] = float(it.get("score", 0.0))
            return items_sorted[:top_n]

        reranked: list[dict[str, object]] = []
        for rr in rerank_results:
            idx = int(rr["index"])
            score = float(rr["relevance_score"])
            if score < threshold:
                continue
            if 0 <= idx < len(items):
                entry = {**items[idx], "rerank_score": score}
                reranked.append(entry)
        return reranked

    def _search_collection_sync(
        self,
        collection: Collection,
        query_vector: Sequence[float],
        candidate_doc_ids: list[str],
        limit: int,
    ) -> list[dict[str, object]]:
        """Synchronous Milvus search — meant to be called via asyncio.to_thread."""
        if not candidate_doc_ids:
            return []
        ids_literal = ",".join([f'"{doc_id}"' for doc_id in candidate_doc_ids])
        expr = f"doc_id in [{ids_literal}]"
        hits = collection.search(
            data=[list(query_vector)],
            anns_field="embedding",
            param={"metric_type": "COSINE", "params": {"ef": 128}},
            limit=limit,
            expr=expr,
            output_fields=["doc_id", "chunk_text"],
        )
        found: list[dict[str, object]] = []
        if not hits:
            return found
        for hit in hits[0]:
            entity = hit.entity
            found.append(
                {
                    "doc_id": str(entity.get("doc_id", "")),
                    "text": str(entity.get("chunk_text", "")),
                    "score": float(hit.distance),
                }
            )
        return found

    async def _search_collection(
        self,
        collection: Collection,
        query_vector: Sequence[float],
        candidate_doc_ids: list[str],
        limit: int,
    ) -> list[dict[str, object]]:
        return await asyncio.to_thread(
            self._search_collection_sync, collection, query_vector, candidate_doc_ids, limit,
        )

    async def retrieve_passages_for_paper_agent(
        self,
        db: AsyncSession,
        user_id: int,
        literature_project_id: int,
        query: str,
        params: RetrievalParams | None = None,
    ) -> str:
        """摘要+块级检索，返回供写作 Agent 阅读的纯文本（不调用对话 LLM）。"""
        p = params or RetrievalParams()
        project_stmt = select(ComputeProject).where(
            ComputeProject.id == literature_project_id,
            ComputeProject.user_id == user_id,
        )
        project = (await db.execute(project_stmt)).scalar_one_or_none()
        if project is None:
            raise ValueError("文献项目不存在或无权访问")

        literature_stmt = (
            select(Literature)
            .where(Literature.project_id == literature_project_id)
            .order_by(Literature.id.desc())
            .limit(500)
        )
        literatures = list((await db.execute(literature_stmt)).scalars().all())
        if not literatures:
            raise ValueError("该文献项目下暂无文献，请先导入文献并完成向量化")

        query_vector = (await LiteratureVectorService._request_embeddings([query]))[0]
        collection = await asyncio.to_thread(ensure_default_collection, len(query_vector))

        abstract_doc_ids = [
            f"u{user_id}:p{literature_project_id}:l{item.id}:abstract" for item in literatures
        ]
        abstract_hits = await self._search_collection(
            collection, query_vector, abstract_doc_ids, limit=p.abstract_top_k
        )
        reranked_abstracts = await self._rerank_items(
            query,
            abstract_hits,
            top_n=p.rerank_top_n,
            threshold=p.abstract_threshold,
        )

        selected_literature_ids: list[int] = []
        seen_lit_ids: set[int] = set()
        for hit in reranked_abstracts:
            parsed = self._parse_doc_id(str(hit.get("doc_id", "")))
            if not parsed:
                continue
            _, _, literature_id, kind = parsed
            if kind != "abstract" or literature_id in seen_lit_ids:
                continue
            seen_lit_ids.add(literature_id)
            selected_literature_ids.append(literature_id)
            if len(selected_literature_ids) >= p.max_selected_literature:
                break

        if not selected_literature_ids:
            selected_literature_ids = [item.id for item in literatures[:3]]

        chunk_doc_ids = [
            f"u{user_id}:p{literature_project_id}:l{lid}:chunk" for lid in selected_literature_ids
        ]
        chunk_hits = await self._search_collection(
            collection, query_vector, chunk_doc_ids, limit=p.chunk_top_k
        )
        reranked_chunks = await self._rerank_items(
            query,
            chunk_hits,
            top_n=p.rerank_top_n,
            threshold=p.chunk_threshold,
        )

        used_context_chunks: list[RetrievedChunkItem] = []
        for index, hit in enumerate(reranked_chunks):
            parsed = self._parse_doc_id(str(hit.get("doc_id", "")))
            if not parsed:
                continue
            _, _, literature_id, kind = parsed
            if kind != "chunk":
                continue
            item = RetrievedChunkItem(
                literature_id=literature_id,
                score=float(hit.get("rerank_score", 0.0)),
                text=str(hit.get("text", ""))[:1200],
            )
            if index < p.max_context_chunks:
                used_context_chunks.append(item)

        context_blocks: list[str] = []
        for idx, chunk in enumerate(used_context_chunks, start=1):
            title_hint = next(
                (lit.title for lit in literatures if lit.id == chunk.literature_id),
                f"id={chunk.literature_id}",
            )
            context_blocks.append(
                f"[片段 {idx}] 《{title_hint[:80]}》 literature_id={chunk.literature_id}, "
                f"score={chunk.score:.3f}\n{chunk.text}"
            )
        if context_blocks:
            return "\n\n".join(context_blocks)
        return "未检索到相关文献片段，可尝试更换查询词或确认文献已向量化。"

    async def ask_stream(
        self,
        db: AsyncSession,
        user_id: int,
        project_id: int,
        query: str,
        conversation_id: int | None = None,
        params: RetrievalParams | None = None,
        llm_model: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Async generator that yields SSE-ready dicts for each processing step."""

        p = params or RetrievalParams()
        llm = LLMService(model=llm_model) if llm_model else LLMService()

        # Validate project
        project_stmt = select(ComputeProject).where(ComputeProject.id == project_id, ComputeProject.user_id == user_id)
        project = (await db.execute(project_stmt)).scalar_one_or_none()
        if project is None:
            raise ValueError("Project not found")

        literature_stmt = (
            select(Literature)
            .where(Literature.project_id == project_id)
            .order_by(Literature.id.desc())
            .limit(500)
        )
        literatures = list((await db.execute(literature_stmt)).scalars().all())
        if not literatures:
            raise ValueError("No literature in selected project")

        # Ensure / create conversation in DB
        conv: Conversation | None = None
        if conversation_id:
            conv = (
                await db.execute(
                    select(Conversation).where(
                        Conversation.id == conversation_id,
                        Conversation.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()

        if conv is None:
            conv = Conversation(
                user_id=user_id,
                project_id=project_id,
                project_name=project.name,
                title=query[:60].strip() or "新对话",
            )
            db.add(conv)
            await db.commit()
            await db.refresh(conv)

        conv_id = conv.id
        conv_title = conv.title
        project_name = conv.project_name

        # Step 1: embedding
        yield {"type": "step", "step": "embedding", "message": "正在生成查询向量..."}
        query_vector = (await LiteratureVectorService._request_embeddings([query]))[0]
        collection = await asyncio.to_thread(ensure_default_collection, len(query_vector))

        # Step 2: abstract search
        yield {"type": "step", "step": "abstract_search", "message": f"正在检索 {len(literatures)} 篇文献摘要 (top-{p.abstract_top_k})..."}
        abstract_doc_ids = [f"u{user_id}:p{project_id}:l{item.id}:abstract" for item in literatures]
        abstract_hits = await self._search_collection(collection, query_vector, abstract_doc_ids, limit=p.abstract_top_k)

        # Step 3: abstract rerank
        threshold_hint = f"，阈值 ≥ {p.abstract_threshold}" if p.abstract_threshold > 0 else ""
        yield {"type": "step", "step": "abstract_rerank", "message": f"正在对 {len(abstract_hits)} 条摘要 Rerank{threshold_hint}..."}
        reranked_abstracts = await self._rerank_items(
            query, abstract_hits, top_n=p.rerank_top_n, threshold=p.abstract_threshold,
        )

        title_map = {item.id: item.title for item in literatures}
        abstract_candidates: list[RetrievedLiteratureItem] = []
        selected_literature_ids: list[int] = []
        seen_lit_ids: set[int] = set()
        for hit in reranked_abstracts:
            parsed = self._parse_doc_id(str(hit.get("doc_id", "")))
            if not parsed:
                continue
            _, _, literature_id, kind = parsed
            if kind != "abstract" or literature_id in seen_lit_ids:
                continue
            seen_lit_ids.add(literature_id)
            selected_literature_ids.append(literature_id)
            abstract_candidates.append(
                RetrievedLiteratureItem(
                    literature_id=literature_id,
                    title=title_map.get(literature_id, f"literature-{literature_id}"),
                    score=float(hit.get("rerank_score", 0.0)),
                    abstract_preview=str(hit.get("text", ""))[:220],
                )
            )
            if len(selected_literature_ids) >= p.max_selected_literature:
                break

        if not selected_literature_ids:
            selected_literature_ids = [item.id for item in literatures[:3]]

        # Step 4: chunk search
        yield {"type": "step", "step": "chunk_search", "message": f"正在对 {len(selected_literature_ids)} 篇文献块级检索 (top-{p.chunk_top_k})..."}
        chunk_doc_ids = [f"u{user_id}:p{project_id}:l{lid}:chunk" for lid in selected_literature_ids]
        chunk_hits = await self._search_collection(collection, query_vector, chunk_doc_ids, limit=p.chunk_top_k)

        # Step 5: chunk rerank
        threshold_hint = f"，阈值 ≥ {p.chunk_threshold}" if p.chunk_threshold > 0 else ""
        yield {"type": "step", "step": "chunk_rerank", "message": f"正在对 {len(chunk_hits)} 个文档块 Rerank{threshold_hint}..."}
        reranked_chunks = await self._rerank_items(
            query, chunk_hits, top_n=p.rerank_top_n, threshold=p.chunk_threshold,
        )

        chunk_candidates: list[RetrievedChunkItem] = []
        used_context_chunks: list[RetrievedChunkItem] = []
        for index, hit in enumerate(reranked_chunks):
            parsed = self._parse_doc_id(str(hit.get("doc_id", "")))
            if not parsed:
                continue
            _, _, literature_id, kind = parsed
            if kind != "chunk":
                continue
            item = RetrievedChunkItem(
                literature_id=literature_id,
                score=float(hit.get("rerank_score", 0.0)),
                text=str(hit.get("text", ""))[:1200],
            )
            chunk_candidates.append(item)
            if index < p.max_context_chunks:
                used_context_chunks.append(item)

        retrieval = RetrievalTrace(
            query=query,
            abstract_candidates=abstract_candidates,
            selected_literature_ids=selected_literature_ids,
            chunk_candidates=chunk_candidates[:20],
            used_context_chunks=used_context_chunks,
        )
        yield {
            "type": "meta",
            "conversation_id": conv_id,
            "conversation_title": conv_title,
            "project_name": project_name,
            "retrieval": retrieval,
        }

        # Step 6: LLM streaming
        context_blocks: list[str] = []
        for idx, chunk in enumerate(used_context_chunks, start=1):
            context_blocks.append(
                f"[Context {idx}] (literature_id={chunk.literature_id}, score={chunk.score:.3f})\n{chunk.text}"
            )
        context_text = "\n\n".join(context_blocks) if context_blocks else "No relevant context retrieved."
        prompt = (
            "你是科研助手。请基于给定文献片段回答问题，并明确区分'依据片段结论'和'你的建议'。\n\n"
            f"用户问题:\n{query}\n\n"
            f"检索片段:\n{context_text}\n\n"
            "回答要求:\n"
            "1) 先给简要结论；\n"
            "2) 再给分点分析与可执行建议；\n"
            "3) 标注风险和不确定性；\n"
            "4) 不要编造未在上下文出现的事实。\n"
            "5) 请使用 Markdown 格式输出回答。"
        )

        yield {"type": "step", "step": "generating", "message": f"正在使用 {llm.model} 生成回答..."}

        full_answer = ""
        try:
            async for token in llm.chat_stream(prompt):
                full_answer += token
                yield {"type": "token", "content": token}
        except Exception as exc:
            logger.exception("LLM streaming failed")
            yield {"type": "error", "message": f"LLM 生成失败: {exc}"}
            return

        # Persist message to DB
        try:
            msg = ConversationMessage(
                conversation_id=conv_id,
                role="pair",
                query=query,
                answer=full_answer,
                model=llm.model,
                retrieval_json=json.dumps(retrieval.model_dump(), ensure_ascii=False),
            )
            db.add(msg)

            msg_count_stmt = select(ConversationMessage).where(
                ConversationMessage.conversation_id == conv_id
            )
            existing = (await db.execute(msg_count_stmt)).scalars().all()
            if len(existing) == 0:
                short_query = query[:50].strip()
                conv.title = f"{short_query} · {project_name}"
                conv_title = conv.title

            await db.commit()
        except Exception:
            logger.exception("Failed to persist message")

        yield {"type": "done", "model": llm.model, "answer": full_answer, "conversation_id": conv_id, "conversation_title": conv_title}
