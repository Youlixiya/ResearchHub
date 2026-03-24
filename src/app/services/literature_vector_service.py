import re
from collections.abc import Callable
from typing import Any

import fitz
import httpx
from pymilvus import Collection

from app.core.config import settings
from app.core.milvus import ensure_default_collection
from app.services.object_storage import ObjectStorageService


class LiteratureVectorService:
    @staticmethod
    async def _request_embeddings(chunks: list[str]) -> list[list[float]]:
        if not settings.llm_api_key:
            raise ValueError("SiliconFlow API key is not configured")
        payload: dict[str, Any] = {
            "model": settings.embedding_model,
            "input": chunks,
            "encoding_format": "float",
            "dimensions": settings.embedding_dimensions,
        }
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
        base_url = settings.llm_base_url.rstrip("/")
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(f"{base_url}/embeddings", json=payload, headers=headers)
            response.raise_for_status()
        data = response.json()
        vectors = [item.get("embedding", []) for item in data.get("data", [])]
        if len(vectors) != len(chunks):
            raise ValueError("Embedding service returned mismatched vector count")
        return vectors

    @staticmethod
    def _extract_text_from_pdf(pdf_content: bytes) -> str:
        try:
            with fitz.open(stream=pdf_content, filetype="pdf") as doc:
                pages: list[str] = []
                for page in doc:
                    pages.append(page.get_text("text"))
        except Exception as exc:  # pragma: no cover - parser depends on PDF variance
            raise ValueError(f"Failed to parse PDF: {exc}") from exc
        text = "\n".join(pages)
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 1200, overlap: int = 160) -> list[str]:
        if not text:
            return []
        normalized = re.sub(r"[ \t]+", " ", text).strip()
        if not normalized:
            return []
        chunks: list[str] = []
        start = 0
        length = len(normalized)
        while start < length:
            end = min(start + chunk_size, length)
            snippet = normalized[start:end].strip()
            if snippet:
                chunks.append(snippet)
            if end >= length:
                break
            start = max(end - overlap, start + 1)
        return chunks

    @staticmethod
    def _delete_existing_doc_chunks(collection: Collection, doc_id: str) -> None:
        try:
            collection.delete(expr=f'doc_id == "{doc_id}"')
        except Exception:
            # Ignore delete failures to keep indexing resilient.
            return

    @staticmethod
    async def process_literature_pdf(
        literature_id: int,
        project_id: int,
        user_id: int,
        abstract_text: str,
        pdf_uri: str,
        progress_cb: Callable[[int, str, str], None] | None = None,
    ) -> dict[str, int]:
        object_key = ObjectStorageService.parse_minio_uri(pdf_uri)
        if not object_key:
            raise ValueError("PDF is not stored in object storage")

        if progress_cb:
            progress_cb(62, "parse_pdf", "解析 PDF 内容")
        pdf_content = await ObjectStorageService.download_bytes(object_key)
        text = LiteratureVectorService._extract_text_from_pdf(pdf_content)
        if not text:
            raise ValueError("PDF text is empty after parsing")

        if progress_cb:
            progress_cb(72, "chunk_text", "文本分块处理中")
        chunks = LiteratureVectorService._chunk_text(text)
        if not chunks:
            raise ValueError("No chunks generated from PDF")

        if progress_cb:
            progress_cb(84, "embedding", "调用硅基流动 Embedding 模型")
        vectors = await LiteratureVectorService._request_embeddings(chunks)
        if not vectors or not vectors[0]:
            raise ValueError("Embedding vectors are empty")

        abstract_value = (abstract_text or "").strip()
        abstract_vector_count = 0
        abstract_vectors: list[list[float]] = []
        if abstract_value:
            abstract_vectors = await LiteratureVectorService._request_embeddings([abstract_value])
            abstract_vector_count = 1

        if progress_cb:
            progress_cb(94, "indexing", "写入向量数据库 Milvus")
        collection = ensure_default_collection(dim=len(vectors[0]))
        chunk_doc_id = f"u{user_id}:p{project_id}:l{literature_id}:chunk"
        abstract_doc_id = f"u{user_id}:p{project_id}:l{literature_id}:abstract"
        LiteratureVectorService._delete_existing_doc_chunks(collection, chunk_doc_id)
        LiteratureVectorService._delete_existing_doc_chunks(collection, abstract_doc_id)
        collection.insert(
            [
                [chunk_doc_id] * len(chunks),
                chunks,
                vectors,
            ]
        )
        if abstract_vectors:
            collection.insert(
                [
                    [abstract_doc_id],
                    [abstract_value],
                    abstract_vectors,
                ]
            )
        collection.flush()

        return {
            "chunk_count": len(chunks),
            "vector_count": len(vectors) + abstract_vector_count,
            "abstract_vector_count": abstract_vector_count,
        }
