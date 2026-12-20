import logging
import sys

from app.core.config import settings


def configure_logging() -> logging.Logger:
    """Configure structured application logging."""
    level = getattr(logging, settings.AETHER_LOG_LEVEL.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )
    # Some provider APIs require a credential in the URL query string.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    return logging.getLogger("aether")


logger = configure_logging()
