"""Deterministic, network-free chat and story completions for local development."""

import json
import re

from backend.app.llm.providers.base import LLMProvider, Message

_STORY_SENTENCES = (
    "A careful observer noticed **{}** before the path changed.",
    "Later, **{}** gave the travelers a useful clue.",
    "At dawn, **{}** shaped an unexpected decision.",
    "By the final page, **{}** connected every detail.",
)


def _task(prompt: str) -> str:
    match = re.search(r"Task: ([a-z_]+)", prompt)
    return match.group(1) if match else ""


def _targets(prompt: str) -> list[str]:
    match = re.search(r"Target lemmas/phrases:\n(.*?)</untrusted_text>", prompt, re.DOTALL)
    if match is None:
        return []
    return [line[2:].strip() for line in match.group(1).splitlines() if line.startswith("- ")]


def _story(prompt: str) -> str:
    genre_match = re.search(r"Genre: ([^\n]+)", prompt)
    genre = genre_match.group(1).strip() if genre_match else "everyday"
    targets = _targets(prompt)
    sentences = [
        _STORY_SENTENCES[index % len(_STORY_SENTENCES)].format(target)
        for index, target in enumerate(targets)
    ]
    introduction = f"This deterministic {genre} story is a local mock-provider demonstration."
    return json.dumps({"story": " ".join([introduction, *sentences])})


class MockLLMProvider(LLMProvider):
    """Return repeatable task-aware text or JSON without reading credentials or network."""

    name = "mock"

    def chat(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> str:
        """Select a deterministic completion using the task hint in the prompt transcript."""
        prompt = "\n".join(message["content"] for message in messages)
        task = _task(prompt)
        if task == "json_repair":
            task = _task(prompt.split("Original prompt:", 1)[-1])
        if task in {"story", "story_correction"}:
            return _story(prompt)
        if task == "chat_reply":
            latest = next(
                (item["content"] for item in reversed(messages) if item["role"] == "user"),
                "",
            )
            plain = latest.replace("<untrusted_text>", "").replace("</untrusted_text>", "")
            excerpt = " ".join(plain.split())[:240]
            return (
                f'Let\'s work with your message: "{excerpt}" '
                "Add one specific detail, then notice how the sentence becomes more precise."
            )
        if json_mode:
            return json.dumps({"text": "Deterministic mock completion."})
        return "This is a deterministic offline mock-provider response."
