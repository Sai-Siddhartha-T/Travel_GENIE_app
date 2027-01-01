"""Structured JSON logging configuration."""

import json
import logging
import re
import sys
from datetime import datetime, timezone

_SENSITIVE_QUERY_RE = re.compile(
    r"([?&](?:api_key|key|token|access_token|secret|signature|auth)=)[^&\s\"'\]\)]+",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Scrub secret query parameters from URLs and log messages."""
    return _SENSITIVE_QUERY_RE.sub(r"\1[REDACTED]", text)


class SecretRedactionFilter(logging.Filter):
    """Redact API keys and tokens from formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            return True
        scrubbed = redact_sensitive_text(rendered)
        if scrubbed != rendered:
            record.msg = scrubbed
            record.args = ()
        return True


class JsonFormatter(logging.Formatter):
    """Emit one JSON object per log line."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_text(record.getMessage()),
        }
        for key in (
            "request_id",
            "method",
            "path",
            "status_code",
            "duration_ms",
            "workflow_id",
            "itinerary_version",
            "pending",
            "resumed",
            "reason",
            "project",
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = redact_sensitive_text(value) if isinstance(value, str) else value
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def silence_noisy_http_loggers() -> None:
    """Prevent HTTP clients from logging raw URLs containing API key query params."""
    for logger_name in ("httpx", "httpx2", "httpcore", "httpcore.http11", "httpcore.connection"):
        logging.getLogger(logger_name).setLevel(logging.WARNING)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(SecretRedactionFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
    silence_noisy_http_loggers()
