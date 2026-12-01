import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    WorkspaceContext,
    get_current_user,
    get_deleted_workspace_context,
    get_workspace_context,
)
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.subject import Subject
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceSettings
from app.schemas.workspace import (
    SubjectConfirmRequest,
    WorkspaceCreateRequest,
    WorkspaceListResponse,
    WorkspaceResponse,
    WorkspaceSettingsResponse,
    WorkspaceSettingsUpdateRequest,
    WorkspaceSubjectSummary,
    WorkspaceUpdateRequest,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "custom-subject"


async def _load_subject_map(
    db: AsyncSession, subject_ids: list[UUID]
) -> dict[UUID, Subject]:
    if not subject_ids:
        return {}
    rows = list(await db.scalars(select(Subject).where(Subject.id.in_(subject_ids))))
    return {row.id: row for row in rows}


def _to_workspace_response(
    workspace: Workspace, subject: Subject | None = None
) -> WorkspaceResponse:
    subject_summary = (
        WorkspaceSubjectSummary.model_validate(subject) if subject is not None else None
    )
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        subject=subject_summary,
        subject_status=workspace.subject_status,
        subject_confidence=workspace.subject_confidence,
        learning_goal=workspace.learning_goal,
        target_date=workspace.target_date,
        status=workspace.status,
        last_activity_at=workspace.last_activity_at,
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


@router.get("", response_model=WorkspaceListResponse)
async def list_workspaces(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    workspace_status: Literal["active", "archived", "all"] = Query(
        default="active", alias="status"
    ),
    limit: int = Query(default=20, ge=1, le=100),
) -> WorkspaceListResponse:
    """List workspaces owned by the authenticated user."""
    stmt = select(Workspace).where(
        Workspace.owner_id == current_user.id,
        Workspace.deleted_at.is_(None),
    )
    if workspace_status != "all":
        stmt = stmt.where(Workspace.status == workspace_status)

    stmt = stmt.order_by(
        Workspace.last_activity_at.desc().nulls_last(),
        Workspace.created_at.desc(),
    ).limit(limit + 1)

    rows = list(await db.scalars(stmt))
    has_more = len(rows) > limit
    visible = rows[:limit]

    subject_ids = [w.primary_subject_id for w in visible if w.primary_subject_id is not None]
    subject_map = await _load_subject_map(db, subject_ids)

    items = [
        _to_workspace_response(
            w, subject_map.get(w.primary_subject_id) if w.primary_subject_id else None
        )
        for w in visible
    ]
    return WorkspaceListResponse(items=items, next_cursor=None, has_more=has_more)


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    payload: WorkspaceCreateRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceResponse:
    """Create a new learning workspace and default settings atomically."""
    subject: Subject | None = None
    subject_status = "pending"
    if payload.subject_id is not None:
        subject = await db.scalar(select(Subject).where(Subject.id == payload.subject_id))
        if subject is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SUBJECT_NOT_FOUND",
                message="Subject not found.",
            )
        subject_status = "confirmed"

    workspace = Workspace(
        owner_id=current_user.id,
        name=payload.name,
        description=payload.description,
        primary_subject_id=subject.id if subject else None,
        subject_status=subject_status,
        learning_goal=payload.learning_goal,
        target_date=payload.target_date,
        status="active",
    )
    db.add(workspace)
    await db.flush()

    db.add(WorkspaceSettings(workspace_id=workspace.id))
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="workspace.created",
            entity_type="workspace",
            entity_id=workspace.id,
            user_agent=request.headers.get("user-agent"),
            metadata_={"name": workspace.name},
        )
    )
    await db.commit()
    await db.refresh(workspace)

    return _to_workspace_response(workspace, subject)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceResponse:
    """Return details for a single owned workspace."""
    subject: Subject | None = None
    if ctx.workspace.primary_subject_id is not None:
        subject = await db.scalar(
            select(Subject).where(Subject.id == ctx.workspace.primary_subject_id)
        )
    return _to_workspace_response(ctx.workspace, subject)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    payload: WorkspaceUpdateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceResponse:
    """Update workspace metadata or archive/unarchive status."""
    updates = payload.model_dump(exclude_unset=True)
    for field_name, field_value in updates.items():
        setattr(ctx.workspace, field_name, field_value)

    ctx.workspace.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(ctx.workspace)

    subject: Subject | None = None
    if ctx.workspace.primary_subject_id is not None:
        subject = await db.scalar(
            select(Subject).where(Subject.id == ctx.workspace.primary_subject_id)
        )
    return _to_workspace_response(ctx.workspace, subject)


@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workspace(
    request: Request,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Soft-delete an owned workspace."""
    now = datetime.now(UTC)
    ctx.workspace.deleted_at = now
    ctx.workspace.updated_at = now

    db.add(
        AuditLog(
            actor_user_id=ctx.owner_id,
            action="workspace.deleted",
            entity_type="workspace",
            entity_id=ctx.workspace_id,
            user_agent=request.headers.get("user-agent"),
        )
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{workspace_id}/restore", response_model=WorkspaceResponse)
async def restore_workspace(
    request: Request,
    ctx: Annotated[WorkspaceContext, Depends(get_deleted_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceResponse:
    """Restore a soft-deleted workspace owned by the current user."""
    ctx.workspace.deleted_at = None
    ctx.workspace.updated_at = datetime.now(UTC)

    db.add(
        AuditLog(
            actor_user_id=ctx.owner_id,
            action="workspace.restored",
            entity_type="workspace",
            entity_id=ctx.workspace_id,
            user_agent=request.headers.get("user-agent"),
        )
    )
    await db.commit()
    await db.refresh(ctx.workspace)

    subject: Subject | None = None
    if ctx.workspace.primary_subject_id is not None:
        subject = await db.scalar(
            select(Subject).where(Subject.id == ctx.workspace.primary_subject_id)
        )
    return _to_workspace_response(ctx.workspace, subject)


@router.get("/{workspace_id}/settings", response_model=WorkspaceSettingsResponse)
async def get_workspace_settings(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceSettingsResponse:
    """Return settings for an owned workspace."""
    settings_row = ctx.workspace.settings
    if settings_row is None:
        settings_row = WorkspaceSettings(workspace_id=ctx.workspace_id)
        db.add(settings_row)
        await db.commit()
        await db.refresh(settings_row)
    return WorkspaceSettingsResponse.model_validate(settings_row)


@router.patch("/{workspace_id}/settings", response_model=WorkspaceSettingsResponse)
async def update_workspace_settings(
    payload: WorkspaceSettingsUpdateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceSettingsResponse:
    """Update settings for an owned workspace."""
    settings_row = ctx.workspace.settings
    if settings_row is None:
        settings_row = WorkspaceSettings(workspace_id=ctx.workspace_id)
        db.add(settings_row)
        await db.flush()

    updates = payload.model_dump(exclude_unset=True)
    for field_name, field_value in updates.items():
        setattr(settings_row, field_name, field_value)

    settings_row.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(settings_row)
    return WorkspaceSettingsResponse.model_validate(settings_row)


@router.post("/{workspace_id}/subject/confirm", response_model=WorkspaceResponse)
async def confirm_workspace_subject(
    payload: SubjectConfirmRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceResponse:
    """Confirm or assign the primary subject for an owned workspace."""
    subject: Subject | None = None
    if payload.subject_id is not None:
        subject = await db.scalar(select(Subject).where(Subject.id == payload.subject_id))
        if subject is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="SUBJECT_NOT_FOUND",
                message="Subject not found.",
            )
    elif payload.new_subject_name is not None:
        slug = _slugify(payload.new_subject_name)
        subject = await db.scalar(select(Subject).where(Subject.slug == slug))
        if subject is None:
            subject = Subject(
                name=payload.new_subject_name,
                slug=slug,
                is_featured=False,
                origin="ai_detected",
            )
            db.add(subject)
            await db.flush()

    assert subject is not None
    ctx.workspace.primary_subject_id = subject.id
    ctx.workspace.subject_status = "confirmed"
    ctx.workspace.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(ctx.workspace)

    return _to_workspace_response(ctx.workspace, subject)
