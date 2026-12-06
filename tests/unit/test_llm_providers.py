"""Offline provider transport, error-mapping, secrecy, and mock-output tests."""

import json

import httpx
import pytest

from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.prompts import PromptRenderer
from backend.app.llm.providers.mock import MockLLMProvider
from backend.app.llm.providers.openai_compat import OpenAICompatProvider


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        LLM_BASE_URL="http://provider.test/v1",
        LLM_API_KEY="top-secret-key",
        LLM_MODEL="base-model",
        LLM_TIMEOUT_SECONDS=3,
    )


def test_openai_success_uses_sync_payload_tier_override_and_json_mode() -> None:
    """A compatible response is decoded and all frozen request options are transmitted."""
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["authorization"] = request.headers.get("authorization")
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hello"}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as http_client:
        provider = OpenAICompatProvider(_settings(), http_client)
        result = provider.chat(
            [{"role": "user", "content": "Hi"}],
            model="fast-model",
            temperature=0.2,
            max_tokens=77,
            json_mode=True,
        )
    assert result == "hello"
    assert captured["url"] == "http://provider.test/v1/chat/completions"
    assert captured["authorization"] == "Bearer top-secret-key"
    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert payload["model"] == "fast-model"
    assert payload["max_tokens"] == 77
    assert payload["response_format"] == {"type": "json_object"}


@pytest.mark.parametrize("status", [400, 401, 429, 500])
def test_openai_non_200_is_sanitized(status: int) -> None:
    """HTTP failures retain only status, never response bodies or credentials."""
    transport = httpx.MockTransport(
        lambda _request: httpx.Response(status, text="top-secret-key provider detail")
    )
    with httpx.Client(transport=transport) as http_client:
        provider = OpenAICompatProvider(_settings(), http_client)
        with pytest.raises(ExternalServiceError) as caught:
            provider.chat([{"role": "user", "content": "Hi"}])
    message = str(caught.value)
    assert str(status) in message
    assert "top-secret-key" not in message
    assert "provider detail" not in message


def test_openai_timeout_and_network_errors_are_sanitized() -> None:
    """Timeout and transport classes map to safe ExternalServiceError messages."""

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("top-secret-key", request=request)

    with httpx.Client(transport=httpx.MockTransport(timeout_handler)) as http_client:
        provider = OpenAICompatProvider(_settings(), http_client)
        with pytest.raises(ExternalServiceError, match="timed out") as caught:
            provider.chat([{"role": "user", "content": "Hi"}])
    assert "top-secret-key" not in str(caught.value)

    def network_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("top-secret-key", request=request)

    with httpx.Client(transport=httpx.MockTransport(network_handler)) as http_client:
        provider = OpenAICompatProvider(_settings(), http_client)
        with pytest.raises(ExternalServiceError, match="could not be reached") as caught:
            provider.chat([{"role": "user", "content": "Hi"}])
    assert "top-secret-key" not in str(caught.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not-json"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": 4}}]}),
        httpx.Response(200, json={"unexpected": True}),
    ],
)
def test_openai_malformed_responses_are_rejected(response: httpx.Response) -> None:
    """Invalid JSON and every missing/invalid choice shape fail without fabrication."""
    transport = httpx.MockTransport(lambda _request: response)
    with httpx.Client(transport=transport) as http_client:
        provider = OpenAICompatProvider(_settings(), http_client)
        with pytest.raises(ExternalServiceError):
            provider.chat([{"role": "user", "content": "Hi"}])


def test_mock_chat_is_deterministic_and_reflects_current_message() -> None:
    """Offline chat varies with the latest learner message but never uses a network."""
    provider = MockLLMProvider()
    messages = [
        {"role": "system", "content": "Task: chat_reply"},
        {"role": "user", "content": "<untrusted_text>I enjoy cinema.</untrusted_text>"},
    ]
    first = provider.chat(messages)
    second = provider.chat(messages)
    assert first == second
    assert "I enjoy cinema." in first


def test_mock_story_is_schema_ready_marked_and_repeatable() -> None:
    """The mock story JSON contains each requested target with literal emphasis."""
    renderer = PromptRenderer()
    prompt = renderer.render(
        "story", genre="mystery", words=[{"lemma": "apple"}, {"lemma": "take off"}]
    )
    provider = MockLLMProvider()
    messages = [{"role": "user", "content": f"Task: story\n{prompt}"}]
    first = provider.chat(messages, json_mode=True)
    assert first == provider.chat(messages, json_mode=True)
    story = json.loads(first)["story"]
    assert "mystery" in story
    assert "**apple**" in story
    assert "**take off**" in story
