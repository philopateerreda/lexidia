"""Unit tests for Krashen i+1 CEFR-aware media scoring and Zipf fallback."""

from sqlalchemy.orm import Session

from backend.app.core.database import write_transaction
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.user import User
from backend.app.models.word import UserWord
from backend.app.services.media.scoring import cefr_i_plus_one_weight, score_media_vocabulary


def test_cefr_i_plus_one_weighting_and_zipf_fallback() -> None:
    """Weights peak at user_cefr and user_cefr+1, with Zipf 3.0-4.5 fallback for unlabeled words."""
    assert cefr_i_plus_one_weight("B1", "B1", 4.5) == 1.0
    assert cefr_i_plus_one_weight("B1", "B2", 3.9) == 1.0
    assert cefr_i_plus_one_weight("B1", "A1", 5.8) < cefr_i_plus_one_weight("B1", "B2", 3.9)
    assert cefr_i_plus_one_weight("B1", "C2", 2.0) < cefr_i_plus_one_weight("B1", "B2", 3.9)
    assert cefr_i_plus_one_weight("B1", None, 3.8) == 1.0
    assert cefr_i_plus_one_weight("B1", None, 6.2) < 1.0


def test_media_scoring_excludes_user_words_and_ranks_i_plus_one(db_session: Session) -> None:
    """Existing deck words in any status are dropped and i+1 repeated words rank highest."""
    with write_transaction(db_session):
        user = db_session.get(User, 1)
        assert user is not None
        user.cefr_estimate = "B1"
        db_session.add_all(
            [
                DictionaryEntry(
                    headword="resilient",
                    headword_lower="resilient",
                    pos="adjective",
                    definition="Able to recover quickly.",
                    cefr_level="B2",
                    zipf_score=3.9,
                    source="test",
                ),
                DictionaryEntry(
                    headword="happy",
                    headword_lower="happy",
                    pos="adjective",
                    definition="Feeling pleasure.",
                    cefr_level="A1",
                    zipf_score=5.5,
                    source="test",
                ),
                UserWord(user_id=1, lemma="already", status="known"),
            ]
        )
    text = (
        "She felt happy already. She stayed resilient through rain. "
        "That resilient team finished on time. Every resilient effort helped."
    )
    results = score_media_vocabulary(db_session, text, user_id=1, limit=10)
    lemmas = [item.lemma for item in results]
    assert "already" not in lemmas
    assert lemmas[0] == "resilient"
    assert results[0].cefr_level == "B2"
    assert results[0].count_in_media == 3
    assert results[0].definition == "Able to recover quickly."
