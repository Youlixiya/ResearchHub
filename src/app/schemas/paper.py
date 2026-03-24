from __future__ import annotations

from pydantic import BaseModel, Field


class TemplateFileInfo(BaseModel):
    filename: str
    content: str
    is_main: bool = False


class PaperTemplateOut(BaseModel):
    id: int
    name: str
    conference: str
    description: str
    is_builtin: bool
    files: list[TemplateFileInfo] = []

    class Config:
        from_attributes = True


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=500)
    description: str = ""
    template_id: int | None = None


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    template_id: int | None
    template_name: str | None = None
    file_count: int = 0
    is_owner: bool = True
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class FileCreateRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=500)
    content: str = ""
    is_main: bool = False


class FileUpdateRequest(BaseModel):
    content: str | None = None
    filename: str | None = None
    is_main: bool | None = None


class PaperFileOut(BaseModel):
    id: int
    project_id: int
    filename: str
    content: str
    is_main: bool

    class Config:
        from_attributes = True


class CompileResult(BaseModel):
    success: bool
    log: str = ""
    pdf_url: str | None = None
