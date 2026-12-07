"""Krashen i+1 CEFR-aware and Zipf-fallback vocabulary scoring for media imports."""

import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import CEFR_LEVELS, DEFAULT_USER_ID, MEDIA_TOP_WORDS
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.user import User
from backend.app.models.word import UserWord
from backend.app.nlp.analyzer import TextAnalyzer

_CEFR_INDEX = {level: idx for idx, level in enumerate(CEFR_LEVELS)}


@dataclass(frozen=True, slots=True)
class ScoredMediaWord:
    """Represent one ranked vocabulary candidate extracted from imported media."""

    lemma: str
    pos: str
    count_in_media: int
    zipf_score: float
    cefr_level: str | None
    score: float
    context_sentence: str
    definition: str | None
    rank: int


def cefr_i_plus_one_weight(user_cefr: str | None, word_cefr: str | None, zipf: float) -> float:
    """Compute Krashen i+1 weight from CEFR distance or smooth Zipf 3.0-4.5 fallback."""
    if word_cefr and word_cefr in _CEFR_INDEX:
        user_idx = _CEFR_INDEX.get(user_cefr or "B1", 2)
        diff = _CEFR_INDEX[word_cefr] - user_idx
        if diff in (0, 1):
            return 1.0
        if diff == 2:
            return 0.65
        if diff == -1:
            return 0.55
        if diff >= 3:
            return 0.35
        return 0.25
    if zipf <= 0.0:
        return 0.05
    if 3.0 <= zipf <= 4.5:
        return 1.0
    distance = (3.0 - zipf) if zipf < 3.0 else (zipf - 4.5)
    return max(0.15, round(1.0 - 0.35 * distance, 4))


def _dictionary_metadata(
    session: Session, lemmas: set[str]
) -> dict[str, tuple[str | None, str | None]]:
    if not lemmas:
        return {}
    rows = session.execute(
        select(
            DictionaryEntry.headword_lower,
            DictionaryEntry.cefr_level,
            DictionaryEntry.definition,
        ).where(DictionaryEntry.headword_lower.in_(lemmas))
    ).all()
    metadata: dict[str, tuple[str | None, str | None]] = {}
    for headword, cefr, definition in rows:
        existing = metadata.get(headword)
        if existing is None or (existing[0] is None and cefr is not None):
            metadata[headword] = (cefr, definition)
    return metadata


def _aggregate_lemmas(
    text: str, excluded_lemmas: set[str]
) -> dict[str, tuple[str, int, str, float]]:
    analysis = TextAnalyzer().analyze(text)
    merged: dict[str, tuple[str, int, str, float]] = {}
    for occ in analysis.occurrences:
        if occ.lemma in excluded_lemmas:
            continue
        if occ.lemma not in merged:
            merged[occ.lemma] = (occ.pos, occ.count, occ.context_sentence, occ.zipf)
        else:
            pos, count, sentence, zipf = merged[occ.lemma]
            merged[occ.lemma] = (pos, count + occ.count, sentence, max(zipf, occ.zipf))
    return merged


def score_media_vocabulary(
    session: Session,
    text: str,
    user_id: int = DEFAULT_USER_ID,
    limit: int = MEDIA_TOP_WORDS,
) -> list[ScoredMediaWord]:
    """Extract, filter, and rank top i+1 words from cleaned media text."""
    user = session.get(User, user_id)
    user_cefr = user.cefr_estimate if user else None
    existing = set(session.scalars(select(UserWord.lemma).where(UserWord.user_id == user_id)))
    aggregated = _aggregate_lemmas(text, existing)
    metadata = _dictionary_metadata(session, set(aggregated))
    scored: list[tuple[float, float, str, str, int, str | None, str, str | None]] = []
    for lemma, (pos, count, context, zipf) in aggregated.items():
        cefr_level, definition = metadata.get(lemma, (None, None))
        weight = cefr_i_plus_one_weight(user_cefr, cefr_level, zipf)
        score = round(weight * math.log(1.0 + count), 4)
        scored.append((score, zipf, lemma, pos, count, cefr_level, context, definition))
    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return [
        ScoredMediaWord(
            lemma=lemma,
            pos=pos,
            count_in_media=count,
            zipf_score=round(zipf, 2),
            cefr_level=cefr_level,
            score=score,
            context_sentence=context,
            definition=definition,
            rank=index,
        )
        for index, (score, zipf, lemma, pos, count, cefr_level, context, definition) in enumerate(
            scored[:limit], start=1
        )
    ]
