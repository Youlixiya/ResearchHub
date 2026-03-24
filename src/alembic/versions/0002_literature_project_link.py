"""link literature with projects

Revision ID: 0002_literature_project_link
Revises: 0001_init_schema
Create Date: 2026-03-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_literature_project_link"
down_revision: str | None = "0001_init_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("literatures", sa.Column("project_id", sa.Integer(), nullable=True))
    op.create_index("ix_literatures_project_id", "literatures", ["project_id"])
    op.create_foreign_key(
        "fk_literatures_project_id_projects",
        "literatures",
        "projects",
        ["project_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_literatures_project_id_projects", "literatures", type_="foreignkey")
    op.drop_index("ix_literatures_project_id", table_name="literatures")
    op.drop_column("literatures", "project_id")
