"""llm_chat_models: synced SiliconFlow chat models

Revision ID: 0007
Revises: 0006
Create Date: 2026-03-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "llm_chat_models",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model_id", sa.String(length=512), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("provider", "model_id", name="uq_llm_chat_models_provider_model"),
    )
    op.create_index("ix_llm_chat_models_provider", "llm_chat_models", ["provider"])
    op.create_index("ix_llm_chat_models_model_id", "llm_chat_models", ["model_id"])


def downgrade() -> None:
    op.drop_index("ix_llm_chat_models_model_id", table_name="llm_chat_models")
    op.drop_index("ix_llm_chat_models_provider", table_name="llm_chat_models")
    op.drop_table("llm_chat_models")
