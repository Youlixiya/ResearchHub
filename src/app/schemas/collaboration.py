from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class InviteCollaboratorRequest(BaseModel):
    email: EmailStr
    role: str = Field(default="editor", pattern="^(editor|viewer)$")


class UpdateCollaboratorRoleRequest(BaseModel):
    role: str = Field(pattern="^(editor|viewer)$")


class CollaboratorOut(BaseModel):
    id: int
    project_id: int
    user_id: int
    email: str
    full_name: str
    role: str
    status: str
    invited_by: int | None
    created_at: str
    updated_at: str


class InvitationOut(BaseModel):
    id: int
    project_id: int
    project_name: str
    role: str
    inviter_name: str
    inviter_email: str
    created_at: str
