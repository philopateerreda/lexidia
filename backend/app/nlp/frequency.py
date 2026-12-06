"""Small word-frequency adapter used by text analysis."""

from wordfreq import zipf_frequency as wordfreq_zipf_frequency

from backend.app.core.constants import FREQUENCY_LANGUAGE


def zipf_frequency(word: str, language: str = FREQUENCY_LANGUAGE) -> float:
    """Return a word's Zipf frequency, or zero for an empty surface form."""
    normalized = word.strip().lower()
    if not normalized:
        return 0.0
    return float(wordfreq_zipf_frequency(normalized, language))
