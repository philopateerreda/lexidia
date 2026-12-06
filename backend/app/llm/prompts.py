"""Strict Jinja2 rendering for versioned plain-text LLM task templates."""

import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from jinja2.exceptions import TemplateNotFound


class PromptRenderer:
    """Render package-local prompts and fail immediately on missing variables."""

    def __init__(self, directory: Path | None = None) -> None:
        prompt_directory = directory or Path(__file__).resolve().parent / "prompts"
        self._environment = Environment(
            loader=FileSystemLoader(str(prompt_directory)),
            undefined=StrictUndefined,
            autoescape=False,
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render(self, task: str, /, **variables: Any) -> str:
        """Render one safe task identifier with the supplied complete variable set."""
        if re.fullmatch(r"[a-z][a-z0-9_]*", task) is None:
            raise ValueError("Prompt task identifiers must be lowercase snake case.")
        try:
            template = self._environment.get_template(f"{task}.j2")
        except TemplateNotFound as error:
            raise ValueError(f"Unknown prompt task: {task}.") from error
        return template.render(**variables)
