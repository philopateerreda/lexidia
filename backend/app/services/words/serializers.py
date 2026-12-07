"""Shared conversion between vocabulary ORM rows and API schemas."""

from backend.app.models.word import UserWord
from backend.app.schemas.dictionary import WordResponse


def word_response(word: UserWord) -> WordResponse:
    """Serialize a spine row with optional primary dictionary metadata."""
    entry = word.dictionary_entry
    return WordResponse(
        id=word.id,
        lemma=word.lemma,
        dictionary_entry_id=word.dictionary_entry_id,
        pos=word.pos or (entry.pos if entry else None),
        status=word.status,
        source=word.source,
        source_ref_id=word.source_ref_id,
        context_sentence=word.context_sentence,
        is_target=word.is_target,
        mastery_weight=word.mastery_weight,
        last_used_at=word.last_used_at,
        due=word.due,
        state=word.state,
        last_review=word.last_review,
        created_at=word.created_at,
        definition=entry.definition if entry else None,
        cefr_level=entry.cefr_level if entry else None,
        ipa=entry.ipa if entry else None,
    )
