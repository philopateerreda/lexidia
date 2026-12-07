"""Unit tests for P3b media condensation, character CRUD/protection, and prompt builder."""

from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.database import write_transaction
from backend.app.core.errors import ConflictError
from backend.app.llm.prompts import PromptRenderer
from backend.app.models.character import Character
from backend.app.models.media import MediaSource, MediaWord
from backend.app.schemas.character import (
    CharacterCreateRequest,
    CharacterProfile,
    CharacterUpdateRequest,
)
from backend.app.services.characters.service import (
    create_character,
    delete_character,
    ensure_builtin_characters,
    list_characters,
    update_character,
)
from backend.app.services.chat.prompt_builder import build_chat_messages
from backend.app.services.media.summary import condense_media_text


def test_condense_media_text_spans_full_transcript_within_budget() -> None:
    """Evenly spaced chunk sampling stays within budget and preserves ending lines."""
    words = [f"word{i}" for i in range(400)]
    condensed = condense_media_text(" ".join(words), word_budget=100)
    assert len(condensed.split()) <= 105  # includes 4 '...' separators
    assert "word0" in condensed
    assert "word399" in condensed


def test_builtin_characters_seed_idempotently_and_resist_delete(
    db_session: Session, tmp_path: Path
) -> None:
    """Three seeded built-in characters cannot be deleted or edited; custom ones have full CRUD."""
    ensure_builtin_characters(db_session, tmp_path)
    ensure_builtin_characters(db_session, tmp_path)
    listed = list_characters(db_session, tmp_path)
    assert len(listed.items) == 3
    assert all(item.is_builtin for item in listed.items)

    with pytest.raises(ConflictError, match="cannot be deleted"):
        delete_character(db_session, listed.items[0].id)

    profile = CharacterProfile(
        role="Skeptical science journalist",
        personality="Curious and precise.",
        speaking_style="Clear clarifying questions.",
        correction_style="direct",
        sample_greeting="Show me your evidence in two sentences.",
    )
    with pytest.raises(ConflictError, match="cannot be modified"):
        update_character(
            db_session,
            listed.items[0].id,
            CharacterUpdateRequest(name="Hacked", profile=profile),
        )

    created = create_character(db_session, CharacterCreateRequest(name="Sam", profile=profile))
    assert created.is_builtin is False
    updated = update_character(
        db_session, created.id, CharacterUpdateRequest(name="Sam v2", profile=profile)
    )
    assert updated.name == "Sam v2"
    delete_character(db_session, created.id)
    assert len(list_characters(db_session, tmp_path).items) == 3


def test_prompt_builder_composes_character_cefr_targets_and_media(
    db_session: Session, settings: Settings
) -> None:
    """System prompt composes persona, learner CEFR, targets, and delimited media summary."""
    character = Character(
        id=10,
        name="Julian",
        is_builtin=True,
        profile={
            "role": "Witty Film Buff",
            "personality": "Playful",
            "speaking_style": "Cinematic",
            "correction_style": "balanced",
        },
    )
    with write_transaction(db_session):
        media = MediaSource(
            user_id=1,
            title="Harbor Watch",
            kind="film",
            original_filename="harbor.srt",
            stored_filename="uuid.srt",
            encoding="utf-8",
            cleaned_text="The crew sailed out.",
            word_count=4,
            summary={
                "synopsis": "A crew faces an unexpected storm.",
                "themes": ["resilience", "trust"],
                "tone": "tense",
                "key_characters": ["Captain"],
            },
        )
        media.words.append(
            MediaWord(
                lemma="recalibrate",
                pos="verb",
                count_in_media=3,
                zipf_score=3.2,
                cefr_level="C1",
                score=1.3,
                rank=1,
            )
        )
        db_session.add(media)
    messages = build_chat_messages(
        [],
        "What did the captain mean?",
        PromptRenderer(),
        character=character,
        user_cefr="B2",
        target_words=["resilient"],
        media_source=media,
    )
    system = messages[0]["content"]
    assert "Witty Film Buff" in system
    assert "B2" in system
    assert "resilient" in system
    assert "Harbor Watch" in system
    assert "recalibrate" in system
    assert "<untrusted_text>" in system
