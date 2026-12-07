"""Cached generated vocabulary image metadata persistence model."""

from datetime import datetime

from sqlalchemy import Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import UTCDateTime
from backend.app.models.base import Base
from backend.app.models.user import utc_now


class WordImage(Base):
    """Store metadata for one cached generated or placeholder word illustration."""

    __tablename__ = "word_images"
    __table_args__ = (
        UniqueConstraint("lemma", "prompt_hash", name="uq_word_image_lemma_prompt"),
        Index("ix_word_images_lemma", "lemma"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lemma: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)
