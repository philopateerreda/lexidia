"""Unit tests for placeholder SVG escaping, OpenAI-compat provider, and cache paths."""

import base64
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

import backend.app.core.database as database
from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError, NotFoundError
from backend.app.models.image import WordImage
from backend.app.services.images.providers import (
    OpenAICompatImageProvider,
    PlaceholderImageProvider,
    create_image_provider,
)
from backend.app.services.images.service import default_image_prompt, read_cached_image
from scripts.migrate import upgrade


def test_placeholder_svg_escapes_untrusted_text() -> None:
    """Placeholder SVG provider escapes XML characters cleanly."""
    provider = PlaceholderImageProvider()
    result = provider.generate('A <script>alert("xss")</script> & rain scene', lemma="<vivid>")
    text = result.content.decode("utf-8")
    assert result.content_type == "image/svg+xml"
    assert result.extension == "svg"
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "&lt;vivid&gt;" in text
    assert "&amp;" in text


def test_default_image_prompt_bounds_length() -> None:
    """Default prompt combines word and definition safely within 600 chars."""
    long_def = "word " * 200
    prompt = default_image_prompt("resilient", long_def)
    assert "resilient" in prompt
    assert len(prompt) <= 600
    assert "vivid" in default_image_prompt("vivid", None)


def test_openai_compat_image_provider_decodes_base64_and_sanitizes_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenAI-compat provider decodes b64_json and never exposes API keys on errors."""
    raw_png = b"\x89PNG\r\n\x1a\nfake-png-bytes"
    encoded = base64.b64encode(raw_png).decode("ascii")

    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer secret-key-123"
        return httpx.Response(200, json={"data": [{"b64_json": encoded}]})

    original_client = httpx.Client

    def mock_client_factory(*args: object, **kwargs: object) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(ok_handler)  # type: ignore[assignment]
        return original_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "Client", mock_client_factory)
    provider = OpenAICompatImageProvider(
        base_url="https://images.example.test/v1/",
        api_key="secret-key-123",
        model="gpt-image-1",
    )
    generated = provider.generate("A bright lantern")
    assert generated.content == raw_png
    assert generated.content_type == "image/png"

    def err_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="bad gateway for secret-key-123")

    def err_client_factory(*args: object, **kwargs: object) -> httpx.Client:
        kwargs["transport"] = httpx.MockTransport(err_handler)  # type: ignore[assignment]
        return original_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "Client", err_client_factory)
    with pytest.raises(ExternalServiceError) as exc_info:
        provider.generate("A bright lantern")
    assert "secret-key-123" not in str(exc_info.value)
    assert "502" in str(exc_info.value)


def test_create_image_provider_and_safe_cache_read(tmp_path: Path) -> None:
    """Cache reader strips directories and rejects missing files cleanly."""
    settings = Settings(
        ENV="test",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'img.db').as_posix()}",
        DATA_DIR=tmp_path / "data",
        NLP_LAZY_LOAD=True,
    )
    upgrade(settings.DATABASE_URL)
    database.configure_database(settings.DATABASE_URL)
    try:
        assert isinstance(create_image_provider(settings), PlaceholderImageProvider)
        with pytest.raises(ExternalServiceError):
            create_image_provider(settings.model_copy(update={"IMAGE_PROVIDER": "unknown"}))
        secret = tmp_path / "secret.txt"
        secret.write_text("do-not-read", encoding="utf-8")
        with Session(database.engine) as session:
            row = WordImage(
                lemma="lantern",
                prompt="A glowing lantern",
                prompt_hash="a" * 64,
                provider="placeholder",
                filename="../../secret.txt",
                content_type="text/plain",
            )
            session.add(row)
            session.commit()
            with pytest.raises(NotFoundError):
                read_cached_image(session, settings, row.id)
    finally:
        database.engine.dispose()
