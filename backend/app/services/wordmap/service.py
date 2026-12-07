"""Word map graph assembly, depth-2 expansion, live deck hydration, and LRU cache."""

from collections import OrderedDict
from pathlib import Path
from threading import Lock

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID, WORDMAP_MAX_NODES
from backend.app.models.word import UserWord
from backend.app.schemas.wordmap import WordMapEdge, WordMapNode, WordMapResponse
from backend.app.services.dictionary.search import normalize_lookup_word
from backend.app.services.wordmap.relations import cooccurrence_relations, wordnet_relations
from backend.app.services.wordmap.vectors import (
    WordVectorIndex,
    load_or_build_vector_index,
    top_vector_neighbors,
)

_GRAPH_CACHE_LOCK = Lock()
_GRAPH_LRU_MAX = 128
_GraphKey = tuple[str, int, str, int, int]
_CachedTopology = tuple[tuple[str, ...], tuple[tuple[str, str, str, float], ...]]
_GRAPH_LRU: OrderedDict[_GraphKey, _CachedTopology] = OrderedDict()


def _neighbor_edges_for_node(
    session: Session,
    data_dir: Path,
    vector_index: WordVectorIndex,
    lemma: str,
    user_id: int,
    vector_limit: int = 6,
) -> list[tuple[str, str, float]]:
    combined: list[tuple[str, str, float]] = []
    seen_targets: set[str] = {lemma}
    for target, rel_type, strength in wordnet_relations(lemma, data_dir):
        if target not in seen_targets:
            seen_targets.add(target)
            combined.append((target, rel_type, strength))
    for target, rel_type, strength in cooccurrence_relations(session, lemma, user_id):
        if target not in seen_targets:
            seen_targets.add(target)
            combined.append((target, rel_type, strength))
    vec_hits = top_vector_neighbors(vector_index, lemma, limit=vector_limit, exclude=seen_targets)
    for target, cosine in vec_hits:
        weak_strength = round(min(0.54, max(0.30, cosine * 0.65)), 4)
        combined.append((target, "vector", weak_strength))
    return combined


def _add_edges_bounded(
    nodes: dict[str, None],
    edges: dict[tuple[str, str, str], float],
    source: str,
    neighbors: list[tuple[str, str, float]],
    max_nodes: int,
) -> list[str]:
    added: list[str] = []
    for target, rel_type, strength in neighbors:
        if target == source:
            continue
        if target not in nodes:
            if len(nodes) >= max_nodes:
                continue
            nodes[target] = None
            added.append(target)
        key = (source, target, rel_type)
        reverse_key = (target, source, rel_type)
        if key not in edges and reverse_key not in edges:
            edges[key] = strength
    return added


def _assemble_topology(
    session: Session,
    data_dir: Path,
    center: str,
    depth: int,
    max_nodes: int,
    user_id: int,
) -> _CachedTopology:
    vector_index = load_or_build_vector_index(session, data_dir, user_id)
    nodes: dict[str, None] = {center: None}
    edges: dict[tuple[str, str, str], float] = {}
    first_neighbors = _neighbor_edges_for_node(
        session, data_dir, vector_index, center, user_id, vector_limit=8
    )
    depth1_nodes = _add_edges_bounded(nodes, edges, center, first_neighbors, max_nodes)
    if depth == 2 and len(nodes) < max_nodes:
        for hub in depth1_nodes[:5]:
            if len(nodes) >= max_nodes:
                break
            second = _neighbor_edges_for_node(
                session, data_dir, vector_index, hub, user_id, vector_limit=4
            )
            _add_edges_bounded(nodes, edges, hub, second[:6], max_nodes)
    edge_tuples = tuple(
        (src, dst, rel_type, strength) for (src, dst, rel_type), strength in edges.items()
    )
    return tuple(nodes.keys()), edge_tuples


def _hydrate_deck_nodes(
    session: Session,
    node_ids: tuple[str, ...],
    user_id: int,
) -> list[WordMapNode]:
    deck_rows = {
        word.lemma: word
        for word in session.scalars(
            select(UserWord).where(UserWord.user_id == user_id, UserWord.lemma.in_(node_ids))
        )
    }
    hydrated: list[WordMapNode] = []
    for node_id in node_ids:
        word = deck_rows.get(node_id)
        hydrated.append(
            WordMapNode(
                id=node_id,
                label=node_id,
                in_deck=word is not None,
                status=word.status if word is not None else None,
                mastery=round(word.mastery_weight, 4) if word is not None else 0.0,
            )
        )
    return hydrated


def build_wordmap(
    session: Session,
    data_dir: Path,
    word: str,
    depth: int = 1,
    max_nodes: int = WORDMAP_MAX_NODES,
    user_id: int = DEFAULT_USER_ID,
) -> WordMapResponse:
    """Build or retrieve an LRU-cached word map annotated with current deck mastery."""
    center, _surface = normalize_lookup_word(word)
    bounded_max = max(2, min(int(max_nodes), WORDMAP_MAX_NODES))
    bounded_depth = 2 if depth >= 2 else 1
    cache_key: _GraphKey = (str(data_dir.resolve()), user_id, center, bounded_depth, bounded_max)
    with _GRAPH_CACHE_LOCK:
        cached = _GRAPH_LRU.get(cache_key)
        if cached is not None:
            _GRAPH_LRU.move_to_end(cache_key)
    if cached is None:
        cached = _assemble_topology(session, data_dir, center, bounded_depth, bounded_max, user_id)
        with _GRAPH_CACHE_LOCK:
            _GRAPH_LRU[cache_key] = cached
            _GRAPH_LRU.move_to_end(cache_key)
            if len(_GRAPH_LRU) > _GRAPH_LRU_MAX:
                _GRAPH_LRU.popitem(last=False)
    node_ids, edge_tuples = cached
    return WordMapResponse(
        center=center,
        depth=bounded_depth,
        max_nodes=bounded_max,
        nodes=_hydrate_deck_nodes(session, node_ids, user_id),
        edges=[
            WordMapEdge(
                source=src,
                target=dst,
                type=rel_type,  # type: ignore[arg-type]
                strength=strength,
            )
            for src, dst, rel_type, strength in edge_tuples
        ],
    )


def clear_wordmap_cache() -> None:
    """Clear cached graph topologies, primarily for isolated test runs."""
    with _GRAPH_CACHE_LOCK:
        _GRAPH_LRU.clear()


def wordmap_cache_size() -> int:
    """Return number of cached `(lemma, depth, max_nodes)` topologies."""
    with _GRAPH_CACHE_LOCK:
        return len(_GRAPH_LRU)
