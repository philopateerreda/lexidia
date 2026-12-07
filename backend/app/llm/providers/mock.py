"""Deterministic, network-free completions across chat, stories, and P2b insights."""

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


def _suggestions(prompt: str) -> str:
    block = re.search(r"Candidates:\n(.*?)\n\nRecent conversation:", prompt, re.DOTALL)
    items: list[dict[str, str]] = []
    if block:
        for line in block.group(1).splitlines():
            match = re.match(r"-\s+([^(]+?)\s+\(", line)
            if not match:
                continue
            lemma = match.group(1).strip()
            items.append(
                {
                    "lemma": lemma,
                    "hint": f"Use '{lemma}' to add specific detail to your reply.",
                }
            )
            if len(items) >= 5:
                break
    return json.dumps({"suggestions": items})


def _extract_field(prompt: str, name: str, default: str = "") -> str:
    match = re.search(rf"{re.escape(name)}:\s*([^\n]+)", prompt)
    return match.group(1).strip() if match else default


def _contrast(prompt: str) -> str:
    lemma = _extract_field(prompt, "Target lemma", "word")
    compare_with = _extract_field(prompt, "Compare with", "")
    synonyms_raw = _extract_field(prompt, "Candidate synonyms", "")
    alternatives = [
        item.strip()
        for item in [compare_with, *synonyms_raw.split(",")]
        if item.strip() and item.strip() not in {"Automatic close synonyms", "None found"}
    ]
    words = [lemma, *dict.fromkeys(word for word in alternatives if word.lower() != lemma.lower())]
    if len(words) == 1:
        words.append("alternative")
    entries = [
        {
            "word": word,
            "register_note": "Neutral to conversational" if idx == 0 else "Slightly more formal",
            "tone": "Direct and clear" if idx == 0 else "Nuanced emphasis",
            "collocations": [f"{word} clearly", f"practical {word}"],
            "example_sentence": f"In everyday conversation, '{word}' fits this context naturally.",
        }
        for idx, word in enumerate(words[:3])
    ]
    return json.dumps(
        {
            "summary": (
                f"'{lemma}' differs subtly in tone and typical collocations from its neighbors."
            ),
            "entries": entries,
        }
    )


def _scene(prompt: str) -> str:
    lemma = _extract_field(prompt, "Lemma", "word")
    return json.dumps(
        {
            "scene_title": f"Quiet Focus: {lemma.title()}",
            "scene": (
                f"Picture a sunlit corner table with rain tapping on the glass. Someone uses "
                f"'{lemma}' aloud while sketching an example in a notebook, tying the sound "
                "and meaning to the warm coffee cup nearby."
            ),
            "visualization_prompts": [
                f"See the word '{lemma}' written boldly across the open page.",
                "Hear the rhythm of the sentence spoken calmly in the room.",
                "Notice one physical detail around you that anchors the meaning.",
            ],
            "anchor_sentence": f"Hearing '{lemma}' in a real scene helps recall come effortlessly.",
        }
    )


def _media_summary(prompt: str) -> str:
    title = _extract_field(prompt, "Title", "Imported Story")
    kind = _extract_field(prompt, "Kind", "film")
    return json.dumps(
        {
            "synopsis": (
                f"'{title}' ({kind}) follows characters confronting pressure, cooperation, "
                "and turning points across key dialogue scenes."
            ),
            "themes": ["resilience", "communication", "decision-making"],
            "tone": "reflective and dramatic",
            "key_characters": ["Main Speaker", "Companion"],
        }
    )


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
        if task == "suggest_words":
            return _suggestions(prompt)
        if task == "word_contrast":
            return _contrast(prompt)
        if task == "word_scene":
            return _scene(prompt)
        if task == "media_summary":
            return _media_summary(prompt)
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
