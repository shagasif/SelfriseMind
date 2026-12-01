from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.user import User, UserConsent, UserProfile
from app.schemas.auth import (
    AuthMeResponse,
    AuthProfileSummary,
    ConsentsRequest,
    ConsentsResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REQUIRED_CONSENTS = ("terms", "privacy")


def _normalize_email(email: str) -> str:
    return email.strip().lower()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Register a new learner account with email and password."""
    normalized_email = _normalize_email(str(payload.email))
    existing = await db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="learner",
        account_status="active",
        last_login_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()

    profile = UserProfile(
        user_id=user.id,
        display_name=payload.display_name.strip(),
    )
    db.add(profile)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="user.registered",
            entity_type="user",
            entity_id=user.id,
            user_agent=request.headers.get("user-agent"),
        )
    )
    await db.commit()

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse:
    """Authenticate with email and password and issue a JWT access token."""
    normalized_email = _normalize_email(str(payload.email))
    user = await db.scalar(
        select(User).where(User.email == normalized_email, User.deleted_at.is_(None))
    )
    if user is None or not user.password_hash or not verify_password(
        payload.password, user.password_hash
    ):
        raise AppError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
        )

    if user.account_status != "active":
        raise AppError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="ACCOUNT_INACTIVE",
            message="This account is not active.",
        )

    user.last_login_at = datetime.now(UTC)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="user.login",
            entity_type="user",
            entity_id=user.id,
            user_agent=request.headers.get("user-agent"),
        )
    )
    await db.commit()

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=AuthMeResponse)
async def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> AuthMeResponse:
    """Return the currently authenticated user's profile and required consents."""
    latest_by_type: dict[str, UserConsent] = {}
    for consent in sorted(current_user.consents, key=lambda c: c.granted_at):
        latest_by_type[consent.consent_type] = consent

    consents_required = [
        ctype
        for ctype in REQUIRED_CONSENTS
        if ctype not in latest_by_type or not latest_by_type[ctype].granted
    ]

    profile_summary = None
    onboarding_completed = False
    if current_user.profile is not None:
        onboarding_completed = current_user.profile.onboarding_completed_at is not None
        profile_summary = AuthProfileSummary(
            display_name=current_user.profile.display_name,
            preferred_language=current_user.profile.preferred_language,
        )

    return AuthMeResponse(
        id=current_user.id,
        email=current_user.email,
        role=current_user.role,
        account_status=current_user.account_status,
        onboarding_completed=onboarding_completed,
        consents_required=consents_required,
        profile=profile_summary,
    )


@router.post("/consents", response_model=ConsentsResponse, status_code=status.HTTP_201_CREATED)
async def record_consents(
    payload: ConsentsRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConsentsResponse:
    """Record one or more policy/legal consent decisions for the current user."""
    for item in payload.consents:
        db.add(
            UserConsent(
                user_id=current_user.id,
                consent_type=item.type,
                document_version=item.document_version,
                granted=item.granted,
            )
        )

    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="user.consents_recorded",
            entity_type="user",
            entity_id=current_user.id,
            user_agent=request.headers.get("user-agent"),
            metadata_={"count": len(payload.consents)},
        )
    )
    await db.commit()

    return ConsentsResponse(recorded=len(payload.consents))
