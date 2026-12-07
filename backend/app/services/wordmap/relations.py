"""WordNet relation and user-text co-occurrence edge extractors."""

import re
from collections import Counter
from pathlib import Path

import nltk
from nltk.corpus import wordnet as wn
from spacy.lang.en.stop_words import STOP_WORDS
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import PROJECT_ROOT
from backend.app.models.chat import ChatMessage, ChatSession
from backend.app.models.word import UserWord
from backend.app.nlp.analyzer import lemmatize_word

_WORD_RE = re.compile(r"[a-z]{3,}")
_EDGE_RE = re.compile(r"^[a-z][a-z -]{1,38}[a-z]$")


def _ensure_wordnet_path(data_dir: Path | None) -> None:
    candidates = [PROJECT_ROOT / "data" / "cache" / "nltk_data"]
    if data_dir is not None:
        candidates.insert(0, data_dir / "cache" / "nltk_data")
    for path in candidates:
        if path.exists() and str(path) not in nltk.data.path:
            nltk.data.path.insert(0, str(path))


def _clean_wn_name(raw: str, center: str) -> str | None:
    candidate = raw.replace("_", " ").strip().lower()
    if not candidate or candidate == center or not _EDGE_RE.match(candidate):
        return None
    if len(candidate.split()) > 3:
        return None
    return candidate


def _collect_synonym_antonyms(
    lemma: str,
    synsets: list[object],
) -> tuple[list[tuple[str, str, float]], set[str]]:
    seen: set[str] = {lemma}
    edges: list[tuple[str, str, float]] = []
    for synset in synsets[:4]:
        for lem in synset.lemmas():  # type: ignore[attr-defined]
            target = _clean_wn_name(lem.name(), lemma)
            if target and target not in seen:
                seen.add(target)
                edges.append((target, "synonym", 0.92))
            for antonym in lem.antonyms():
                ant = _clean_wn_name(antonym.name(), lemma)
                if ant and ant not in seen:
                    seen.add(ant)
                    edges.append((ant, "antonym", 0.72))
    return edges[:12], seen


def wordnet_relations(
    lemma: str,
    data_dir: Path | None = None,
) -> list[tuple[str, str, float]]:
    """Extract strong synonym and medium antonym/hypernym/hyponym edges from WordNet."""
    _ensure_wordnet_path(data_dir)
    key = lemma.replace(" ", "_").strip().lower()
    try:
        synsets = wn.synsets(key)
    except LookupError:
        return []
    edges, seen = _collect_synonym_antonyms(lemma, synsets)
    for synset in synsets[:2]:
        for hyper in synset.hypernyms()[:3]:
            for lem in hyper.lemmas()[:2]:
                target = _clean_wn_name(lem.name(), lemma)
                if target and target not in seen:
                    seen.add(target)
                    edges.append((target, "hypernym", 0.65))
        for hypo in synset.hyponyms()[:3]:
            for lem in hypo.lemmas()[:2]:
                target = _clean_wn_name(lem.name(), lemma)
                if target and target not in seen:
                    seen.add(target)
                    edges.append((target, "hyponym", 0.65))
    return edges[:16]


def cooccurrence_relations(
    session: Session,
    lemma: str,
    user_id: int,
    limit: int = 6,
) -> list[tuple[str, str, float]]:
    """Extract medium co-occurrence links from user context sentences and chat history."""
    pattern = re.compile(rf"\b{re.escape(lemma)}\b", re.IGNORECASE)
    contexts = list(
        session.scalars(
            select(UserWord.context_sentence)
            .where(UserWord.user_id == user_id, UserWord.context_sentence.is_not(None))
            .limit(250)
        )
    )
    messages = list(
        session.scalars(
            select(ChatMessage.content)
            .join(ChatSession, ChatSession.id == ChatMessage.session_id)
            .where(ChatSession.user_id == user_id)
            .order_by(desc(ChatMessage.id))
            .limit(200)
        )
    )
    counts: Counter[str] = Counter()
    for text in [*contexts, *messages]:
        if not text or not pattern.search(text):
            continue
        tokens = set(_WORD_RE.findall(text.lower()))
        for token in tokens:
            if token in STOP_WORDS or token == lemma:
                continue
            norm = lemmatize_word(token) or token
            if norm != lemma and norm not in STOP_WORDS and _EDGE_RE.match(norm):
                counts[norm] += 1
    if not counts:
        return []
    max_count = max(counts.values())
    return [
        (word, "cooccurrence", round(0.55 + 0.23 * (count / max_count), 4))
        for word, count in counts.most_common(limit)
    ]
