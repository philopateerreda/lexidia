"""Typed schemas for vector-backed lexical association graphs."""

from typing import Literal

from pydantic import BaseModel, Field

WordMapEdgeType = Literal[
    "synonym",
    "antonym",
    "hypernym",
    "hyponym",
    "cooccurrence",
    "vector",
]


class WordMapNode(BaseModel):
    """Represent one word node annotated with live learner deck and mastery status."""

    id: str
    label: str
    in_deck: bool
    status: str | None = None
    mastery: float = Field(default=0.0, ge=0.0, le=1.0)


class WordMapEdge(BaseModel):
    """Represent one weighted semantic, co-occurrence, or vector similarity edge."""

    source: str
    target: str
    type: WordMapEdgeType
    strength: float = Field(ge=0.0, le=1.0)


class WordMapResponse(BaseModel):
    """Return bounded graph nodes, typed edges, and center metadata."""

    center: str
    depth: int
    max_nodes: int
    nodes: list[WordMapNode]
    edges: list[WordMapEdge]
