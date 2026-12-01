from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.subject import Subject
from app.models.user import User
from app.schemas.subject import SubjectItem, SubjectListResponse

router = APIRouter(prefix="/subjects", tags=["subjects"])


@router.get("", response_model=SubjectListResponse)
async def list_subjects(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    featured: bool | None = Query(default=None),
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
) -> SubjectListResponse:
    """List featured and discovered subjects with optional featured/search filters."""
    stmt = select(Subject)

    if featured is not None:
        stmt = stmt.where(Subject.is_featured.is_(featured))

    if q:
        search_term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Subject.name.ilike(search_term), Subject.slug.ilike(search_term))
        )

    stmt = stmt.order_by(Subject.is_featured.desc(), Subject.name.asc()).limit(limit + 1)
    rows = list(await db.scalars(stmt))

    has_more = len(rows) > limit
    items = [SubjectItem.model_validate(row) for row in rows[:limit]]
    return SubjectListResponse(items=items, next_cursor=None, has_more=has_more)
