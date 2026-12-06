"""Validate actual story target occurrences with spaCy lemmas and phrase n-grams."""

from collections.abc import Sequence

from spacy.language import Language

from backend.app.nlp.engine import get_nlp


def _tokens(pipeline: Language, text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    doc = pipeline(text)
    lemmas = tuple((token.lemma_.lower() or token.lower_) for token in doc if token.is_alpha)
    surfaces = tuple(token.lower_ for token in doc if token.is_alpha)
    return lemmas, surfaces


def _ngrams(tokens: tuple[str, ...]) -> set[tuple[str, ...]]:
    return {
        tuple(tokens[start : start + length])
        for length in (1, 2, 3)
        for start in range(len(tokens) - length + 1)
    }


def validate_story_targets(
    story: str, targets: Sequence[str], nlp: Language | None = None
) -> tuple[list[str], list[str]]:
    """Return ordered found/missing targets using real lemmas, never substrings."""
    pipeline = nlp or get_nlp()
    story_lemmas, story_surfaces = _tokens(pipeline, story)
    lemma_grams = _ngrams(story_lemmas)
    surface_grams = _ngrams(story_surfaces)
    found: list[str] = []
    missing: list[str] = []
    for target in targets:
        target_lemmas, target_surfaces = _tokens(pipeline, target)
        present = bool(target_lemmas) and (
            target_lemmas in lemma_grams or target_surfaces in surface_grams
        )
        (found if present else missing).append(target)
    return found, missing
