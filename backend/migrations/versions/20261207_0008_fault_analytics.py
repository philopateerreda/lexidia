"""Add error_logs, error_category_stats, and milestones tables for P4a fault analytics."""

import sqlalchemy as sa
from alembic import op

from backend.app.core.constants import ERROR_CATEGORY_VALUES

revision = "20261207_0008"
down_revision = "20261207_0007"
branch_labels = None
depends_on = None

_CATEGORY_SQL = ", ".join(f"'{value}'" for value in ERROR_CATEGORY_VALUES)


def upgrade() -> None:
    """Create fault logging, category streak statistics, and milestones tables."""
    op.create_table(
        "error_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chat_message_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("original_span", sa.Text(), nullable=False),
        sa.Column("correction", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source_sentence", sa.Text(), nullable=True),
        sa.Column("related_lemma", sa.String(length=255), nullable=True),
        sa.Column("user_word_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_error_log_category"),
        sa.ForeignKeyConstraint(["chat_message_id"], ["chat_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_word_id"], ["user_words.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("error_logs", schema=None) as batch_op:
        batch_op.create_index("ix_error_logs_user_created", ["user_id", "created_at"], unique=False)
        batch_op.create_index("ix_error_logs_user_category", ["user_id", "category"], unique=False)

    op.create_table(
        "error_category_stats",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False),
        sa.Column("clean_streak", sa.Integer(), nullable=False),
        sa.Column("last_error_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_error_stat_category"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category", name="uq_error_stat_user_category"),
    )

    op.create_table(
        "milestones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("occurrences_before", sa.Integer(), nullable=False),
        sa.Column("clean_streak", sa.Integer(), nullable=False),
        sa.Column("achieved_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_milestone_category"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category", name="uq_milestone_user_category"),
    )


def downgrade() -> None:
    """Drop P4a fault analytics tables."""
    op.drop_table("milestones")
    op.drop_table("error_category_stats")
    with op.batch_alter_table("error_logs", schema=None) as batch_op:
        batch_op.drop_index("ix_error_logs_user_category")
        batch_op.drop_index("ix_error_logs_user_created")
    op.drop_table("error_logs")
