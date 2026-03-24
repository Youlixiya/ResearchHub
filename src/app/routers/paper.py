from __future__ import annotations

import io
import json
import zipfile

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user_id
from app.models.paper import PaperFile, PaperProject
from app.models.project_collaborator import CollaboratorRole
from app.schemas.paper import (
    CompileResult,
    FileCreateRequest,
    FileUpdateRequest,
    PaperFileOut,
    PaperTemplateOut,
    ProjectCreateRequest,
    ProjectOut,
    TemplateFileInfo,
)
from app.services.collaboration_service import CollaborationService
from app.services.paper_service import PaperService

router = APIRouter(prefix="/paper", tags=["paper"])


# ── Templates ──────────────────────────────────────────────────

@router.get("/templates", response_model=list[PaperTemplateOut])
async def list_templates(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[PaperTemplateOut]:
    templates = await PaperService.list_templates(db, user_id)
    out = []
    for t in templates:
        files = json.loads(t.files_json or "[]")
        out.append(
            PaperTemplateOut(
                id=t.id,
                name=t.name,
                conference=t.conference,
                description=t.description,
                is_builtin=t.is_builtin,
                files=[TemplateFileInfo(**f) for f in files],
            )
        )
    return out


@router.post("/templates/upload", response_model=PaperTemplateOut)
async def upload_template(
    name: str = Form(...),
    conference: str = Form(default="Custom"),
    description: str = Form(default=""),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> PaperTemplateOut:
    """Upload a custom template as a .zip or single .tex file."""
    content = await file.read()
    files_data: list[dict] = []

    if file.filename and file.filename.endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    fname = info.filename
                    if fname.startswith("__MACOSX") or fname.startswith("."):
                        continue
                    try:
                        fcontent = zf.read(info).decode("utf-8", errors="replace")
                    except Exception:
                        continue
                    files_data.append(
                        {
                            "filename": fname,
                            "content": fcontent,
                            "is_main": fname.endswith("main.tex"),
                        }
                    )
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=400, detail="Invalid zip file") from exc
    else:
        fname = file.filename or "main.tex"
        files_data.append(
            {
                "filename": fname,
                "content": content.decode("utf-8", errors="replace"),
                "is_main": True,
            }
        )

    if not files_data:
        raise HTTPException(status_code=400, detail="No files found in upload")

    has_main = any(f["is_main"] for f in files_data)
    if not has_main:
        files_data[0]["is_main"] = True

    tpl = await PaperService.create_custom_template(
        db, user_id, name, conference, description, files_data
    )
    return PaperTemplateOut(
        id=tpl.id,
        name=tpl.name,
        conference=tpl.conference,
        description=tpl.description,
        is_builtin=tpl.is_builtin,
        files=[TemplateFileInfo(**f) for f in files_data],
    )


# ── Projects ───────────────────────────────────────────────────

@router.post("/projects/upload", response_model=ProjectOut)
async def upload_project(
    name: str = Form(...),
    description: str = Form(default=""),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ProjectOut:
    """Create a new project by uploading a .zip or single .tex file."""
    from app.services.paper_service import encode_binary, is_text_file

    raw = await file.read()
    files_data: list[dict] = []

    if file.filename and file.filename.endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    fname = info.filename
                    if fname.startswith("__MACOSX") or fname.startswith("."):
                        continue
                    file_bytes = zf.read(info)
                    if is_text_file(fname):
                        fcontent = file_bytes.decode("utf-8", errors="replace")
                    else:
                        fcontent = encode_binary(file_bytes)
                    files_data.append(
                        {"filename": fname, "content": fcontent, "is_main": fname.endswith("main.tex")}
                    )
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=400, detail="Invalid zip file") from exc
    else:
        fname = file.filename or "main.tex"
        if is_text_file(fname):
            fcontent = raw.decode("utf-8", errors="replace")
        else:
            fcontent = encode_binary(raw)
        files_data.append({"filename": fname, "content": fcontent, "is_main": True})

    if not files_data:
        raise HTTPException(status_code=400, detail="No files found in upload")

    if not any(f["is_main"] for f in files_data):
        tex_files = [f for f in files_data if f["filename"].endswith(".tex")]
        if tex_files:
            tex_files[0]["is_main"] = True
        else:
            files_data[0]["is_main"] = True

    project = PaperProject(user_id=user_id, name=name, description=description)
    db.add(project)
    await db.flush()

    for fd in files_data:
        db.add(PaperFile(project_id=project.id, filename=fd["filename"], content=fd["content"], is_main=fd["is_main"]))
    await db.commit()
    await db.refresh(project)

    projects = await PaperService.list_projects(db, user_id)
    matched = next((p for p in projects if p["id"] == project.id), None)
    if matched:
        return ProjectOut(**matched)
    return ProjectOut(
        id=project.id, name=project.name, description=project.description,
        template_id=None, file_count=len(files_data),
        created_at=project.created_at.isoformat() if project.created_at else "",
        updated_at=project.updated_at.isoformat() if project.updated_at else "",
    )


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[ProjectOut]:
    return [ProjectOut(**p) for p in await PaperService.list_projects(db, user_id)]


@router.post("/projects", response_model=ProjectOut)
async def create_project(
    payload: ProjectCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> ProjectOut:
    project = await PaperService.create_project(db, user_id, payload)
    projects = await PaperService.list_projects(db, user_id)
    matched = next((p for p in projects if p["id"] == project.id), None)
    if matched:
        return ProjectOut(**matched)
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        template_id=project.template_id,
        file_count=0,
        created_at=project.created_at.isoformat() if project.created_at else "",
        updated_at=project.updated_at.isoformat() if project.updated_at else "",
    )


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    await PaperService.delete_project(db, project_id, user_id)
    return {"ok": True}


# ── Files ──────────────────────────────────────────────────────

@router.get("/projects/{project_id}/files", response_model=list[PaperFileOut])
async def list_files(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[PaperFileOut]:
    await PaperService.get_project(db, project_id, user_id)
    files = await PaperService.list_files(db, project_id)
    return [PaperFileOut.model_validate(f) for f in files]


@router.post("/projects/{project_id}/files", response_model=PaperFileOut)
async def create_file(
    project_id: int,
    payload: FileCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> PaperFileOut:
    await CollaborationService.check_access(db, project_id, user_id, CollaboratorRole.editor)
    f = await PaperService.create_file(db, project_id, payload)
    return PaperFileOut.model_validate(f)


@router.get("/projects/{project_id}/files/{file_id}", response_model=PaperFileOut)
async def get_file(
    project_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> PaperFileOut:
    await PaperService.get_project(db, project_id, user_id)
    f = await PaperService.get_file(db, file_id)
    if f.project_id != project_id:
        raise HTTPException(status_code=404, detail="File not found in this project")
    return PaperFileOut.model_validate(f)


@router.put("/projects/{project_id}/files/{file_id}", response_model=PaperFileOut)
async def update_file(
    project_id: int,
    file_id: int,
    payload: FileUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> PaperFileOut:
    await CollaborationService.check_access(db, project_id, user_id, CollaboratorRole.editor)
    f = await PaperService.get_file(db, file_id)
    if f.project_id != project_id:
        raise HTTPException(status_code=404, detail="File not found in this project")
    f = await PaperService.update_file(db, file_id, payload)
    return PaperFileOut.model_validate(f)


@router.delete("/projects/{project_id}/files/{file_id}")
async def delete_file(
    project_id: int,
    file_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    await CollaborationService.check_access(db, project_id, user_id, CollaboratorRole.editor)
    f = await PaperService.get_file(db, file_id)
    if f.project_id != project_id:
        raise HTTPException(status_code=404, detail="File not found in this project")
    await PaperService.delete_file(db, file_id)
    return {"ok": True}


# ── Compile ────────────────────────────────────────────────────

@router.post("/projects/{project_id}/compile", response_model=CompileResult)
async def compile_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> CompileResult:
    pdf_bytes, log_text = await PaperService.compile_project(db, project_id, user_id)
    if pdf_bytes:
        return CompileResult(success=True, log=log_text, pdf_url=f"/api/v1/paper/projects/{project_id}/pdf")
    return CompileResult(success=False, log=log_text)


@router.get("/projects/{project_id}/pdf")
async def get_project_pdf(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Response:
    pdf_bytes, log_text = await PaperService.compile_project(db, project_id, user_id)
    if not pdf_bytes:
        raise HTTPException(status_code=422, detail=f"Compilation failed:\n{log_text[:2000]}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=paper_{project_id}.pdf"},
    )


# ── Upload files to project ───────────────────────────────────

@router.post("/projects/{project_id}/upload", response_model=list[PaperFileOut])
async def upload_files_to_project(
    project_id: int,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[PaperFileOut]:
    from app.services.paper_service import encode_binary, is_text_file

    await CollaborationService.check_access(db, project_id, user_id, CollaboratorRole.editor)
    created = []
    for upload in files:
        raw = await upload.read()
        fname = upload.filename or "uploaded.tex"
        if is_text_file(fname):
            content = raw.decode("utf-8", errors="replace")
        else:
            content = encode_binary(raw)
        f = await PaperService.create_file(
            db,
            project_id,
            FileCreateRequest(filename=fname, content=content, is_main=False),
        )
        created.append(PaperFileOut.model_validate(f))
    return created
