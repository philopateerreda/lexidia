"""Unit tests for P2b chat suggestions, fallback behavior, contrast, and scene insights."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from backend.app.core.config import Settings
from backend.app.core.database import write_transaction
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.providers.mock import MockLLMProvider
from backend.app.llm.service import LLMService
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.word import UserWord
from backend.app.services.chat.suggestions import get_chat_suggestions, select_suggestion_pool
from backend.app.services.flashcards.scheduler import new_card
from backend.app.services.vocab.insights import contrast_word, mental_scene
from tests.llm_fakes import SequenceProvider


def test_suggestion_pool_prioritizes_targets_and_excludes_recent_used(
    db_session: Session, settings: Settings
) -> None:
    """Pool puts pinned targets first, lowest mastery next, and skips recently used words."""
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    card = new_card(now)
    with write_transaction(db_session):
        db_session.add_all(
            [
                UserWord(
                    user_id=1,
                    lemma="recent",
                    status="learning",
                    is_target=True,
                    mastery_weight=0.0,
                    fsrs_card=card.card_json,
                    due=now,
                    state=card.state,
                ),
                UserWord(
                    user_id=1,
                    lemma="pinned",
                    status="learning",
                    is_target=True,
                    mastery_weight=0.5,
                    fsrs_card=card.card_json,
                    due=now + timedelta(days=2),
                    state=card.state,
                ),
                UserWord(
                    user_id=1,
                    lemma="weak",
                    status="learning",
                    is_target=False,
                    mastery_weight=0.1,
                    fsrs_card=card.card_json,
                    due=now,
                    state=card.state,
                ),
                UserWord(
                    user_id=1,
                    lemma="strong",
                    status="learning",
                    is_target=False,
                    mastery_weight=0.9,
                    fsrs_card=card.card_json,
                    due=now,
                    state=card.state,
                ),
                UserWord(user_id=1, lemma="knownword", status="known"),
            ]
        )
        chat_session = ChatSession(user_id=1, title="Test", mode="free")
        db_session.add(chat_session)
        db_session.flush()
        db_session.add(
            ChatMessage(
                session=chat_session,
                role="user",
                content="I noticed a recent change.",
                meta={"used_targets": ["recent"]},
            )
        )
    pool = select_suggestion_pool(db_session, chat_session, 1)
    assert [word.lemma for word in pool] == ["pinned", "weak", "strong"]

    broken_llm = LLMService(SequenceProvider([ExternalServiceError("down")]), settings)
    fallback = get_chat_suggestions(db_session, chat_session.id, broken_llm, 1)
    assert fallback.source == "fallback"
    assert [item.lemma for item in fallback.items] == ["pinned", "weak", "strong"]

    out_of_pool_llm = LLMService(
        SequenceProvider(['{"suggestions":[{"lemma":"hallucinated","hint":"nope"}]}']), settings
    )
    validated_fallback = get_chat_suggestions(db_session, chat_session.id, out_of_pool_llm, 1)
    assert validated_fallback.source == "fallback"


def test_contrast_and_scene_insights_use_dictionary_and_wordnet(
    db_session: Session, settings: Settings
) -> None:
    """Contrast combines WordNet synonyms and collocations; scene returns structured imagery."""
    with write_transaction(db_session):
        db_session.add(
            DictionaryEntry(
                headword="happy",
                headword_lower="happy",
                pos="adjective",
                definition="Feeling or showing pleasure.",
                collocations=["happy ending", "happy memory"],
                example_sentence="They felt happy after finishing.",
                source="test",
            )
        )
    llm_service = LLMService(MockLLMProvider(), settings)
    contrast = contrast_word(db_session, "happy", "joyful", llm_service, settings.DATA_DIR)
    assert contrast.lemma == "happy"
    assert "joyful" in contrast.compared_with
    assert len(contrast.entries) >= 2
    assert contrast.entries[0].register_note and contrast.entries[0].example_sentence

    scene = mental_scene(db_session, "happy", llm_service)
    assert scene.lemma == "happy"
    assert scene.scene_title and scene.scene
    assert len(scene.visualization_prompts) >= 1
