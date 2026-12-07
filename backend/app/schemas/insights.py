"""Typed schemas for synonym contrast and mental scene vocabulary insights."""

from pydantic import BaseModel, Field


class WordContrastRequest(BaseModel):
    """Validate an optional learner-chosen comparison word."""

    compare_with: str | None = Field(default=None, max_length=100)


class ContrastEntry(BaseModel):
    """Describe register, tone, collocations, and an example for one contrasted word."""

    word: str
    register_note: str
    tone: str
    collocations: list[str]
    example_sentence: str


class WordContrastResponse(BaseModel):
    """Return structured synonym/comparison analysis for a dictionary or deck lemma."""

    lemma: str
    compared_with: list[str]
    summary: str
    entries: list[ContrastEntry]


class WordSceneResponse(BaseModel):
    """Return a vivid mental scene and visualization prompts for a target word."""

    lemma: str
    scene_title: str
    scene: str
    visualization_prompts: list[str]
    anchor_sentence: str
