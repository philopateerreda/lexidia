"""Compose base rules, character persona, learner CEFR, targets, and media context."""

from collections.abc import Sequence
from typing import Any

from backend.app.llm.prompts import PromptRenderer
from backend.app.llm.providers.base import Message
from backend.app.models.character import Character
from backend.app.models.chat import ChatMessage
from backend.app.models.media import MediaSource


def _untrusted(content: str) -> str:
    return f"<untrusted_text>\n{content}\n</untrusted_text>"


def _character_vars(character: Character | None) -> dict[str, Any] | None:
    if character is None:
        return None
    profile = character.profile or {}
    return {
        "name": character.name,
        "role": profile.get("role", ""),
        "personality": profile.get("personality", ""),
        "speaking_style": profile.get("speaking_style", ""),
        "correction_style": profile.get("correction_style", "balanced"),
    }


def _media_vars(media: MediaSource | None) -> dict[str, Any] | None:
    if media is None:
        return None
    summary = media.summary or {}
    return {
        "title": media.title,
        "kind": media.kind,
        "synopsis": summary.get("synopsis", ""),
        "themes": summary.get("themes", []),
        "words": [word.lemma for word in media.words[:12]],
    }


def build_chat_messages(
    history: Sequence[ChatMessage],
    content: str,
    renderer: PromptRenderer,
    *,
    character: Character | None = None,
    user_cefr: str | None = None,
    target_words: Sequence[str] = (),
    media_source: MediaSource | None = None,
) -> list[Message]:
    """Combine base rules, persona/learner/media context, history, and untrusted input."""
    system_prompt = renderer.render(
        "chat_system",
        character=_character_vars(character),
        user_cefr=user_cefr,
        target_words=list(target_words),
        media_context=_media_vars(media_source),
    )
    messages: list[Message] = [{"role": "system", "content": system_prompt}]
    for item in history:
        content_text = _untrusted(item.content) if item.role == "user" else item.content
        messages.append({"role": item.role, "content": content_text})
    messages.append({"role": "user", "content": _untrusted(content)})
    return messages
