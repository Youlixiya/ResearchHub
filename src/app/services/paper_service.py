from __future__ import annotations

import asyncio
import base64
import json
import os
import tempfile

from fastapi import HTTPException
from sqlalchemy import delete, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper import PaperFile, PaperProject, PaperTemplate
from app.models.project_collaborator import CollaboratorStatus, ProjectCollaborator
from app.schemas.paper import FileCreateRequest, FileUpdateRequest, ProjectCreateRequest
from app.services.paper_templates import get_seed_templates

BINARY_PREFIX = "data:application/octet-stream;base64,"

TEXT_EXTENSIONS = frozenset({
    ".tex", ".bib", ".bst", ".cls", ".sty", ".bbl", ".txt", ".md",
    ".cfg", ".def", ".fd", ".dtx", ".ins", ".ltx", ".csv", ".tsv",
    ".log", ".aux", ".toc", ".lof", ".lot", ".idx", ".ist", ".gls",
})


def is_text_file(filename: str) -> bool:
    _, ext = os.path.splitext(filename.lower())
    return ext in TEXT_EXTENSIONS


def encode_binary(data: bytes) -> str:
    return BINARY_PREFIX + base64.b64encode(data).decode("ascii")


def decode_binary(content: str) -> bytes:
    return base64.b64decode(content[len(BINARY_PREFIX):])


def is_binary_content(content: str) -> bool:
    return content.startswith(BINARY_PREFIX)


class PaperService:

    # ── Templates ──────────────────────────────────────────────

    @staticmethod
    async def seed_builtin_templates(db: AsyncSession) -> None:
        seed_data = get_seed_templates()
        for tpl_data in seed_data:
            stmt = select(PaperTemplate).where(
                PaperTemplate.is_builtin.is_(True),
                PaperTemplate.name == tpl_data["name"],
            )
            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()
            if existing:
                existing.files_json = tpl_data["files_json"]
                existing.description = tpl_data["description"]
                existing.conference = tpl_data["conference"]
            else:
                db.add(PaperTemplate(**tpl_data))
        await db.commit()

    @staticmethod
    async def list_templates(db: AsyncSession, user_id: int) -> list[PaperTemplate]:
        stmt = (
            select(PaperTemplate)
            .where((PaperTemplate.is_builtin.is_(True)) | (PaperTemplate.user_id == user_id))
            .order_by(PaperTemplate.id)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_custom_template(
        db: AsyncSession,
        user_id: int,
        name: str,
        conference: str,
        description: str,
        files: list[dict],
    ) -> PaperTemplate:
        tpl = PaperTemplate(
            name=name,
            conference=conference,
            description=description,
            is_builtin=False,
            user_id=user_id,
            files_json=json.dumps(files, ensure_ascii=False),
        )
        db.add(tpl)
        await db.commit()
        await db.refresh(tpl)
        return tpl

    # ── Projects ───────────────────────────────────────────────

    @staticmethod
    async def list_projects(db: AsyncSession, user_id: int) -> list[dict]:
        # Own projects + projects shared to user (accepted)
        shared_ids_q = (
            select(ProjectCollaborator.project_id)
            .where(
                ProjectCollaborator.user_id == user_id,
                ProjectCollaborator.status == CollaboratorStatus.accepted,
            )
        )
        stmt = (
            select(PaperProject)
            .where(
                or_(
                    PaperProject.user_id == user_id,
                    PaperProject.id.in_(shared_ids_q),
                )
            )
            .order_by(desc(PaperProject.created_at))
        )
        result = await db.execute(stmt)
        projects = list(result.scalars().all())

        out = []
        for p in projects:
            file_count = await db.scalar(
                select(func.count()).select_from(PaperFile).where(PaperFile.project_id == p.id)
            )
            tpl_name = None
            if p.template_id:
                tpl = await db.get(PaperTemplate, p.template_id)
                if tpl:
                    tpl_name = tpl.name
            out.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "description": p.description,
                    "template_id": p.template_id,
                    "template_name": tpl_name,
                    "file_count": file_count or 0,
                    "is_owner": p.user_id == user_id,
                    "created_at": p.created_at.isoformat() if p.created_at else "",
                    "updated_at": p.updated_at.isoformat() if p.updated_at else "",
                }
            )
        return out

    @staticmethod
    async def create_project(
        db: AsyncSession, user_id: int, payload: ProjectCreateRequest
    ) -> PaperProject:
        project = PaperProject(
            user_id=user_id,
            name=payload.name,
            description=payload.description,
            template_id=payload.template_id,
        )
        db.add(project)
        await db.flush()

        if payload.template_id:
            tpl = await db.get(PaperTemplate, payload.template_id)
            if tpl:
                files_data: list[dict] = json.loads(tpl.files_json or "[]")
                for f in files_data:
                    db.add(
                        PaperFile(
                            project_id=project.id,
                            filename=f["filename"],
                            content=f.get("content", ""),
                            is_main=f.get("is_main", False),
                        )
                    )
        else:
            db.add(
                PaperFile(
                    project_id=project.id,
                    filename="main.tex",
                    content="\\documentclass{article}\n\n\\begin{document}\n\n\\title{Untitled}\n\\maketitle\n\n\\end{document}\n",
                    is_main=True,
                )
            )

        await db.commit()
        await db.refresh(project)
        return project

    @staticmethod
    async def get_project(db: AsyncSession, project_id: int, user_id: int) -> PaperProject:
        project = await db.get(PaperProject, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        if project.user_id != user_id:
            collab = (
                await db.execute(
                    select(ProjectCollaborator).where(
                        ProjectCollaborator.project_id == project_id,
                        ProjectCollaborator.user_id == user_id,
                        ProjectCollaborator.status == CollaboratorStatus.accepted,
                    )
                )
            ).scalar_one_or_none()
            if collab is None:
                raise HTTPException(status_code=404, detail="Project not found")
        return project

    @staticmethod
    async def delete_project(db: AsyncSession, project_id: int, user_id: int) -> None:
        project = await db.get(PaperProject, project_id)
        if not project or project.user_id != user_id:
            raise HTTPException(status_code=403, detail="Only project owner can delete")
        await db.execute(delete(PaperFile).where(PaperFile.project_id == project.id))
        await db.delete(project)
        await db.commit()

    # ── Files ──────────────────────────────────────────────────

    @staticmethod
    async def list_files(db: AsyncSession, project_id: int) -> list[PaperFile]:
        stmt = (
            select(PaperFile)
            .where(PaperFile.project_id == project_id)
            .order_by(desc(PaperFile.is_main), PaperFile.filename)
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_file(db: AsyncSession, file_id: int) -> PaperFile:
        f = await db.get(PaperFile, file_id)
        if not f:
            raise HTTPException(status_code=404, detail="File not found")
        return f

    @staticmethod
    async def create_file(
        db: AsyncSession, project_id: int, payload: FileCreateRequest
    ) -> PaperFile:
        f = PaperFile(
            project_id=project_id,
            filename=payload.filename,
            content=payload.content,
            is_main=payload.is_main,
        )
        db.add(f)
        await db.commit()
        await db.refresh(f)
        return f

    @staticmethod
    async def update_file(
        db: AsyncSession, file_id: int, payload: FileUpdateRequest
    ) -> PaperFile:
        f = await PaperService.get_file(db, file_id)
        if payload.content is not None:
            f.content = payload.content
        if payload.filename is not None:
            f.filename = payload.filename
        if payload.is_main is not None:
            f.is_main = payload.is_main
        await db.commit()
        await db.refresh(f)
        return f

    @staticmethod
    async def delete_file(db: AsyncSession, file_id: int) -> None:
        f = await PaperService.get_file(db, file_id)
        await db.delete(f)
        await db.commit()

    # ── Compile ────────────────────────────────────────────────

    @staticmethod
    async def _run_cmd(
        cmd: list[str], cwd: str, timeout: int = 120
    ) -> tuple[int, str]:
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return proc.returncode, stdout.decode(errors="replace")
        except FileNotFoundError:
            return -1, f"{cmd[0]} not found. Please ensure TeX Live is installed."
        except asyncio.TimeoutError:
            return -1, f"Command timed out ({timeout}s limit)."

    @staticmethod
    async def compile_project(
        db: AsyncSession, project_id: int, user_id: int
    ) -> tuple[bytes | None, str]:
        """Compile the project's LaTeX files.

        Pipeline: pdflatex -> bibtex -> pdflatex -> pdflatex
        Returns (pdf_bytes | None, log_text).
        """
        await PaperService.get_project(db, project_id, user_id)
        files = await PaperService.list_files(db, project_id)
        if not files:
            raise HTTPException(status_code=400, detail="Project has no files")

        main_file = next((f for f in files if f.is_main), None)
        if not main_file:
            raise HTTPException(status_code=400, detail="No main .tex file designated")

        with tempfile.TemporaryDirectory(prefix="paper_compile_") as tmpdir:
            for f in files:
                fpath = os.path.join(tmpdir, f.filename)
                os.makedirs(os.path.dirname(fpath), exist_ok=True)
                if is_binary_content(f.content):
                    with open(fpath, "wb") as fh:
                        fh.write(decode_binary(f.content))
                else:
                    with open(fpath, "w", encoding="utf-8") as fh:
                        fh.write(f.content)

            main_basename = main_file.filename
            job_name = main_basename.rsplit(".", 1)[0]
            pdflatex_cmd = [
                "pdflatex", "-interaction=nonstopmode", "-halt-on-error", main_basename
            ]
            has_bib = any(f.filename.endswith(".bib") for f in files)

            # Pass 1: pdflatex
            rc, log1 = await PaperService._run_cmd(pdflatex_cmd, tmpdir)
            if rc < 0:
                return None, log1
            if rc != 0:
                return None, PaperService._read_log(tmpdir, job_name, log1)

            # BibTeX (only when .bib files exist)
            if has_bib:
                _, bib_log = await PaperService._run_cmd(["bibtex", job_name], tmpdir)

            # Pass 2 + 3: resolve cross-references
            for _ in range(2):
                rc, log_n = await PaperService._run_cmd(pdflatex_cmd, tmpdir)

            log_output = PaperService._read_log(tmpdir, job_name, log_n)

            pdf_path = os.path.join(tmpdir, job_name + ".pdf")
            if os.path.exists(pdf_path):
                with open(pdf_path, "rb") as pf:
                    return pf.read(), log_output
            return None, log_output

    @staticmethod
    def _read_log(tmpdir: str, job_name: str, fallback: str) -> str:
        log_file = os.path.join(tmpdir, job_name + ".log")
        if os.path.exists(log_file):
            with open(log_file, encoding="utf-8", errors="replace") as lf:
                return lf.read()
        return fallback
