"""literatures.thumbnail_url for PDF first-page preview

Revision ID: 0009
Revises: 0008
Create Date: 2026-03-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "literatures",
        sa.Column("thumbnail_url", sa.String(length=1024), nullable=False, server_default=""),
    )
    op.alter_column("literatures", "thumbnail_url", server_default=None)


def downgrade() -> None:
    op.drop_column("literatures", "thumbnail_url")
