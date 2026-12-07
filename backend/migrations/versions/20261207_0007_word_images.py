"""Add word_images cache table and user_words.chosen_image_id.

Revision ID: 20261207_0007
Revises: 20261207_0006
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261207_0007"
down_revision: str | None = "20261207_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create word_images and attach chosen_image_id to user_words."""
    op.create_table(
        "word_images",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lemma", sa.String(length=255), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lemma", "prompt_hash", name="uq_word_image_lemma_prompt"),
    )
    op.create_index("ix_word_images_lemma", "word_images", ["lemma"])
    with op.batch_alter_table("user_words") as batch_op:
        batch_op.add_column(sa.Column("chosen_image_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_user_words_chosen_image_id",
            "word_images",
            ["chosen_image_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """Remove P3c word_images and chosen_image_id."""
    with op.batch_alter_table("user_words") as batch_op:
        batch_op.drop_constraint("fk_user_words_chosen_image_id", type_="foreignkey")
        batch_op.drop_column("chosen_image_id")
    op.drop_index("ix_word_images_lemma", table_name="word_images")
    op.drop_table("word_images")
