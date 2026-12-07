"""Add characters, media_sources.summary, and chat_sessions character/media links.

Revision ID: 20261207_0006
Revises: 20261207_0005
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261207_0006"
down_revision: str | None = "20261207_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create characters table and link media summary/character columns to chat."""
    op.create_table(
        "characters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("slug", sa.String(length=80), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("profile", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_characters_user_builtin", "characters", ["user_id", "is_builtin"])
    with op.batch_alter_table("media_sources") as batch_op:
        batch_op.add_column(sa.Column("summary", sa.JSON(), nullable=True))
    with op.batch_alter_table("chat_sessions") as batch_op:
        batch_op.add_column(sa.Column("character_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("media_source_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_chat_sessions_character_id",
            "characters",
            ["character_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_chat_sessions_media_source_id",
            "media_sources",
            ["media_source_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """Remove P3b characters, summary column, and chat foreign keys."""
    with op.batch_alter_table("chat_sessions") as batch_op:
        batch_op.drop_constraint("fk_chat_sessions_media_source_id", type_="foreignkey")
        batch_op.drop_constraint("fk_chat_sessions_character_id", type_="foreignkey")
        batch_op.drop_column("media_source_id")
        batch_op.drop_column("character_id")
    with op.batch_alter_table("media_sources") as batch_op:
        batch_op.drop_column("summary")
    op.drop_index("ix_characters_user_builtin", table_name="characters")
    op.drop_table("characters")
