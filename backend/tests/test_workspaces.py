from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete, select

from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.audit import AuditLog
from app.models.subject import Subject
from app.models.user import User


async def _cleanup(emails: list[str], subject_slugs: list[str] | None = None) -> None:
    async with AsyncSessionLocal() as session:
        for email in emails:
            await session.execute(delete(User).where(User.email == email.lower()))
        if subject_slugs:
            await session.execute(delete(Subject).where(Subject.slug.in_(subject_slugs)))
        await session.commit()


async def _register(client: httpx.AsyncClient, email: str, name: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "display_name": name},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.mark.anyio
async def test_workspace_lifecycle_settings_subject_and_audit_logs() -> None:
    email = f"ws.owner.{uuid4().hex[:8]}@example.com"
    custom_subject_name = f"Sarf and Nahw {uuid4().hex[:6]}"
    custom_slug = f"sarf-and-nahw-{custom_subject_name.split()[-1].lower()}"
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _register(client, email, "Owner")

            # 1. Create workspace (auto-creates default workspace_settings)
            create_res = await client.post(
                "/api/v1/workspaces",
                headers=headers,
                json={
                    "name": "English – Grammar Book",
                    "description": "Class 9 notes",
                    "learning_goal": "Master tenses",
                    "target_date": "2027-03-15",
                },
            )
            assert create_res.status_code == 201
            ws = create_res.json()
            ws_id = ws["id"]
            assert ws["name"] == "English – Grammar Book"
            assert ws["status"] == "active"
            assert ws["subject_status"] == "pending"
            assert ws["subject"] is None

            # 2. Default workspace_settings created automatically
            settings_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/settings", headers=headers
            )
            assert settings_res.status_code == 200
            settings_data = settings_res.json()
            assert settings_data["answer_mode"] == "mixed_labeled"
            assert settings_data["study_days"] == [1, 2, 3, 4, 5, 6]

            # 3. Update settings + validation
            bad_settings = await client.patch(
                f"/api/v1/workspaces/{ws_id}/settings",
                headers=headers,
                json={"daily_study_minutes": 2},
            )
            assert bad_settings.status_code == 422

            patch_settings = await client.patch(
                f"/api/v1/workspaces/{ws_id}/settings",
                headers=headers,
                json={
                    "answer_mode": "source_only",
                    "explanation_language": "roman_ur",
                    "learner_level": "intermediate",
                    "daily_study_minutes": 45,
                    "study_days": [5, 1, 3],
                },
            )
            assert patch_settings.status_code == 200
            updated_s = patch_settings.json()
            assert updated_s["answer_mode"] == "source_only"
            assert updated_s["daily_study_minutes"] == 45
            assert updated_s["study_days"] == [1, 3, 5]

            # 4. Confirm subject with custom subject name (origin='ai_detected')
            confirm_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/subject/confirm",
                headers=headers,
                json={"new_subject_name": custom_subject_name},
            )
            assert confirm_res.status_code == 200
            confirmed_ws = confirm_res.json()
            assert confirmed_ws["subject_status"] == "confirmed"
            assert confirmed_ws["subject"]["name"] == custom_subject_name

            # 5. Update & archive workspace, check list filters
            patch_res = await client.patch(
                f"/api/v1/workspaces/{ws_id}",
                headers=headers,
                json={"name": "Arabic – Grammar", "status": "archived"},
            )
            assert patch_res.status_code == 200
            assert patch_res.json()["status"] == "archived"

            active_list = await client.get("/api/v1/workspaces?status=active", headers=headers)
            assert active_list.status_code == 200
            assert active_list.json()["items"] == []

            archived_list = await client.get(
                "/api/v1/workspaces?status=archived", headers=headers
            )
            assert archived_list.status_code == 200
            assert len(archived_list.json()["items"]) == 1

            # 6. Restore when not deleted -> 409
            not_deleted_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/restore", headers=headers
            )
            assert not_deleted_res.status_code == 409
            assert not_deleted_res.json()["error"]["code"] == "WORKSPACE_NOT_DELETED"

            # 7. Soft-delete -> GET returns 404
            del_res = await client.delete(f"/api/v1/workspaces/{ws_id}", headers=headers)
            assert del_res.status_code == 204
            get_deleted = await client.get(f"/api/v1/workspaces/{ws_id}", headers=headers)
            assert get_deleted.status_code == 404
            assert get_deleted.json()["error"]["code"] == "WORKSPACE_NOT_FOUND"

            # 8. Owner restore -> GET returns 200
            restore_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/restore", headers=headers
            )
            assert restore_res.status_code == 200
            assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=headers)).status_code == 200

            # 9. Verify audit logs recorded for created, deleted, restored
            async with AsyncSessionLocal() as session:
                actions = list(
                    await session.scalars(
                        select(AuditLog.action)
                        .where(AuditLog.entity_id == ws_id)
                        .order_by(AuditLog.created_at.asc())
                    )
                )
            assert actions == ["workspace.created", "workspace.deleted", "workspace.restored"]
    finally:
        await _cleanup([email], [custom_slug])
        await engine.dispose()


@pytest.mark.anyio
async def test_two_user_workspace_isolation_returns_404_everywhere() -> None:
    email_a = f"user.a.{uuid4().hex[:8]}@example.com"
    email_b = f"user.b.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers_a = await _register(client, email_a, "User A")
            headers_b = await _register(client, email_b, "User B")

            # Unauthenticated rejected
            assert (await client.get("/api/v1/workspaces")).status_code == 401

            # User A creates an active workspace and a soft-deleted workspace
            ws_a = (
                await client.post(
                    "/api/v1/workspaces",
                    headers=headers_a,
                    json={"name": "User A Private Book"},
                )
            ).json()
            ws_a_id = ws_a["id"]

            ws_a_del = (
                await client.post(
                    "/api/v1/workspaces",
                    headers=headers_a,
                    json={"name": "User A Deleted Book"},
                )
            ).json()
            ws_a_del_id = ws_a_del["id"]
            assert (
                await client.delete(f"/api/v1/workspaces/{ws_a_del_id}", headers=headers_a)
            ).status_code == 204

            # User B sees 0 workspaces in list
            list_b = await client.get("/api/v1/workspaces?status=all", headers=headers_b)
            assert list_b.status_code == 200
            assert list_b.json()["items"] == []

            # User B gets 404 WORKSPACE_NOT_FOUND on every User A workspace endpoint
            checks = [
                await client.get(f"/api/v1/workspaces/{ws_a_id}", headers=headers_b),
                await client.patch(
                    f"/api/v1/workspaces/{ws_a_id}",
                    headers=headers_b,
                    json={"name": "Hacked"},
                ),
                await client.delete(f"/api/v1/workspaces/{ws_a_id}", headers=headers_b),
                await client.post(
                    f"/api/v1/workspaces/{ws_a_del_id}/restore", headers=headers_b
                ),
                await client.get(f"/api/v1/workspaces/{ws_a_id}/settings", headers=headers_b),
                await client.patch(
                    f"/api/v1/workspaces/{ws_a_id}/settings",
                    headers=headers_b,
                    json={"answer_mode": "source_only"},
                ),
                await client.post(
                    f"/api/v1/workspaces/{ws_a_id}/subject/confirm",
                    headers=headers_b,
                    json={"new_subject_name": "Hacked Subject"},
                ),
                await client.get(f"/api/v1/workspaces/{uuid4()}", headers=headers_b),
            ]
            for res in checks:
                assert res.status_code == 404
                assert res.json()["error"]["code"] == "WORKSPACE_NOT_FOUND"

            # Verify User A's workspace was untouched
            verify_a = await client.get(f"/api/v1/workspaces/{ws_a_id}", headers=headers_a)
            assert verify_a.status_code == 200
            assert verify_a.json()["name"] == "User A Private Book"
    finally:
        await _cleanup([email_a, email_b])
        await engine.dispose()
