import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user_id
from app.core.database import get_db
from app.schemas.literature import (
    ArxivImportRequest,
    ConferenceImportRequest,
    ImportProgressOut,
    LiteratureCreate,
    LiteratureOut,
    ProjectCreate,
    ProjectOut,
)
from app.services.import_progress_service import ImportProgressService
from app.services.literature_service import MAX_LITERATURE_PDF_UPLOAD_BYTES, LiteratureService
from app.services.object_storage import ObjectStorageService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/literature", tags=["literature"])


@router.post("/projects", response_model=ProjectOut)
async def create_project(
    payload: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ProjectOut:
    try:
        project = await LiteratureService.create_project(db, user_id, payload)
    except ValueError as exc:
        detail = str(exc)
        status_code = 409 if detail == "Project name already exists" else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc
    out = ProjectOut.model_validate(project)
    out.document_count = 0
    return out


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    user_id: int = Depends(get_current_user_id),
) -> list[ProjectOut]:
    projects = await LiteratureService.list_projects(db, user_id, limit=limit)
    return [ProjectOut.model_validate(project) for project in projects]


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict[str, str]:
    try:
        await LiteratureService.delete_project(db, user_id, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}


@router.post("/projects/{project_id}/import-from-pdf", response_model=LiteratureOut)
async def import_literature_from_pdf(
    request: Request,
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> LiteratureOut:
    max_part = min(MAX_LITERATURE_PDF_UPLOAD_BYTES + 2 * 1024 * 1024, 100 * 1024 * 1024)
    form = await request.form(max_part_size=max_part)
    file = form.get("file")
    if file is None:
        raise HTTPException(status_code=400, detail='缺少表单字段 "file"')
    if not hasattr(file, "read"):
        raise HTTPException(status_code=400, detail="无效的上传文件")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file")
    original_filename = getattr(file, "filename", "") or ""
    try:
        item = await LiteratureService.create_literature_from_pdf_upload(
            db, user_id, project_id, raw, original_filename
        )
    except ValueError as exc:
        detail = str(exc)
        status_code = 404 if detail == "Project not found" else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return LiteratureOut.model_validate(item)


@router.post("/", response_model=LiteratureOut)
async def create_literature(
    payload: LiteratureCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> LiteratureOut:
    try:
        item = await LiteratureService.create(db, user_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return LiteratureOut.model_validate(item)


@router.get("/", response_model=list[LiteratureOut])
async def list_literature(
    project_id: int = Query(ge=1),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    user_id: int = Depends(get_current_user_id),
) -> list[LiteratureOut]:
    items = await LiteratureService.list_recent(db, user_id=user_id, project_id=project_id, limit=limit)
    return [LiteratureOut.model_validate(i) for i in items]


@router.delete("/{literature_id}")
async def delete_literature(
    literature_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict[str, str]:
    try:
        await LiteratureService.delete_literature(db, user_id, literature_id)
    except ValueError as exc:
        status_code = 404 if str(exc) == "Literature not found" else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return {"status": "deleted"}


@router.get("/{literature_id}/pdf")
async def render_literature_pdf(
    literature_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Response:
    item = await LiteratureService.get_literature_or_none(db, user_id, literature_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Literature not found")
    try:
        content = await LiteratureService.get_pdf_bytes_for_item(db, item)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    headers = {"Content-Disposition": f'inline; filename="literature-{literature_id}.pdf"'}
    return Response(content=content, media_type="application/pdf", headers=headers)


@router.get("/{literature_id}/thumbnail")
async def literature_thumbnail(
    literature_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Response:
    item = await LiteratureService.get_literature_or_none(db, user_id, literature_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Literature not found")
    if not (item.pdf_url or "").strip():
        raise HTTPException(status_code=404, detail="No PDF for this literature")

    async def _bytes_from_storage() -> bytes | None:
        key = ObjectStorageService.parse_minio_uri((item.thumbnail_url or "").strip())
        if not key:
            return None
        try:
            return await ObjectStorageService.download_bytes(key)
        except ValueError:
            return None

    content = await _bytes_from_storage()
    if content is None:
        await LiteratureService.refresh_thumbnail(db, item)
        await db.refresh(item)
        content = await _bytes_from_storage()
    if not content:
        raise HTTPException(status_code=404, detail="Thumbnail could not be generated")
    return Response(
        content=content,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.post("/{literature_id}/pdf-upload", response_model=LiteratureOut)
async def upload_literature_pdf(
    request: Request,
    literature_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> LiteratureOut:
    # Starlette 默认 multipart 单字段仅 1MB，必须放宽才能上传 PDF
    max_part = min(MAX_LITERATURE_PDF_UPLOAD_BYTES + 2 * 1024 * 1024, 100 * 1024 * 1024)
    form = await request.form(max_part_size=max_part)
    file = form.get("file")
    if file is None:
        raise HTTPException(status_code=400, detail='缺少表单字段 "file"')
    if not hasattr(file, "read"):
        raise HTTPException(status_code=400, detail="无效的上传文件")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file")
    try:
        item = await LiteratureService.upload_user_pdf_file(db, user_id, literature_id, raw)
    except ValueError as exc:
        detail = str(exc)
        status_code = 404 if detail == "Literature not found" else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc
    return LiteratureOut.model_validate(item)


@router.post("/import/arxiv", response_model=LiteratureOut)
async def import_arxiv(
    payload: ArxivImportRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> LiteratureOut:
    progress_id = (payload.progress_id or "").strip()
    if progress_id:
        ImportProgressService.init(progress_id, "已接收导入请求")

    def report(percent: int, step: str, message: str) -> None:
        if progress_id:
            ImportProgressService.update(progress_id, percent, step, message)

    try:
        item = await LiteratureService.import_arxiv(
            db,
            user_id,
            payload.project_id,
            payload.arxiv_id_or_url,
            progress_cb=report if progress_id else None,
        )
    except ValueError as exc:
        detail = str(exc)
        if progress_id:
            ImportProgressService.fail(progress_id, detail)
        status_code = 404 if "Project not found" in detail else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc
    except Exception as exc:
        logger.exception("arXiv import failed (project_id=%s)", payload.project_id)
        msg = str(exc)
        if len(msg) > 500:
            msg = msg[:497] + "..."
        if progress_id:
            ImportProgressService.fail(progress_id, msg)
        raise HTTPException(status_code=500, detail=msg) from exc
    if progress_id:
        ImportProgressService.done(progress_id, "导入完成")
    return LiteratureOut.model_validate(item)


@router.get("/import/progress/{progress_id}", response_model=ImportProgressOut)
async def get_import_progress(progress_id: str, _: int = Depends(get_current_user_id)) -> ImportProgressOut:
    progress = ImportProgressService.get(progress_id)
    if progress is None:
        raise HTTPException(status_code=404, detail="Import progress not found")
    return ImportProgressOut.model_validate(progress)


@router.post("/import/cvf")
async def import_cvf(
    payload: ConferenceImportRequest,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> dict[str, int]:
    count = await LiteratureService.import_cvf(db, payload.conference, payload.year)
    return {"imported": count}


@router.post("/import/openreview")
async def import_openreview(
    payload: ConferenceImportRequest,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> dict[str, int]:
    count = await LiteratureService.import_openreview(db, payload.conference, payload.year)
    return {"imported": count}


@router.post("/import/semantic-scholar")
async def import_semantic_scholar(
    query: str,
    db: AsyncSession = Depends(get_db),
    _: int = Depends(get_current_user_id),
) -> dict[str, int]:
    count = await LiteratureService.search_and_import_semantic_scholar(db, query)
    return {"imported": count}
