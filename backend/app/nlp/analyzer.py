"""Refactored spaCy vocabulary-candidate analysis with no database coupling."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from spacy.language import Language
from spacy.tokens import Doc, Token

from backend.app.core.constants import EXCLUDED_ENTITY_LABELS, EXCLUDED_POS, MIN_WORD_LENGTH
from backend.app.nlp.engine import get_nlp
from backend.app.nlp.frequency import zipf_frequency
from backend.app.nlp.text_cleaning import clean_text


@dataclass(frozen=True, slots=True)
class LemmaOccurrence:
    """Aggregate one lemma/POS pair and preserve its observed forms and context."""

    lemma: str
    pos: str
    surface_forms: tuple[str, ...]
    count: int
    context_sentence: str
    zipf: float


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """Contain ordered sentence text and deterministic vocabulary aggregates."""

    sentences: tuple[str, ...]
    occurrences: tuple[LemmaOccurrence, ...]


@dataclass(slots=True)
class _OccurrenceBuilder:
    pos: str
    context_sentence: str
    surface_forms: set[str] = field(default_factory=set)
    count: int = 0


def _excluded_token_indices(doc: Doc) -> set[int]:
    return {
        index
        for entity in doc.ents
        if entity.label_ in EXCLUDED_ENTITY_LABELS
        for index in range(entity.start, entity.end)
    }


def _is_candidate(token: Token, excluded: set[int], minimum_length: int) -> bool:
    return not (
        token.i in excluded
        or token.pos_ in EXCLUDED_POS
        or token.is_stop
        or token.is_punct
        or token.is_space
        or token.like_num
        or not token.is_alpha
        or len(token.text) < minimum_length
    )


def _lemma(token: Token, minimum_length: int) -> str:
    lemma = token.lemma_.lower().strip()
    if not lemma.isalpha() or len(lemma) < minimum_length:
        return ""
    return lemma


class TextAnalyzer:
    """Extract filtered, counted lemma candidates using one injected spaCy pipeline."""

    def __init__(self, nlp: Language | None = None, min_word_length: int = MIN_WORD_LENGTH) -> None:
        if min_word_length < 1:
            raise ValueError("min_word_length must be positive")
        self._nlp = nlp
        self._min_word_length = min_word_length

    def analyze(self, text: str) -> AnalysisResult:
        """Analyze sentences and aggregate eligible lemmatized vocabulary occurrences."""
        doc = self._nlp(clean_text(text)) if self._nlp is not None else get_nlp()(clean_text(text))
        sentences = tuple(
            clean_text(sentence.text) for sentence in doc.sents if sentence.text.strip()
        )
        excluded = _excluded_token_indices(doc)
        groups: dict[tuple[str, str], _OccurrenceBuilder] = {}
        for token in doc:
            if not _is_candidate(token, excluded, self._min_word_length):
                continue
            lemma = _lemma(token, self._min_word_length)
            if not lemma:
                continue
            key = (lemma, token.pos_)
            group = groups.setdefault(
                key,
                _OccurrenceBuilder(pos=token.pos_, context_sentence=clean_text(token.sent.text)),
            )
            group.surface_forms.add(token.text)
            group.count += 1
        occurrences = tuple(
            LemmaOccurrence(
                lemma=lemma,
                pos=group.pos,
                surface_forms=tuple(sorted(group.surface_forms, key=str.casefold)),
                count=group.count,
                context_sentence=group.context_sentence,
                zipf=zipf_frequency(lemma),
            )
            for (lemma, _), group in sorted(
                groups.items(), key=lambda item: (-item[1].count, item[0][0], item[0][1])
            )
        )
        return AnalysisResult(sentences=sentences, occurrences=occurrences)


def lemmatize_word(word: str) -> str:
    """Return the lowercase spaCy lemma for a single surface word."""
    cleaned = clean_text(word).lower()
    if not cleaned:
        return ""
    doc = get_nlp()(cleaned)
    token = next((item for item in doc if not item.is_space and not item.is_punct), None)
    return token.lemma_.lower() if token is not None and token.lemma_ else cleaned


def normalize_phrase(text: str) -> str:
    """Lowercase and lemmatize alphabetic tokens in a word or multiword phrase."""
    cleaned = clean_text(text).lower()
    if not cleaned:
        return ""
    doc = get_nlp()(cleaned)
    return " ".join(token.lemma_.lower() for token in doc if token.is_alpha and token.lemma_)


def _alpha_tokens(pipeline: Language, text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    doc = pipeline(clean_text(text))
    lemmas = tuple((token.lemma_.lower() or token.lower_) for token in doc if token.is_alpha)
    surfaces = tuple(token.lower_ for token in doc if token.is_alpha)
    return lemmas, surfaces


def _token_ngrams(tokens: tuple[str, ...]) -> set[tuple[str, ...]]:
    return {
        tuple(tokens[start : start + length])
        for length in (1, 2, 3)
        for start in range(len(tokens) - length + 1)
    }


def match_targets(
    text: str, targets: Sequence[str], nlp: Language | None = None
) -> tuple[list[str], list[str]]:
    """Return ordered found/missing targets using spaCy lemmas and 1-3 word n-grams."""
    pipeline = nlp or get_nlp()
    text_lemmas, text_surfaces = _alpha_tokens(pipeline, text)
    lemma_grams = _token_ngrams(text_lemmas)
    surface_grams = _token_ngrams(text_surfaces)
    found: list[str] = []
    missing: list[str] = []
    for target in targets:
        target_lemmas, target_surfaces = _alpha_tokens(pipeline, target)
        present = bool(target_lemmas) and (
            target_lemmas in lemma_grams or target_surfaces in surface_grams
        )
        (found if present else missing).append(target)
    return found, missing
