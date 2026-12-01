from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload to register a new learner account."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=100)


class LoginRequest(BaseModel):
    """Payload to authenticate with email and password."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AuthProfileSummary(BaseModel):
    """Minimal profile summary returned by GET /auth/me."""

    display_name: str
    preferred_language: str


class AuthMeResponse(BaseModel):
    """Current authenticated user summary matching API_SPECIFICATION.md §2."""

    id: UUID
    email: str
    role: str
    account_status: str
    onboarding_completed: bool
    consents_required: list[str]
    profile: AuthProfileSummary | None = None


class ConsentItem(BaseModel):
    """Single consent decision."""

    type: Literal["terms", "privacy", "guardian_consent", "marketing"]
    document_version: str = Field(..., min_length=1, max_length=64)
    granted: bool


class ConsentsRequest(BaseModel):
    """Batch consent submission."""

    consents: list[ConsentItem] = Field(..., min_length=1, max_length=10)


class ConsentsResponse(BaseModel):
    """Number of consent records saved."""

    recorded: int
