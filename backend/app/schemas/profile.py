from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

AgeGroup = Literal["under_13", "13_17", "18_24", "25_plus"]
EducationLevel = Literal[
    "primary",
    "matric",
    "intermediate",
    "o_level",
    "a_level",
    "undergraduate",
    "professional",
    "other",
]
SupportedLanguage = Literal["en", "ur", "roman_ur", "ar"]
UILanguage = Literal["en"]


class ProfileResponse(BaseModel):
    """Full learner profile returned by GET and PATCH /api/v1/profile."""

    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    display_name: str
    age_group: str | None = None
    education_level: str | None = None
    preferred_language: str
    ui_language: str
    timezone: str
    learning_preferences: dict[str, Any]
    onboarding_completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


class ProfileUpdateRequest(BaseModel):
    """Partial update payload for PATCH /api/v1/profile."""

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    age_group: AgeGroup | None = None
    education_level: EducationLevel | None = None
    preferred_language: SupportedLanguage | None = None
    ui_language: UILanguage | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    learning_preferences: dict[str, Any] | None = None
    complete_onboarding: bool | None = None

    @field_validator("display_name")
    @classmethod
    def strip_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("display_name cannot be blank")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown timezone: {value}") from exc
        return value
