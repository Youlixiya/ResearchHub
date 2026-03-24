"""project_collaborators table

Revision ID: 0006
Revises: 0005_paper_agent
Create Date: 2026-03-24
"""

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005_paper_agent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_collaborators",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("paper_projects.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "role",
            sa.Enum("owner", "editor", "viewer", name="collaboratorrole"),
            nullable=False,
            server_default="editor",
        ),
        sa.Column(
            "status",
            sa.Enum("pending", "accepted", name="collaboratorstatus"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "invited_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_user"),
    )


def downgrade() -> None:
    op.drop_table("project_collaborators")
    op.execute("DROP TYPE IF EXISTS collaboratorrole")
    op.execute("DROP TYPE IF EXISTS collaboratorstatus")
