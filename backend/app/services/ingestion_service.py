from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, func, select, update

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.job import ProcessingJob
from app.models.material import DocumentChunk, DocumentPage, Material
from app.models.subject import Subject
from app.models.topic import Topic, TopicSource
from app.models.workspace import Workspace
from app.services.document_extractor import (
    ExtractedPage,
    ExtractionError,
    chunk_page_text,
    detect_headings_and_topics,
    extract_docx_sections,
    extract_image_material,
    extract_pdf_page_batch,
    get_pdf_page_count,
)
from app.services.ocr_service import resolve_page_ocr_languages
from app.services.storage_service import resolve_material_file


def resolve_ocr_languages(material: Material, workspace_subject: str | None = None) -> str:
    """Select free local OCR language pack per document without workspace-name false matches."""
    if material.detected_language == "ur":
        return settings.ocr_languages_urdu_mixed
    if material.detected_language == "ar":
        return settings.ocr_languages_arabic
    if material.detected_language == "en":
        return settings.ocr_languages_default

    doc_hints = " ".join(
        part for part in (material.title or "", material.original_filename or "") if part
    ).lower()
    subject_hint = (workspace_subject or "").lower()

    if any(tok in doc_hints for tok in ("urdu", "urd", "اردو", "arbia", "past_paper", "sample_paper")):
        return settings.ocr_languages_urdu_mixed
    if "urdu" in subject_hint or "اردو" in subject_hint:
        return settings.ocr_languages_urdu_mixed
    if material.material_category == "test_reference" and any(
        tok in doc_hints for tok in ("exam", "paper", "امتحان")
    ):
        return settings.ocr_languages_urdu_mixed

    has_doc_arabic_script = any("\u0600" <= ch <= "\u06FF" for ch in doc_hints)
    has_explicit_arabic = any(
        tok in doc_hints for tok in ("العربية", "عربي", "arab", "arabic")
    )

    if has_explicit_arabic:
        return settings.ocr_languages_arabic
    if has_doc_arabic_script:
        if "arab" in subject_hint or "عربي" in subject_hint:
            return settings.ocr_languages_arabic
        # Ambiguous Arabic-script title/filename -> safe Urdu+Arabic+English fallback
        return settings.ocr_languages_urdu_mixed

    return settings.ocr_languages_default


async def _mark_failed(
    material_id: UUID,
    job_id: UUID,
    error_code: str,
    error_message: str,
) -> None:
    async with AsyncSessionLocal() as session:
        material = await session.scalar(select(Material).where(Material.id == material_id))
        job = await session.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id))
        now = datetime.now(UTC)

        if material is not None:
            material.processing_status = "failed"
            material.processing_error = error_message
            material.updated_at = now
        if job is not None:
            job.status = "failed"
            job.error_code = error_code
            job.error_message = error_message
            job.finished_at = now
        await session.commit()


async def _upsert_page_batch(
    session,
    material: Material,
    batch_pages: list[ExtractedPage],
) -> None:
    """Upsert extracted pages in a batch without overwriting manually corrected pages."""
    page_nums = [p.page_number for p in batch_pages]
    existing_rows = list(
        await session.scalars(
            select(DocumentPage).where(
                DocumentPage.material_id == material.id,
                DocumentPage.page_number.in_(page_nums),
            )
        )
    )
    existing_by_num = {row.page_number: row for row in existing_rows}

    for p in batch_pages:
        existing = existing_by_num.get(p.page_number)
        if existing is not None:
            if existing.page_status == "manually_corrected":
                continue
            existing.extraction_method = p.extraction_method
            existing.extracted_text = p.extracted_text
            existing.extraction_confidence = p.extraction_confidence
            existing.needs_review = p.needs_review
            existing.page_status = p.page_status
            existing.language = p.language
            existing.updated_at = datetime.now(UTC)
        else:
            session.add(
                DocumentPage(
                    material_id=material.id,
                    workspace_id=material.workspace_id,
                    page_number=p.page_number,
                    extraction_method=p.extraction_method,
                    extracted_text=p.extracted_text,
                    extraction_confidence=p.extraction_confidence,
                    needs_review=p.needs_review,
                    page_status=p.page_status,
                    language=p.language,
                )
            )


async def _rebuild_topics_and_chunks(
    session,
    material: Material,
    all_pages: list[ExtractedPage],
) -> tuple[int, int, bool]:
    """Detect topics and rebuild tsvector chunks cleanly without duplicates."""
    await session.execute(delete(DocumentChunk).where(DocumentChunk.material_id == material.id))
    await session.execute(delete(TopicSource).where(TopicSource.material_id == material.id))

    detected_topics = detect_headings_and_topics(all_pages)
    existing_topics = list(
        await session.scalars(
            select(Topic).where(
                Topic.workspace_id == material.workspace_id,
                Topic.deleted_at.is_(None),
            )
        )
    )
    existing_by_title = {t.title.lower(): t for t in existing_topics}

    created_topics: list[Topic] = []
    for dt in detected_topics:
        existing = existing_by_title.get(dt.title.lower())
        if existing is not None:
            created_topics.append(existing)
            continue

        parent_id = (
            created_topics[dt.parent_index].id
            if dt.parent_index is not None and dt.parent_index < len(created_topics)
            else None
        )
        depth = 1 if parent_id is not None else 0
        topic = Topic(
            workspace_id=material.workspace_id,
            parent_topic_id=parent_id,
            title=dt.title,
            topic_type=dt.topic_type,
            order_index=dt.order_index,
            depth=depth,
            origin="ai_detected",
            is_confirmed=False,
        )
        session.add(topic)
        await session.flush()
        existing_by_title[dt.title.lower()] = topic
        created_topics.append(topic)

    seen_topic_source_ids: set[UUID] = set()
    for dt, topic in zip(detected_topics, created_topics, strict=True):
        if topic.id in seen_topic_source_ids:
            continue
        seen_topic_source_ids.add(topic.id)
        session.add(
            TopicSource(
                topic_id=topic.id,
                material_id=material.id,
                workspace_id=material.workspace_id,
                start_page=dt.start_page,
                end_page=dt.end_page,
            )
        )

    chunk_idx = 0
    for p in all_pages:
        matching_topic = None
        for dt, topic in zip(detected_topics, created_topics, strict=True):
            if dt.start_page <= p.page_number <= dt.end_page:
                matching_topic = topic
        heading_path = matching_topic.title if matching_topic else material.title
        for chunk in chunk_page_text(
            p.extracted_text,
            p.page_number,
            heading_path,
            start_chunk_index=chunk_idx,
        ):
            session.add(
                DocumentChunk(
                    workspace_id=material.workspace_id,
                    material_id=material.id,
                    topic_id=matching_topic.id if matching_topic else None,
                    chunk_index=chunk.chunk_index,
                    page_start=chunk.page_start,
                    page_end=chunk.page_end,
                    heading_path=chunk.heading_path,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    language=p.language,
                    embedding=None,
                    embedding_model=None,
                )
            )
            chunk_idx += 1

    any_review = any(
        p.needs_review or p.page_status in {"low_confidence", "timed_out", "failed"}
        for p in all_pages
    )
    return len(created_topics), chunk_idx, any_review


async def run_material_ingestion(material_id: UUID, job_id: UUID) -> None:
    """In-process BackgroundTask that extracts text in memory-efficient batches with checkpoints."""
    async with AsyncSessionLocal() as session:
        now = datetime.now(UTC)
        # Atomic lock: prevent overlapping runs for the same job
        claimed_id = await session.scalar(
            update(ProcessingJob)
            .where(
                ProcessingJob.id == job_id,
                ProcessingJob.status.in_(["queued", "failed"]),
            )
            .values(
                status="running",
                started_at=now,
                current_step="extract",
                progress_pct=5,
                attempt_count=ProcessingJob.attempt_count + 1,
                error_code=None,
                error_message=None,
            )
            .returning(ProcessingJob.id)
        )
        if claimed_id is None:
            await session.rollback()
            return

        material = await session.scalar(select(Material).where(Material.id == material_id))
        job = await session.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id))
        if material is None or job is None or material.deleted_at is not None:
            await session.rollback()
            return

        material.processing_status = "processing"
        material.processing_error = None
        material.updated_at = now
        await session.commit()

        try:
            if not material.storage_path:
                raise ExtractionError("MISSING_FILE", "No stored file found for material.")

            file_path: Path = resolve_material_file(material.storage_path)
            mime = material.mime_type or ""
            ws_subject = await session.scalar(
                select(Subject.name)
                .join(Workspace, Workspace.primary_subject_id == Subject.id)
                .where(Workspace.id == material.workspace_id)
            )
            ocr_langs = resolve_ocr_languages(material, ws_subject)

            if mime == "application/pdf":
                total_pages = get_pdf_page_count(file_path, settings.max_pages_per_file)
                material.page_count = total_pages
                await session.commit()

                start_from = max(1, (job.last_completed_page or 0) + 1)
                batch_size = max(1, settings.internal_page_batch_size)
                for batch_start in range(start_from, total_pages + 1, batch_size):
                    batch_end = min(total_pages, batch_start + batch_size - 1)
                    batch_pages = await extract_pdf_page_batch(
                        file_path, batch_start, batch_end, ocr_languages=ocr_langs
                    )
                    await _upsert_page_batch(session, material, batch_pages)
                    job.last_completed_page = batch_end
                    job.progress_pct = min(75, 10 + int((batch_end / total_pages) * 65))
                    await session.commit()
            elif mime.startswith("image/"):
                img_pages = await extract_image_material(file_path, ocr_languages=ocr_langs)
                await _upsert_page_batch(session, material, img_pages)
                job.last_completed_page = len(img_pages)
                job.progress_pct = 75
                await session.commit()
            else:
                docx_pages = await extract_docx_sections(file_path, ocr_languages=ocr_langs)
                await _upsert_page_batch(session, material, docx_pages)
                job.last_completed_page = len(docx_pages)
                job.progress_pct = 75
                await session.commit()

            job.current_step = "structure"
            job.progress_pct = 82
            await session.commit()

            db_pages = list(
                await session.scalars(
                    select(DocumentPage)
                    .where(DocumentPage.material_id == material.id)
                    .order_by(DocumentPage.page_number.asc())
                )
            )
            all_pages = [
                ExtractedPage(
                    page_number=p.page_number,
                    extraction_method=p.extraction_method,
                    extracted_text=p.corrected_text if p.corrected_text is not None else p.extracted_text,
                    extraction_confidence=p.extraction_confidence or 0,
                    needs_review=p.needs_review,
                    page_status=p.page_status,
                    language=p.language,
                )
                for p in db_pages
            ]

            topics_count, chunk_idx, any_review = await _rebuild_topics_and_chunks(
                session, material, all_pages
            )

            finished_at = datetime.now(UTC)
            material.page_count = len(all_pages)
            material.processing_status = "needs_review" if any_review else "ready"
            material.processing_error = None
            material.updated_at = finished_at

            job.status = "succeeded"
            job.current_step = "done"
            job.progress_pct = 100
            job.finished_at = finished_at
            job.result = {
                "page_count": len(all_pages),
                "topics_detected": topics_count,
                "chunks_created": chunk_idx,
                "needs_review": any_review,
            }
            await session.commit()

        except ExtractionError as exc:
            await session.rollback()
            await _mark_failed(material_id, job_id, exc.code, exc.message)
        except Exception as exc:  # noqa: BLE001 — background task must record failure state
            await session.rollback()
            await _mark_failed(
                material_id,
                job_id,
                "EXTRACTION_FAILED",
                f"Unexpected error processing document: {exc}",
            )


async def retry_single_material_page(
    session,
    material: Material,
    page: DocumentPage,
) -> DocumentPage:
    """Re-run OCR/extraction for a single page without reprocessing the whole book."""
    if not material.storage_path:
        raise ExtractionError("MISSING_FILE", "No stored file found for material.")

    file_path = resolve_material_file(material.storage_path)
    mime = material.mime_type or ""
    ws_subject = await session.scalar(
        select(Subject.name)
        .join(Workspace, Workspace.primary_subject_id == Subject.id)
        .where(Workspace.id == material.workspace_id)
    )
    base_ocr_langs = resolve_ocr_languages(material, ws_subject)
    ocr_langs = resolve_page_ocr_languages(base_ocr_langs, page.extracted_text)
    if mime == "application/pdf":
        extracted = await extract_pdf_page_batch(
            file_path, page.page_number, page.page_number, ocr_languages=ocr_langs
        )
    elif mime.startswith("image/"):
        extracted = await extract_image_material(file_path, ocr_languages=ocr_langs)
    else:
        sections = await extract_docx_sections(file_path, ocr_languages=ocr_langs)
        extracted = [s for s in sections if s.page_number == page.page_number]
        if not extracted:
            raise ExtractionError("PAGE_NOT_FOUND", "Section could not be matched in DOCX.")

    new_page = extracted[0]
    page.extraction_method = new_page.extraction_method
    page.extracted_text = new_page.extracted_text
    page.extraction_confidence = new_page.extraction_confidence
    page.needs_review = new_page.needs_review
    page.page_status = new_page.page_status
    page.language = new_page.language
    page.updated_at = datetime.now(UTC)

    # Replace only chunks for this page_number (zero duplicate chunks)
    existing_chunk = await session.scalar(
        select(DocumentChunk)
        .where(
            DocumentChunk.material_id == material.id,
            DocumentChunk.page_start == page.page_number,
        )
        .order_by(DocumentChunk.chunk_index.asc())
    )
    topic_id = existing_chunk.topic_id if existing_chunk else None
    heading_path = existing_chunk.heading_path if existing_chunk else material.title

    await session.execute(
        delete(DocumentChunk).where(
            DocumentChunk.material_id == material.id,
            DocumentChunk.page_start == page.page_number,
        )
    )
    max_idx = await session.scalar(
        select(func.max(DocumentChunk.chunk_index)).where(DocumentChunk.material_id == material.id)
    )
    next_idx = (max_idx or 0) + 1
    text_for_chunks = page.corrected_text if page.corrected_text is not None else page.extracted_text
    for chunk in chunk_page_text(
        text_for_chunks,
        page.page_number,
        heading_path,
        start_chunk_index=next_idx,
    ):
        session.add(
            DocumentChunk(
                workspace_id=material.workspace_id,
                material_id=material.id,
                topic_id=topic_id,
                chunk_index=chunk.chunk_index,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                heading_path=chunk.heading_path,
                content=chunk.content,
                token_count=chunk.token_count,
                language=page.language,
                embedding=None,
                embedding_model=None,
            )
        )

    remaining_review = await session.scalar(
        select(func.count())
        .select_from(DocumentPage)
        .where(
            DocumentPage.material_id == material.id,
            DocumentPage.page_number != page.page_number,
            DocumentPage.needs_review.is_(True),
        )
    )
    material.processing_status = (
        "needs_review" if (page.needs_review or (remaining_review or 0) > 0) else "ready"
    )
    material.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(page)
    return page
