"""Fast vector-backed lexical graph endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from backend.app.core.constants import WORDMAP_MAX_NODES
from backend.app.core.deps import CurrentUserDep, SessionDep
from backend.app.schemas.wordmap import WordMapResponse
from backend.app.services.wordmap.service import build_wordmap

router = APIRouter(prefix="/api/wordmap", tags=["wordmap"])


@router.get("/{lemma}", response_model=WordMapResponse)
def get_wordmap(
    session: SessionDep,
    user: CurrentUserDep,
    request: Request,
    lemma: str,
    depth: Annotated[int, Query(ge=1, le=2)] = 1,
    max_nodes: Annotated[int, Query(ge=2, le=WORDMAP_MAX_NODES)] = WORDMAP_MAX_NODES,
) -> WordMapResponse:
    """Return an LRU-cached lexical graph annotated with deck membership and mastery."""
    return build_wordmap(
        session,
        request.app.state.settings.DATA_DIR,
        lemma,
        depth=depth,
        max_nodes=max_nodes,
        user_id=user.id,
    )
