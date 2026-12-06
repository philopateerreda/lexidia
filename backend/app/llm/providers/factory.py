"""Construct the configured synchronous language-model provider."""

from backend.app.core.config import Settings
from backend.app.llm.providers.base import LLMProvider
from backend.app.llm.providers.mock import MockLLMProvider
from backend.app.llm.providers.openai_compat import OpenAICompatProvider


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Select mock or OpenAI-compatible operation without implicit network fallback."""
    provider = settings.LLM_PROVIDER.strip().lower()
    if provider == "mock":
        return MockLLMProvider()
    if provider in {"openai", "openai_compatible"}:
        return OpenAICompatProvider(settings)
    raise ValueError("LLM_PROVIDER must be 'mock' or 'openai_compatible'.")
