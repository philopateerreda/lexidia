"""Pluggable placeholder SVG and OpenAI-compatible image providers."""

import base64
import textwrap
from abc import ABC, abstractmethod
from dataclasses import dataclass
from xml.sax.saxutils import escape

import httpx

from backend.app.core.config import Settings
from backend.app.core.errors import ExternalServiceError


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    """Hold raw image bytes, MIME content type, file extension, and provider name."""

    content: bytes
    content_type: str
    extension: str
    provider: str


class ImageProvider(ABC):
    """Define synchronous image generation for vocabulary memory aids."""

    name: str

    @abstractmethod
    def generate(self, prompt: str, lemma: str = "") -> GeneratedImage:
        """Return image bytes for one vocabulary illustration prompt."""


class PlaceholderImageProvider(ImageProvider):
    """Render an offline, XML-escaped SVG card when no AI image backend is configured."""

    name = "placeholder"

    def generate(self, prompt: str, lemma: str = "") -> GeneratedImage:
        """Build a styled vector placeholder SVG safely escaping word and prompt text."""
        title = escape((lemma or "Vocabulary card").strip()[:48])
        lines = textwrap.wrap(prompt.strip(), width=46)[:3] or ["Visual memory cue"]
        line_nodes = "".join(
            f'<text x="48" y="{204 + idx * 24}" fill="#4b5563" font-size="16" '
            f'font-family="Segoe UI, Arial, sans-serif">{escape(line)}</text>'
            for idx, line in enumerate(lines)
        )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" '
            'viewBox="0 0 640 360" role="img" aria-label="Vocabulary illustration placeholder">'
            "<defs>"
            '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#f3f4ff"/><stop offset="100%" stop-color="#eef7f2"/>'
            "</linearGradient>"
            "</defs>"
            '<rect width="640" height="360" rx="20" fill="url(#bg)"/>'
            '<circle cx="545" cy="90" r="76" fill="#4f46e5" fill-opacity="0.10"/>'
            '<circle cx="515" cy="128" r="44" fill="#10b981" fill-opacity="0.14"/>'
            '<rect x="48" y="42" width="176" height="28" rx="14" '
            'fill="#4f46e5" fill-opacity="0.12"/>'
            '<text x="64" y="61" fill="#4338ca" font-size="13" font-weight="600" '
            'font-family="Segoe UI, Arial, sans-serif">OFFLINE VISUAL CUE</text>'
            '<text x="48" y="142" fill="#111827" font-size="38" font-weight="700" '
            f'font-family="Georgia, serif">{title}</text>'
            f"{line_nodes}"
            '<text x="48" y="314" fill="#6b7280" font-size="13" '
            'font-family="Segoe UI, Arial, sans-serif">'
            "Placeholder provider active · Edit prompt or configure IMAGE_PROVIDER for AI art"
            "</text></svg>"
        )
        return GeneratedImage(
            content=svg.encode("utf-8"),
            content_type="image/svg+xml",
            extension="svg",
            provider=self.name,
        )


class OpenAICompatImageProvider(ImageProvider):
    """Call an OpenAI-compatible `/images/generations` endpoint synchronously."""

    name = "openai_compat"

    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        model: str = "",
        timeout_seconds: float = 60.0,
    ) -> None:
        self._base_url = base_url.strip().rstrip("/")
        self._api_key = api_key.strip() if api_key else None
        self._model = model.strip()
        self._timeout_seconds = timeout_seconds

    def generate(self, prompt: str, lemma: str = "") -> GeneratedImage:
        """Request one PNG illustration via synchronous httpx and decode base64 output."""
        del lemma
        if not self._base_url:
            raise ExternalServiceError("Image provider base URL is not configured.")
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload: dict[str, object] = {
            "prompt": prompt,
            "n": 1,
            "size": "1024x1024",
            "response_format": "b64_json",
        }
        if self._model:
            payload["model"] = self._model
        try:
            with httpx.Client(timeout=self._timeout_seconds) as client:
                response = client.post(
                    f"{self._base_url}/images/generations",
                    headers=headers,
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ExternalServiceError("Image generation service is unavailable.") from exc
        if response.status_code >= 400:
            raise ExternalServiceError(
                f"Image generation provider returned HTTP {response.status_code}."
            )
        return self._decode_response(response)

    def _decode_response(self, response: httpx.Response) -> GeneratedImage:
        try:
            body = response.json()
            encoded = body["data"][0]["b64_json"]
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ExternalServiceError(
                "Image generation provider returned an unexpected response."
            ) from exc
        return GeneratedImage(
            content=raw,
            content_type="image/png",
            extension="png",
            provider=self.name,
        )


def create_image_provider(settings: Settings) -> ImageProvider:
    """Construct the active ImageProvider from validated application settings."""
    kind = settings.IMAGE_PROVIDER.strip().lower()
    if kind in {"placeholder", ""}:
        return PlaceholderImageProvider()
    if kind in {"openai_compat", "openai"}:
        api_key = settings.IMAGE_API_KEY.get_secret_value() if settings.IMAGE_API_KEY else None
        return OpenAICompatImageProvider(
            base_url=settings.IMAGE_BASE_URL,
            api_key=api_key,
            model=settings.IMAGE_MODEL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    raise ExternalServiceError(f"Unsupported image provider: {settings.IMAGE_PROVIDER}")
