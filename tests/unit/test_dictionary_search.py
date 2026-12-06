"""FTS5 external-content trigger and prefix ranking integration tests."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.models.dictionary import DictionaryEntry
from backend.app.services.dictionary.search import search_dictionary


def test_fts_insert_update_delete_stay_synchronized(db_session: Session) -> None:
    """ORM inserts, updates, and deletes immediately change FTS5 matches."""
    entry = DictionaryEntry(
        headword="Photon", headword_lower="photon", definition="a particle of light", source="test"
    )
    db_session.add(entry)
    db_session.commit()
    match = "SELECT rowid FROM dictionary_fts WHERE dictionary_fts MATCH :query"
    assert db_session.execute(text(match), {"query": "pho*"}).scalar_one() == entry.id
    entry.headword = "Photon wave"
    db_session.commit()
    assert db_session.execute(text(match), {"query": "wave*"}).scalar_one() == entry.id
    db_session.delete(entry)
    db_session.commit()
    assert db_session.execute(text(match), {"query": "wave*"}).first() is None


def test_search_ranks_headword_prefix_and_json_metadata(db_session: Session) -> None:
    """Prefix matches use ORM JSON decoding and return ranked real metadata."""
    db_session.add_all(
        [
            DictionaryEntry(
                headword="running",
                headword_lower="running",
                definition="moving quickly",
                source="test",
                zipf_score=4.0,
            ),
            DictionaryEntry(
                headword="run",
                headword_lower="run",
                definition="to move quickly",
                source="test",
                zipf_score=5.0,
                collocations=["run fast"],
            ),
        ]
    )
    db_session.commit()
    response = search_dictionary(db_session, "ru")
    assert response.results[0].headword == "run"
    assert response.results[0].collocations == ["run fast"]
    assert {item.headword for item in response.results} == {"run", "running"}
