"""p3_3_ocr_chunked_uploads_and_page_status

Revision ID: c7a2d9e14f08
Revises: b5196a877b56
Create Date: 2026-11-29 17:25:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7a2d9e14f08"
down_revision: str | Sequence[str] | None = "b5196a877b56"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Apply additive P3.3 schema changes while preserving all existing data."""
    op.drop_constraint("ck_materials_file_size", "materials", type_="check")
    op.create_check_constraint(
        "ck_materials_file_size",
        "materials",
        "file_size_bytes IS NULL OR file_size_bytes <= 524288000",
    )

    op.drop_constraint("ck_document_pages_method", "document_pages", type_="check")
    op.create_check_constraint(
        "ck_document_pages_method",
        "document_pages",
        "extraction_method IN ('text_layer', 'vision_ocr', 'cloud_ocr', "
        "'tesseract_ocr', 'docx_ocr', 'ocr_timeout', 'docx', 'html')",
    )

    op.add_column(
        "document_pages",
        sa.Column(
            "page_status",
            sa.Text(),
            server_default=sa.text("'completed'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_document_pages_status",
        "document_pages",
        "page_status IN ('completed', 'low_confidence', 'timed_out', 'failed', 'manually_corrected')",
    )

    op.add_column(
        "processing_jobs",
        sa.Column(
            "last_completed_page",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    op.create_table(
        "upload_sessions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("uploaded_by", sa.UUID(), nullable=False),
        sa.Column("material_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("material_category", sa.Text(), nullable=False),
        sa.Column("material_type", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=False),
        sa.Column("total_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False),
        sa.Column("total_chunks", sa.Integer(), nullable=False),
        sa.Column(
            "received_chunks",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("temp_dir", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'active'"), nullable=False),
        sa.Column("assembly_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "material_category IN ('learning', 'test_reference')",
            name="ck_upload_sessions_category",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'assembling', 'completed', 'abandoned', 'expired', 'failed')",
            name="ck_upload_sessions_status",
        ),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_upload_sessions_ws_status",
        "upload_sessions",
        ["workspace_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    """Revert P3.3 schema additions."""
    op.drop_index("ix_upload_sessions_ws_status", table_name="upload_sessions")
    op.drop_table("upload_sessions")
    op.drop_column("processing_jobs", "last_completed_page")
    op.drop_constraint("ck_document_pages_status", "document_pages", type_="check")
    op.drop_column("document_pages", "page_status")
    op.drop_constraint("ck_document_pages_method", "document_pages", type_="check")
    op.create_check_constraint(
        "ck_document_pages_method",
        "document_pages",
        "extraction_method IN ('text_layer', 'vision_ocr', 'cloud_ocr', 'docx', 'html')",
    )
    op.drop_constraint("ck_materials_file_size", "materials", type_="check")
    op.create_check_constraint(
        "ck_materials_file_size",
        "materials",
        "file_size_bytes IS NULL OR file_size_bytes <= 10485760",
    )
