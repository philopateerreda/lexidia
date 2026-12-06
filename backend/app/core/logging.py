"""Idempotent standard-library logging configuration."""

import logging

_configured = False


def configure_logging(level: str = "INFO") -> None:
    """Configure application logging once, leaving test and embedder handlers intact."""
    global _configured
    if _configured:
        return
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    _configured = True
