"""Dictionary search and normalized lookup routes."""

from typing import Annotated

from fastapi import APIRouter, Query

from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.dictionary import DictionaryLookupResponse, DictionarySearchResponse
from backend.app.services.dictionary.search import lookup_dictionary, search_dictionary

router = APIRouter(prefix="/api/dictionary", tags=["dictionary"])


@router.get("/search", response_model=DictionarySearchResponse)
def search(
    session: SessionDep, query: Annotated[str, Query(alias="q", min_length=1, max_length=100)]
) -> DictionarySearchResponse:
    """Return ranked FTS5 prefix matches for a live dictionary search."""
    return search_dictionary(session, query)


@router.get("/lookup", response_model=DictionaryLookupResponse)
def lookup(
    session: SessionDep,
    user: CurrentUserDep,
    word: Annotated[str, Query(min_length=1, max_length=255)],
) -> DictionaryLookupResponse:
    """Lemmatize a word or phrase and return definitions plus deck metadata."""
    return lookup_dictionary(session, word, user.id)
