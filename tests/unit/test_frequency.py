"""Real wordfreq adapter tests."""

from wordfreq import zipf_frequency as reference_frequency

from backend.app.nlp.frequency import zipf_frequency


def test_frequency_matches_wordfreq_after_normalization() -> None:
    """The wrapper lowercases and trims before calling the real library."""
    assert zipf_frequency(" Learning ") == reference_frequency("learning", "en")
    assert zipf_frequency("learning") > 0


def test_empty_frequency_is_zero() -> None:
    """Blank input has a defined zero-frequency result."""
    assert zipf_frequency(" \n") == 0.0
