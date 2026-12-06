"""Frozen synchronous interface implemented by every language-model provider."""

from abc import ABC, abstractmethod

Message = dict[str, str]


class LLMProvider(ABC):
    """Define the provider contract shared by real and deterministic offline LLMs."""

    name = "llm"

    @abstractmethod
    def chat(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> str:
        """Return one completion for chat messages without performing retries."""
        raise NotImplementedError
