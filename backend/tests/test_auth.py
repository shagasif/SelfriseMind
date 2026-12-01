from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from sqlalchemy import delete, select, update

from app.core.config import settings
from app.core.security import verify_password
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.user import User


async def _cleanup_user(email: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(delete(User).where(User.email == email.lower()))
        await session.commit()


async def _get_user(email: str) -> User | None:
    async with AsyncSessionLocal() as session:
        return await session.scalar(select(User).where(User.email == email.lower()))


async def _set_user_status(email: str, status_value: str) -> None:
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User).where(User.email == email.lower()).values(account_status=status_value)
        )
        await session.commit()


@pytest.mark.anyio
async def test_register_login_me_and_consents_flow() -> None:
    email = f"Test.Learner.{uuid4().hex[:8]}@Example.COM"
    normalized_email = email.lower()
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Register
            reg_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": "StrongPassword123!",
                    "display_name": "Bilal Learner",
                },
            )
            assert reg_res.status_code == 201
            reg_data = reg_res.json()
            assert reg_data["token_type"] == "bearer"
            assert reg_data["access_token"]
            assert reg_data["expires_in"] == settings.access_token_expire_minutes * 60

            # Verify password was hashed with Argon2 (never stored in plaintext)
            db_user = await _get_user(normalized_email)
            assert db_user is not None
            assert db_user.email == normalized_email
            assert db_user.password_hash is not None
            assert db_user.password_hash != "StrongPassword123!"
            assert db_user.password_hash.startswith("$argon2")
            assert verify_password("StrongPassword123!", db_user.password_hash)

            # 2. Duplicate registration returns 409
            dup_res = await client.post(
                "/api/v1/auth/register",
                json={
                    "email": normalized_email,
                    "password": "StrongPassword123!",
                    "display_name": "Duplicate",
                },
            )
            assert dup_res.status_code == 409
            assert dup_res.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

            # 3. GET /auth/me with issued token
            me_res = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {reg_data['access_token']}"},
            )
            assert me_res.status_code == 200
            me_data = me_res.json()
            assert me_data["email"] == normalized_email
            assert me_data["role"] == "learner"
            assert me_data["account_status"] == "active"
            assert me_data["onboarding_completed"] is False
            assert me_data["consents_required"] == ["terms", "privacy"]
            assert me_data["profile"]["display_name"] == "Bilal Learner"

            # 4. POST /auth/consents
            consent_res = await client.post(
                "/api/v1/auth/consents",
                headers={"Authorization": f"Bearer {reg_data['access_token']}"},
                json={
                    "consents": [
                        {"type": "terms", "document_version": "terms-2026-11", "granted": True},
                        {"type": "privacy", "document_version": "privacy-2026-11", "granted": True},
                    ]
                },
            )
            assert consent_res.status_code == 201
            assert consent_res.json() == {"recorded": 2}

            # 5. GET /auth/me now shows no pending required consents
            me_after = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {reg_data['access_token']}"},
            )
            assert me_after.status_code == 200
            assert me_after.json()["consents_required"] == []

            # 6. Login with valid credentials
            login_res = await client.post(
                "/api/v1/auth/login",
                json={"email": normalized_email, "password": "StrongPassword123!"},
            )
            assert login_res.status_code == 200
            assert login_res.json()["access_token"]

            # 7. Login with wrong password returns 401
            bad_login = await client.post(
                "/api/v1/auth/login",
                json={"email": normalized_email, "password": "WrongPassword!"},
            )
            assert bad_login.status_code == 401
            assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

            # 8. Suspended account is rejected with 403
            await _set_user_status(normalized_email, "suspended")
            suspended_me = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {reg_data['access_token']}"},
            )
            assert suspended_me.status_code == 403
            assert suspended_me.json()["error"]["code"] == "ACCOUNT_INACTIVE"
    finally:
        await _cleanup_user(normalized_email)
        await engine.dispose()


@pytest.mark.anyio
async def test_auth_security_rejects_missing_invalid_and_expired_tokens() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Missing token
        no_auth = await client.get("/api/v1/auth/me")
        assert no_auth.status_code == 401
        assert no_auth.json()["error"]["code"] == "UNAUTHORIZED"

        # Tampered / invalid token
        bad_auth = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer not-a-valid-jwt"},
        )
        assert bad_auth.status_code == 401
        assert bad_auth.json()["error"]["code"] == "INVALID_TOKEN"

        # Expired token
        expired_payload = {
            "sub": str(uuid4()),
            "email": "expired@example.com",
            "role": "learner",
            "type": "access",
            "iat": int((datetime.now(UTC) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(UTC) - timedelta(hours=1)).timestamp()),
        }
        expired_token = jwt.encode(
            expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )
        exp_auth = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert exp_auth.status_code == 401
        assert exp_auth.json()["error"]["code"] == "INVALID_TOKEN"


@pytest.mark.anyio
async def test_register_validation_rejects_short_password_and_invalid_email() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "short",
                "display_name": "Test",
            },
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"
