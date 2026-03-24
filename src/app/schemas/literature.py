from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""


class ProjectOut(ProjectCreate):
    id: int
    document_count: int = 0

    class Config:
        from_attributes = True


class LiteratureCreate(BaseModel):
    project_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=500)
    authors: str = Field(min_length=1)
    abstract: str = ""
    source: str = "manual"
    source_id: str = ""
    pdf_url: str = ""
    thumbnail_url: str = ""
    tags: str = ""


class LiteratureOut(LiteratureCreate):
    id: int

    class Config:
        from_attributes = True


class ArxivImportRequest(BaseModel):
    project_id: int = Field(ge=1)
    arxiv_id_or_url: str
    progress_id: str | None = None


class ImportProgressOut(BaseModel):
    progress_id: str
    percent: int
    step: str
    message: str
    done: bool
    error: str = ""


class ConferenceImportRequest(BaseModel):
    conference: str
    year: int
