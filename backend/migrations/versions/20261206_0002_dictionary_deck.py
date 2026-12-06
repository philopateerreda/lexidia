"""Create dictionary, FTS5, learner words, and review logs.

Revision ID: 20261206_0002
Revises: 20261206_0001
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261206_0002"
down_revision: str | None = "20261206_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_dictionary() -> None:
    op.create_table(
        "dictionary_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("headword", sa.String(length=255), nullable=False),
        sa.Column("headword_lower", sa.String(length=255), nullable=False),
        sa.Column("pos", sa.String(length=40), nullable=True),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("ipa", sa.String(length=255), nullable=True),
        sa.Column("cefr_level", sa.String(length=2), nullable=True),
        sa.Column("zipf_score", sa.Float(), nullable=True),
        sa.Column("example_sentence", sa.Text(), nullable=True),
        sa.Column("collocations", sa.JSON(), nullable=True),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("headword_lower", "definition", name="uq_dictionary_word_definition"),
    )
    op.create_index("ix_dictionary_headword_lower", "dictionary_entries", ["headword_lower"])
    op.execute(
        "CREATE VIRTUAL TABLE dictionary_fts USING fts5("
        "headword, definition, example_sentence, collocations, "
        "content='dictionary_entries', content_rowid='id')"
    )


def _create_fts_triggers() -> None:
    columns = "headword, definition, example_sentence, collocations"
    op.execute(
        f"CREATE TRIGGER dictionary_fts_insert AFTER INSERT ON dictionary_entries BEGIN "
        f"INSERT INTO dictionary_fts(rowid, {columns}) "
        f"VALUES (new.id, new.headword, new.definition, new.example_sentence, "
        f"new.collocations); END"
    )
    op.execute(
        f"CREATE TRIGGER dictionary_fts_delete AFTER DELETE ON dictionary_entries BEGIN "
        f"INSERT INTO dictionary_fts(dictionary_fts, rowid, {columns}) "
        f"VALUES ('delete', old.id, old.headword, old.definition, old.example_sentence, "
        f"old.collocations); END"
    )
    op.execute(
        f"CREATE TRIGGER dictionary_fts_update AFTER UPDATE ON dictionary_entries BEGIN "
        f"INSERT INTO dictionary_fts(dictionary_fts, rowid, {columns}) "
        f"VALUES ('delete', old.id, old.headword, old.definition, old.example_sentence, "
        f"old.collocations); INSERT INTO dictionary_fts(rowid, {columns}) "
        f"VALUES (new.id, new.headword, new.definition, new.example_sentence, "
        f"new.collocations); END"
    )


def _create_words() -> None:
    op.create_table(
        "user_words",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("lemma", sa.String(length=255), nullable=False),
        sa.Column("dictionary_entry_id", sa.Integer(), nullable=True),
        sa.Column("pos", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("source_ref_id", sa.Integer(), nullable=True),
        sa.Column("context_sentence", sa.Text(), nullable=True),
        sa.Column("is_target", sa.Boolean(), nullable=False),
        sa.Column("mastery_weight", sa.Float(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("fsrs_card", sa.Text(), nullable=True),
        sa.Column("due", sa.DateTime(), nullable=True),
        sa.Column("state", sa.Integer(), nullable=True),
        sa.Column("last_review", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["dictionary_entry_id"], ["dictionary_entries.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "lemma", name="uq_user_word_lemma"),
        sa.CheckConstraint("mastery_weight >= 0 AND mastery_weight <= 1", name="ck_mastery_weight"),
        sa.CheckConstraint("status IN ('learning', 'known', 'ignored')", name="ck_word_status"),
    )
    op.create_index("ix_user_words_due", "user_words", ["due"])
    op.create_index("ix_user_words_user_status", "user_words", ["user_id", "status"])
    op.create_table(
        "review_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_word_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(), nullable=False),
        sa.Column("due_after", sa.DateTime(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(["user_word_id"], ["user_words.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("rating BETWEEN 1 AND 4", name="ck_review_rating"),
        sa.CheckConstraint("kind IN ('manual', 'implicit_chat')", name="ck_review_kind"),
    )
    op.create_index("ix_review_logs_reviewed_at", "review_logs", ["reviewed_at"])
    op.create_index("ix_review_logs_word_reviewed", "review_logs", ["user_word_id", "reviewed_at"])


def upgrade() -> None:
    """Create the complete P1a persistence surface and FTS synchronization."""
    _create_dictionary()
    _create_fts_triggers()
    _create_words()


def downgrade() -> None:
    """Remove P1a review state and dictionary structures."""
    op.drop_table("review_logs")
    op.drop_index("ix_user_words_user_status", table_name="user_words")
    op.drop_index("ix_user_words_due", table_name="user_words")
    op.drop_table("user_words")
    for suffix in ("update", "delete", "insert"):
        op.execute(f"DROP TRIGGER IF EXISTS dictionary_fts_{suffix}")
    op.execute("DROP TABLE dictionary_fts")
    op.drop_index("ix_dictionary_headword_lower", table_name="dictionary_entries")
    op.drop_table("dictionary_entries")
