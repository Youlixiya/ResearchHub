"""add project owner user

Revision ID: 0003_project_owner_user
Revises: 0002_literature_project_link
Create Date: 2026-03-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003_project_owner_user"
down_revision: str | None = "0002_literature_project_link"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_index("ix_projects_user_id", "projects", ["user_id"])
    op.create_foreign_key(
        "fk_projects_user_id_users",
        "projects",
        "users",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Backfill existing projects to admin user first; if absent, fallback to any earliest user.
    op.execute(
        """
        UPDATE projects
        SET user_id = COALESCE(
            (SELECT id FROM users WHERE email = 'admin@qq.com' ORDER BY id ASC LIMIT 1),
            (SELECT id FROM users ORDER BY id ASC LIMIT 1)
        )
        WHERE user_id IS NULL;
        """
    )


def downgrade() -> None:
    op.drop_constraint("fk_projects_user_id_users", "projects", type_="foreignkey")
    op.drop_index("ix_projects_user_id", table_name="projects")
    op.drop_column("projects", "user_id")
