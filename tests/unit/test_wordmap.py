"""Unit tests for P4b normalized float32 vector cache, WordNet links, and LRU cache."""

from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.models.word import UserWord
from backend.app.services.dictionary.storage import (
    DictionaryRecord,
    rebuild_fts,
    write_dictionary_records,
)
from backend.app.services.wordmap.relations import wordnet_relations
from backend.app.services.wordmap.service import (
    build_wordmap,
    clear_wordmap_cache,
    wordmap_cache_size,
)
from backend.app.services.wordmap.vectors import (
    clear_vector_cache,
    load_or_build_vector_index,
    top_vector_neighbors,
)
from scripts.migrate import upgrade


def test_vector_matrix_cache_normalization_and_dot_product(tmp_path: Path) -> None:
    """Normalized float32 matrix persists to word_vectors.npz and serves dot-product search."""
    settings = Settings(
        ENV="test",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'wm.db').as_posix()}",
        DATA_DIR=tmp_path / "data",
        NLP_LAZY_LOAD=False,
    )
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    clear_vector_cache()
    try:
        with Session(database.engine) as session:
            write_dictionary_records(
                session,
                [
                    DictionaryRecord(
                        headword=word,
                        definition=f"Meaning of {word}",
                        source="unit",
                        zipf_score=5.0,
                    )
                    for word in ("happy", "joyful", "cheerful", "ocean", "harbor")
                ],
            )
            rebuild_fts(session)
            index = load_or_build_vector_index(session, settings.DATA_DIR)
            assert (settings.DATA_DIR / "cache" / "word_vectors.npz").is_file()
            assert index.matrix.dtype == np.float32
            norms = np.linalg.norm(index.matrix, axis=1)
            assert np.allclose(norms, 1.0, atol=1e-4)

            clear_vector_cache()
            reloaded = load_or_build_vector_index(session, settings.DATA_DIR)
            assert reloaded.words == index.words
            neighbors = top_vector_neighbors(reloaded, "happy", limit=3)
            assert neighbors
            assert any(word in {"joyful", "cheerful"} for word, _score in neighbors)
    finally:
        clear_vector_cache()
        database.engine.dispose()


def test_wordnet_and_lru_graph_cache(tmp_path: Path) -> None:
    """WordNet extracts typed edges and LRU caches topology while hydrating deck updates."""
    relations = wordnet_relations("happy")
    assert any(rel == "synonym" for _target, rel, _strength in relations)

    settings = Settings(
        ENV="test",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'lru.db').as_posix()}",
        DATA_DIR=tmp_path / "data",
        NLP_LAZY_LOAD=False,
    )
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    clear_wordmap_cache()
    clear_vector_cache()
    try:
        from backend.app.services.system.bootstrap import ensure_default_user

        with Session(database.engine) as session:
            ensure_default_user(session)
            first = build_wordmap(session, settings.DATA_DIR, "happy", depth=1, max_nodes=12)
            assert wordmap_cache_size() == 1
            assert len(first.nodes) <= 12
            session.add(UserWord(user_id=1, lemma="happy", status="learning", mastery_weight=0.75))
            session.commit()
            second = build_wordmap(session, settings.DATA_DIR, "happy", depth=1, max_nodes=12)
            assert wordmap_cache_size() == 1
            center_node = next(node for node in second.nodes if node.id == "happy")
            assert center_node.in_deck is True
            assert center_node.mastery == 0.75
    finally:
        clear_wordmap_cache()
        clear_vector_cache()
        database.engine.dispose()
