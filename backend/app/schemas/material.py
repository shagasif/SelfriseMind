from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MaterialCategory = Literal["learning", "test_reference"]
MaterialType = Literal[
    "book",
    "syllabus",
    "class_notes",
    "chapter",
    "study_guide",
    "document",
    "past_paper",
    "sample_paper",
    "exam_pattern",
    "marking_scheme",
    "other",
]
TopicType = Literal["unit", "chapter", "topic", "subtopic", "concept"]


class JobSummary(BaseModel):
    """Background job summary returned on async endpoints and GET /jobs/{id}."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_type: str
    status: str
    current_step: str | None = None
    progress_pct: int
    last_completed_page: int = 0
    attempt_count: int
    max_attempts: int
    error_code: str | None = None
    error_message: str | None = None
    subject_type: str | None = None
    subject_id: UUID | None = None
    result: dict[str, Any] | None = None
    queued_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class MaterialResponse(BaseModel):
    """Material metadata representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    title: str
    material_category: str
    material_type: str
    source_type: str
    original_filename: str | None = None
    mime_type: str | None = None
    file_size_bytes: int | None = None
    page_count: int | None = None
    processing_status: str
    processing_error: str | None = None
    copyright_attested_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


class MaterialUploadResponse(BaseModel):
    """202 Accepted response for POST /materials/upload."""

    material: MaterialResponse
    job: JobSummary


class MaterialListResponse(BaseModel):
    """List of materials in a workspace."""

    items: list[MaterialResponse]
    next_cursor: str | None = None
    has_more: bool = False


class MaterialUpdateRequest(BaseModel):
    """Partial update payload for a material."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    material_category: MaterialCategory | None = None
    material_type: MaterialType | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title cannot be blank")
        return cleaned


class MaterialStatusResponse(BaseModel):
    """Processing status summary for a material."""

    material_id: UUID
    processing_status: str
    processing_error: str | None = None
    page_count: int | None = None
    pages_needs_review: int = 0
    topics_detected: int = 0
    job: JobSummary | None = None


class DocumentPageResponse(BaseModel):
    """Single extracted page with raw/corrected text."""

    page_number: int
    extraction_method: str
    text: str
    extracted_text: str
    corrected_text: str | None = None
    is_corrected: bool
    extraction_confidence: Decimal | None = None
    needs_review: bool
    page_status: str = "completed"


class UploadSessionCreateRequest(BaseModel):
    """Initialize a resumable chunked upload session."""

    title: str = Field(..., min_length=1, max_length=200)
    material_category: MaterialCategory
    material_type: MaterialType
    original_filename: str = Field(..., min_length=1, max_length=255)
    total_size_bytes: int = Field(..., gt=0)
    copyright_attested: bool = False


class UploadSessionResponse(BaseModel):
    """Upload session metadata and received chunk list."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    material_id: UUID | None = None
    title: str
    material_category: str
    material_type: str
    original_filename: str
    total_size_bytes: int
    chunk_size_bytes: int
    total_chunks: int
    received_chunks: list[int]
    status: str
    expires_at: datetime
    created_at: datetime


class UploadChunkResponse(BaseModel):
    """Response after uploading a single chunk."""

    session_id: UUID
    chunk_index: int
    received_chunks: list[int]
    total_chunks: int


class DocumentPageListResponse(BaseModel):
    """Paginated pages for a material."""

    items: list[DocumentPageResponse]
    total_pages: int


class DocumentPageCorrectRequest(BaseModel):
    """Learner correction for a page's extracted text."""

    corrected_text: str = Field(..., min_length=1, max_length=50000)


class TopicSourceSummary(BaseModel):
    material_id: UUID
    start_page: int | None = None
    end_page: int | None = None


class TopicNodeResponse(BaseModel):
    """Hierarchical topic node with children."""

    id: UUID
    title: str
    topic_type: str
    description: str | None = None
    order_index: int
    depth: int
    origin: str
    is_confirmed: bool
    sources: list[TopicSourceSummary] = Field(default_factory=list)
    children: list["TopicNodeResponse"] = Field(default_factory=list)


class TopicTreeResponse(BaseModel):
    items: list[TopicNodeResponse]


class TopicCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    topic_type: TopicType = "topic"
    parent_topic_id: UUID | None = None
    description: str | None = Field(default=None, max_length=1000)
    order_index: int = Field(default=0, ge=0)


class TopicUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    topic_type: TopicType | None = None
    parent_topic_id: UUID | None = None
    description: str | None = Field(default=None, max_length=1000)
    order_index: int | None = Field(default=None, ge=0)


class TopicConfirmRequest(BaseModel):
    topic_ids: list[UUID] | None = None
    confirm_all: bool = False


class SearchResultItem(BaseModel):
    chunk_id: UUID
    material_id: UUID
    material_title: str
    page_start: int
    page_end: int
    heading_path: str | None = None
    snippet: str
    score: float


class SearchResponse(BaseModel):
    items: list[SearchResultItem]
