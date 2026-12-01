from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import AppError
from app.db.session import get_db
from app.models.user import User
from app.schemas.profile import ProfileResponse, ProfileUpdateRequest

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileResponse)
async def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProfileResponse:
    """Return the authenticated user's profile."""
    if current_user.profile is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PROFILE_NOT_FOUND",
            message="User profile not found.",
        )
    return ProfileResponse.model_validate(current_user.profile)


@router.patch("", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ProfileResponse:
    """Update the authenticated user's profile and optionally complete onboarding."""
    profile = current_user.profile
    if profile is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PROFILE_NOT_FOUND",
            message="User profile not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    complete_onboarding = updates.pop("complete_onboarding", None)

    for field_name, field_value in updates.items():
        setattr(profile, field_name, field_value)

    if complete_onboarding is True and profile.onboarding_completed_at is None:
        profile.onboarding_completed_at = datetime.now(UTC)

    profile.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(profile)

    return ProfileResponse.model_validate(profile)
