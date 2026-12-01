from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import docx
import httpx
import pytest
from sqlalchemy import delete, func, select

from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.material import DocumentChunk, DocumentPage, Material
from app.models.user import User
from app.services.storage_service import get_storage_root


def _make_docx_bytes(chapters: list[tuple[str, str, str]]) -> bytes:
    doc = docx.Document()
    for ch_title, sub_title, body in chapters:
        doc.add_heading(ch_title, level=1)
        doc.add_heading(sub_title, level=2)
        doc.add_paragraph(body)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_simple_pdf_bytes(text: str = "Newton gravity force", num_pages: int = 1) -> bytes:
    """Create a minimal valid multi-page PDF with selectable text."""
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages, 3: Font
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

    kids = " ".join(f"{4 + i * 2} 0 R" for i in range(num_pages))
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n".encode()
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    safe_text = text.replace("(", "").replace(")", "")
    for i in range(num_pages):
        page_obj_num = 4 + i * 2
        content_obj_num = page_obj_num + 1
        stream = f"BT /F1 12 Tf 72 720 Td ({safe_text} page {i + 1}) Tj ET".encode()
        objects.append(
            f"{page_obj_num} 0 obj\n<< /Type /Page /Parent 2 0 R "
            f"/MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {content_obj_num} 0 R >>\nendobj\n".encode()
        )
        objects.append(
            f"{content_obj_num} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


async def _cleanup_users(emails: list[str]) -> None:
    async with AsyncSessionLocal() as session:
        for email in emails:
            await session.execute(delete(User).where(User.email == email.lower()))
        await session.commit()


async def _register_and_create_workspace(
    client: httpx.AsyncClient, email: str, name: str
) -> tuple[dict[str, str], str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "display_name": name},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ws = await client.post(
        "/api/v1/workspaces",
        headers=headers,
        json={"name": f"{name} Workspace"},
    )
    assert ws.status_code == 201
    return headers, ws.json()["id"]


@pytest.mark.anyio
async def test_docx_upload_extract_download_search_correct_retry_and_delete() -> None:
    email = f"mat.docx.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)
    docx_bytes = _make_docx_bytes(
        [
            (
                "Chapter 1: Laws of Motion",
                "1.1 Second Law",
                "Force equals mass times acceleration in classical mechanics.",
            )
        ]
    )

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers, ws_id = await _register_and_create_workspace(client, email, "Docx User")

            # 1. Upload DOCX
            up_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Physics Notes",
                    "material_category": "learning",
                    "material_type": "class_notes",
                    "copyright_attested": "true",
                },
                files={
                    "file": (
                        "notes.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert up_res.status_code == 202
            up_data = up_res.json()
            mat_id = up_data["material"]["id"]
            job_id = up_data["job"]["id"]

            # 2. Check status & job
            status_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}/status", headers=headers
            )
            assert status_res.status_code == 200
            st = status_res.json()
            assert st["processing_status"] == "ready"
            assert st["page_count"] == 1
            assert st["topics_detected"] == 2

            job_res = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
            assert job_res.status_code == 200
            assert job_res.json()["status"] == "succeeded"
            assert job_res.json()["progress_pct"] == 100

            # 3. Download file directly
            dl_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}/download", headers=headers
            )
            assert dl_res.status_code == 200
            assert dl_res.content == docx_bytes

            # 4. Topic tree & confirm
            tree_res = await client.get(f"/api/v1/workspaces/{ws_id}/topics", headers=headers)
            assert tree_res.status_code == 200
            roots = tree_res.json()["items"]
            assert len(roots) == 1
            assert roots[0]["title"] == "Chapter 1: Laws of Motion"
            assert len(roots[0]["children"]) == 1
            assert roots[0]["children"][0]["title"] == "1.1 Second Law"

            conf_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/topics/confirm",
                headers=headers,
                json={"confirm_all": True},
            )
            assert conf_res.status_code == 200
            assert conf_res.json()["confirmed"] == 2

            # 5. Keyword tsvector search
            search_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/search?q=acceleration", headers=headers
            )
            assert search_res.status_code == 200
            assert len(search_res.json()["items"]) == 1
            assert search_res.json()["items"][0]["page_start"] == 1

            # 6. Page retrieval & correction (updates search index)
            pages_res = await client.get(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}/pages", headers=headers
            )
            assert pages_res.status_code == 200
            assert pages_res.json()["total_pages"] == 1

            corr_res = await client.patch(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}/pages/1",
                headers=headers,
                json={"corrected_text": "Kinematics studies velocity and displacement."},
            )
            assert corr_res.status_code == 200
            assert corr_res.json()["is_corrected"] is True

            search_corr = await client.get(
                f"/api/v1/workspaces/{ws_id}/search?q=kinematics", headers=headers
            )
            assert search_corr.status_code == 200
            assert len(search_corr.json()["items"]) == 1

            # 7. Safe retry does not duplicate pages or chunks
            retry_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}/retry", headers=headers
            )
            assert retry_res.status_code == 202
            async with AsyncSessionLocal() as session:
                page_cnt = await session.scalar(
                    select(func.count())
                    .select_from(DocumentPage)
                    .where(DocumentPage.material_id == UUID(mat_id))
                )
                chunk_cnt = await session.scalar(
                    select(func.count())
                    .select_from(DocumentChunk)
                    .where(DocumentChunk.material_id == UUID(mat_id))
                )
                assert page_cnt == 1
                assert chunk_cnt == 1

            # 8. Delete removes file, pages, chunks, and hides from search
            del_res = await client.delete(
                f"/api/v1/workspaces/{ws_id}/materials/{mat_id}", headers=headers
            )
            assert del_res.status_code == 204
            assert (
                await client.get(
                    f"/api/v1/workspaces/{ws_id}/search?q=acceleration", headers=headers
                )
            ).json()["items"] == []
            assert (
                await client.get(
                    f"/api/v1/workspaces/{ws_id}/materials/{mat_id}", headers=headers
                )
            ).status_code == 404
    finally:
        await _cleanup_users([email])
        await engine.dispose()


@pytest.mark.anyio
async def test_pdf_extraction_and_validation_and_limits() -> None:
    email = f"mat.limits.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)
    valid_pdf = _make_simple_pdf_bytes("Gravity pulls objects downward", num_pages=1)
    too_many_pages_pdf = _make_simple_pdf_bytes("Overflow", num_pages=1001)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers, ws_id = await _register_and_create_workspace(client, email, "Limits User")

            # 1. Normal PDF upload without copyright_attested succeeds & leaves copyright_attested_at as None
            no_att = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Personal Study PDF",
                    "material_category": "learning",
                    "material_type": "book",
                },
                files={"file": ("personal_book.pdf", _make_simple_pdf_bytes("Personal notes", 1), "application/pdf")},
            )
            assert no_att.status_code == 202
            assert no_att.json()["material"]["copyright_attested_at"] is None
            await client.delete(
                f"/api/v1/workspaces/{ws_id}/materials/{no_att.json()['material']['id']}",
                headers=headers,
            )

            # 2. Fake PDF magic bytes -> 422
            fake_pdf = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Fake PDF",
                    "material_category": "learning",
                    "material_type": "book",
                    "copyright_attested": "true",
                },
                files={"file": ("fake.pdf", b"not a real pdf", "application/pdf")},
            )
            assert fake_pdf.status_code == 422
            assert fake_pdf.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

            # 3. Over configured size limit -> 413 (using image 20 MB limit or monkeypatched PDF cap)
            oversized_img = b"\x89PNG\r\n\x1a\n" + (b"0" * (20 * 1024 * 1024))
            big_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Huge PNG",
                    "material_category": "learning",
                    "material_type": "document",
                    "copyright_attested": "true",
                },
                files={"file": ("big.png", oversized_img, "image/png")},
            )
            assert big_res.status_code == 413
            assert big_res.json()["error"]["code"] == "FILE_TOO_LARGE"

            # 4. Valid digital PDF -> extracted & searchable
            ok_pdf = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Gravity PDF",
                    "material_category": "learning",
                    "material_type": "book",
                    "copyright_attested": "true",
                },
                files={"file": ("gravity.pdf", valid_pdf, "application/pdf")},
            )
            assert ok_pdf.status_code == 202
            ok_mat_id = ok_pdf.json()["material"]["id"]
            st = (
                await client.get(
                    f"/api/v1/workspaces/{ws_id}/materials/{ok_mat_id}/status",
                    headers=headers,
                )
            ).json()
            assert st["processing_status"] == "ready"
            assert st["page_count"] == 1

            search_pdf = await client.get(
                f"/api/v1/workspaces/{ws_id}/search?q=gravity", headers=headers
            )
            assert len(search_pdf.json()["items"]) == 1

            # 5. Duplicate checksum in same workspace -> 409
            dup_res = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Duplicate Gravity",
                    "material_category": "learning",
                    "material_type": "book",
                    "copyright_attested": "true",
                },
                files={"file": ("gravity.pdf", valid_pdf, "application/pdf")},
            )
            assert dup_res.status_code == 409
            assert dup_res.json()["error"]["code"] == "DUPLICATE_MATERIAL"

            # 6. 101-page PDF fails during extraction with PAGE_LIMIT_EXCEEDED
            over_pages = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "101 Pages",
                    "material_category": "learning",
                    "material_type": "book",
                    "copyright_attested": "true",
                },
                files={"file": ("101.pdf", too_many_pages_pdf, "application/pdf")},
            )
            assert over_pages.status_code == 202
            over_id = over_pages.json()["material"]["id"]
            over_st = (
                await client.get(
                    f"/api/v1/workspaces/{ws_id}/materials/{over_id}/status",
                    headers=headers,
                )
            ).json()
            assert over_st["processing_status"] == "failed"
            assert over_st["job"]["error_code"] == "PAGE_LIMIT_EXCEEDED"

            # 7. Upload 3 more unique PDFs (total 5) then 6th is rejected with 422
            for idx in range(3):
                p = _make_simple_pdf_bytes(f"Unique sample content {idx}")
                r = await client.post(
                    f"/api/v1/workspaces/{ws_id}/materials/upload",
                    headers=headers,
                    data={
                        "title": f"Extra {idx}",
                        "material_category": "learning",
                        "material_type": "document",
                        "copyright_attested": "true",
                    },
                    files={"file": (f"extra_{idx}.pdf", p, "application/pdf")},
                )
                assert r.status_code == 202

            sixth = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Sixth File",
                    "material_category": "learning",
                    "material_type": "document",
                    "copyright_attested": "true",
                },
                files={
                    "file": (
                        "sixth.pdf",
                        _make_simple_pdf_bytes("Sixth unique"),
                        "application/pdf",
                    )
                },
            )
            assert sixth.status_code == 422
            assert sixth.json()["error"]["code"] == "WORKSPACE_FILE_LIMIT_REACHED"
    finally:
        # Clean up stored files and DB rows
        async with AsyncSessionLocal() as session:
            paths = list(
                await session.scalars(
                    select(Material.storage_path)
                    .join(User, User.id == Material.uploaded_by)
                    .where(User.email == email.lower())
                )
            )
        root = get_storage_root()
        for sp in paths:
            if sp:
                target = Path(root / sp)
                if target.is_file():
                    target.unlink()
        await _cleanup_users([email])
        await engine.dispose()


@pytest.mark.anyio
async def test_two_user_material_topic_search_and_job_isolation() -> None:
    email_a = f"mat.a.{uuid4().hex[:8]}@example.com"
    email_b = f"mat.b.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)
    pdf_a = _make_simple_pdf_bytes("Secret quantum mechanics notes")

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers_a, ws_a = await _register_and_create_workspace(client, email_a, "User A")
            headers_b, ws_b = await _register_and_create_workspace(client, email_b, "User B")

            up = await client.post(
                f"/api/v1/workspaces/{ws_a}/materials/upload",
                headers=headers_a,
                data={
                    "title": "User A Secret",
                    "material_category": "learning",
                    "material_type": "book",
                    "copyright_attested": "true",
                },
                files={"file": ("secret.pdf", pdf_a, "application/pdf")},
            )
            assert up.status_code == 202
            mat_id = up.json()["material"]["id"]
            job_id = up.json()["job"]["id"]

            # User B cannot access User A's materials, pages, topics, search, or jobs
            checks = [
                await client.get(f"/api/v1/workspaces/{ws_a}/materials", headers=headers_b),
                await client.get(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}", headers=headers_b
                ),
                await client.get(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/download", headers=headers_b
                ),
                await client.delete(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}", headers=headers_b
                ),
                await client.get(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/status", headers=headers_b
                ),
                await client.post(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/retry", headers=headers_b
                ),
                await client.get(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/pages", headers=headers_b
                ),
                await client.patch(
                    f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/pages/1",
                    headers=headers_b,
                    json={"corrected_text": "hacked"},
                ),
                await client.get(f"/api/v1/workspaces/{ws_a}/topics", headers=headers_b),
                await client.get(
                    f"/api/v1/workspaces/{ws_a}/search?q=quantum", headers=headers_b
                ),
                await client.get(f"/api/v1/jobs/{job_id}", headers=headers_b),
            ]
            for res in checks:
                assert res.status_code == 404

            # User B searching their own workspace never sees User A's chunks
            search_b = await client.get(
                f"/api/v1/workspaces/{ws_b}/search?q=quantum", headers=headers_b
            )
            assert search_b.status_code == 200
            assert search_b.json()["items"] == []

            # Clean up User A's stored file
            await client.delete(
                f"/api/v1/workspaces/{ws_a}/materials/{mat_id}", headers=headers_a
            )
    finally:
        await _cleanup_users([email_a, email_b])
        await engine.dispose()
