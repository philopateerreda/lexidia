"""Generate marked deck-word stories with one target-correction retry."""

from pydantic import BaseModel, Field
from spacy.language import Language
from sqlalchemy.orm import Session

from backend.app.core.constants import DEFAULT_USER_ID
from backend.app.llm.service import LLMService
from backend.app.schemas.story import StoryRequest, StoryResponse
from backend.app.services.story.selection import select_story_words
from backend.app.services.story.validation import validate_story_targets
from backend.app.services.words.serializers import word_response


class StoryCompletion(BaseModel):
    """Validate the sole structured output field requested from story prompts."""

    story: str = Field(min_length=1, max_length=30000)


def generate_story(
    session: Session,
    payload: StoryRequest,
    llm_service: LLMService,
    user_id: int = DEFAULT_USER_ID,
    nlp: Language | None = None,
) -> StoryResponse:
    """Generate once, correct missing targets once, and report measured final matches."""
    words = select_story_words(session, user_id, payload.word_count, payload.word_ids)
    targets = [word.lemma for word in words]
    prompt_words = [{"lemma": lemma} for lemma in targets]
    completion = llm_service.complete_json(
        "story", StoryCompletion, genre=payload.genre, words=prompt_words
    )
    story = completion.story.strip()
    found, missing = validate_story_targets(story, targets, nlp)
    attempts = 1
    if missing:
        attempts = 2
        corrected = llm_service.complete_json(
            "story_correction",
            StoryCompletion,
            genre=payload.genre,
            words=prompt_words,
            missing=missing,
            original_story=story,
        )
        story = corrected.story.strip()
        found, missing = validate_story_targets(story, targets, nlp)
    return StoryResponse(
        story=story,
        genre=payload.genre,
        words=[word_response(word) for word in words],
        found=found,
        missing=missing,
        attempts=attempts,
    )
