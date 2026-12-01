"""p4_ai_teacher_tables

Revision ID: d4e8f1a29b01
Revises: c7a2d9e14f08
Create Date: 2026-11-30 14:50:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "d4e8f1a29b01"
down_revision: str | Sequence[str] | None = "c7a2d9e14f08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create conversations, messages, and message_citations tables for P4 AI Teacher."""
    op.create_table(
        "conversations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("mode", sa.Text(), server_default=sa.text("'teacher'"), nullable=False),
        sa.Column("topic_id", sa.UUID(), nullable=True),
        sa.Column("revision_item_id", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mode IN ('teacher', 'revision', 'voice')", name="ck_conversations_mode"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["topic_id", "workspace_id"],
            ["topics.id", "topics.workspace_id"],
            name="fk_conversations_topic_ws",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "workspace_id", name="uq_conversations_id_workspace"),
    )
    op.create_index(
        "ix_conversations_ws_user_updated",
        "conversations",
        ["workspace_id", "user_id", sa.text("updated_at DESC")],
        unique=False,
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("learning_action", sa.Text(), nullable=True),
        sa.Column("input_mode", sa.Text(), server_default=sa.text("'text'"), nullable=False),
        sa.Column("language", sa.Text(), nullable=True),
        sa.Column("grounding_status", sa.Text(), nullable=True),
        sa.Column("page_context", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ai_run_id", sa.UUID(), nullable=True),
        sa.Column("feedback_rating", sa.SmallInteger(), nullable=True),
        sa.Column("feedback_comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('user', 'assistant', 'system_note')", name="ck_messages_role"),
        sa.CheckConstraint(
            "learning_action IS NULL OR learning_action IN ("
            "'ask_book', 'explain_page', 'teach_again', 'explain_examples', "
            "'simplify', 'test_understanding', 'free_chat')",
            name="ck_messages_learning_action",
        ),
        sa.CheckConstraint("input_mode IN ('text', 'voice')", name="ck_messages_input_mode"),
        sa.CheckConstraint(
            "grounding_status IS NULL OR grounding_status IN ("
            "'grounded', 'partially_grounded', 'general_knowledge', 'insufficient_source')",
            name="ck_messages_grounding_status",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id", "workspace_id"],
            ["conversations.id", "conversations.workspace_id"],
            name="fk_messages_conversation_ws",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_messages_conversation_created",
        "messages",
        ["conversation_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "message_citations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("message_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("chunk_id", sa.UUID(), nullable=True),
        sa.Column("material_id", sa.UUID(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("quote_snippet", sa.Text(), nullable=True),
        sa.Column("relevance_score", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.ForeignKeyConstraint(["chunk_id"], ["document_chunks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_message_citations_message_id",
        "message_citations",
        ["message_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop P4 AI Teacher tables."""
    op.drop_index("ix_message_citations_message_id", table_name="message_citations")
    op.drop_table("message_citations")
    op.drop_index("ix_messages_conversation_created", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_conversations_ws_user_updated", table_name="conversations")
    op.drop_table("conversations")
