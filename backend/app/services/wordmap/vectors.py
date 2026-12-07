"""Precomputed L2-normalized spaCy vector matrix and single dot-product search."""

import uuid
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

import numpy as np
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, WORDMAP_VECTOR_DICT_LIMIT
from backend.app.models.dictionary import DictionaryEntry
from backend.app.models.word import UserWord
from backend.app.nlp.engine import get_nlp

_CACHE_LOCK = Lock()
_MEMORY_CACHE: dict[str, "WordVectorIndex"] = {}


@dataclass(frozen=True, slots=True)
class WordVectorIndex:
    """Store row-normalized float32 word vectors and fast lemma lookup mapping."""

    words: tuple[str, ...]
    matrix: np.ndarray
    word_to_idx: dict[str, int]


def vector_for_term(term: str) -> np.ndarray | None:
    """Compute one unit-normalized float32 spaCy vector without parser overhead."""
    cleaned = " ".join(term.lower().split()).strip()
    if not cleaned:
        return None
    nlp = get_nlp()
    if " " not in cleaned and cleaned in nlp.vocab and nlp.vocab[cleaned].has_vector:
        raw = nlp.vocab[cleaned].vector
    else:
        raw = nlp.make_doc(cleaned).vector
    vec = np.asarray(raw, dtype=np.float32)
    if vec.ndim != 1 or vec.size == 0:
        return None
    norm = float(np.linalg.norm(vec))
    if norm <= 1e-8:
        return None
    return (vec / norm).astype(np.float32)


def _candidate_vocabulary(
    session: Session,
    user_id: int,
    dict_limit: int = WORDMAP_VECTOR_DICT_LIMIT,
) -> tuple[list[str], set[str]]:
    deck_words = [
        str(item).lower().strip()
        for item in session.scalars(select(UserWord.lemma).where(UserWord.user_id == user_id))
        if item
    ]
    dict_words = list(
        session.scalars(
            select(DictionaryEntry.headword_lower)
            .group_by(DictionaryEntry.headword_lower)
            .order_by(desc(DictionaryEntry.zipf_score))
            .limit(dict_limit)
        )
    )
    ordered = list(dict.fromkeys([*deck_words, *(w.lower().strip() for w in dict_words if w)]))
    return ordered, set(deck_words)


def _encode_words(terms: list[str]) -> tuple[tuple[str, ...], np.ndarray]:
    kept: list[str] = []
    rows: list[np.ndarray] = []
    for term in terms:
        vec = vector_for_term(term)
        if vec is not None:
            kept.append(term)
            rows.append(vec)
    if not rows:
        return (), np.zeros((0, 0), dtype=np.float32)
    matrix = np.vstack(rows).astype(np.float32)
    return tuple(kept), matrix


def _write_npz(cache_path: Path, words: tuple[str, ...], matrix: np.ndarray) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_name(f"{cache_path.stem}.{uuid.uuid4().hex}.tmp.npz")
    np.savez(tmp_path, words=np.array(words, dtype=str), matrix=matrix)
    tmp_path.replace(cache_path)


def _load_npz(cache_path: Path) -> WordVectorIndex | None:
    if not cache_path.is_file():
        return None
    try:
        with np.load(cache_path, allow_pickle=False) as archive:
            words = tuple(str(item) for item in archive["words"].tolist())
            matrix = np.asarray(archive["matrix"], dtype=np.float32)
    except (OSError, ValueError, KeyError):
        return None
    if len(words) != matrix.shape[0]:
        return None
    return WordVectorIndex(
        words=words,
        matrix=matrix,
        word_to_idx={word: idx for idx, word in enumerate(words)},
    )


def _extend_with_deck_words(
    cache_path: Path,
    index: WordVectorIndex,
    deck_words: set[str],
) -> WordVectorIndex:
    missing = [word for word in sorted(deck_words) if word not in index.word_to_idx]
    if not missing:
        return index
    extra_words, extra_matrix = _encode_words(missing)
    if not extra_words:
        return index
    combined_words = index.words + extra_words
    combined_matrix = (
        np.vstack([index.matrix, extra_matrix]).astype(np.float32)
        if index.matrix.size > 0
        else extra_matrix
    )
    updated = WordVectorIndex(
        words=combined_words,
        matrix=combined_matrix,
        word_to_idx={word: idx for idx, word in enumerate(combined_words)},
    )
    _write_npz(cache_path, updated.words, updated.matrix)
    return updated


def load_or_build_vector_index(
    session: Session,
    data_dir: Path,
    user_id: int = DEFAULT_USER_ID,
) -> WordVectorIndex:
    """Return cached or freshly built normalized word vector matrix for deck + dictionary."""
    cache_path = data_dir / "cache" / "word_vectors.npz"
    cache_key = str(cache_path.resolve())
    deck_words = {
        str(item).lower().strip()
        for item in session.scalars(select(UserWord.lemma).where(UserWord.user_id == user_id))
        if item
    }
    with _CACHE_LOCK:
        cached = _MEMORY_CACHE.get(cache_key)
        if cached is not None and deck_words.issubset(cached.word_to_idx):
            return cached
        disk_index = cached or _load_npz(cache_path)
        if disk_index is not None:
            updated = _extend_with_deck_words(cache_path, disk_index, deck_words)
            _MEMORY_CACHE[cache_key] = updated
            return updated
        vocab, _ = _candidate_vocabulary(session, user_id)
        words, matrix = _encode_words(vocab)
        _write_npz(cache_path, words, matrix)
        built = WordVectorIndex(
            words=words,
            matrix=matrix,
            word_to_idx={word: idx for idx, word in enumerate(words)},
        )
        _MEMORY_CACHE[cache_key] = built
        return built


def top_vector_neighbors(
    index: WordVectorIndex,
    term: str,
    limit: int = 8,
    min_score: float = 0.35,
    exclude: set[str] | None = None,
) -> list[tuple[str, float]]:
    """Compute cosine neighbors via a single `matrix @ vec` dot product."""
    if index.matrix.size == 0 or not index.words:
        return []
    query = vector_for_term(term)
    if query is None or query.shape[0] != index.matrix.shape[1]:
        return []
    scores = index.matrix @ query
    skip = {term.lower().strip()}
    if exclude:
        skip.update(item.lower().strip() for item in exclude)
    candidate_k = min(len(scores), max(limit + len(skip) + 8, limit * 3))
    if candidate_k < len(scores):
        top_idx = np.argpartition(scores, -candidate_k)[-candidate_k:]
        ordered_idx = top_idx[np.argsort(scores[top_idx])[::-1]]
    else:
        ordered_idx = np.argsort(scores)[::-1]
    results: list[tuple[str, float]] = []
    for idx in ordered_idx:
        score = float(scores[int(idx)])
        if score < min_score:
            break
        word = index.words[int(idx)]
        if word in skip:
            continue
        results.append((word, round(min(1.0, max(0.0, score)), 4)))
        if len(results) >= limit:
            break
    return results


def clear_vector_cache() -> None:
    """Clear in-memory vector matrices, primarily for test isolation."""
    with _CACHE_LOCK:
        _MEMORY_CACHE.clear()
