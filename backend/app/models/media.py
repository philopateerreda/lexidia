"""Imported subtitle/text media source and scored vocabulary persistence models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now


class MediaSource(Base):
    """Represent one imported .srt or .txt film, episode, or reading transcript."""

    __tablename__ = "media_sources"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('film', 'episode', 'text', 'article')", name="ck_media_source_kind"
        ),
        Index("ix_media_sources_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), default="film", nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    encoding: Mapped[str] = mapped_column(String(32), nullable=False)
    cleaned_text: Mapped[str] = mapped_column(Text, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
    words: Mapped[list["MediaWord"]] = relationship(
        back_populates="media_source",
        cascade="all, delete-orphan",
        order_by="MediaWord.rank",
        lazy="selectin",
    )


class MediaWord(Base):
    """Store one CEFR/Zipf i+1 scored candidate lemma extracted from a media import."""

    __tablename__ = "media_words"
    __table_args__ = (
        UniqueConstraint("media_source_id", "lemma", name="uq_media_word_lemma"),
        Index("ix_media_words_source_rank", "media_source_id", "rank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    media_source_id: Mapped[int] = mapped_column(
        ForeignKey("media_sources.id", ondelete="CASCADE"), nullable=False
    )
    lemma: Mapped[str] = mapped_column(String(255), nullable=False)
    pos: Mapped[str | None] = mapped_column(String(40))
    count_in_media: Mapped[int] = mapped_column(Integer, nullable=False)
    zipf_score: Mapped[float] = mapped_column(Float, nullable=False)
    cefr_level: Mapped[str | None] = mapped_column(String(2))
    score: Mapped[float] = mapped_column(Float, nullable=False)
    context_sentence: Mapped[str | None] = mapped_column(Text)
    definition: Mapped[str | None] = mapped_column(Text)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    media_source: Mapped[MediaSource] = relationship(back_populates="words")
