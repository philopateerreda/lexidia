"""Reusable deterministic provider test double with recorded synchronous calls."""

from typing import Any

from backend.app.llm.providers.base import LLMProvider, Message


class SequenceProvider(LLMProvider):
    """Return queued outputs or exceptions and record every provider invocation."""

    name = "sequence"

    def __init__(self, outputs: list[str | Exception]) -> None:
        self.outputs = list(outputs)
        self.calls: list[dict[str, Any]] = []

    def chat(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> str:
        """Record the exact request and produce the next queued result."""
        self.calls.append(
            {
                "messages": [dict(item) for item in messages],
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "json_mode": json_mode,
            }
        )
        if not self.outputs:
            raise AssertionError("SequenceProvider received an unexpected extra call.")
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output
