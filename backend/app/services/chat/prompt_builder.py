"""Build bounded-role chat messages from the strict base system prompt."""

from collections.abc import Sequence

from backend.app.llm.prompts import PromptRenderer
from backend.app.llm.providers.base import Message
from backend.app.models.chat import ChatMessage


def _untrusted(content: str) -> str:
    return f"<untrusted_text>\n{content}\n</untrusted_text>"


def build_chat_messages(
    history: Sequence[ChatMessage], content: str, renderer: PromptRenderer
) -> list[Message]:
    """Combine base rules, persisted roles, and a delimited new learner message."""
    messages: list[Message] = [{"role": "system", "content": renderer.render("chat_system")}]
    for item in history:
        content_text = _untrusted(item.content) if item.role == "user" else item.content
        messages.append({"role": item.role, "content": content_text})
    messages.append({"role": "user", "content": _untrusted(content)})
    return messages
