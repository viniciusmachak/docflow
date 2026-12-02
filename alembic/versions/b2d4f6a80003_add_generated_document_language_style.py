"""add language and style to generated documents

Revision ID: b2d4f6a80003
Revises: a1c3e5f70002
Create Date: 2026-12-02 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2d4f6a80003"
down_revision: str | None = "a1c3e5f70002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("generated_documents", sa.Column("language", sa.String(length=5), nullable=True))
    op.add_column("generated_documents", sa.Column("style", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("generated_documents", "style")
    op.drop_column("generated_documents", "language")
