"""Fault analytics, category streak statistics, and mastery milestone models."""

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.constants import ERROR_CATEGORY_VALUES
from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now

_CATEGORY_SQL = ", ".join(f"'{value}'" for value in ERROR_CATEGORY_VALUES)


class ErrorLog(Base):
    """Persist one detected learner error extracted silently from chat messages."""

    __tablename__ = "error_logs"
    __table_args__ = (
        CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_error_log_category"),
        Index("ix_error_logs_user_created", "user_id", "created_at"),
        Index("ix_error_logs_user_category", "user_id", "category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    chat_message_id: Mapped[int | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL")
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    original_span: Mapped[str] = mapped_column(Text, nullable=False)
    correction: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    source_sentence: Mapped[str | None] = mapped_column(Text)
    related_lemma: Mapped[str | None] = mapped_column(String(255))
    user_word_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_words.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class ErrorCategoryStat(Base):
    """Track cumulative occurrences and clean-message streaks per error category."""

    __tablename__ = "error_category_stats"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_error_stat_user_category"),
        CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_error_stat_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    occurrences: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clean_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)


class Milestone(Base):
    """Record a one-time category recovery milestone after sustained clean messages."""

    __tablename__ = "milestones"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_milestone_user_category"),
        CheckConstraint(f"category IN ({_CATEGORY_SQL})", name="ck_milestone_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurrences_before: Mapped[int] = mapped_column(Integer, nullable=False)
    clean_streak: Mapped[int] = mapped_column(Integer, nullable=False)
    achieved_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
