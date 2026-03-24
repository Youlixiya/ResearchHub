"""add autodl_tokens table

Revision ID: 0004_autodl_tokens
Revises: 0003_project_owner_user
Create Date: 2026-03-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_autodl_tokens"
down_revision: str | None = "0003_project_owner_user"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "autodl_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_autodl_tokens_user_id", "autodl_tokens", ["user_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_autodl_tokens_user_id", table_name="autodl_tokens")
    op.drop_table("autodl_tokens")
