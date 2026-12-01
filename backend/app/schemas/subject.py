from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SubjectItem(BaseModel):
    """Subject catalogue entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    is_featured: bool
    origin: str
    created_at: datetime


class SubjectListResponse(BaseModel):
    """Paginated list response for GET /api/v1/subjects."""

    items: list[SubjectItem]
    next_cursor: str | None = None
    has_more: bool = False
