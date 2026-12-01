from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete, func, select

from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.material import DocumentChunk, DocumentPage, Material
from app.models.user import User
from app.services.ingestion_service import resolve_ocr_languages, retry_single_material_page
from app.services.ocr_service import OcrResult, has_urdu_page_signals, resolve_page_ocr_languages


async def _cleanup_user(email: str) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(delete(User).where(User.email == email))
        await db.commit()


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


def test_page_language_arabic_only_vs_urdu_and_mixed() -> None:
    # 1. Arabic-only textbook page stays ara
    arabic_page = "سالمٌ يُحِبُّ كثيراً تلك الحَلْوَى التي تَصْنَعُها أُمُّهُ بِيَدَيْها"
    assert has_urdu_page_signals(arabic_page) is False
    assert resolve_page_ocr_languages("ara", arabic_page) == "ara"

    # 2. Urdu exercise heading (including OCR typo 'ترحم') escalates to urd+ara
    urdu_heading_page = "<<\nالتدريب الخامس:\nترحم من الأردية إلى العربية:\n(1): مل بي ريك"
    assert has_urdu_page_signals(urdu_heading_page) is True
    assert resolve_page_ocr_languages("ara", urdu_heading_page) == "urd+ara"

    # 3. Mixed Arabic heading + Urdu Nastaliq text escalates to urd+ara
    mixed_page = "التدريب الخامس\nمیں ہمیشہ گھر کے پکے ہوئے کھانوں کو ترجیح دیتا ہوں۔"
    assert has_urdu_page_signals(mixed_page) is True
    assert resolve_page_ocr_languages("ara", mixed_page) == "urd+ara"

    # 4. Ambiguous Arabic-script book title falls back to urd+ara+eng at document level,
    # while Arabic-subject page without Urdu markers stays conservative ("ara")
    ambiguous_book = Material(
        workspace_id=uuid4(),
        uploaded_by=uuid4(),
        title="کتاب",
        material_category="learning",
        material_type="book",
        original_filename="کتاب.pdf",
    )
    assert resolve_ocr_languages(ambiguous_book, None) == "urd+ara+eng"
    assert resolve_page_ocr_languages("ara", "الدرس الأول") == "ara"


@pytest.mark.anyio
async def test_pages_pagination_and_workspace_isolation() -> None:
    email_a = f"pages-a-{uuid4().hex[:8]}@example.com"
    email_b = f"pages-b-{uuid4().hex[:8]}@example.com"
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers_a, ws_a = await _register_and_create_workspace(client, email_a, "Owner A")
            headers_b, ws_b = await _register_and_create_workspace(client, email_b, "Owner B")

            async with AsyncSessionLocal() as db:
                user_a = await db.scalar(select(User).where(User.email == email_a))
                assert user_a is not None
                mat_large = Material(
                    workspace_id=ws_a,
                    uploaded_by=user_a.id,
                    title="Large Book 176",
                    material_category="learning",
                    material_type="book",
                    original_filename="large.pdf",
                    mime_type="application/pdf",
                    processing_status="needs_review",
                    page_count=176,
                )
                mat_small = Material(
                    workspace_id=ws_a,
                    uploaded_by=user_a.id,
                    title="Small Book 12",
                    material_category="learning",
                    material_type="book",
                    original_filename="small.pdf",
                    mime_type="application/pdf",
                    processing_status="ready",
                    page_count=12,
                )
                db.add_all([mat_large, mat_small])
                await db.flush()

                for pno in range(1, 177):
                    db.add(
                        DocumentPage(
                            material_id=mat_large.id,
                            workspace_id=ws_a,
                            page_number=pno,
                            extraction_method="tesseract_ocr",
                            extracted_text=f"Page {pno} Arabic text",
                            extraction_confidence=Decimal("0.600"),
                            needs_review=True,
                            page_status="low_confidence",
                        )
                    )
                for pno in range(1, 13):
                    db.add(
                        DocumentPage(
                            material_id=mat_small.id,
                            workspace_id=ws_a,
                            page_number=pno,
                            extraction_method="text_layer",
                            extracted_text=f"Small page {pno}",
                            extraction_confidence=Decimal("0.950"),
                            needs_review=False,
                            page_status="completed",
                        )
                    )
                await db.commit()
                large_id = str(mat_large.id)
                small_id = str(mat_small.id)

            # Material with > 100 pages: batch 1 (1..100) + batch 2 (101..176)
            b1 = await client.get(
                f"/api/v1/workspaces/{ws_a}/materials/{large_id}/pages?from_page=1&to_page=100",
                headers=headers_a,
            )
            b2 = await client.get(
                f"/api/v1/workspaces/{ws_a}/materials/{large_id}/pages?from_page=101&to_page=176",
                headers=headers_a,
            )
            assert b1.status_code == 200 and b2.status_code == 200
            d1, d2 = b1.json(), b2.json()
            assert d1["total_pages"] == 176
            assert d2["total_pages"] == 176
            all_nums = [p["page_number"] for p in d1["items"]] + [p["page_number"] for p in d2["items"]]
            assert all_nums == list(range(1, 177))

            # Material with < 100 pages
            sm = await client.get(
                f"/api/v1/workspaces/{ws_a}/materials/{small_id}/pages?from_page=1&to_page=100",
                headers=headers_a,
            )
            assert sm.status_code == 200
            assert sm.json()["total_pages"] == 12
            assert [p["page_number"] for p in sm.json()["items"]] == list(range(1, 13))

            # Workspace isolation: user B cannot access user A's material pages or retry
            iso_get = await client.get(
                f"/api/v1/workspaces/{ws_b}/materials/{large_id}/pages",
                headers=headers_b,
            )
            iso_retry = await client.post(
                f"/api/v1/workspaces/{ws_b}/materials/{large_id}/pages/1/retry",
                headers=headers_b,
            )
            assert iso_get.status_code == 404
            assert iso_retry.status_code == 404
    finally:
        await _cleanup_user(email_a)
        await _cleanup_user(email_b)
        await engine.dispose()


@pytest.mark.anyio
async def test_retry_single_page_no_duplicate_pages_or_chunks() -> None:
    email = f"retry-nodup-{uuid4().hex[:8]}@example.com"
    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers, ws_id = await _register_and_create_workspace(client, email, "Retry Tester")
            async with AsyncSessionLocal() as db:
                user = await db.scalar(select(User).where(User.email == email))
                assert user is not None
                mat = Material(
                    workspace_id=ws_id,
                    uploaded_by=user.id,
                    title="العربية للطالبين",
                    material_category="learning",
                    material_type="book",
                    original_filename="test.pdf",
                    mime_type="application/pdf",
                    storage_path="dummy/test.pdf",
                    processing_status="needs_review",
                    page_count=1,
                )
                db.add(mat)
                await db.flush()
                page = DocumentPage(
                    material_id=mat.id,
                    workspace_id=ws_id,
                    page_number=15,
                    extraction_method="tesseract_ocr",
                    extracted_text="التدريب الخامس:\nترحم من الأردية إلى العربية:",
                    extraction_confidence=Decimal("0.433"),
                    needs_review=True,
                    page_status="low_confidence",
                    language="ar",
                )
                chunk = DocumentChunk(
                    workspace_id=ws_id,
                    material_id=mat.id,
                    chunk_index=1,
                    page_start=15,
                    page_end=15,
                    heading_path="التدريب الخامس",
                    content="التدريب الخامس",
                    token_count=4,
                    language="ar",
                )
                db.add_all([page, chunk])
                await db.commit()

                mock_ocr = OcrResult(
                    text="التدريب الخامس:\nترجم من الأردية إلى العربية:\nمیں ہمیشہ گھر کے پکے ہوئے کھانوں",
                    confidence=Decimal("0.680"),
                    page_status="low_confidence",
                    needs_review=True,
                    language="ar",
                )
                with (
                    patch("app.services.ingestion_service.resolve_material_file", return_value=Path("dummy.pdf")),
                    patch(
                        "app.services.document_extractor.render_pdf_page_png",
                        new=AsyncMock(return_value=b"png"),
                    ),
                    patch(
                        "app.services.document_extractor.ocr_page_with_routing",
                        new=AsyncMock(return_value=mock_ocr),
                    ) as mock_ocr_call,
                ):
                    # Also patch pdfplumber.open in document_extractor to avoid opening dummy.pdf
                    class _FakePage:
                        def extract_text(self) -> str:
                            return ""

                    class _FakePdf:
                        pages = [_FakePage()] * 15
                        def __enter__(self):
                            return self
                        def __exit__(self, *args):
                            return False

                    with patch("app.services.document_extractor.pdfplumber.open", return_value=_FakePdf()):
                        updated = await retry_single_material_page(db, mat, page)

                assert mock_ocr_call.await_args is not None
                assert mock_ocr_call.await_args.kwargs["languages"] == "urd+ara"
                assert updated.needs_review is True
                assert updated.page_status == "low_confidence"

                page_count = await db.scalar(
                    select(func.count()).select_from(DocumentPage).where(DocumentPage.material_id == mat.id)
                )
                chunk_count = await db.scalar(
                    select(func.count()).select_from(DocumentChunk).where(DocumentChunk.material_id == mat.id)
                )
                assert page_count == 1
                assert chunk_count == 1
    finally:
        await _cleanup_user(email)
        await engine.dispose()
