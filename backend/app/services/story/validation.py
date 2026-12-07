"""Validate actual story target occurrences with spaCy lemmas and phrase n-grams."""

from collections.abc import Sequence

from spacy.language import Language

from backend.app.nlp.analyzer import match_targets


def validate_story_targets(
    story: str, targets: Sequence[str], nlp: Language | None = None
) -> tuple[list[str], list[str]]:
    """Return ordered found/missing targets using real lemmas, never substrings."""
    return match_targets(story, targets, nlp=nlp)
