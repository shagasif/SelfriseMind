from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete, func, select

from app.db.seed import FEATURED_SUBJECTS, seed_featured_subjects
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.subject import Subject
from app.models.user import User


async def _cleanup_user(email: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(delete(User).where(User.email == email.lower()))
        await session.commit()


@pytest.mark.anyio
async def test_profile_get_patch_and_onboarding() -> None:
    email = f"profile.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated rejected
            unauth = await client.get("/api/v1/profile")
            assert unauth.status_code == 401

            # Register user
            reg_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": "StrongPassword123!",
                    "display_name": "Sara",
                },
            )
            assert reg_res.status_code == 201
            headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

            # GET /profile
            get_res = await client.get("/api/v1/profile", headers=headers)
            assert get_res.status_code == 200
            profile_data = get_res.json()
            assert profile_data["display_name"] == "Sara"
            assert profile_data["preferred_language"] == "en"
            assert profile_data["timezone"] == "Asia/Karachi"
            assert profile_data["onboarding_completed_at"] is None

            # PATCH /profile with invalid timezone -> 422
            bad_tz = await client.patch(
                "/api/v1/profile",
                headers=headers,
                json={"timezone": "Mars/Olympus"},
            )
            assert bad_tz.status_code == 422
            assert bad_tz.json()["error"]["code"] == "VALIDATION_ERROR"

            # PATCH /profile with valid updates + complete_onboarding
            patch_res = await client.patch(
                "/api/v1/profile",
                headers=headers,
                json={
                    "display_name": "Sara Khan",
                    "age_group": "13_17",
                    "education_level": "matric",
                    "preferred_language": "roman_ur",
                    "learning_preferences": {"explanation_style": "examples_first"},
                    "complete_onboarding": True,
                },
            )
            assert patch_res.status_code == 200
            updated = patch_res.json()
            assert updated["display_name"] == "Sara Khan"
            assert updated["age_group"] == "13_17"
            assert updated["education_level"] == "matric"
            assert updated["preferred_language"] == "roman_ur"
            assert updated["learning_preferences"] == {"explanation_style": "examples_first"}
            assert updated["onboarding_completed_at"] is not None

            # Confirm GET /auth/me reflects onboarding_completed = True
            me_res = await client.get("/api/v1/auth/me", headers=headers)
            assert me_res.status_code == 200
            assert me_res.json()["onboarding_completed"] is True
    finally:
        await _cleanup_user(email)
        await engine.dispose()


@pytest.mark.anyio
async def test_featured_subjects_seed_and_filters() -> None:
    email = f"subjects.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)

    try:
        # Verify idempotent seeding
        async with AsyncSessionLocal() as session:
            await seed_featured_subjects(session)
            await seed_featured_subjects(session)
            count = await session.scalar(
                select(func.count()).select_from(Subject).where(Subject.is_featured.is_(True))
            )
            assert count == len(FEATURED_SUBJECTS) == 11

        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # Unauthenticated rejected
            assert (await client.get("/api/v1/subjects")).status_code == 401

            reg_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": "StrongPassword123!",
                    "display_name": "Ahmed",
                },
            )
            headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

            # All featured subjects
            all_res = await client.get("/api/v1/subjects?featured=true", headers=headers)
            assert all_res.status_code == 200
            items = all_res.json()["items"]
            assert len(items) == 11
            assert all(item["is_featured"] is True for item in items)

            # Search filter ?q=phy
            search_res = await client.get("/api/v1/subjects?q=phy", headers=headers)
            assert search_res.status_code == 200
            search_items = search_res.json()["items"]
            assert len(search_items) == 1
            assert search_items[0]["name"] == "Physics"
            assert search_items[0]["slug"] == "physics"

            # ?featured=false returns empty list when no non-featured subjects exist
            non_feat = await client.get("/api/v1/subjects?featured=false", headers=headers)
            assert non_feat.status_code == 200
            assert non_feat.json()["items"] == []
    finally:
        await _cleanup_user(email)
        await engine.dispose()
