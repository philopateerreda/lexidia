"""Synchronous OpenAI-compatible chat-completions HTTP provider."""

from typing import Any

import httpx

from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.providers.base import LLMProvider, Message


class OpenAICompatProvider(LLMProvider):
    """Call a configured `/chat/completions` endpoint with sanitized failures."""

    name = "openai_compatible"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        key = self._settings.LLM_API_KEY
        if key is not None and key.get_secret_value():
            headers["Authorization"] = f"Bearer {key.get_secret_value()}"
        return headers

    def _payload(
        self,
        messages: list[Message],
        model: str | None,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model or self._settings.LLM_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        url = f"{self._settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
        if self._client is not None:
            return self._client.post(url, json=payload, headers=self._headers())
        with httpx.Client(timeout=self._settings.LLM_TIMEOUT_SECONDS) as client:
            return client.post(url, json=payload, headers=self._headers())

    @staticmethod
    def _content(response: httpx.Response) -> str:
        if response.status_code != 200:
            raise ExternalServiceError(
                f"The language model returned HTTP {response.status_code}. Please try again."
            )
        try:
            payload = response.json()
        except ValueError as error:
            raise ExternalServiceError("The language model returned malformed JSON.") from error
        if not isinstance(payload, dict) or not isinstance(payload.get("choices"), list):
            raise ExternalServiceError("The language model response has an invalid shape.")
        choices = payload["choices"]
        first = choices[0] if choices else None
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ExternalServiceError("The language model response has no completion text.")
        return content.strip()

    def chat(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> str:
        """Make one bounded synchronous request and map all provider failures safely."""
        payload = self._payload(messages, model, temperature, max_tokens, json_mode)
        try:
            response = self._post(payload)
        except httpx.TimeoutException as error:
            raise ExternalServiceError("The language model timed out. Please try again.") from error
        except httpx.HTTPError as error:
            raise ExternalServiceError("The language model could not be reached.") from error
        return self._content(response)
