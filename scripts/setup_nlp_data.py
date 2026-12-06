"""Install and verify the pinned spaCy model, WordNet, and cmudict data."""

import importlib.util

if __package__:
    from scripts._bootstrap import reexecute_in_venv
else:
    from _bootstrap import reexecute_in_venv

reexecute_in_venv()

import cmudict  # noqa: E402
import nltk  # noqa: E402
import spacy  # noqa: E402
from nltk.corpus import wordnet  # noqa: E402
from spacy.cli import download  # noqa: E402

from backend.app.core.config import get_settings  # noqa: E402


def _ensure_wordnet(resource_dir: object) -> None:
    nltk.data.path.insert(0, str(resource_dir))
    try:
        nltk.data.find("corpora/wordnet")
    except LookupError:
        downloaded = nltk.download(
            "wordnet",
            download_dir=str(resource_dir),
            quiet=True,
            raise_on_error=True,
        )
        if not downloaded:
            raise RuntimeError("NLTK did not download WordNet successfully.") from None
    if not wordnet.synsets("learning"):
        raise RuntimeError("WordNet was installed but returned no verification synsets.")


def _ensure_spacy_model(model_name: str) -> int:
    if importlib.util.find_spec(model_name) is None:
        download(model_name, False, False, None, "--no-input")
    pipeline = spacy.load(model_name)
    if pipeline.vocab.vectors_length < 1:
        raise RuntimeError(f"spaCy model {model_name} has no word vectors.")
    return pipeline.vocab.vectors_length


def main() -> int:
    """Install missing resources idempotently and verify real local lookups."""
    settings = get_settings()
    settings.ensure_data_directories()
    settings.nltk_data_dir.mkdir(parents=True, exist_ok=True)
    vector_length = _ensure_spacy_model(settings.SPACY_MODEL)
    _ensure_wordnet(settings.nltk_data_dir)
    pronunciations = cmudict.dict()
    if not pronunciations.get("learning"):
        raise RuntimeError("cmudict did not contain the verification word 'learning'.")
    print(f"spaCy: {settings.SPACY_MODEL} loaded; vectors dimension={vector_length}")
    print(f"WordNet: {len(wordnet.synsets('learning'))} synsets for 'learning'")
    print(f"cmudict: {len(pronunciations)} entries; pronunciation for 'learning' verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
