from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.deps import get_current_user_id
from app.models.project_collaborator import CollaboratorRole
from app.models.user import User
from app.schemas.collaboration import (
    CollaboratorOut,
    InvitationOut,
    InviteCollaboratorRequest,
    UpdateCollaboratorRoleRequest,
)
from app.services.collaboration_service import CollaborationService
from app.services.paper_service import PaperService
from app.services.yjs_service import yjs_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/paper", tags=["collaboration"])


# ── Collaborators CRUD ─────────────────────────────────────────


@router.post(
    "/projects/{project_id}/collaborators",
    response_model=CollaboratorOut,
)
async def invite_collaborator(
    project_id: int,
    payload: InviteCollaboratorRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> CollaboratorOut:
    collab = await CollaborationService.invite_collaborator(
        db,
        project_id=project_id,
        inviter_id=user_id,
        invitee_email=payload.email,
        role=CollaboratorRole(payload.role),
    )
    collabs = await CollaborationService.list_collaborators(db, project_id)
    matched = next((c for c in collabs if c["id"] == collab.id), None)
    if matched:
        return CollaboratorOut(**matched)
    raise HTTPException(status_code=500, detail="Failed to retrieve collaborator")


@router.get(
    "/projects/{project_id}/collaborators",
    response_model=list[CollaboratorOut],
)
async def list_collaborators(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[CollaboratorOut]:
    await CollaborationService.check_access(db, project_id, user_id)
    collabs = await CollaborationService.list_collaborators(db, project_id)
    return [CollaboratorOut(**c) for c in collabs]


@router.put(
    "/projects/{project_id}/collaborators/{collaborator_id}",
    response_model=CollaboratorOut,
)
async def update_collaborator_role(
    project_id: int,
    collaborator_id: int,
    payload: UpdateCollaboratorRoleRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> CollaboratorOut:
    await CollaborationService.update_collaborator_role(
        db, project_id, collaborator_id, user_id, CollaboratorRole(payload.role)
    )
    collabs = await CollaborationService.list_collaborators(db, project_id)
    matched = next((c for c in collabs if c["id"] == collaborator_id), None)
    if matched:
        return CollaboratorOut(**matched)
    raise HTTPException(status_code=404, detail="Collaborator not found")


@router.delete("/projects/{project_id}/collaborators/{collaborator_id}")
async def remove_collaborator(
    project_id: int,
    collaborator_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    await CollaborationService.remove_collaborator(
        db, project_id, collaborator_id, user_id
    )
    return {"ok": True}


@router.post("/projects/{project_id}/collaborators/{collaborator_id}/accept")
async def accept_invitation(
    project_id: int,
    collaborator_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    await CollaborationService.accept_invitation(db, collaborator_id, user_id)
    return {"ok": True}


# ── User invitations ──────────────────────────────────────────


@router.get("/invitations", response_model=list[InvitationOut])
async def list_my_invitations(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[InvitationOut]:
    invitations = await CollaborationService.list_user_invitations(db, user_id)
    return [InvitationOut(**inv) for inv in invitations]


# ── Yjs Collaboration WebSocket ───────────────────────────────


def _ws_authenticate(token: str) -> int:
    """Validate JWT and return user_id."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_sub = payload.get("sub")
        if user_sub is None:
            raise ValueError("no sub")
        return int(user_sub)
    except (JWTError, ValueError) as exc:
        raise WebSocketDisconnect(code=4001, reason="Invalid token") from exc


@router.websocket("/projects/{project_id}/files/{file_id}/collaborate")
async def collaborate_ws(
    websocket: WebSocket,
    project_id: int,
    file_id: int,
    token: str = Query(""),
) -> None:
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    try:
        user_id = _ws_authenticate(token)
    except WebSocketDisconnect:
        await websocket.close(code=4001, reason="Invalid token")
        return

    async with SessionLocal() as db:
        try:
            role = await CollaborationService.check_access(
                db, project_id, user_id, CollaboratorRole.viewer
            )
        except HTTPException:
            await websocket.close(code=4003, reason="No access")
            return

        f = await PaperService.get_file(db, file_id)
        if f.project_id != project_id:
            await websocket.close(code=4004, reason="File not in project")
            return

        from sqlalchemy import select
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        user_name = user.full_name if user else f"User {user_id}"

    readonly = role == CollaboratorRole.viewer

    await websocket.accept()
    logger.info(
        "[Collab WS] user=%d project=%d file=%d role=%s",
        user_id, project_id, file_id, role.value,
    )

    await yjs_service.handle_connection(
        ws=websocket,
        file_id=file_id,
        user_id=user_id,
        user_name=user_name,
        readonly=readonly,
    )

