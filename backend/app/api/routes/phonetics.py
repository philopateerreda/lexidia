"""IPA chart, word pronunciation lookup, and phonetics drill routes."""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from backend.app.schemas.phonetics import (
    MinimalPairDrillsResponse,
    PhoneticsChartResponse,
    SymbolMatchDrillsResponse,
    WordPronunciationResponse,
)
from backend.app.services.phonetics.drills import (
    generate_minimal_pair_drills,
    generate_symbol_match_drills,
)
from backend.app.services.phonetics.service import get_phonetics_chart, get_pronunciation

router = APIRouter(prefix="/api/phonetics", tags=["phonetics"])


@router.get("/chart", response_model=PhoneticsChartResponse)
def chart(request: Request) -> PhoneticsChartResponse:
    """Return grouped vowel and consonant inventory in IPA and simplified notation."""
    return get_phonetics_chart(request.app.state.settings.DATA_DIR)


@router.get("/pronounce/{word}", response_model=WordPronunciationResponse)
def pronounce(request: Request, word: str) -> WordPronunciationResponse:
    """Look up cmudict IPA and simple respelling for a single English word."""
    return get_pronunciation(word, request.app.state.settings.DATA_DIR)


@router.get("/drills/symbol-match", response_model=SymbolMatchDrillsResponse)
def symbol_match_drills(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> SymbolMatchDrillsResponse:
    """Generate multiple-choice phoneme symbol drills."""
    return generate_symbol_match_drills(request.app.state.settings.DATA_DIR, limit=limit)


@router.get("/drills/minimal-pairs", response_model=MinimalPairDrillsResponse)
def minimal_pair_drills(
    request: Request,
    contrast_group: str | None = None,
    expand: bool = False,
    limit: Annotated[int, Query(ge=1, le=30)] = 8,
) -> MinimalPairDrillsResponse:
    """Generate minimal-pair discrimination drills with optional cmudict expansion."""
    return generate_minimal_pair_drills(
        request.app.state.settings.DATA_DIR,
        contrast_group=contrast_group,
        expand=expand,
        limit=limit,
    )
