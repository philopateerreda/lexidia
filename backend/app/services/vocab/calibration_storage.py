"""Database lookups and idempotent word persistence for vocabulary calibration."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import CEFR_LEVELS
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.word import UserWord
from backend.app.services.flashcards.scheduler import new_card


def _cefr_rank(level: str | None) -> int:
    return CEFR_LEVELS.index(level) if level in CEFR_LEVELS else 99


def dictionary_cefr_map(session: Session, lemmas: set[str]) -> dict[str, str]:
    """Resolve lowest valid CEFR label per lemma from dictionary rows."""
    if not lemmas:
        return {}
    rows = session.execute(
        select(DictionaryEntry.headword_lower, DictionaryEntry.cefr_level).where(
            DictionaryEntry.headword_lower.in_(lemmas), DictionaryEntry.cefr_level.is_not(None)
        )
    ).all()
    resolved: dict[str, str] = {}
    for headword, cefr in rows:
        if cefr not in CEFR_LEVELS:
            continue
        current = resolved.get(headword)
        if current is None or _cefr_rank(cefr) < _cefr_rank(current):
            resolved[headword] = cefr
    return resolved


def existing_words_map(session: Session, user_id: int, lemmas: set[str]) -> dict[str, UserWord]:
    """Load existing learner words keyed by lowercase lemma."""
    if not lemmas:
        return {}
    rows = session.scalars(
        select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma.in_(lemmas))
    )
    return {row.lemma: row for row in rows}


def dictionary_entry_map(session: Session, lemmas: set[str]) -> dict[str, DictionaryEntry]:
    """Load primary dictionary entry rows keyed by lowercase headword."""
    if not lemmas:
        return {}
    rows = session.scalars(
        select(DictionaryEntry).where(DictionaryEntry.headword_lower.in_(lemmas))
    )
    resolved: dict[str, DictionaryEntry] = {}
    for entry in rows:
        resolved.setdefault(entry.headword_lower, entry)
    return resolved


def _upsert_unknown_word(
    session: Session,
    user_id: int,
    session_id: int,
    lemma: str,
    entry: DictionaryEntry | None,
    current: UserWord | None,
    context: str | None,
    moment: datetime,
) -> int:
    if current is None:
        card = new_card(moment)
        session.add(
            UserWord(
                user_id=user_id,
                lemma=lemma,
                dictionary_entry_id=entry.id if entry else None,
                pos=entry.pos if entry else None,
                status="learning",
                source="calibration",
                source_ref_id=session_id,
                context_sentence=context,
                fsrs_card=card.card_json,
                due=card.due,
                state=card.state,
            )
        )
        return 1
    if current.status == "learning":
        return 0
    current.status = "learning"
    if not current.fsrs_card:
        card = new_card(moment)
        current.fsrs_card = card.card_json
        current.due = card.due
        current.state = card.state
        current.last_review = None
    elif current.due is None:
        current.due = moment
    return 1


def apply_calibration_words(
    session: Session,
    user_id: int,
    session_id: int,
    unknown_lemmas: set[str],
    known_candidates: set[str],
    contexts: dict[str, str],
    moment: datetime,
) -> tuple[int, int]:
    """Save unknown words as learning cards and unmarked passage lemmas as known."""
    evaluated = unknown_lemmas | known_candidates
    entries = dictionary_entry_map(session, evaluated)
    existing = existing_words_map(session, user_id, evaluated)
    learning_added = 0
    known_recorded = 0
    for lemma in sorted(unknown_lemmas):
        entry = entries.get(lemma)
        context = contexts.get(lemma) or (entry.example_sentence if entry else None)
        learning_added += _upsert_unknown_word(
            session, user_id, session_id, lemma, entry, existing.get(lemma), context, moment
        )
    for lemma in sorted(known_candidates - unknown_lemmas):
        if lemma in existing:
            continue
        entry = entries.get(lemma)
        session.add(
            UserWord(
                user_id=user_id,
                lemma=lemma,
                dictionary_entry_id=entry.id if entry else None,
                pos=entry.pos if entry else None,
                status="known",
                source="calibration",
                source_ref_id=session_id,
                context_sentence=contexts.get(lemma) or (entry.example_sentence if entry else None),
                fsrs_card=None,
                due=None,
                state=None,
            )
        )
        known_recorded += 1
    return learning_added, known_recorded
