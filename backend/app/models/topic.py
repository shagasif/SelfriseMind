from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Topic(Base):
    """Learning hierarchy node (unit, chapter, topic, subtopic, concept) within a workspace."""

    __tablename__ = "topics"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="uq_topics_id_workspace"),
        ForeignKeyConstraint(
            ["parent_topic_id", "workspace_id"],
            ["topics.id", "topics.workspace_id"],
            ondelete="CASCADE",
            name="fk_topics_parent_ws",
        ),
        CheckConstraint(
            "topic_type IN ('unit', 'chapter', 'topic', 'subtopic', 'concept')",
            name="ck_topics_type",
        ),
        CheckConstraint(
            "origin IN ('ai_detected', 'syllabus', 'user_created')",
            name="ck_topics_origin",
        ),
        Index(
            "ix_topics_workspace_hierarchy",
            "workspace_id",
            "parent_topic_id",
            "order_index",
        ),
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
    parent_topic_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    topic_type: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    depth: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("0"))
    origin: Mapped[str] = mapped_column(Text, nullable=False)
    subject_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TopicSource(Base):
    """Many-to-many mapping between topics and source materials with page ranges."""

    __tablename__ = "topic_sources"
    __table_args__ = (
        ForeignKeyConstraint(
            ["topic_id", "workspace_id"],
            ["topics.id", "topics.workspace_id"],
            ondelete="CASCADE",
            name="fk_topic_sources_topic_ws",
        ),
        ForeignKeyConstraint(
            ["material_id", "workspace_id"],
            ["materials.id", "materials.workspace_id"],
            ondelete="CASCADE",
            name="fk_topic_sources_material_ws",
        ),
    )

    topic_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    material_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    start_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mapping_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
