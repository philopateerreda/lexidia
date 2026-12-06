"""Shared dictionary-entry persistence model."""

from datetime import datetime

from sqlalchemy import JSON, Float, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now


class DictionaryEntry(Base):
    """Store one deduplicated definition for an English headword."""

    __tablename__ = "dictionary_entries"
    __table_args__ = (
        UniqueConstraint("headword_lower", "definition", name="uq_dictionary_word_definition"),
        Index("ix_dictionary_headword_lower", "headword_lower"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    headword: Mapped[str] = mapped_column(String(255), nullable=False)
    headword_lower: Mapped[str] = mapped_column(String(255), nullable=False)
    pos: Mapped[str | None] = mapped_column(String(40))
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    ipa: Mapped[str | None] = mapped_column(String(255))
    cefr_level: Mapped[str | None] = mapped_column(String(2))
    zipf_score: Mapped[float | None] = mapped_column(Float)
    example_sentence: Mapped[str | None] = mapped_column(Text)
    collocations: Mapped[list[str] | None] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
