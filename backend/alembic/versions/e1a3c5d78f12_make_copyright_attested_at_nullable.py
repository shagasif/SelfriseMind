"""make_copyright_attested_at_nullable

Revision ID: e1a3c5d78f12
Revises: d4e8f1a29b01
Create Date: 2026-11-30 18:54:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e1a3c5d78f12"
down_revision: str | Sequence[str] | None = "d4e8f1a29b01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Allow materials.copyright_attested_at to be NULL while preserving existing timestamps."""
    op.alter_column(
        "materials",
        "copyright_attested_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
    )


def downgrade() -> None:
    """Restore NOT NULL on materials.copyright_attested_at (backfilling NULLs with created_at)."""
    op.execute(
        "UPDATE materials SET copyright_attested_at = created_at WHERE copyright_attested_at IS NULL"
    )
    op.alter_column(
        "materials",
        "copyright_attested_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
