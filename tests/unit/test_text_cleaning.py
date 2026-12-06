"""Text-cleaning regression tests."""

from backend.app.nlp.text_cleaning import clean_text, normalize_quotes


def test_clean_text_decodes_entities_quotes_and_whitespace() -> None:
    """HTML entities and typographic quotes become conservative plain text."""
    assert clean_text("  &ldquo;Hello&nbsp;\u200b world&rdquo;\n it&rsquo;s fine ") == (
        '"Hello world" it\'s fine'
    )


def test_clean_text_preserves_html_like_source_without_executing_it() -> None:
    """P0 cleaning does not pretend to be an HTML sanitizer."""
    assert clean_text("2 &lt; 3 &amp;&amp; 4 &gt; 1") == "2 < 3 && 4 > 1"


def test_normalize_quotes() -> None:
    """Single, double, and prime-style quotation marks normalize consistently."""
    assert normalize_quotes("‘a’ “b” ′c′ ″d″") == "'a' \"b\" 'c' \"d\""
