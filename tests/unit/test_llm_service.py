"""Strict prompt rendering, model tiers, history caps, and JSON repair tests."""

from pathlib import Path

import pytest
from jinja2.exceptions import UndefinedError
from pydantic import BaseModel

from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError
from backend.app.llm.prompts import PromptRenderer
from backend.app.llm.providers.mock import MockLLMProvider
from backend.app.llm.service import LLMService
from backend.app.services.story.service import StoryCompletion
from tests.llm_fakes import SequenceProvider


class SampleOutput(BaseModel):
    """Exercise generic structured output independently of story-specific behavior."""

    text: str
    count: int = 1


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "LLM_MODEL": "base",
        "LLM_FAST_MODEL": "fast",
        "LLM_SMART_MODEL": "smart",
        "LLM_MAX_TOKENS": 321,
        "CHAT_HISTORY_MESSAGES": 4,
    }
    values.update(overrides)
    return Settings(**values)


def _variables() -> dict[str, object]:
    return {
        "genre": "mystery",
        "words": [{"lemma": "apple"}, {"lemma": "take off"}],
        "missing": ["apple"],
        "original_story": "An untrusted original story.",
        "task": "story",
        "original_prompt": "Task: story\nuntrusted prompt",
        "invalid_output": "{broken",
        "validation_error": "invalid JSON",
        "expected_schema": '{"type":"object"}',
        "candidates": [
            {
                "lemma": "resilient",
                "pos": "adjective",
                "definition": "able to recover",
                "is_target": True,
            }
        ],
        "recent_context": "user: Tell me about your week.",
        "lemma": "resilient",
        "definition": "Able to recover quickly.",
        "collocations": ["resilient spirit"],
        "synonyms": ["tough", "adaptable"],
        "compare_with": "tough",
        "pos": "adjective",
        "example_sentence": "She stayed resilient during the storm.",
        "title": "Storm Harbor",
        "kind": "film",
        "excerpt": "We need to recalibrate the instruments before the storm arrives.",
        "character": {
            "name": "Maya",
            "role": "Tutor",
            "personality": "Warm",
            "speaking_style": "Clear",
            "correction_style": "gentle",
        },
        "user_cefr": "B1",
        "target_words": ["resilient"],
        "media_context": {
            "title": "Storm Harbor",
            "kind": "film",
            "synopsis": "A storm tests a crew.",
            "themes": ["teamwork"],
            "words": ["recalibrate"],
        },
        "learner_message": "I depend of my friends for honest feedback.",
        "categories": "preposition, article, verb_tense",
        "category": "preposition",
        "original_span": "depend of",
        "correction": "depend on",
        "source_sentence": "I depend of my friends.",
        "expected_correction": "depend on",
        "learner_answer": "depend on",
    }


def test_every_prompt_template_renders_with_sample_inputs() -> None:
    """Every package template has its required header and renders under StrictUndefined."""
    directory = Path(__file__).resolve().parents[2] / "backend" / "app" / "llm" / "prompts"
    paths = sorted(directory.glob("*.j2"))
    assert {path.stem for path in paths} == {
        "chat_system",
        "story",
        "story_correction",
        "json_repair",
        "suggest_words",
        "word_contrast",
        "word_scene",
        "media_summary",
        "fault_analysis",
        "fault_drill_choices",
        "fault_judge",
    }
    renderer = PromptRenderer()
    for path in paths:
        source = path.read_text(encoding="utf-8")
        assert source.startswith("{#")
        assert "Purpose:" in source and "Inputs:" in source and "Expected output:" in source
        rendered = renderer.render(path.stem, **_variables())
        assert rendered.strip()
        assert "{%" not in rendered and "{{" not in rendered
    assert "<untrusted_text>" in renderer.render("story", **_variables())


def test_prompt_renderer_rejects_missing_variables_and_bad_task_names() -> None:
    """Missing sample values and path-like task identifiers fail before provider calls."""
    renderer = PromptRenderer()
    with pytest.raises(UndefinedError):
        renderer.render("story", genre="mystery")
    with pytest.raises(ValueError, match="identifiers"):
        renderer.render("../secret")


def test_complete_text_uses_fast_model_configured_tokens_and_cap() -> None:
    """Fast completion preserves the system prompt and only the latest capped history."""
    provider = SequenceProvider(["reply"])
    service = LLMService(provider, _settings())
    messages = [{"role": "system", "content": "Task: chat_reply"}]
    messages += [
        {"role": "user" if index % 2 else "assistant", "content": str(index)} for index in range(6)
    ]
    assert service.complete_text("chat_reply", messages=messages) == "reply"
    call = provider.calls[0]
    assert call["model"] == "fast"
    assert call["max_tokens"] == 321
    assert len(call["messages"]) == 4
    assert call["messages"][0]["role"] == "system"
    assert call["messages"][-1]["content"] == "5"


def test_complete_json_uses_smart_model_and_validates() -> None:
    """Structured output selects smart tier and returns a populated Pydantic object."""
    provider = SequenceProvider(['{"text":"valid","count":3}'])
    service = LLMService(provider, _settings())
    result = service.complete_json(
        "story", SampleOutput, genre="mystery", words=[{"lemma": "apple"}]
    )
    assert result == SampleOutput(text="valid", count=3)
    assert provider.calls[0]["model"] == "smart"
    assert provider.calls[0]["json_mode"] is True


def test_malformed_json_gets_exactly_one_contextual_repair() -> None:
    """The first malformed response triggers one repair carrying prompt/schema/error context."""
    provider = SequenceProvider(["not-json", '{"text":"fixed","count":2}'])
    service = LLMService(provider, _settings())
    result = service.complete_json(
        "story", SampleOutput, genre="mystery", words=[{"lemma": "apple"}]
    )
    assert result.text == "fixed"
    assert len(provider.calls) == 2
    repair = provider.calls[1]["messages"][0]["content"]
    assert "Task: json_repair" in repair
    assert "Original prompt:" in repair and "not-json" in repair
    assert "Expected JSON schema:" in repair


def test_schema_invalid_json_also_gets_one_repair() -> None:
    """Syntactically valid JSON with wrong fields follows the same one-repair policy."""
    provider = SequenceProvider(['{"wrong":true}', '{"text":"valid"}'])
    service = LLMService(provider, _settings())
    result = service.complete_json(
        "story", SampleOutput, genre="mystery", words=[{"lemma": "apple"}]
    )
    assert result == SampleOutput(text="valid")
    assert len(provider.calls) == 2


def test_second_invalid_json_raises_after_exactly_two_calls() -> None:
    """A failed repair never creates a fallback object or a third provider request."""
    provider = SequenceProvider(["bad", "still-bad", "unused"])
    service = LLMService(provider, _settings())
    with pytest.raises(ExternalServiceError, match="after one repair"):
        service.complete_json("story", SampleOutput, genre="mystery", words=[{"lemma": "apple"}])
    assert len(provider.calls) == 2
    assert provider.outputs == ["unused"]


def test_provider_failure_is_not_misclassified_as_repairable_json() -> None:
    """Transport/domain failures propagate immediately without an additional repair call."""
    provider = SequenceProvider([ExternalServiceError("Provider unavailable.")])
    service = LLMService(provider, _settings())
    with pytest.raises(ExternalServiceError, match="unavailable"):
        service.complete_json("story", SampleOutput, genre="mystery", words=[{"lemma": "apple"}])
    assert len(provider.calls) == 1


def test_invalid_tier_and_empty_text_fail_cleanly() -> None:
    """Unsupported tiers and empty completions do not return invented content."""
    provider = SequenceProvider([""])
    service = LLMService(provider, _settings())
    with pytest.raises(ValueError, match="tier"):
        service.complete_text("chat_reply", tier="medium", messages=[])
    assert not provider.calls
    with pytest.raises(ExternalServiceError, match="empty"):
        service.complete_text("chat_reply", messages=[])


def test_mock_story_passes_real_story_completion_schema() -> None:
    """The standard mock exercises the complete smart-tier structured story path offline."""
    service = LLMService(MockLLMProvider(), _settings())
    result = service.complete_json(
        "story", StoryCompletion, genre="fantasy", words=[{"lemma": "dragon"}]
    )
    assert "**dragon**" in result.story
