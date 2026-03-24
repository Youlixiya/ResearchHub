import asyncio
import logging
from collections.abc import Callable

from sqlalchemy import delete, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.literature import Literature
from app.models.project import ComputeProject
from app.schemas.literature import LiteratureCreate, ProjectCreate
from app.services.importers.arxiv_importer import fetch_arxiv_metadata
from app.services.importers.cvf_importer import fetch_cvf_papers
from app.services.importers.openreview_importer import fetch_openreview_papers
from app.services.importers.semantic_scholar import search_semantic_scholar
from app.services.literature_pdf_meta import infer_literature_from_pdf
from app.services.literature_pdf_thumb import pdf_first_page_jpeg
from app.services.literature_vector_service import LiteratureVectorService
from app.services.object_storage import ObjectStorageService


MAX_LITERATURE_PDF_UPLOAD_BYTES = 80 * 1024 * 1024

logger = logging.getLogger(__name__)


class LiteratureService:
    @staticmethod
    async def create_project(db: AsyncSession, user_id: int, payload: ProjectCreate) -> ComputeProject:
        normalized_name = payload.name.strip()
        if not normalized_name:
            raise ValueError("Project name cannot be empty")

        existing_stmt = select(ComputeProject).where(
            ComputeProject.user_id == user_id,
            func.lower(ComputeProject.name) == normalized_name.lower(),
        )
        existing_project = (await db.execute(existing_stmt)).scalar_one_or_none()
        if existing_project is not None:
            raise ValueError("Project name already exists")

        entity = ComputeProject(user_id=user_id, name=normalized_name, description=payload.description.strip())
        db.add(entity)
        await db.commit()
        await db.refresh(entity)
        return entity

    @staticmethod
    async def list_projects(db: AsyncSession, user_id: int, limit: int = 100) -> list[ComputeProject]:
        stmt = (
            select(ComputeProject, func.count(Literature.id).label("document_count"))
            .outerjoin(Literature, Literature.project_id == ComputeProject.id)
            .where(ComputeProject.user_id == user_id)
            .group_by(ComputeProject.id)
            .order_by(desc(ComputeProject.id))
            .limit(limit)
        )
        result = await db.execute(stmt)
        rows = result.all()
        projects: list[ComputeProject] = []
        for project, document_count in rows:
            setattr(project, "document_count", int(document_count or 0))
            projects.append(project)
        return projects

    @staticmethod
    async def get_project_or_none(db: AsyncSession, user_id: int, project_id: int) -> ComputeProject | None:
        stmt = select(ComputeProject).where(ComputeProject.id == project_id, ComputeProject.user_id == user_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def delete_project(db: AsyncSession, user_id: int, project_id: int) -> None:
        project = await LiteratureService.get_project_or_none(db, user_id, project_id)
        if project is None:
            raise ValueError("Project not found")

        await db.execute(delete(Literature).where(Literature.project_id == project_id))
        await db.delete(project)
        await db.commit()

    @staticmethod
    async def delete_literature(db: AsyncSession, user_id: int, literature_id: int) -> Literature:
        item = await LiteratureService.get_literature_or_none(db, user_id, literature_id)
        if item is None:
            raise ValueError("Literature not found")

        for uri in ((item.pdf_url or "").strip(), (item.thumbnail_url or "").strip()):
            object_key = ObjectStorageService.parse_minio_uri(uri)
            if object_key:
                await ObjectStorageService.delete_object_if_exists(object_key)

        await db.delete(item)
        await db.commit()
        return item

    @staticmethod
    async def create(db: AsyncSession, user_id: int, payload: LiteratureCreate) -> Literature:
        project = await LiteratureService.get_project_or_none(db, user_id, payload.project_id)
        if project is None:
            raise ValueError("Project not found")
        entity = Literature(**payload.model_dump())
        db.add(entity)
        await db.commit()
        await db.refresh(entity)
        return entity

    @staticmethod
    async def list_recent(db: AsyncSession, user_id: int, project_id: int, limit: int = 100) -> list[Literature]:
        stmt = (
            select(Literature)
            .join(ComputeProject, ComputeProject.id == Literature.project_id)
            .where(Literature.project_id == project_id, ComputeProject.user_id == user_id)
            .order_by(desc(Literature.id))
            .limit(limit)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_literature_or_none(db: AsyncSession, user_id: int, literature_id: int) -> Literature | None:
        stmt = (
            select(Literature)
            .join(ComputeProject, ComputeProject.id == Literature.project_id)
            .where(Literature.id == literature_id, ComputeProject.user_id == user_id)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def ensure_pdf_cached_in_object_storage(db: AsyncSession, item: Literature) -> str:
        pdf_url = (item.pdf_url or "").strip()
        if not pdf_url:
            raise ValueError("Literature has no PDF URL")

        existing_object_key = ObjectStorageService.parse_minio_uri(pdf_url)
        if existing_object_key:
            return pdf_url

        object_key = ObjectStorageService.build_object_key(
            source=item.source,
            source_id=item.source_id,
            fallback_id=item.id,
        )
        minio_uri = await ObjectStorageService.upload_pdf_from_url(pdf_url, object_key)
        item.pdf_url = minio_uri
        db.add(item)
        await db.commit()
        return minio_uri

    @staticmethod
    async def get_pdf_bytes_for_item(db: AsyncSession, item: Literature) -> bytes:
        minio_uri = await LiteratureService.ensure_pdf_cached_in_object_storage(db, item)
        object_key = ObjectStorageService.parse_minio_uri(minio_uri)
        if not object_key:
            raise ValueError("PDF is not stored in object storage")
        try:
            return await ObjectStorageService.download_bytes(object_key)
        except ValueError as exc:
            detail = str(exc)
            if "NoSuchKey" not in detail:
                raise

            # Self-heal: object is missing in MinIO, try to recover from source metadata.
            if item.source == "arxiv" and (item.source_id or "").strip():
                fallback_url = f"https://arxiv.org/pdf/{item.source_id}.pdf"
                repaired_uri = await ObjectStorageService.upload_pdf_from_url(fallback_url, object_key)
                item.pdf_url = repaired_uri
                db.add(item)
                await db.commit()
                return await ObjectStorageService.download_bytes(object_key)

            raise ValueError("PDF object missing in storage and cannot be auto-recovered") from exc

    @staticmethod
    async def refresh_thumbnail(db: AsyncSession, item: Literature) -> None:
        if not (item.pdf_url or "").strip():
            return
        try:
            pdf_bytes = await LiteratureService.get_pdf_bytes_for_item(db, item)
        except ValueError:
            return
        try:
            jpeg = await asyncio.to_thread(pdf_first_page_jpeg, pdf_bytes)
        except ValueError:
            return
        thumb_key = ObjectStorageService.build_literature_thumbnail_key(item.id)
        uri = await ObjectStorageService.upload_jpeg_bytes(thumb_key, jpeg)
        item.thumbnail_url = uri
        db.add(item)
        await db.commit()

    @staticmethod
    async def upload_user_pdf_file(
        db: AsyncSession,
        user_id: int,
        literature_id: int,
        file_content: bytes,
    ) -> Literature:
        if len(file_content) > MAX_LITERATURE_PDF_UPLOAD_BYTES:
            mb = MAX_LITERATURE_PDF_UPLOAD_BYTES // (1024 * 1024)
            raise ValueError(f"PDF 超过最大体积限制（{mb} MB）")
        item = await LiteratureService.get_literature_or_none(db, user_id, literature_id)
        if item is None:
            raise ValueError("Literature not found")
        for uri in ((item.pdf_url or "").strip(), (item.thumbnail_url or "").strip()):
            key = ObjectStorageService.parse_minio_uri(uri)
            if key:
                await ObjectStorageService.delete_object_if_exists(key)
        object_key = ObjectStorageService.build_user_upload_pdf_key(literature_id)
        minio_uri = await ObjectStorageService.upload_pdf_bytes(object_key, file_content)
        item.pdf_url = minio_uri
        item.thumbnail_url = ""
        if item.source in ("", "manual") and not (item.source_id or "").strip():
            item.source = "user_upload"
            item.source_id = f"local-{literature_id}"
        db.add(item)
        await db.commit()
        await db.refresh(item)
        await LiteratureService.refresh_thumbnail(db, item)
        await db.refresh(item)
        try:
            await LiteratureVectorService.process_literature_pdf(
                literature_id=item.id,
                project_id=item.project_id,
                user_id=user_id,
                abstract_text=item.abstract,
                pdf_uri=item.pdf_url,
                progress_cb=None,
            )
        except Exception:
            logger.exception(
                "Literature vector indexing failed after user PDF upload (literature_id=%s)",
                item.id,
            )
        return item

    @staticmethod
    async def create_literature_from_pdf_upload(
        db: AsyncSession,
        user_id: int,
        project_id: int,
        file_content: bytes,
        original_filename: str = "",
    ) -> Literature:
        if len(file_content) > MAX_LITERATURE_PDF_UPLOAD_BYTES:
            mb = MAX_LITERATURE_PDF_UPLOAD_BYTES // (1024 * 1024)
            raise ValueError(f"PDF 超过最大体积限制（{mb} MB）")
        project = await LiteratureService.get_project_or_none(db, user_id, project_id)
        if project is None:
            raise ValueError("Project not found")
        try:
            title, authors, abstract = await asyncio.to_thread(
                infer_literature_from_pdf, file_content, original_filename
            )
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

        entity = Literature(
            project_id=project_id,
            title=title,
            authors=authors,
            abstract=abstract,
            source="pdf_upload",
            source_id="",
            pdf_url="",
            tags="",
        )
        db.add(entity)
        await db.commit()
        await db.refresh(entity)

        entity.source_id = f"pdf-{entity.id}"
        object_key = ObjectStorageService.build_user_upload_pdf_key(entity.id)
        minio_uri = await ObjectStorageService.upload_pdf_bytes(object_key, file_content)
        entity.pdf_url = minio_uri
        entity.thumbnail_url = ""
        db.add(entity)
        await db.commit()
        await db.refresh(entity)

        try:
            await LiteratureService.refresh_thumbnail(db, entity)
        except Exception:
            logger.exception("PDF 导入：缩略图失败 literature_id=%s", entity.id)
        await db.refresh(entity)
        try:
            await LiteratureVectorService.process_literature_pdf(
                literature_id=entity.id,
                project_id=project_id,
                user_id=user_id,
                abstract_text=entity.abstract,
                pdf_uri=entity.pdf_url,
                progress_cb=None,
            )
        except Exception:
            logger.exception("PDF 导入：向量化失败 literature_id=%s", entity.id)
        return entity

    @staticmethod
    async def import_arxiv(
        db: AsyncSession,
        user_id: int,
        project_id: int,
        arxiv_id_or_url: str,
        progress_cb: Callable[[int, str, str], None] | None = None,
    ) -> Literature:
        project = await LiteratureService.get_project_or_none(db, user_id, project_id)
        if project is None:
            raise ValueError("Project not found")
        if progress_cb:
            progress_cb(10, "fetch_metadata", "获取 arXiv 元数据")

        data = fetch_arxiv_metadata(arxiv_id_or_url)
        data["project_id"] = project_id

        if progress_cb:
            progress_cb(22, "check_duplicate", "检查文献是否已存在")
        duplicate_stmt = select(Literature).where(
            Literature.project_id == project_id,
            Literature.source == "arxiv",
            Literature.source_id == data.get("source_id", ""),
        )
        duplicate = (await db.execute(duplicate_stmt)).scalar_one_or_none()
        if duplicate is not None:
            if progress_cb:
                progress_cb(100, "done", "文献已存在，已返回现有记录")
            return duplicate

        raw_pdf_url = (data.get("pdf_url") or "").strip()
        if raw_pdf_url:
            if progress_cb:
                progress_cb(44, "upload_pdf", "下载 PDF 并上传对象存储")
            object_key = ObjectStorageService.build_object_key(
                source="arxiv",
                source_id=data.get("source_id", ""),
            )
            try:
                data["pdf_url"] = await ObjectStorageService.upload_pdf_from_url(raw_pdf_url, object_key)
            except ValueError as exc:
                logger.warning(
                    "arXiv PDF 未能写入 MinIO，保留 arxiv.org 直链（可在打开 PDF 时再缓存）: %s",
                    exc,
                )
                data["pdf_url"] = raw_pdf_url

        entity = Literature(**data)
        db.add(entity)
        await db.commit()
        await db.refresh(entity)

        vector_ok = False
        if entity.pdf_url:
            try:
                await LiteratureVectorService.process_literature_pdf(
                    literature_id=entity.id,
                    project_id=project_id,
                    user_id=user_id,
                    abstract_text=entity.abstract,
                    pdf_uri=entity.pdf_url,
                    progress_cb=progress_cb,
                )
                vector_ok = True
            except Exception:
                logger.exception(
                    "arXiv 导入：向量化失败（literature_id=%s），文献记录与 PDF 已保留",
                    entity.id,
                )
            try:
                await LiteratureService.refresh_thumbnail(db, entity)
            except Exception:
                logger.exception(
                    "arXiv 导入：缩略图生成失败（literature_id=%s）",
                    entity.id,
                )
        if progress_cb:
            done_msg = (
                "导入、分块与向量化完成"
                if vector_ok
                else "导入完成：PDF 已保存；向量化或缩略图失败（可检查 LLM_API_KEY、Milvus、MinIO 日志）"
            )
            progress_cb(100, "done", done_msg)
        return entity

    @staticmethod
    async def import_cvf(db: AsyncSession, conference: str, year: int) -> int:
        papers = await fetch_cvf_papers(conference=conference, year=year)
        for p in papers:
            db.add(Literature(**p))
        await db.commit()
        return len(papers)

    @staticmethod
    async def import_openreview(db: AsyncSession, venue: str, year: int) -> int:
        papers = await fetch_openreview_papers(venue=venue, year=year)
        for p in papers:
            db.add(Literature(**p))
        await db.commit()
        return len(papers)

    @staticmethod
    async def search_and_import_semantic_scholar(db: AsyncSession, query: str) -> int:
        papers = await search_semantic_scholar(query=query)
        for p in papers:
            db.add(Literature(**p))
        await db.commit()
        return len(papers)
