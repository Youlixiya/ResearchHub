"""user_paper_agent_prefs; paper_conversations.paper_project_id nullable

Revision ID: 0008
Revises: 0007
Create Date: 2026-03-24
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    if "user_paper_agent_prefs" not in insp.get_table_names():
        op.create_table(
            "user_paper_agent_prefs",
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column(
                "default_literature_project_id",
                sa.Integer(),
                sa.ForeignKey("projects.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        )
    cols = {c["name"]: c for c in insp.get_columns("paper_conversations")}
    pp = cols.get("paper_project_id")
    if pp is not None and pp.get("nullable") is False:
        op.alter_column(
            "paper_conversations",
            "paper_project_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade() -> None:
    op.alter_column(
        "paper_conversations",
        "paper_project_id",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.drop_table("user_paper_agent_prefs")
