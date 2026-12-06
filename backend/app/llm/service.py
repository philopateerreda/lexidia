"""Tiered text completion and one-repair structured JSON orchestration."""

import json
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.prompts import PromptRenderer
from backend.app.llm.providers.base import LLMProvider, Message

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class LLMService:
    """Apply prompt, model-tier, history, token, validation, and repair policies."""

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings,
        renderer: PromptRenderer | None = None,
    ) -> None:
        self.provider = provider
        self.provider_name = provider.name
        self.settings = settings
        self.renderer = renderer or PromptRenderer()

    def model_for(self, tier: str) -> str:
        """Resolve fast/smart tiers, which Settings defaults to the primary model."""
        if tier == "fast":
            return str(self.settings.LLM_FAST_MODEL)
        if tier == "smart":
            return str(self.settings.LLM_SMART_MODEL)
        raise ValueError("LLM tier must be 'fast' or 'smart'.")

    def _cap_history(self, messages: list[Message]) -> list[Message]:
        limit = self.settings.CHAT_HISTORY_MESSAGES
        if len(messages) <= limit:
            return list(messages)
        if messages and messages[0].get("role") == "system":
            return [messages[0], *messages[-(limit - 1) :]]
        return messages[-limit:]

    def _messages(self, task: str, variables: dict[str, Any]) -> list[Message]:
        supplied = variables.pop("messages", None)
        if supplied is not None:
            return self._cap_history([dict(message) for message in supplied])
        prompt = self.renderer.render(task, **variables)
        return [{"role": "user", "content": f"Task: {task}\n{prompt}"}]

    def complete_text(self, task: str, tier: str = "fast", **variables: Any) -> str:
        """Complete rendered text or supplied chat history using the selected model tier."""
        messages = self._messages(task, variables)
        content = self.provider.chat(
            messages,
            model=self.model_for(tier),
            max_tokens=self.settings.LLM_MAX_TOKENS,
            json_mode=False,
        )
        if not content.strip():
            raise ExternalServiceError("The language model returned an empty completion.")
        return content.strip()

    @staticmethod
    def _parse(content: str, schema: type[SchemaT]) -> SchemaT:
        return schema.model_validate(json.loads(content.strip()))

    @staticmethod
    def _transcript(messages: list[Message]) -> str:
        return "\n".join(f"{item['role']}: {item['content']}" for item in messages)

    def _repair_messages(
        self,
        task: str,
        messages: list[Message],
        content: str,
        error: ValueError,
        schema: type[BaseModel],
    ) -> list[Message]:
        prompt = self.renderer.render(
            "json_repair",
            task=task,
            original_prompt=self._transcript(messages),
            invalid_output=content,
            validation_error=str(error)[:1200],
            expected_schema=json.dumps(schema.model_json_schema(), sort_keys=True),
        )
        return [{"role": "user", "content": f"Task: json_repair\n{prompt}"}]

    def complete_json(
        self, task: str, schema: type[SchemaT], tier: str = "smart", **variables: Any
    ) -> SchemaT:
        """Validate JSON and issue exactly one repair request after malformed output."""
        messages = self._messages(task, variables)
        model = self.model_for(tier)
        content = self.provider.chat(
            messages,
            model=model,
            max_tokens=self.settings.LLM_MAX_TOKENS,
            json_mode=True,
        )
        try:
            return self._parse(content, schema)
        except (ValueError, ValidationError) as error:
            repair = self._repair_messages(task, messages, content, error, schema)
        repaired = self.provider.chat(
            repair,
            model=model,
            max_tokens=self.settings.LLM_MAX_TOKENS,
            json_mode=True,
        )
        try:
            return self._parse(repaired, schema)
        except (ValueError, ValidationError) as error:
            raise ExternalServiceError(
                "The language model did not return valid structured output after one repair."
            ) from error
