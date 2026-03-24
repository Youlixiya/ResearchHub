"""add paper_conversations, paper_conversation_messages, paper_agent_memories tables

Revision ID: 0005_paper_agent
Revises: 0004_autodl_tokens
Create Date: 2026-03-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_paper_agent"
down_revision: str | None = "0004_autodl_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "paper_conversations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "paper_project_id",
            sa.Integer(),
            sa.ForeignKey("paper_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(512), nullable=False, server_default="新对话"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_paper_conversations_user_id", "paper_conversations", ["user_id"])
    op.create_index(
        "ix_paper_conversations_project_id", "paper_conversations", ["paper_project_id"]
    )

    op.create_table(
        "paper_conversation_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "conversation_id",
            sa.Integer(),
            sa.ForeignKey("paper_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("tool_calls_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_paper_conversation_messages_conv_id",
        "paper_conversation_messages",
        ["conversation_id"],
    )

    op.create_table(
        "paper_agent_memories",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "paper_project_id",
            sa.Integer(),
            sa.ForeignKey("paper_projects.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source", sa.String(50), nullable=False, server_default="agent_tool"),
        sa.Column(
            "source_conversation_id",
            sa.Integer(),
            sa.ForeignKey("paper_conversations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("importance", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("access_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_paper_agent_memories_user_id", "paper_agent_memories", ["user_id"])
    op.create_index(
        "ix_paper_agent_memories_project_id", "paper_agent_memories", ["paper_project_id"]
    )
    op.create_index("ix_paper_agent_memories_category", "paper_agent_memories", ["category"])


def downgrade() -> None:
    op.drop_index("ix_paper_agent_memories_category", table_name="paper_agent_memories")
    op.drop_index("ix_paper_agent_memories_project_id", table_name="paper_agent_memories")
    op.drop_index("ix_paper_agent_memories_user_id", table_name="paper_agent_memories")
    op.drop_table("paper_agent_memories")

    op.drop_index(
        "ix_paper_conversation_messages_conv_id", table_name="paper_conversation_messages"
    )
    op.drop_table("paper_conversation_messages")

    op.drop_index("ix_paper_conversations_project_id", table_name="paper_conversations")
    op.drop_index("ix_paper_conversations_user_id", table_name="paper_conversations")
    op.drop_table("paper_conversations")
