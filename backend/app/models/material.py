from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Material(Base):
    """Uploaded learning material or test reference inside a workspace."""

    __tablename__ = "materials"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_materials_id_workspace"),
        CheckConstraint(
            "material_category IN ('learning', 'test_reference')",
            name="ck_materials_category",
        ),
        CheckConstraint(
            "material_type IN ('book', 'syllabus', 'class_notes', 'chapter', "
            "'study_guide', 'document', 'past_paper', 'sample_paper', "
            "'exam_pattern', 'marking_scheme', 'other')",
            name="ck_materials_type",
        ),
        CheckConstraint("source_type IN ('file', 'url')", name="ck_materials_source_type"),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes <= 524288000",
            name="ck_materials_file_size",
        ),
        CheckConstraint(
            "processing_status IN ('awaiting_upload', 'queued', 'processing', "
            "'needs_review', 'ready', 'failed')",
            name="ck_materials_status",
        ),
        Index(
            "uq_materials_workspace_checksum",
            "workspace_id",
            "checksum_sha256",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND checksum_sha256 IS NOT NULL"),
        ),
        Index(
            "ix_materials_workspace_category",
            "workspace_id",
            "material_category",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_materials_processing_status", "processing_status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    uploaded_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    material_category: Mapped[str] = mapped_column(Text, nullable=False)
    material_type: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'file'"))
    original_filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_language: Mapped[str | None] = mapped_column(Text, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'queued'")
    )
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    copyright_attested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DocumentPage(Base):
    """Extracted text per page for a material."""

    __tablename__ = "document_pages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["material_id", "workspace_id"],
            ["materials.id", "materials.workspace_id"],
            ondelete="CASCADE",
            name="fk_document_pages_material_ws",
        ),
        UniqueConstraint("material_id", "page_number", name="uq_document_pages_mat_page"),
        CheckConstraint("page_number >= 1", name="ck_document_pages_page_number"),
        CheckConstraint(
            "extraction_method IN ('text_layer', 'vision_ocr', 'cloud_ocr', "
            "'tesseract_ocr', 'docx_ocr', 'ocr_timeout', 'docx', 'html')",
            name="ck_document_pages_method",
        ),
        CheckConstraint(
            "page_status IN ('completed', 'low_confidence', 'timed_out', "
            "'failed', 'manually_corrected')",
            name="ck_document_pages_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    material_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    extraction_method: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    language: Mapped[str | None] = mapped_column(Text, nullable=True)
    needs_review: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    page_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'completed'")
    )
    page_image_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DocumentChunk(Base):
    """Searchable text chunk with PostgreSQL tsvector and nullable 768-dim embedding."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["material_id", "workspace_id"],
            ["materials.id", "materials.workspace_id"],
            ondelete="CASCADE",
            name="fk_document_chunks_material_ws",
        ),
        ForeignKeyConstraint(
            ["topic_id", "workspace_id"],
            ["topics.id", "topics.workspace_id"],
            ondelete="SET NULL",
            name="fk_document_chunks_topic_ws",
        ),
        Index("ix_document_chunks_ws_material", "workspace_id", "material_id"),
        Index("ix_document_chunks_ws_topic", "workspace_id", "topic_id"),
        Index("ix_document_chunks_tsv", "content_tsv", postgresql_using="gin"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    workspace_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    material_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    topic_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    heading_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('simple', content)", persisted=True),
        nullable=False,
    )
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(768), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class UploadSession(Base):
    """Resumable chunked upload session for large materials."""

    __tablename__ = "upload_sessions"
    __table_args__ = (
        CheckConstraint(
            "material_category IN ('learning', 'test_reference')",
            name="ck_upload_sessions_category",
        ),
        CheckConstraint(
            "status IN ('active', 'assembling', 'completed', 'abandoned', 'expired', 'failed')",
            name="ck_upload_sessions_status",
        ),
        Index("ix_upload_sessions_ws_status", "workspace_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    uploaded_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    material_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("materials.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    material_category: Mapped[str] = mapped_column(Text, nullable=False)
    material_type: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str] = mapped_column(Text, nullable=False)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    total_chunks: Mapped[int] = mapped_column(Integer, nullable=False)
    received_chunks: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    temp_dir: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    assembly_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
