"""FTS5 prefix search and spaCy-normalized dictionary lookup."""

import re
from datetime import datetime

from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, MAX_SEARCH_RESULTS
from backend.app.core.errors import ValidationFailed
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.word import UserWord
from backend.app.nlp.analyzer import lemmatize_word, normalize_phrase
from backend.app.schemas.dictionary import (
    DictionaryDefinition,
    DictionaryLookupResponse,
    DictionarySearchResponse,
)
from backend.app.services.dictionary.starter import STARTER_SOURCE


def _definition(entry: DictionaryEntry) -> DictionaryDefinition:
    return DictionaryDefinition(
        id=entry.id,
        headword=entry.headword,
        pos=entry.pos,
        definition=entry.definition,
        ipa=entry.ipa,
        cefr_level=entry.cefr_level,
        cefr_is_approximate=entry.source == STARTER_SOURCE,
        zipf_score=entry.zipf_score,
        example_sentence=entry.example_sentence,
        collocations=entry.collocations or [],
        source=entry.source,
    )


def _match_query(query: str) -> str:
    tokens = re.findall(r"[a-z0-9]+(?:['-][a-z0-9]+)?", query.lower())
    return " ".join(f'"{token}"*' for token in tokens[:8])


def search_dictionary(session: Session, query: str) -> DictionarySearchResponse:
    """Rank real FTS5 prefix matches by headword match, CEFR, and Zipf frequency."""
    match = _match_query(query)
    if not match:
        return DictionarySearchResponse(query=query, results=[])
    statement = text(
        "SELECT dictionary_entries.* FROM dictionary_fts "
        "JOIN dictionary_entries ON dictionary_entries.id = dictionary_fts.rowid "
        "WHERE dictionary_fts MATCH :match "
        "ORDER BY CASE WHEN headword_lower = :exact THEN 0 "
        "WHEN headword_lower LIKE :prefix THEN 1 ELSE 2 END, "
        "CASE cefr_level WHEN 'A1' THEN 0 WHEN 'A2' THEN 1 WHEN 'B1' THEN 2 "
        "WHEN 'B2' THEN 3 WHEN 'C1' THEN 4 WHEN 'C2' THEN 5 ELSE 6 END, "
        "COALESCE(zipf_score, 0) DESC, bm25(dictionary_fts) LIMIT :limit"
    )
    entries = session.scalars(
        select(DictionaryEntry).from_statement(statement),
        {
            "match": match,
            "exact": query.lower(),
            "prefix": f"{query.lower()}%",
            "limit": MAX_SEARCH_RESULTS,
        },
    )
    results = [_definition(entry) for entry in entries]
    return DictionarySearchResponse(query=query, results=results)


def normalize_lookup_word(word: str) -> tuple[str, str]:
    """Return normalized lemma and lowercase surface form for up to three tokens."""
    surface = " ".join(word.lower().split()).strip()
    if not surface:
        raise ValidationFailed("A word or phrase is required.")
    if len(surface.split()) > 3:
        raise ValidationFailed("Lookups support one word or a two-to-three-word phrase.")
    normalized = lemmatize_word(surface) if " " not in surface else normalize_phrase(surface)
    return normalized or surface, surface


def _lookup_entries(
    session: Session, normalized: str, surface: str
) -> tuple[str, list[DictionaryEntry]]:
    for candidate in dict.fromkeys((normalized, surface)):
        entries = list(
            session.scalars(
                select(DictionaryEntry)
                .where(DictionaryEntry.headword_lower == candidate)
                .order_by(desc(DictionaryEntry.zipf_score), DictionaryEntry.id)
                .limit(20)
            )
        )
        if entries:
            return candidate, entries
    return normalized, []


def lookup_dictionary(
    session: Session, word: str, user_id: int = DEFAULT_USER_ID
) -> DictionaryLookupResponse:
    """Resolve lemma then surface fallback, including current deck metadata."""
    normalized, surface = normalize_lookup_word(word)
    lemma, entries = _lookup_entries(session, normalized, surface)
    user_word = session.scalar(
        select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma == lemma)
    )
    due: datetime | None = user_word.due if user_word else None
    return DictionaryLookupResponse(
        query=word,
        lemma=lemma,
        found=bool(entries),
        definitions=[_definition(entry) for entry in entries],
        in_deck=user_word is not None,
        user_word_id=user_word.id if user_word else None,
        status=user_word.status if user_word else None,
        is_target=user_word.is_target if user_word else False,
        mastery_weight=user_word.mastery_weight if user_word else 0.0,
        last_used_at=user_word.last_used_at if user_word else None,
        context_sentence=user_word.context_sentence if user_word else None,
        due=due,
    )
