"""Optional observability configuration.

LangSmith tracing is strictly opt-in. The application and its test suite must
work with tracing disabled and without the optional ``langsmith`` package.
"""

import logging
import os

from app.core.config import settings

logger = logging.getLogger("travel_genie.observability")


def configure_tracing() -> None:
    """Enable LangSmith tracing only when explicitly configured and available."""
    if not settings.langsmith_tracing:
        return
    if not settings.langsmith_api_key:
        logger.warning(
            "langsmith_tracing_disabled",
            extra={"reason": "LANGSMITH_API_KEY is not set"},
        )
        return
    try:
        import langsmith  # noqa: F401
    except ImportError:
        logger.warning(
            "langsmith_tracing_disabled",
            extra={"reason": "langsmith package is not installed"},
        )
        return

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    logger.info("langsmith_tracing_enabled", extra={"project": settings.langsmith_project})
