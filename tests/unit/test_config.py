"""Settings validation and default-tier tests."""

from backend.app.core.config import Settings


def test_model_tiers_default_to_primary() -> None:
    """Both optional tiers inherit LLM_MODEL when omitted."""
    settings = Settings(_env_file=None, LLM_MODEL="local-model", LLM_API_KEY="secret")
    assert settings.LLM_FAST_MODEL == "local-model"
    assert settings.LLM_SMART_MODEL == "local-model"
    assert settings.LLM_API_KEY is not None
    assert settings.LLM_API_KEY.get_secret_value() == "secret"
    assert "secret" not in repr(settings)


def test_explicit_model_tiers_are_preserved() -> None:
    """Explicit fast and smart model names remain independent."""
    settings = Settings(
        _env_file=None,
        LLM_MODEL="base",
        LLM_FAST_MODEL="fast",
        LLM_SMART_MODEL="smart",
    )
    assert (settings.LLM_FAST_MODEL, settings.LLM_SMART_MODEL) == ("fast", "smart")


def test_local_network_defaults() -> None:
    """P0 defaults to a loopback host, mock provider, and medium spaCy model."""
    settings = Settings(_env_file=None)
    assert settings.HOST == "127.0.0.1"
    assert settings.LLM_PROVIDER == "mock"
    assert settings.SPACY_MODEL == "en_core_web_md"
    assert settings.MAX_UPLOAD_MB == 5
