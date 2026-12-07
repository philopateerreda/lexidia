"""Approximate vocabulary calibration workflow and CEFR estimation."""

from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import CEFR_LEVELS, DEFAULT_USER_ID
from backend.app.core.database import write_transaction
from backend.app.core.errors import NotFoundError, ValidationFailed
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.user import User, utc_now
from backend.app.nlp.frequency import zipf_frequency
from backend.app.schemas.calibration import (
    CalibrationBandStat,
    CalibrationPassage,
    CalibrationResultResponse,
    CalibrationSessionResponse,
    CalibrationStatusResponse,
    CalibrationSubmitRequest,
    CalibrationToken,
)
from backend.app.services.dictionary.search import normalize_lookup_word
from backend.app.services.dictionary.starter import approximate_cefr
from backend.app.services.vocab.calibration_passages import (
    SeedPassage,
    load_calibration_passages,
    tokenize_passage,
)
from backend.app.services.vocab.calibration_storage import (
    apply_calibration_words,
    dictionary_cefr_map,
    existing_words_map,
)

APPROXIMATE_CALIBRATION_NOTE = (
    "Approximate estimate from vocabulary familiarity and Zipf frequency bands, not a formal exam."
)


def get_calibration_status(
    session: Session, user_id: int = DEFAULT_USER_ID
) -> CalibrationStatusResponse:
    """Return the learner's stored approximate CEFR status."""
    user = session.get(User, user_id)
    if user is None:
        raise NotFoundError("The local learner record does not exist.")
    return CalibrationStatusResponse(
        cefr_estimate=user.cefr_estimate,
        is_approximate=True,
        label=f"Approx. {user.cefr_estimate}" if user.cefr_estimate else None,
        calibrated_at=user.calibrated_at,
        note=APPROXIMATE_CALIBRATION_NOTE,
    )


def start_calibration_session(
    session: Session, data_dir: Path, user_id: int = DEFAULT_USER_ID
) -> CalibrationSessionResponse:
    """Create a calibration chat session and return pre-tokenized leveled passages."""
    passages = load_calibration_passages(data_dir)
    analyzed = [(passage, tokenize_passage(passage.text)[0]) for passage in passages]
    lemmas = {token.lemma for _p, tokens in analyzed for token in tokens if token.lemma}
    cefr_by_lemma = dictionary_cefr_map(session, lemmas)
    deck_by_lemma = existing_words_map(session, user_id, lemmas)
    with write_transaction(session):
        chat_session = ChatSession(
            user_id=user_id, title="Vocabulary calibration", mode="calibration"
        )
        session.add(chat_session)
        session.flush()
        session_id = chat_session.id
    rendered = [
        CalibrationPassage(
            id=passage.id,
            title=passage.title,
            level_band=passage.level_band,
            text=passage.text,
            tokens=[
                CalibrationToken(
                    text=tok.text,
                    whitespace=tok.whitespace,
                    lemma=tok.lemma,
                    is_selectable=tok.is_selectable,
                    cefr_level=cefr_by_lemma.get(tok.lemma) if tok.lemma else None,
                    zipf_score=tok.zipf_score,
                    in_deck=tok.lemma in deck_by_lemma if tok.lemma else False,
                    status=deck_by_lemma[tok.lemma].status
                    if tok.lemma and tok.lemma in deck_by_lemma
                    else None,
                )
                for tok in tokens
            ],
        )
        for passage, tokens in analyzed
    ]
    return CalibrationSessionResponse(
        session_id=session_id,
        is_approximate=True,
        note=APPROXIMATE_CALIBRATION_NOTE,
        passages=rendered,
    )


def _select_passages(passages: list[SeedPassage], requested: list[str] | None) -> list[SeedPassage]:
    if not requested:
        return passages
    by_id = {passage.id: passage for passage in passages}
    selected: list[SeedPassage] = []
    for passage_id in requested:
        if passage_id not in by_id:
            raise ValidationFailed(f"Unknown calibration passage ID: {passage_id}")
        selected.append(by_id[passage_id])
    return selected


def _estimate_cefr(
    evaluated_lemmas: set[str],
    unknown_lemmas: set[str],
    cefr_by_lemma: dict[str, str],
) -> tuple[str, list[CalibrationBandStat]]:
    totals = {level: 0 for level in CEFR_LEVELS}
    knowns = {level: 0 for level in CEFR_LEVELS}
    for lemma in evaluated_lemmas:
        level = cefr_by_lemma.get(lemma) or approximate_cefr(zipf_frequency(lemma))
        totals[level] += 1
        if lemma not in unknown_lemmas:
            knowns[level] += 1
    breakdown = [
        CalibrationBandStat(
            level=level,
            total=totals[level],
            known=knowns[level],
            unknown=totals[level] - knowns[level],
        )
        for level in CEFR_LEVELS
    ]
    estimate = "A1"
    for level in CEFR_LEVELS:
        if totals[level] == 0:
            continue
        ratio = knowns[level] / totals[level]
        if ratio < 0.50:
            break
        if ratio >= 0.65:
            estimate = level
    return estimate, breakdown


def _owned_calibration_session(session: Session, session_id: int, user_id: int) -> ChatSession:
    chat_session = session.scalar(
        select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id)
    )
    if chat_session is None:
        raise NotFoundError("The calibration session does not exist.")
    if chat_session.mode != "calibration":
        raise ValidationFailed("The referenced session is not a calibration session.")
    return chat_session


def _passage_contexts(passages: list[SeedPassage]) -> dict[str, str]:
    contexts: dict[str, str] = {}
    for passage in passages:
        _, passage_contexts = tokenize_passage(passage.text)
        for lemma, sentence in passage_contexts.items():
            contexts.setdefault(lemma, sentence)
    return contexts


def _persist_calibration_result(
    session: Session,
    user_id: int,
    session_id: int,
    unknown_lemmas: set[str],
    contexts: dict[str, str],
    estimate: str,
    moment: datetime,
) -> tuple[int, int]:
    with write_transaction(session):
        user = session.get(User, user_id)
        if user is None:
            raise NotFoundError("The local learner record does not exist.")
        learning_added, known_recorded = apply_calibration_words(
            session, user_id, session_id, unknown_lemmas, set(contexts), contexts, moment
        )
        user.cefr_estimate = estimate
        user.calibrated_at = moment
        summary = (
            f"Calibration complete: Approx. {estimate} "
            f"({learning_added} learning, {known_recorded} known)."
        )
        session.add(
            ChatMessage(
                session_id=session_id,
                role="assistant",
                content=summary,
                meta={"task": "calibration_submit", "cefr_estimate": estimate},
                created_at=moment,
            )
        )
    return learning_added, known_recorded


def submit_calibration(
    session: Session,
    session_id: int,
    payload: CalibrationSubmitRequest,
    data_dir: Path,
    user_id: int = DEFAULT_USER_ID,
) -> CalibrationResultResponse:
    """Save unknown/known calibration words and store an approximate CEFR estimate."""
    _owned_calibration_session(session, session_id, user_id)
    passages = _select_passages(load_calibration_passages(data_dir), payload.passage_ids)
    contexts = _passage_contexts(passages)
    unknown_lemmas = {normalize_lookup_word(raw)[0] for raw in payload.unknown_words if raw.strip()}
    evaluated = set(contexts) | unknown_lemmas
    estimate, breakdown = _estimate_cefr(
        evaluated, unknown_lemmas, dictionary_cefr_map(session, evaluated)
    )
    moment = utc_now()
    session.rollback()
    learning_added, known_recorded = _persist_calibration_result(
        session, user_id, session_id, unknown_lemmas, contexts, estimate, moment
    )
    return CalibrationResultResponse(
        session_id=session_id,
        cefr_estimate=estimate,
        is_approximate=True,
        label=f"Approx. {estimate}",
        note=APPROXIMATE_CALIBRATION_NOTE,
        calibrated_at=moment,
        learning_added=learning_added,
        known_recorded=known_recorded,
        unknown_words=sorted(unknown_lemmas),
        known_count=max(0, len(evaluated) - len(unknown_lemmas)),
        total_evaluated=len(evaluated),
        band_breakdown=breakdown,
    )
