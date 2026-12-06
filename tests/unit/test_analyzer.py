"""Real spaCy model tests for the refactored vocabulary analyzer."""

import pytest
from spacy.language import Language

from backend.app.nlp.analyzer import TextAnalyzer, lemmatize_word, normalize_phrase
from backend.app.nlp.engine import get_nlp, is_nlp_loaded


@pytest.fixture(scope="module")
def nlp() -> Language:
    """Load the installed medium model once for this test module."""
    return get_nlp()


def test_engine_is_process_singleton(nlp: Language) -> None:
    """Repeated engine access returns the identical loaded pipeline."""
    assert is_nlp_loaded()
    assert get_nlp() is nlp
    assert nlp.vocab.vectors_length == 300


def test_analyzer_counts_lemmas_and_filters_candidates(nlp: Language) -> None:
    """Content lemmas retain counts, forms, contexts, POS, and real Zipf scores."""
    result = TextAnalyzer(nlp).analyze("The dogs saw another dog. The dogs barked loudly.")
    assert result.sentences == ("The dogs saw another dog.", "The dogs barked loudly.")
    by_key = {(item.lemma, item.pos): item for item in result.occurrences}
    dog = by_key[("dog", "NOUN")]
    assert dog.count == 3
    assert dog.surface_forms == ("dog", "dogs")
    assert dog.context_sentence == "The dogs saw another dog."
    assert dog.zipf > 0
    assert ("bark", "VERB") in by_key
    assert "the" not in {item.lemma for item in result.occurrences}
    assert "another" not in {item.lemma for item in result.occurrences}


def test_analyzer_excludes_named_people_and_places(nlp: Language) -> None:
    """Specified named entities and proper nouns never become vocabulary candidates."""
    result = TextAnalyzer(nlp).analyze("Alice visited Google in London with Robert.")
    lemmas = {item.lemma for item in result.occurrences}
    assert {"alice", "google", "london", "robert"}.isdisjoint(lemmas)


def test_analyzer_rejects_short_numeric_and_non_alpha_tokens(nlp: Language) -> None:
    """Short tokens, numbers, punctuation, and mixed alphanumeric forms are excluded."""
    result = TextAnalyzer(nlp).analyze("An ox bought 42 abc123 tokens; it was odd.")
    lemmas = {item.lemma for item in result.occurrences}
    assert "ox" not in lemmas
    assert "42" not in lemmas
    assert "abc123" not in lemmas


def test_word_and_phrase_normalization(nlp: Language) -> None:
    """Single words and phrases use spaCy lemmatization rather than handwritten rules."""
    assert is_nlp_loaded()
    assert lemmatize_word("Cats") == "cat"
    assert normalize_phrase("The cats were running") == "the cat be run"
    assert normalize_phrase("  ") == ""
