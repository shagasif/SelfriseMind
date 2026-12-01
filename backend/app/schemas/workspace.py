from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

WorkspaceStatus = Literal["active", "archived"]
AnswerMode = Literal["source_only", "mixed_labeled"]
LearnerLevel = Literal["beginner", "intermediate", "advanced"]
ExplanationLanguage = Literal["en", "ur", "roman_ur", "ar"]


class WorkspaceSubjectSummary(BaseModel):
    """Minimal subject info embedded in workspace responses."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str


class WorkspaceCounts(BaseModel):
    """Summary counts for a workspace (placeholder 0s until Phase 3+ modules)."""

    materials: int = 0
    topics: int = 0
    open_revision_items: int = 0
    tests_taken: int = 0


class WorkspaceReadiness(BaseModel):
    """Readiness flags for workspace onboarding progress."""

    materials_ready: bool = False
    diagnostic_done: bool = False
    active_plan: bool = False


class WorkspaceCreateRequest(BaseModel):
    """Payload to create a new learning workspace."""

    name: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    subject_id: UUID | None = None
    learning_goal: str | None = Field(default=None, max_length=500)
    target_date: date | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Workspace name cannot be blank")
        return cleaned


class WorkspaceUpdateRequest(BaseModel):
    """Partial update payload for a workspace."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    learning_goal: str | None = Field(default=None, max_length=500)
    target_date: date | None = None
    status: WorkspaceStatus | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Workspace name cannot be blank")
        return cleaned


class WorkspaceResponse(BaseModel):
    """Workspace representation returned by create, list, update, restore, detail."""

    id: UUID
    name: str
    description: str | None = None
    subject: WorkspaceSubjectSummary | None = None
    subject_status: str
    subject_confidence: Decimal | None = None
    learning_goal: str | None = None
    target_date: date | None = None
    status: str
    last_activity_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    counts: WorkspaceCounts = Field(default_factory=WorkspaceCounts)
    readiness: WorkspaceReadiness = Field(default_factory=WorkspaceReadiness)


class WorkspaceListResponse(BaseModel):
    """Paginated list of workspaces owned by the current user."""

    items: list[WorkspaceResponse]
    next_cursor: str | None = None
    has_more: bool = False


class WorkspaceSettingsResponse(BaseModel):
    """Workspace settings representation."""

    model_config = ConfigDict(from_attributes=True)

    workspace_id: UUID
    answer_mode: str
    explanation_language: str | None = None
    learner_level: str | None = None
    daily_study_minutes: int | None = None
    study_days: list[int]
    settings: dict[str, Any]
    updated_at: datetime | None = None


class WorkspaceSettingsUpdateRequest(BaseModel):
    """Partial update payload for workspace settings."""

    answer_mode: AnswerMode | None = None
    explanation_language: ExplanationLanguage | None = None
    learner_level: LearnerLevel | None = None
    daily_study_minutes: int | None = Field(default=None, ge=5, le=600)
    study_days: list[int] | None = Field(default=None, min_length=1, max_length=7)
    settings: dict[str, Any] | None = None

    @field_validator("study_days")
    @classmethod
    def validate_study_days(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("study_days must contain ISO weekdays between 1 and 7")
        if len(set(value)) != len(value):
            raise ValueError("study_days cannot contain duplicate days")
        return sorted(value)


class SubjectConfirmRequest(BaseModel):
    """Confirm an existing subject or register a new subject name for the workspace."""

    subject_id: UUID | None = None
    new_subject_name: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("new_subject_name")
    @classmethod
    def clean_subject_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("new_subject_name cannot be blank")
        return cleaned

    @model_validator(mode="after")
    def require_exactly_one_choice(self) -> "SubjectConfirmRequest":
        has_id = self.subject_id is not None
        has_name = self.new_subject_name is not None
        if has_id == has_name:
            raise ValueError("Provide either subject_id or new_subject_name, not both.")
        return self
