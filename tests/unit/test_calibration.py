"""Unit tests for seeded/CSV calibration passages and CEFR estimation."""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT
from backend.app.core.database import write_transaction
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.user import User
from backend.app.models.word import UserWord
from backend.app.schemas.calibration import CalibrationSubmitRequest
from backend.app.services.flashcards.scheduler import new_card
from backend.app.services.vocab.calibration import (
    get_calibration_status,
    start_calibration_session,
    submit_calibration,
)
from backend.app.services.vocab.calibration_passages import (
    import_calibration_texts_csv,
    load_calibration_passages,
)


def test_seed_passages_and_optional_csv_importer() -> None:
    """Three A2-C2 passages load from seeds and optional CEFR CSV fixtures parse safely."""
    passages = load_calibration_passages(PROJECT_ROOT / "data")
    assert len(passages) == 3
    assert [item.level_band for item in passages] == ["A2-B1", "B1-B2", "B2-C2"]
    imported = import_calibration_texts_csv(
        PROJECT_ROOT / "tests" / "fixtures" / "calibration" / "cefr_texts.csv"
    )
    assert [(item.level_band, item.text) for item in imported] == [
        ("A2", "The morning sun warmed the quiet village street."),
        ("B2", "Negotiating municipal budgets requires patience and diplomacy."),
        ("C1", "Ambiguous evidence calls for epistemic humility."),
    ]


def test_calibration_saves_unknown_known_and_uses_dictionary_cefr(
    db_session: Session, tmp_path: Path
) -> None:
    """Calibration preserves existing cards, labels approximate CEFR, and uses real CEFR labels."""
    existing_card = new_card()
    with write_transaction(db_session):
        db_session.add(
            DictionaryEntry(
                headword="epistemic",
                headword_lower="epistemic",
                pos="adjective",
                definition="Relating to knowledge or knowing.",
                cefr_level="C2",
                zipf_score=2.5,
                source="oxford-test",
            )
        )
        db_session.add(
            UserWord(
                user_id=1,
                lemma="morning",
                status="learning",
                source="manual",
                fsrs_card=existing_card.card_json,
                due=existing_card.due,
                state=existing_card.state,
            )
        )
    started = start_calibration_session(db_session, tmp_path)
    assert len(started.passages) == 3
    assert any(token.is_selectable for token in started.passages[0].tokens)

    result = submit_calibration(
        db_session,
        started.session_id,
        CalibrationSubmitRequest(unknown_words=["epistemic", "anomalies"]),
        tmp_path,
    )
    assert result.is_approximate is True
    assert result.label.startswith("Approx. ")
    assert result.learning_added == 2
    assert result.known_recorded > 20

    epistemic = db_session.scalar(select(UserWord).where(UserWord.lemma == "epistemic"))
    morning = db_session.scalar(select(UserWord).where(UserWord.lemma == "morning"))
    known_word = db_session.scalar(
        select(UserWord).where(UserWord.source == "calibration", UserWord.status == "known")
    )
    assert epistemic is not None and epistemic.status == "learning" and epistemic.fsrs_card
    assert morning is not None and morning.status == "learning"
    assert morning.fsrs_card == existing_card.card_json
    assert known_word is not None and known_word.fsrs_card is None

    user = db_session.get(User, 1)
    assert user is not None and user.cefr_estimate == result.cefr_estimate
    status = get_calibration_status(db_session, 1)
    assert status.label == result.label and status.is_approximate is True
