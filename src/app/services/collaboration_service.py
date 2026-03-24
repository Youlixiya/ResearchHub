from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project_collaborator import (
    CollaboratorRole,
    CollaboratorStatus,
    ProjectCollaborator,
)
from app.models.paper import PaperProject
from app.models.user import User

_ROLE_RANK = {
    CollaboratorRole.viewer: 0,
    CollaboratorRole.editor: 1,
    CollaboratorRole.owner: 2,
}


class CollaborationService:

    @staticmethod
    async def invite_collaborator(
        db: AsyncSession,
        project_id: int,
        inviter_id: int,
        invitee_email: str,
        role: CollaboratorRole = CollaboratorRole.editor,
    ) -> ProjectCollaborator:
        project = await db.get(PaperProject, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        inviter_role = await CollaborationService.get_user_role(db, project_id, inviter_id)
        if inviter_role is None:
            if project.user_id != inviter_id:
                raise HTTPException(status_code=403, detail="No permission to invite")
        elif _ROLE_RANK.get(inviter_role, -1) < _ROLE_RANK[CollaboratorRole.editor]:
            raise HTTPException(status_code=403, detail="Viewers cannot invite collaborators")

        invitee = (
            await db.execute(select(User).where(User.email == invitee_email))
        ).scalar_one_or_none()
        if invitee is None:
            raise HTTPException(status_code=404, detail="User not found with this email")
        if invitee.id == project.user_id:
            raise HTTPException(status_code=400, detail="Cannot invite the project owner")

        existing = (
            await db.execute(
                select(ProjectCollaborator).where(
                    ProjectCollaborator.project_id == project_id,
                    ProjectCollaborator.user_id == invitee.id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=409, detail="User is already a collaborator")

        collab = ProjectCollaborator(
            project_id=project_id,
            user_id=invitee.id,
            role=role,
            status=CollaboratorStatus.pending,
            invited_by=inviter_id,
        )
        db.add(collab)
        await db.commit()
        await db.refresh(collab)
        return collab

    @staticmethod
    async def accept_invitation(
        db: AsyncSession, collaborator_id: int, user_id: int
    ) -> ProjectCollaborator:
        collab = await db.get(ProjectCollaborator, collaborator_id)
        if not collab or collab.user_id != user_id:
            raise HTTPException(status_code=404, detail="Invitation not found")
        if collab.status == CollaboratorStatus.accepted:
            return collab
        collab.status = CollaboratorStatus.accepted
        await db.commit()
        await db.refresh(collab)
        return collab

    @staticmethod
    async def remove_collaborator(
        db: AsyncSession, project_id: int, collaborator_id: int, requester_id: int
    ) -> None:
        project = await db.get(PaperProject, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        collab = await db.get(ProjectCollaborator, collaborator_id)
        if not collab or collab.project_id != project_id:
            raise HTTPException(status_code=404, detail="Collaborator not found")

        is_owner = project.user_id == requester_id
        is_self = collab.user_id == requester_id
        if not is_owner and not is_self:
            raise HTTPException(status_code=403, detail="Only owner or self can remove")

        await db.delete(collab)
        await db.commit()

    @staticmethod
    async def update_collaborator_role(
        db: AsyncSession,
        project_id: int,
        collaborator_id: int,
        requester_id: int,
        new_role: CollaboratorRole,
    ) -> ProjectCollaborator:
        project = await db.get(PaperProject, project_id)
        if not project or project.user_id != requester_id:
            raise HTTPException(status_code=403, detail="Only owner can change roles")

        collab = await db.get(ProjectCollaborator, collaborator_id)
        if not collab or collab.project_id != project_id:
            raise HTTPException(status_code=404, detail="Collaborator not found")

        collab.role = new_role
        await db.commit()
        await db.refresh(collab)
        return collab

    @staticmethod
    async def list_collaborators(
        db: AsyncSession, project_id: int
    ) -> list[dict]:
        stmt = (
            select(ProjectCollaborator, User)
            .join(User, ProjectCollaborator.user_id == User.id)
            .where(ProjectCollaborator.project_id == project_id)
            .order_by(ProjectCollaborator.created_at)
        )
        rows = (await db.execute(stmt)).all()
        return [
            {
                "id": collab.id,
                "project_id": collab.project_id,
                "user_id": collab.user_id,
                "email": user.email,
                "full_name": user.full_name,
                "role": collab.role.value,
                "status": collab.status.value,
                "invited_by": collab.invited_by,
                "created_at": collab.created_at.isoformat() if collab.created_at else "",
                "updated_at": collab.updated_at.isoformat() if collab.updated_at else "",
            }
            for collab, user in rows
        ]

    @staticmethod
    async def get_user_role(
        db: AsyncSession, project_id: int, user_id: int
    ) -> CollaboratorRole | None:
        """Return the user's collaborator role, or None if not a collaborator."""
        collab = (
            await db.execute(
                select(ProjectCollaborator).where(
                    and_(
                        ProjectCollaborator.project_id == project_id,
                        ProjectCollaborator.user_id == user_id,
                        ProjectCollaborator.status == CollaboratorStatus.accepted,
                    )
                )
            )
        ).scalar_one_or_none()
        if collab is None:
            return None
        return collab.role

    @staticmethod
    async def check_access(
        db: AsyncSession,
        project_id: int,
        user_id: int,
        min_role: CollaboratorRole = CollaboratorRole.viewer,
    ) -> CollaboratorRole:
        """Check access and return role. Raises 404 if no access."""
        project = await db.get(PaperProject, project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        if project.user_id == user_id:
            return CollaboratorRole.owner

        role = await CollaborationService.get_user_role(db, project_id, user_id)
        if role is None:
            raise HTTPException(status_code=404, detail="Project not found")

        if _ROLE_RANK[role] < _ROLE_RANK[min_role]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        return role

    @staticmethod
    async def list_user_invitations(
        db: AsyncSession, user_id: int
    ) -> list[dict]:
        stmt = (
            select(ProjectCollaborator, PaperProject, User)
            .join(PaperProject, ProjectCollaborator.project_id == PaperProject.id)
            .join(User, ProjectCollaborator.invited_by == User.id)
            .where(
                ProjectCollaborator.user_id == user_id,
                ProjectCollaborator.status == CollaboratorStatus.pending,
            )
            .order_by(ProjectCollaborator.created_at.desc())
        )
        rows = (await db.execute(stmt)).all()
        return [
            {
                "id": collab.id,
                "project_id": project.id,
                "project_name": project.name,
                "role": collab.role.value,
                "inviter_name": inviter.full_name,
                "inviter_email": inviter.email,
                "created_at": collab.created_at.isoformat() if collab.created_at else "",
            }
            for collab, project, inviter in rows
        ]
