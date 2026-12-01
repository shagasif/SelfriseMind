from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Workspace(Base):
    """Isolated learning workspace for a book, course, or subject."""

    __tablename__ = "workspaces"
    __table_args__ = (
        UniqueConstraint("id", "owner_id", name="uq_workspaces_id_owner"),
        CheckConstraint(
            "subject_status IN ('pending', 'ai_suggested', 'needs_confirmation', 'confirmed')",
            name="ck_workspaces_subject_status",
        ),
        CheckConstraint("status IN ('active', 'archived')", name="ck_workspaces_status"),
        Index(
            "ix_workspaces_owner_active",
            "owner_id",
            "status",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_workspaces_owner_recent",
            "owner_id",
            text("last_activity_at DESC"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    owner_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_subject_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_status: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'pending'")
    )
    subject_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    learning_goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    last_activity_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    settings: Mapped["WorkspaceSettings | None"] = relationship(
        back_populates="workspace", uselist=False, cascade="all, delete-orphan"
    )


class WorkspaceSettings(Base):
    """One-to-one configuration for a learning workspace."""

    __tablename__ = "workspace_settings"
    __table_args__ = (
        CheckConstraint(
            "answer_mode IN ('source_only', 'mixed_labeled')",
            name="ck_workspace_settings_answer_mode",
        ),
        CheckConstraint(
            "learner_level IS NULL OR learner_level IN ('beginner', 'intermediate', 'advanced')",
            name="ck_workspace_settings_learner_level",
        ),
        CheckConstraint(
            "daily_study_minutes IS NULL OR (daily_study_minutes >= 5 AND daily_study_minutes <= 600)",
            name="ck_workspace_settings_daily_minutes",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        primary_key=True,
    )
    answer_mode: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'mixed_labeled'")
    )
    explanation_language: Mapped[str | None] = mapped_column(Text, nullable=True)
    learner_level: Mapped[str | None] = mapped_column(Text, nullable=True)
    daily_study_minutes: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    study_days: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger),
        nullable=False,
        server_default=text("'{1,2,3,4,5,6}'::smallint[]"),
    )
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    workspace: Mapped["Workspace"] = relationship(back_populates="settings")
