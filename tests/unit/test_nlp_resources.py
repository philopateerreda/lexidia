"""Verify locally installed WordNet and cmudict resources without network access."""

from pathlib import Path

import cmudict
import nltk
from nltk.corpus import wordnet


def test_wordnet_and_cmudict_are_usable() -> None:
    """The setup script's repository-local WordNet and packaged cmudict answer lookups."""
    resource_dir = Path(__file__).resolve().parents[2] / "data" / "cache" / "nltk_data"
    nltk.data.path.insert(0, str(resource_dir))
    assert resource_dir.is_dir()
    assert wordnet.synsets("learning")
    dictionary = cmudict.dict()
    assert dictionary["learning"]
    assert len(dictionary) > 100_000
