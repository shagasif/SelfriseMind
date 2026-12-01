from datetime import UTC, datetime, timedelta
from math import ceil
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, get_workspace_context
from app.core.config import settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.job import ProcessingJob
from app.models.material import DocumentChunk, DocumentPage, Material, UploadSession
from app.models.topic import Topic, TopicSource
from app.schemas.material import (
    DocumentPageCorrectRequest,
    DocumentPageListResponse,
    DocumentPageResponse,
    JobSummary,
    MaterialCategory,
    MaterialListResponse,
    MaterialResponse,
    MaterialStatusResponse,
    MaterialType,
    MaterialUpdateRequest,
    MaterialUploadResponse,
    SearchResponse,
    SearchResultItem,
    TopicConfirmRequest,
    TopicCreateRequest,
    TopicNodeResponse,
    TopicSourceSummary,
    TopicTreeResponse,
    TopicUpdateRequest,
    UploadChunkResponse,
    UploadSessionCreateRequest,
    UploadSessionResponse,
)
from app.services.document_extractor import chunk_page_text
from app.services.ingestion_service import retry_single_material_page, run_material_ingestion
from app.services.storage_service import (
    ALLOWED_EXTENSIONS,
    assemble_chunks_to_file,
    cleanup_temp_dir,
    compute_sha256,
    delete_material_file,
    get_session_temp_dir,
    max_bytes_for_extension,
    resolve_material_file,
    save_material_file,
    validate_assembled_file,
    validate_file_signature,
    write_chunk_atomic,
)

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["materials"])


async def _get_owned_material(
    db: AsyncSession, ctx: WorkspaceContext, material_id: UUID
) -> Material:
    material = await db.scalar(
        select(Material).where(
            Material.id == material_id,
            Material.workspace_id == ctx.workspace_id,
            Material.deleted_at.is_(None),
        )
    )
    if material is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="MATERIAL_NOT_FOUND",
            message="Material not found.",
        )
    return material


async def _sweep_expired_and_stuck_sessions(db: AsyncSession, workspace_id: UUID) -> None:
    """Expire stale upload sessions and recover sessions stuck in assembling."""
    now = datetime.now(UTC)
    expired = list(
        await db.scalars(
            select(UploadSession).where(
                UploadSession.workspace_id == workspace_id,
                UploadSession.status == "active",
                UploadSession.expires_at < now,
            )
        )
    )
    for sess in expired:
        sess.status = "expired"
        cleanup_temp_dir(sess.temp_dir)

    stuck_cutoff = now - timedelta(minutes=5)
    stuck = list(
        await db.scalars(
            select(UploadSession).where(
                UploadSession.workspace_id == workspace_id,
                UploadSession.status == "assembling",
                UploadSession.assembly_started_at < stuck_cutoff,
            )
        )
    )
    for sess in stuck:
        sess.status = "active"
        sess.assembly_started_at = None

    if expired or stuck:
        await db.flush()


async def _check_workspace_quotas(
    db: AsyncSession,
    workspace_id: UUID,
    new_size_bytes: int,
) -> None:
    """Enforce file-count and 2 GB workspace storage quotas including active upload sessions."""
    mat_count = (
        await db.scalar(
            select(func.count())
            .select_from(Material)
            .where(Material.workspace_id == workspace_id, Material.deleted_at.is_(None))
        )
    ) or 0
    sess_count = (
        await db.scalar(
            select(func.count())
            .select_from(UploadSession)
            .where(
                UploadSession.workspace_id == workspace_id,
                UploadSession.status.in_(["active", "assembling"]),
            )
        )
    ) or 0
    if mat_count + sess_count >= settings.max_files_per_workspace:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="WORKSPACE_FILE_LIMIT_REACHED",
            message=f"Maximum {settings.max_files_per_workspace} files allowed per workspace.",
        )

    mat_bytes = (
        await db.scalar(
            select(func.coalesce(func.sum(Material.file_size_bytes), 0)).where(
                Material.workspace_id == workspace_id,
                Material.deleted_at.is_(None),
            )
        )
    ) or 0
    sess_bytes = (
        await db.scalar(
            select(func.coalesce(func.sum(UploadSession.total_size_bytes), 0)).where(
                UploadSession.workspace_id == workspace_id,
                UploadSession.status.in_(["active", "assembling"]),
            )
        )
    ) or 0
    if int(mat_bytes) + int(sess_bytes) + new_size_bytes > settings.max_workspace_storage_bytes:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="WORKSPACE_STORAGE_LIMIT_REACHED",
            message="Workspace storage quota (2 GB) exceeded.",
        )


@router.post(
    "/materials/upload",
    response_model=MaterialUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_material(
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str, Form(..., min_length=1, max_length=200)],
    material_category: Annotated[MaterialCategory, Form(...)],
    material_type: Annotated[MaterialType, Form(...)],
    copyright_attested: Annotated[bool, Form()] = False,
) -> MaterialUploadResponse:
    """Upload a PDF, DOCX, or image directly to local storage and queue extraction."""
    cleaned_title = title.strip()
    if not cleaned_title:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Material title cannot be blank.",
        )

    await _sweep_expired_and_stuck_sessions(db, ctx.workspace_id)

    ext_hint = Path(file.filename or "").suffix.lower()
    if ext_hint and ext_hint not in ALLOWED_EXTENSIONS:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="UNSUPPORTED_FILE_TYPE",
            message="Only valid PDF, DOCX, PNG, JPEG, and WebP files are supported.",
        )
    max_allowed = max_bytes_for_extension(ext_hint or ".pdf")
    content = await file.read(max_allowed + 1)
    if len(content) > max_allowed:
        raise AppError(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="FILE_TOO_LARGE",
            message=f"File exceeds the {max_allowed // (1024 * 1024)} MB maximum size limit.",
        )

    await _check_workspace_quotas(db, ctx.workspace_id, len(content))
    extension, mime_type = validate_file_signature(content, file.filename)
    checksum = compute_sha256(content)

    duplicate = await db.scalar(
        select(Material).where(
            Material.workspace_id == ctx.workspace_id,
            Material.checksum_sha256 == checksum,
            Material.deleted_at.is_(None),
        )
    )
    if duplicate is not None:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_MATERIAL",
            message="This exact file has already been uploaded to this workspace.",
        )

    material_id = uuid4()
    storage_path = save_material_file(
        user_id=ctx.owner_id,
        workspace_id=ctx.workspace_id,
        material_id=material_id,
        extension=extension,
        content=content,
    )

    now = datetime.now(UTC)
    material = Material(
        id=material_id,
        workspace_id=ctx.workspace_id,
        uploaded_by=ctx.owner_id,
        title=cleaned_title,
        material_category=material_category,
        material_type=material_type,
        source_type="file",
        original_filename=file.filename,
        mime_type=mime_type,
        file_size_bytes=len(content),
        storage_path=storage_path,
        checksum_sha256=checksum,
        processing_status="queued",
        copyright_attested_at=now if copyright_attested else None,
    )
    db.add(material)
    await db.flush()

    job = ProcessingJob(
        user_id=ctx.owner_id,
        workspace_id=ctx.workspace_id,
        job_type="document_ingestion",
        subject_type="material",
        subject_id=material.id,
        status="queued",
        current_step="queued",
        progress_pct=0,
    )
    db.add(job)
    await db.flush()

    db.add(
        AuditLog(
            actor_user_id=ctx.owner_id,
            action="material.uploaded",
            entity_type="material",
            entity_id=material.id,
            user_agent=request.headers.get("user-agent"),
            metadata_={"workspace_id": str(ctx.workspace_id), "size_bytes": len(content)},
        )
    )
    await db.commit()
    await db.refresh(material)
    await db.refresh(job)

    background_tasks.add_task(run_material_ingestion, material.id, job.id)

    return MaterialUploadResponse(
        material=MaterialResponse.model_validate(material),
        job=JobSummary.model_validate(job),
    )


@router.post(
    "/materials/upload-sessions",
    response_model=UploadSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_upload_session(
    payload: UploadSessionCreateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UploadSessionResponse:
    """Create a resumable chunked upload session for large books or documents."""
    cleaned_title = payload.title.strip()
    if not cleaned_title:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Material title cannot be blank.",
        )

    ext = Path(payload.original_filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="UNSUPPORTED_FILE_TYPE",
            message="Only valid PDF, DOCX, PNG, JPEG, and WebP files are supported.",
        )

    max_allowed = max_bytes_for_extension(ext)
    if payload.total_size_bytes > max_allowed:
        raise AppError(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="FILE_TOO_LARGE",
            message=f"File exceeds the {max_allowed // (1024 * 1024)} MB maximum size limit.",
        )

    await _sweep_expired_and_stuck_sessions(db, ctx.workspace_id)
    await _check_workspace_quotas(db, ctx.workspace_id, payload.total_size_bytes)

    session_id = uuid4()
    chunk_size = settings.upload_chunk_size_bytes
    total_chunks = max(1, ceil(payload.total_size_bytes / chunk_size))
    temp_dir = get_session_temp_dir(ctx.workspace_id, session_id)
    now = datetime.now(UTC)

    upload_sess = UploadSession(
        id=session_id,
        workspace_id=ctx.workspace_id,
        uploaded_by=ctx.owner_id,
        title=cleaned_title,
        material_category=payload.material_category,
        material_type=payload.material_type,
        original_filename=payload.original_filename,
        total_size_bytes=payload.total_size_bytes,
        chunk_size_bytes=chunk_size,
        total_chunks=total_chunks,
        received_chunks=[],
        temp_dir=str(temp_dir),
        status="active",
        expires_at=now + timedelta(hours=24),
    )
    db.add(upload_sess)
    await db.commit()
    await db.refresh(upload_sess)
    return UploadSessionResponse.model_validate(upload_sess)


@router.get(
    "/materials/upload-sessions/{session_id}",
    response_model=UploadSessionResponse,
)
async def get_upload_session(
    session_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UploadSessionResponse:
    """Retrieve upload session state for resuming chunked uploads."""
    await _sweep_expired_and_stuck_sessions(db, ctx.workspace_id)
    sess = await db.scalar(
        select(UploadSession).where(
            UploadSession.id == session_id,
            UploadSession.workspace_id == ctx.workspace_id,
        )
    )
    if sess is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="UPLOAD_SESSION_NOT_FOUND",
            message="Upload session not found.",
        )
    await db.commit()
    return UploadSessionResponse.model_validate(sess)


@router.put(
    "/materials/upload-sessions/{session_id}/chunks/{chunk_index}",
    response_model=UploadChunkResponse,
)
async def upload_session_chunk(
    session_id: UUID,
    chunk_index: int,
    request: Request,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UploadChunkResponse:
    """Idempotently store a single chunk for an active upload session."""
    sess = await db.scalar(
        select(UploadSession)
        .where(
            UploadSession.id == session_id,
            UploadSession.workspace_id == ctx.workspace_id,
        )
        .with_for_update()
    )
    if sess is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="UPLOAD_SESSION_NOT_FOUND",
            message="Upload session not found.",
        )
    if sess.status != "active":
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="UPLOAD_SESSION_NOT_ACTIVE",
            message=f"Upload session is {sess.status}.",
        )
    if chunk_index < 0 or chunk_index >= sess.total_chunks:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_CHUNK_INDEX",
            message="Chunk index out of range.",
        )

    chunk_bytes = await request.body()
    if not chunk_bytes or len(chunk_bytes) > sess.chunk_size_bytes:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_CHUNK_SIZE",
            message="Chunk size is empty or exceeds configured chunk limit.",
        )

    write_chunk_atomic(Path(sess.temp_dir), chunk_index, chunk_bytes)
    received = sorted(set(sess.received_chunks or []) | {chunk_index})
    sess.received_chunks = received
    await db.commit()

    return UploadChunkResponse(
        session_id=sess.id,
        chunk_index=chunk_index,
        received_chunks=received,
        total_chunks=sess.total_chunks,
    )


@router.post(
    "/materials/upload-sessions/{session_id}/complete",
    response_model=MaterialUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def complete_upload_session(
    session_id: UUID,
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MaterialUploadResponse:
    """Assemble uploaded chunks into one logical Material, preserving chunks on recoverable failure."""
    await _sweep_expired_and_stuck_sessions(db, ctx.workspace_id)
    sess = await db.scalar(
        select(UploadSession)
        .where(
            UploadSession.id == session_id,
            UploadSession.workspace_id == ctx.workspace_id,
        )
        .with_for_update()
    )
    if sess is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="UPLOAD_SESSION_NOT_FOUND",
            message="Upload session not found.",
        )

    if sess.status == "completed" and sess.material_id is not None:
        existing_mat = await db.scalar(
            select(Material).where(Material.id == sess.material_id)
        )
        existing_job = await db.scalar(
            select(ProcessingJob)
            .where(ProcessingJob.subject_id == sess.material_id)
            .order_by(ProcessingJob.queued_at.desc())
        )
        if existing_mat and existing_job:
            return MaterialUploadResponse(
                material=MaterialResponse.model_validate(existing_mat),
                job=JobSummary.model_validate(existing_job),
            )

    if sess.status != "active":
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="UPLOAD_SESSION_NOT_ACTIVE",
            message=f"Upload session is {sess.status}.",
        )

    received = set(sess.received_chunks or [])
    if len(received) < sess.total_chunks:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="INCOMPLETE_UPLOAD",
            message=f"Uploaded {len(received)} of {sess.total_chunks} chunks.",
        )

    now = datetime.now(UTC)
    sess.status = "assembling"
    sess.assembly_started_at = now
    await db.commit()

    ext_hint = Path(sess.original_filename).suffix.lower() or ".pdf"
    material_id = uuid4()
    storage_path: str | None = None

    try:
        storage_path, checksum, actual_bytes = assemble_chunks_to_file(
            temp_dir=Path(sess.temp_dir),
            total_chunks=sess.total_chunks,
            user_id=ctx.owner_id,
            workspace_id=ctx.workspace_id,
            material_id=material_id,
            extension=ext_hint,
        )
        assembled_file = resolve_material_file(storage_path)
        extension, mime_type = validate_assembled_file(assembled_file, sess.original_filename)
    except AppError as exc:
        if storage_path:
            delete_material_file(storage_path)
        if exc.code in {"UNSUPPORTED_FILE_TYPE", "FILE_CONTENT_MISMATCH", "CORRUPTED_FILE"}:
            sess.status = "failed"
            cleanup_temp_dir(sess.temp_dir)
        else:
            sess.status = "active"
            sess.assembly_started_at = None
        await db.commit()
        raise
    except Exception:
        if storage_path:
            delete_material_file(storage_path)
        sess.status = "active"
        sess.assembly_started_at = None
        await db.commit()
        raise

    duplicate = await db.scalar(
        select(Material).where(
            Material.workspace_id == ctx.workspace_id,
            Material.checksum_sha256 == checksum,
            Material.deleted_at.is_(None),
        )
    )
    if duplicate is not None:
        delete_material_file(storage_path)
        sess.status = "failed"
        cleanup_temp_dir(sess.temp_dir)
        await db.commit()
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_MATERIAL",
            message="This exact file has already been uploaded to this workspace.",
        )

    try:
        material = Material(
            id=material_id,
            workspace_id=ctx.workspace_id,
            uploaded_by=ctx.owner_id,
            title=sess.title,
            material_category=sess.material_category,
            material_type=sess.material_type,
            source_type="file",
            original_filename=sess.original_filename,
            mime_type=mime_type,
            file_size_bytes=actual_bytes,
            storage_path=storage_path,
            checksum_sha256=checksum,
            processing_status="queued",
            copyright_attested_at=None,
        )
        db.add(material)
        await db.flush()

        job = ProcessingJob(
            user_id=ctx.owner_id,
            workspace_id=ctx.workspace_id,
            job_type="document_ingestion",
            subject_type="material",
            subject_id=material.id,
            status="queued",
            current_step="queued",
            progress_pct=0,
        )
        db.add(job)
        await db.flush()

        # Transfer quota atomically from upload_session to material inside this transaction
        sess.status = "completed"
        sess.material_id = material.id

        db.add(
            AuditLog(
                actor_user_id=ctx.owner_id,
                action="material.uploaded",
                entity_type="material",
                entity_id=material.id,
                user_agent=request.headers.get("user-agent"),
                metadata_={"workspace_id": str(ctx.workspace_id), "size_bytes": actual_bytes},
            )
        )
        await db.commit()
        await db.refresh(material)
        await db.refresh(job)
    except Exception:
        await db.rollback()
        delete_material_file(storage_path)
        sess.status = "active"
        sess.assembly_started_at = None
        await db.commit()
        raise

    cleanup_temp_dir(sess.temp_dir)
    background_tasks.add_task(run_material_ingestion, material.id, job.id)

    return MaterialUploadResponse(
        material=MaterialResponse.model_validate(material),
        job=JobSummary.model_validate(job),
    )


@router.delete(
    "/materials/upload-sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cancel_upload_session(
    session_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Cancel an active upload session and purge temporary chunks."""
    sess = await db.scalar(
        select(UploadSession).where(
            UploadSession.id == session_id,
            UploadSession.workspace_id == ctx.workspace_id,
        )
    )
    if sess is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="UPLOAD_SESSION_NOT_FOUND",
            message="Upload session not found.",
        )
    if sess.status != "completed":
        sess.status = "abandoned"
        cleanup_temp_dir(sess.temp_dir)
        await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/materials", response_model=MaterialListResponse)
async def list_materials(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    category: Annotated[MaterialCategory | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> MaterialListResponse:
    """List non-deleted materials in the owned workspace."""
    stmt = select(Material).where(
        Material.workspace_id == ctx.workspace_id,
        Material.deleted_at.is_(None),
    )
    if category is not None:
        stmt = stmt.where(Material.material_category == category)

    stmt = stmt.order_by(Material.created_at.desc()).limit(limit + 1)
    rows = list(await db.scalars(stmt))
    has_more = len(rows) > limit
    return MaterialListResponse(
        items=[MaterialResponse.model_validate(r) for r in rows[:limit]],
        next_cursor=None,
        has_more=has_more,
    )


@router.get("/materials/{material_id}", response_model=MaterialResponse)
async def get_material(
    material_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MaterialResponse:
    """Return metadata for a single material in the owned workspace."""
    material = await _get_owned_material(db, ctx, material_id)
    return MaterialResponse.model_validate(material)


@router.patch("/materials/{material_id}", response_model=MaterialResponse)
async def update_material(
    material_id: UUID,
    payload: MaterialUpdateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MaterialResponse:
    """Update material title, category, or type."""
    material = await _get_owned_material(db, ctx, material_id)
    updates = payload.model_dump(exclude_unset=True)
    for field_name, field_value in updates.items():
        setattr(material, field_name, field_value)
    material.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(material)
    return MaterialResponse.model_validate(material)


@router.get("/materials/{material_id}/download")
async def download_material(
    material_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FileResponse:
    """Serve the original uploaded file directly after workspace ownership check."""
    material = await _get_owned_material(db, ctx, material_id)
    if not material.storage_path:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="FILE_NOT_FOUND",
            message="Stored file not found.",
        )
    file_path = resolve_material_file(material.storage_path)
    return FileResponse(
        path=file_path,
        media_type=material.mime_type or "application/octet-stream",
        filename=material.original_filename or file_path.name,
    )


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_material(
    material_id: UUID,
    request: Request,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Soft-delete a material, remove its pages/chunks/files, and log audit event."""
    material = await _get_owned_material(db, ctx, material_id)
    storage_path = material.storage_path

    await db.execute(delete(DocumentChunk).where(DocumentChunk.material_id == material.id))
    await db.execute(delete(DocumentPage).where(DocumentPage.material_id == material.id))
    await db.execute(delete(TopicSource).where(TopicSource.material_id == material.id))

    now = datetime.now(UTC)
    material.deleted_at = now
    material.updated_at = now
    material.storage_path = None

    db.add(
        AuditLog(
            actor_user_id=ctx.owner_id,
            action="material.deleted",
            entity_type="material",
            entity_id=material.id,
            user_agent=request.headers.get("user-agent"),
            metadata_={"workspace_id": str(ctx.workspace_id)},
        )
    )
    await db.commit()
    delete_material_file(storage_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/materials/{material_id}/status", response_model=MaterialStatusResponse)
async def get_material_status(
    material_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MaterialStatusResponse:
    """Return processing status, latest job, and counts for a material."""
    material = await _get_owned_material(db, ctx, material_id)
    latest_job = await db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.subject_type == "material",
            ProcessingJob.subject_id == material.id,
            ProcessingJob.workspace_id == ctx.workspace_id,
        )
        .order_by(ProcessingJob.queued_at.desc())
    )
    needs_review_count = await db.scalar(
        select(func.count())
        .select_from(DocumentPage)
        .where(DocumentPage.material_id == material.id, DocumentPage.needs_review.is_(True))
    )
    topics_count = await db.scalar(
        select(func.count())
        .select_from(TopicSource)
        .where(TopicSource.material_id == material.id)
    )

    return MaterialStatusResponse(
        material_id=material.id,
        processing_status=material.processing_status,
        processing_error=material.processing_error,
        page_count=material.page_count,
        pages_needs_review=needs_review_count or 0,
        topics_detected=topics_count or 0,
        job=JobSummary.model_validate(latest_job) if latest_job else None,
    )


@router.post(
    "/materials/{material_id}/retry",
    response_model=MaterialUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_material_ingestion(
    material_id: UUID,
    background_tasks: BackgroundTasks,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MaterialUploadResponse:
    """Safely retry failed or needs_review material processing without duplicating records."""
    material = await _get_owned_material(db, ctx, material_id)
    if material.processing_status in {"queued", "processing"}:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="PROCESSING_IN_PROGRESS",
            message="Material is already queued or processing.",
        )

    latest_job = await db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.subject_type == "material",
            ProcessingJob.subject_id == material.id,
            ProcessingJob.workspace_id == ctx.workspace_id,
        )
        .order_by(ProcessingJob.queued_at.desc())
    )
    if latest_job is not None and latest_job.attempt_count >= latest_job.max_attempts:
        raise AppError(
            status_code=status.HTTP_409_CONFLICT,
            code="MAX_RETRIES_EXCEEDED",
            message="Maximum retry attempts reached for this material.",
        )

    if latest_job is None:
        latest_job = ProcessingJob(
            user_id=ctx.owner_id,
            workspace_id=ctx.workspace_id,
            job_type="document_ingestion",
            subject_type="material",
            subject_id=material.id,
            status="queued",
            current_step="queued",
            progress_pct=0,
        )
        db.add(latest_job)
        await db.flush()
    else:
        latest_job.status = "queued"
        latest_job.current_step = "queued"
        latest_job.progress_pct = 0
        latest_job.error_code = None
        latest_job.error_message = None
        latest_job.finished_at = None

    material.processing_status = "queued"
    material.processing_error = None
    material.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(material)
    await db.refresh(latest_job)

    background_tasks.add_task(run_material_ingestion, material.id, latest_job.id)
    return MaterialUploadResponse(
        material=MaterialResponse.model_validate(material),
        job=JobSummary.model_validate(latest_job),
    )


@router.get("/materials/{material_id}/pages", response_model=DocumentPageListResponse)
async def list_material_pages(
    material_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    from_page: int = Query(default=1, ge=1),
    to_page: int = Query(default=20, ge=1, le=1000),
) -> DocumentPageListResponse:
    """List extracted pages for a material."""
    material = await _get_owned_material(db, ctx, material_id)
    total_pages = await db.scalar(
        select(func.count())
        .select_from(DocumentPage)
        .where(DocumentPage.material_id == material.id)
    )
    rows = list(
        await db.scalars(
            select(DocumentPage)
            .where(
                DocumentPage.material_id == material.id,
                DocumentPage.page_number >= from_page,
                DocumentPage.page_number <= to_page,
            )
            .order_by(DocumentPage.page_number.asc())
        )
    )
    items = [
        DocumentPageResponse(
            page_number=p.page_number,
            extraction_method=p.extraction_method,
            text=p.corrected_text if p.corrected_text is not None else p.extracted_text,
            extracted_text=p.extracted_text,
            corrected_text=p.corrected_text,
            is_corrected=p.corrected_text is not None,
            extraction_confidence=p.extraction_confidence,
            needs_review=p.needs_review,
            page_status=p.page_status,
        )
        for p in rows
    ]
    return DocumentPageListResponse(items=items, total_pages=total_pages or 0)


@router.patch(
    "/materials/{material_id}/pages/{page_number}",
    response_model=DocumentPageResponse,
)
async def correct_material_page(
    material_id: UUID,
    page_number: int,
    payload: DocumentPageCorrectRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentPageResponse:
    """Save learner-corrected text for a page and re-index that page's search chunks."""
    material = await _get_owned_material(db, ctx, material_id)
    page = await db.scalar(
        select(DocumentPage).where(
            DocumentPage.material_id == material.id,
            DocumentPage.page_number == page_number,
        )
    )
    if page is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PAGE_NOT_FOUND",
            message="Document page not found.",
        )

    cleaned = payload.corrected_text.strip()
    page.corrected_text = cleaned
    page.needs_review = False
    page.page_status = "manually_corrected"
    page.updated_at = datetime.now(UTC)

    # Re-chunk this page so tsvector keyword search immediately reflects the correction
    existing_chunk = await db.scalar(
        select(DocumentChunk)
        .where(
            DocumentChunk.material_id == material.id,
            DocumentChunk.page_start == page_number,
        )
        .order_by(DocumentChunk.chunk_index.asc())
    )
    topic_id = existing_chunk.topic_id if existing_chunk else None
    heading_path = existing_chunk.heading_path if existing_chunk else material.title

    await db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.material_id == material.id,
            DocumentChunk.page_start == page_number,
            DocumentChunk.page_end == page_number,
        )
    )
    base_idx = (page_number - 1) * 100
    for chunk in chunk_page_text(cleaned, page_number, heading_path, start_chunk_index=base_idx):
        db.add(
            DocumentChunk(
                workspace_id=ctx.workspace_id,
                material_id=material.id,
                topic_id=topic_id,
                chunk_index=chunk.chunk_index,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                heading_path=chunk.heading_path,
                content=chunk.content,
                token_count=chunk.token_count,
                embedding=None,
                embedding_model=None,
            )
        )

    remaining_review = await db.scalar(
        select(func.count())
        .select_from(DocumentPage)
        .where(
            DocumentPage.material_id == material.id,
            DocumentPage.page_number != page_number,
            DocumentPage.needs_review.is_(True),
        )
    )
    material.processing_status = "needs_review" if (remaining_review or 0) > 0 else "ready"
    material.updated_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(page)
    return DocumentPageResponse(
        page_number=page.page_number,
        extraction_method=page.extraction_method,
        text=page.corrected_text or page.extracted_text,
        extracted_text=page.extracted_text,
        corrected_text=page.corrected_text,
        is_corrected=page.corrected_text is not None,
        extraction_confidence=page.extraction_confidence,
        needs_review=page.needs_review,
        page_status=page.page_status,
    )


@router.post(
    "/materials/{material_id}/pages/{page_number}/retry",
    response_model=DocumentPageResponse,
)
async def retry_material_page(
    material_id: UUID,
    page_number: int,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentPageResponse:
    """Retry OCR/extraction for a single failed, timed-out, or low-confidence page."""
    material = await _get_owned_material(db, ctx, material_id)
    page = await db.scalar(
        select(DocumentPage).where(
            DocumentPage.material_id == material.id,
            DocumentPage.page_number == page_number,
        )
    )
    if page is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="PAGE_NOT_FOUND",
            message="Document page not found.",
        )

    updated = await retry_single_material_page(db, material, page)
    return DocumentPageResponse(
        page_number=updated.page_number,
        extraction_method=updated.extraction_method,
        text=updated.corrected_text if updated.corrected_text is not None else updated.extracted_text,
        extracted_text=updated.extracted_text,
        corrected_text=updated.corrected_text,
        is_corrected=updated.corrected_text is not None,
        extraction_confidence=updated.extraction_confidence,
        needs_review=updated.needs_review,
        page_status=updated.page_status,
    )


@router.get("/topics", response_model=TopicTreeResponse)
async def get_topic_tree(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TopicTreeResponse:
    """Return hierarchical topic tree for the owned workspace."""
    topics = list(
        await db.scalars(
            select(Topic)
            .where(Topic.workspace_id == ctx.workspace_id, Topic.deleted_at.is_(None))
            .order_by(Topic.depth.asc(), Topic.order_index.asc(), Topic.created_at.asc())
        )
    )
    sources = list(
        await db.scalars(
            select(TopicSource).where(TopicSource.workspace_id == ctx.workspace_id)
        )
    )
    sources_by_topic: dict[UUID, list[TopicSourceSummary]] = {}
    for src in sources:
        sources_by_topic.setdefault(src.topic_id, []).append(
            TopicSourceSummary(
                material_id=src.material_id,
                start_page=src.start_page,
                end_page=src.end_page,
            )
        )

    nodes_by_id: dict[UUID, TopicNodeResponse] = {}
    roots: list[TopicNodeResponse] = []
    for t in topics:
        node = TopicNodeResponse(
            id=t.id,
            title=t.title,
            topic_type=t.topic_type,
            description=t.description,
            order_index=t.order_index,
            depth=t.depth,
            origin=t.origin,
            is_confirmed=t.is_confirmed,
            sources=sources_by_topic.get(t.id, []),
        )
        nodes_by_id[t.id] = node

    for t in topics:
        node = nodes_by_id[t.id]
        if t.parent_topic_id is not None and t.parent_topic_id in nodes_by_id:
            nodes_by_id[t.parent_topic_id].children.append(node)
        else:
            roots.append(node)

    return TopicTreeResponse(items=roots)


@router.post("/topics", response_model=TopicNodeResponse, status_code=status.HTTP_201_CREATED)
async def create_topic(
    payload: TopicCreateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TopicNodeResponse:
    """Manually add a topic to the workspace."""
    depth = 0
    if payload.parent_topic_id is not None:
        parent = await db.scalar(
            select(Topic).where(
                Topic.id == payload.parent_topic_id,
                Topic.workspace_id == ctx.workspace_id,
                Topic.deleted_at.is_(None),
            )
        )
        if parent is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="TOPIC_NOT_FOUND",
                message="Parent topic not found.",
            )
        depth = parent.depth + 1

    topic = Topic(
        workspace_id=ctx.workspace_id,
        parent_topic_id=payload.parent_topic_id,
        title=payload.title.strip(),
        topic_type=payload.topic_type,
        description=payload.description,
        order_index=payload.order_index,
        depth=depth,
        origin="user_created",
        is_confirmed=True,
    )
    db.add(topic)
    await db.commit()
    await db.refresh(topic)
    return TopicNodeResponse(
        id=topic.id,
        title=topic.title,
        topic_type=topic.topic_type,
        description=topic.description,
        order_index=topic.order_index,
        depth=topic.depth,
        origin=topic.origin,
        is_confirmed=topic.is_confirmed,
    )


@router.patch("/topics/{topic_id}", response_model=TopicNodeResponse)
async def update_topic(
    topic_id: UUID,
    payload: TopicUpdateRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TopicNodeResponse:
    """Update a topic's title, type, parent, or order."""
    topic = await db.scalar(
        select(Topic).where(
            Topic.id == topic_id,
            Topic.workspace_id == ctx.workspace_id,
            Topic.deleted_at.is_(None),
        )
    )
    if topic is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="TOPIC_NOT_FOUND",
            message="Topic not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "parent_topic_id" in updates and updates["parent_topic_id"] is not None:
        if updates["parent_topic_id"] == topic.id:
            raise AppError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="INVALID_PARENT_TOPIC",
                message="A topic cannot be its own parent.",
            )
        parent = await db.scalar(
            select(Topic).where(
                Topic.id == updates["parent_topic_id"],
                Topic.workspace_id == ctx.workspace_id,
                Topic.deleted_at.is_(None),
            )
        )
        if parent is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="TOPIC_NOT_FOUND",
                message="Parent topic not found.",
            )
        topic.depth = parent.depth + 1

    for field_name, field_value in updates.items():
        setattr(topic, field_name, field_value)
    topic.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(topic)

    return TopicNodeResponse(
        id=topic.id,
        title=topic.title,
        topic_type=topic.topic_type,
        description=topic.description,
        order_index=topic.order_index,
        depth=topic.depth,
        origin=topic.origin,
        is_confirmed=topic.is_confirmed,
    )


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(
    topic_id: UUID,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Soft-delete a topic in the owned workspace."""
    topic = await db.scalar(
        select(Topic).where(
            Topic.id == topic_id,
            Topic.workspace_id == ctx.workspace_id,
            Topic.deleted_at.is_(None),
        )
    )
    if topic is None:
        raise AppError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="TOPIC_NOT_FOUND",
            message="Topic not found.",
        )
    now = datetime.now(UTC)
    topic.deleted_at = now
    topic.updated_at = now
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/topics/confirm")
async def confirm_topics(
    payload: TopicConfirmRequest,
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, int]:
    """Confirm detected topics in the owned workspace."""
    stmt = select(Topic).where(
        Topic.workspace_id == ctx.workspace_id,
        Topic.deleted_at.is_(None),
    )
    if not payload.confirm_all:
        if not payload.topic_ids:
            return {"confirmed": 0}
        stmt = stmt.where(Topic.id.in_(payload.topic_ids))

    topics = list(await db.scalars(stmt))
    now = datetime.now(UTC)
    for t in topics:
        t.is_confirmed = True
        t.updated_at = now
    await db.commit()
    return {"confirmed": len(topics)}


@router.get("/search", response_model=SearchResponse)
async def search_workspace_materials(
    ctx: Annotated[WorkspaceContext, Depends(get_workspace_context)],
    db: Annotated[AsyncSession, Depends(get_db)],
    q: Annotated[str, Query(..., min_length=1, max_length=200)],
    material_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> SearchResponse:
    """Search workspace document chunks using PostgreSQL tsvector keyword search."""
    ts_query = func.plainto_tsquery("simple", q.strip())
    rank_expr = func.ts_rank(DocumentChunk.content_tsv, ts_query)
    snippet_expr = func.ts_headline(
        "simple",
        DocumentChunk.content,
        ts_query,
        "MaxWords=35, MinWords=10",
    )

    stmt = (
        select(
            DocumentChunk.id,
            DocumentChunk.material_id,
            Material.title.label("material_title"),
            DocumentChunk.page_start,
            DocumentChunk.page_end,
            DocumentChunk.heading_path,
            snippet_expr.label("snippet"),
            rank_expr.label("score"),
        )
        .join(Material, Material.id == DocumentChunk.material_id)
        .where(
            DocumentChunk.workspace_id == ctx.workspace_id,
            Material.workspace_id == ctx.workspace_id,
            Material.deleted_at.is_(None),
            DocumentChunk.content_tsv.op("@@")(ts_query),
        )
    )
    if material_id is not None:
        stmt = stmt.where(DocumentChunk.material_id == material_id)

    stmt = stmt.order_by(rank_expr.desc()).limit(limit)
    rows = (await db.execute(stmt)).all()

    return SearchResponse(
        items=[
            SearchResultItem(
                chunk_id=r.id,
                material_id=r.material_id,
                material_title=r.material_title,
                page_start=r.page_start,
                page_end=r.page_end,
                heading_path=r.heading_path,
                snippet=r.snippet,
                score=float(r.score),
            )
            for r in rows
        ]
    )
