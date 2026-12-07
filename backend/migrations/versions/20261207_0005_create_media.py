"""Add media_sources and media_words tables for P3a subtitle/text imports.

Revision ID: 20261207_0005
Revises: 20261207_0004
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261207_0005"
down_revision: str | None = "20261207_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create media_sources and media_words tables with ownership/cascade constraints."""
    op.create_table(
        "media_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("encoding", sa.String(length=32), nullable=False),
        sa.Column("cleaned_text", sa.Text(), nullable=False),
        sa.Column("word_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "kind IN ('film', 'episode', 'text', 'article')", name="ck_media_source_kind"
        ),
    )
    op.create_index("ix_media_sources_user_created", "media_sources", ["user_id", "created_at"])
    op.create_table(
        "media_words",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("media_source_id", sa.Integer(), nullable=False),
        sa.Column("lemma", sa.String(length=255), nullable=False),
        sa.Column("pos", sa.String(length=40), nullable=True),
        sa.Column("count_in_media", sa.Integer(), nullable=False),
        sa.Column("zipf_score", sa.Float(), nullable=False),
        sa.Column("cefr_level", sa.String(length=2), nullable=True),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("context_sentence", sa.Text(), nullable=True),
        sa.Column("definition", sa.Text(), nullable=True),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["media_source_id"], ["media_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("media_source_id", "lemma", name="uq_media_word_lemma"),
    )
    op.create_index("ix_media_words_source_rank", "media_words", ["media_source_id", "rank"])


def downgrade() -> None:
    """Remove P3a media import tables without altering prior revisions."""
    op.drop_index("ix_media_words_source_rank", table_name="media_words")
    op.drop_table("media_words")
    op.drop_index("ix_media_sources_user_created", table_name="media_sources")
    op.drop_table("media_sources")
