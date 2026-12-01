from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.models.workspace import Workspace

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class WorkspaceContext:
    """Verified owner + workspace context injected into workspace-scoped routes."""

    user: User
    workspace: Workspace

    @property
    def workspace_id(self) -> UUID:
        return self.workspace.id

    @property
    def owner_id(self) -> UUID:
        return self.user.id


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Validate the Bearer JWT and return the active User from PostgreSQL."""
    if credentials is None or not credentials.credentials:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(str(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
            message="Invalid or expired authentication token.",
        ) from exc

    stmt = (
        select(User)
        .options(selectinload(User.profile), selectinload(User.consents))
        .where(User.id == user_id, User.deleted_at.is_(None))
    )
    user = await db.scalar(stmt)

    if user is None:
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            message="User not found or session no longer valid.",
        )

    if user.account_status != "active":
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ACCOUNT_INACTIVE",
            message="This account is not active.",
        )

    return user


async def get_workspace_context(
    workspace_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceContext:
    """Load an active (non-deleted) workspace strictly owned by current_user."""
    stmt = (
        select(Workspace)
        .options(selectinload(Workspace.settings))
        .where(
            Workspace.id == workspace_id,
            Workspace.owner_id == current_user.id,
            Workspace.deleted_at.is_(None),
        )
    )
    workspace = await db.scalar(stmt)
    if workspace is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="WORKSPACE_NOT_FOUND",
            message="Workspace not found.",
        )
    return WorkspaceContext(user=current_user, workspace=workspace)


async def get_deleted_workspace_context(
    workspace_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WorkspaceContext:
    """Load a soft-deleted workspace strictly owned by current_user for restoration."""
    stmt = (
        select(Workspace)
        .options(selectinload(Workspace.settings))
        .where(
            Workspace.id == workspace_id,
            Workspace.owner_id == current_user.id,
        )
    )
    workspace = await db.scalar(stmt)
    if workspace is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="WORKSPACE_NOT_FOUND",
            message="Workspace not found.",
        )
    if workspace.deleted_at is None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="WORKSPACE_NOT_DELETED",
            message="Workspace is not deleted.",
        )
    return WorkspaceContext(user=current_user, workspace=workspace)
