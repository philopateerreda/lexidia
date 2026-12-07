"""Vocabulary-spine and review-history persistence models."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now


class UserWord(Base):
    """Represent one local learner word or two-to-three-word phrase."""

    __tablename__ = "user_words"
    __table_args__ = (
        UniqueConstraint("user_id", "lemma", name="uq_user_word_lemma"),
        CheckConstraint("mastery_weight >= 0 AND mastery_weight <= 1", name="ck_mastery_weight"),
        CheckConstraint("status IN ('learning', 'known', 'ignored')", name="ck_word_status"),
        Index("ix_user_words_due", "due"),
        Index("ix_user_words_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lemma: Mapped[str] = mapped_column(String(255), nullable=False)
    dictionary_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("dictionary_entries.id", ondelete="SET NULL")
    )
    pos: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="learning", nullable=False)
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)
    source_ref_id: Mapped[int | None]
    context_sentence: Mapped[str | None] = mapped_column(Text)
    is_target: Mapped[bool] = mapped_column(default=False, nullable=False)
    mastery_weight: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    fsrs_card: Mapped[str | None] = mapped_column(Text)
    due: Mapped[datetime | None] = mapped_column(UTCDateTime())
    state: Mapped[int | None]
    last_review: Mapped[datetime | None] = mapped_column(UTCDateTime())
    chosen_image_id: Mapped[int | None] = mapped_column(
        ForeignKey("word_images.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    dictionary_entry: Mapped["DictionaryEntry | None"] = relationship(lazy="joined")
    chosen_image: Mapped["WordImage | None"] = relationship(lazy="joined")
    review_logs: Mapped[list["ReviewLog"]] = relationship(
        back_populates="user_word", cascade="all, delete-orphan"
    )


class ReviewLog(Base):
    """Record every manual or implicit FSRS rating without scheduler logic."""

    __tablename__ = "review_logs"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 4", name="ck_review_rating"),
        CheckConstraint("kind IN ('manual', 'implicit_chat')", name="ck_review_kind"),
        Index("ix_review_logs_reviewed_at", "reviewed_at"),
        Index("ix_review_logs_word_reviewed", "user_word_id", "reviewed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_word_id: Mapped[int] = mapped_column(
        ForeignKey("user_words.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    due_after: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)
    user_word: Mapped[UserWord] = relationship(back_populates="review_logs")


from backend.app.models.dictionary import DictionaryEntry  # noqa: E402,I001
from backend.app.models.image import WordImage  # noqa: E402,I001
