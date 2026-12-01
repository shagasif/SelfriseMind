from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.material import DocumentChunk, DocumentPage, Material, UploadSession
from app.models.user import User
from app.services.document_extractor import ExtractedPage, detect_headings_and_topics
from app.services.ingestion_service import resolve_ocr_languages
from sqlalchemy import delete


async def _cleanup_user(email: str) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(delete(User).where(User.email == email))
        await db.commit()


def _make_simple_pdf_bytes(text: str = "Newton gravity force", num_pages: int = 1) -> bytes:
    objects: list[bytes] = [b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"]
    kids = " ".join(f"{4 + i * 2} 0 R" for i in range(num_pages))
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n".encode()
    )
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    safe_text = text.replace("(", "").replace(")", "")
    for i in range(num_pages):
        p_num = 4 + i * 2
        c_num = p_num + 1
        stream = f"BT /F1 12 Tf 72 720 Td ({safe_text} page {i + 1}) Tj ET".encode()
        objects.append(
            f"{p_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {c_num} 0 R >>\nendobj\n".encode()
        )
        objects.append(
            f"{c_num} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream\nendobj\n"
        )
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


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
        json={"name": f"{name} Workspace", "subject_name": "Arabic"},
    )
    assert ws.status_code == 201
    return headers, ws.json()["id"]


def _levenshtein(a: str, b: str) -> int:
    if len(a) < len(b):
        return _levenshtein(b, a)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        curr = [i + 1]
        for j, cb in enumerate(b):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j + 1] + 1, prev[j] + cost))
        prev = curr
    return prev[-1]


def test_arabic_heading_detection() -> None:
    pages = [
        ExtractedPage(
            page_number=1,
            extraction_method="tesseract_ocr",
            extracted_text="الدرس الأول\nالتدريبات\nنص القراءة",
            extraction_confidence=Decimal("0.850"),
            needs_review=False,
        ),
        ExtractedPage(
            page_number=2,
            extraction_method="tesseract_ocr",
            extracted_text="المفردات الجديدة\nكلمة ومعناها",
            extraction_confidence=Decimal("0.850"),
            needs_review=False,
        ),
    ]
    topics = detect_headings_and_topics(pages)
    titles = [t.title for t in topics]
    assert "الدرس الأول" in titles
    assert "التدريبات" in titles
    assert topics[0].topic_type == "chapter"
    assert topics[1].topic_type == "topic"


def test_resolve_ocr_languages_per_document() -> None:
    now = __import__("datetime").datetime.now()
    arabic_book = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="العربية للطالبين",
        material_category="learning",
        material_type="book",
        original_filename="العربية للطالبين (المستوی الربع).pdf",
        copyright_attested_at=now,
    )
    assert resolve_ocr_languages(arabic_book, "Arabic") == "ara"

    # Ambiguous Arabic-script title (e.g. Urdu book without 'urdu' keyword) -> safe fallback
    urdu_ambiguous = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="کتاب",
        material_category="learning",
        material_type="book",
        original_filename="کتاب.pdf",
        copyright_attested_at=now,
    )
    assert resolve_ocr_languages(urdu_ambiguous, None) == "urd+ara+eng"

    # English PDF inside an Arabic-named/Arabic-subject workspace -> retains ara+eng
    english_in_arabic_ws = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="English Grammar Guide",
        material_category="learning",
        material_type="book",
        original_filename="grammar_guide.pdf",
        copyright_attested_at=now,
    )
    assert resolve_ocr_languages(english_in_arabic_ws, "Arabic") == "ara+eng"

    urdu_exam = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="Arbia Exam Paper",
        material_category="test_reference",
        material_type="past_paper",
        original_filename="arbia.docx",
        copyright_attested_at=now,
    )
    assert resolve_ocr_languages(urdu_exam, "Arabic") == "urd+ara+eng"

    english_book = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="Physics Mechanics",
        material_category="learning",
        material_type="book",
        original_filename="physics.pdf",
        detected_language="en",
        copyright_attested_at=now,
    )
    assert resolve_ocr_languages(english_book, "Physics") == "ara+eng"


@pytest.mark.anyio
async def test_chunked_upload_resume_quota_and_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_chunk_size_bytes", 200)
    email_a = f"p33.a.{uuid4().hex[:8]}@example.com"
    email_b = f"p33.b.{uuid4().hex[:8]}@example.com"
    pdf_bytes = _make_simple_pdf_bytes("Chunked Arabic Book Test", num_pages=2)
    transport = httpx.ASGITransport(app=app)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers_a, ws_a = await _register_and_create_workspace(client, email_a, "Owner A")
            headers_b, _ws_b = await _register_and_create_workspace(client, email_b, "Owner B")

            # 1. Create upload session
            sess_res = await client.post(
                f"/api/v1/workspaces/{ws_a}/materials/upload-sessions",
                headers=headers_a,
                json={
                    "title": "Chunked Book",
                    "material_category": "learning",
                    "material_type": "book",
                    "original_filename": "chunked.pdf",
                    "total_size_bytes": len(pdf_bytes),
                    "copyright_attested": True,
                },
            )
            assert sess_res.status_code == 201
            sess = sess_res.json()
            sess_id = sess["id"]
            total_chunks = sess["total_chunks"]
            assert total_chunks >= 2

            # 2. User B cannot access User A's upload session -> 404
            iso_res = await client.get(
                f"/api/v1/workspaces/{ws_a}/materials/upload-sessions/{sess_id}",
                headers=headers_b,
            )
            assert iso_res.status_code == 404

            # 3. Upload chunks with idempotent retry on chunk 0
            chunk_size = sess["chunk_size_bytes"]
            for idx in range(total_chunks):
                piece = pdf_bytes[idx * chunk_size : (idx + 1) * chunk_size]
                put_res = await client.put(
                    f"/api/v1/workspaces/{ws_a}/materials/upload-sessions/{sess_id}/chunks/{idx}",
                    headers=headers_a,
                    content=piece,
                )
                assert put_res.status_code == 200
            # Re-send chunk 0 idempotently
            dup_chunk = await client.put(
                f"/api/v1/workspaces/{ws_a}/materials/upload-sessions/{sess_id}/chunks/0",
                headers=headers_a,
                content=pdf_bytes[:chunk_size],
            )
            assert dup_chunk.status_code == 200
            assert len(dup_chunk.json()["received_chunks"]) == total_chunks

            # 4. Complete session -> 202, temp dir cleaned, status=completed
            comp_res = await client.post(
                f"/api/v1/workspaces/{ws_a}/materials/upload-sessions/{sess_id}/complete",
                headers=headers_a,
            )
            assert comp_res.status_code == 202
            mat_id = comp_res.json()["material"]["id"]

            # Idempotent re-complete returns existing material without duplicate
            comp_again = await client.post(
                f"/api/v1/workspaces/{ws_a}/materials/upload-sessions/{sess_id}/complete",
                headers=headers_a,
            )
            assert comp_again.status_code == 202
            assert comp_again.json()["material"]["id"] == mat_id

            async with AsyncSessionLocal() as db:
                db_sess = await db.scalar(select(UploadSession).where(UploadSession.id == sess_id))
                assert db_sess is not None
                assert db_sess.status == "completed"
                assert not Path(db_sess.temp_dir).exists()

            # 5. Page-level retry does not create duplicate pages or chunks
            retry_page = await client.post(
                f"/api/v1/workspaces/{ws_a}/materials/{mat_id}/pages/1/retry",
                headers=headers_a,
            )
            assert retry_page.status_code == 200
            assert retry_page.json()["page_status"] == "completed"

            async with AsyncSessionLocal() as db:
                pages = list(
                    await db.scalars(
                        select(DocumentPage).where(
                            DocumentPage.material_id == mat_id,
                            DocumentPage.page_number == 1,
                        )
                    )
                )
                assert len(pages) == 1
                chunks = list(
                    await db.scalars(
                        select(DocumentChunk).where(
                            DocumentChunk.material_id == mat_id,
                            DocumentChunk.page_start == 1,
                        )
                    )
                )
                assert len(chunks) == 1
    finally:
        await _cleanup_user(email_a)
        await _cleanup_user(email_b)
        await engine.dispose()


@pytest.mark.anyio
async def test_image_upload_magic_bytes_and_cancel_cleanup() -> None:
    email = f"p33.img.{uuid4().hex[:8]}@example.com"
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers, ws_id = await _register_and_create_workspace(client, email, "Img User")

            # Fake PNG rejected
            bad = await client.post(
                f"/api/v1/workspaces/{ws_id}/materials/upload",
                headers=headers,
                data={
                    "title": "Bad PNG",
                    "material_category": "learning",
                    "material_type": "document",
                    "copyright_attested": "true",
                },
                files={"file": ("bad.png", b"not-a-png", "image/png")},
            )
            assert bad.status_code == 422

            # Cancel upload session cleans up chunks
            sess = (
                await client.post(
                    f"/api/v1/workspaces/{ws_id}/materials/upload-sessions",
                    headers=headers,
                    json={
                        "title": "Cancel Test",
                        "material_category": "learning",
                        "material_type": "book",
                        "original_filename": "cancel.pdf",
                        "total_size_bytes": 1000,
                        "copyright_attested": True,
                    },
                )
            ).json()
            await client.put(
                f"/api/v1/workspaces/{ws_id}/materials/upload-sessions/{sess['id']}/chunks/0",
                headers=headers,
                content=b"%PDF-1.4\n" + b"0" * 100,
            )
            del_res = await client.delete(
                f"/api/v1/workspaces/{ws_id}/materials/upload-sessions/{sess['id']}",
                headers=headers,
            )
            assert del_res.status_code == 204
            async with AsyncSessionLocal() as db:
                db_sess = await db.scalar(
                    select(UploadSession).where(UploadSession.id == sess["id"])
                )
                assert db_sess is not None
                assert db_sess.status == "abandoned"
                assert not Path(db_sess.temp_dir).exists()
    finally:
        await _cleanup_user(email)
        await engine.dispose()
