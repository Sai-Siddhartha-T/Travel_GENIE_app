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

_PII_KEY_NAMES = frozenset({
    "api_key",
    "apikey",
    "key",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "password",
    "authorization",
    "cookie",
    "aadhaar",
    "aadhaar_number",
    "passport",
    "passport_number",
    "pan",
    "pan_number",
    "id_number",
    "email",
    "phone",
    "phone_number",
    "mobile",
    "card_number",
    "cvv",
    "dob",
    "date_of_birth",
    "address",
})

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}(?!\d)|(?<!\d)\d{12}(?!\d)")
_API_KEY_PREFIX_RE = re.compile(
    r"\b(?:AIza[0-9A-Za-z_-]{20,}|gsk_[0-9A-Za-z]{20,}|rzp_(?:test|live)_[0-9A-Za-z]{8,}|sk-lf-[0-9a-f-]{16,}|pk-lf-[0-9a-f-]{16,}|sk-[0-9A-Za-z]{20,})\b"
)


def redact_sensitive_text(text: str) -> str:
    """Scrub secret query params, key prefixes, bearer tokens, emails, phones, PAN, and Aadhaar."""
    scrubbed = _SENSITIVE_QUERY_RE.sub(r"\1[REDACTED]", text)
    scrubbed = _BEARER_RE.sub(r"\1[REDACTED]", scrubbed)
    scrubbed = _API_KEY_PREFIX_RE.sub("[API_KEY_REDACTED]", scrubbed)
    scrubbed = _EMAIL_RE.sub("[EMAIL_REDACTED]", scrubbed)
    scrubbed = _PHONE_RE.sub("[PHONE_REDACTED]", scrubbed)
    scrubbed = _PAN_RE.sub("[PAN_REDACTED]", scrubbed)
    scrubbed = _AADHAAR_RE.sub("[AADHAAR_REDACTED]", scrubbed)
    return scrubbed


def redact_pii_recursive(value: object) -> object:
    """Recursively redact sensitive keys and PII patterns across dicts, lists, tuples, and strings."""
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if str(k).casefold() in _PII_KEY_NAMES else redact_pii_recursive(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_pii_recursive(item) for item in value]
    if isinstance(value, tuple):
        return [redact_pii_recursive(item) for item in value]
    if isinstance(value, str):
        return redact_sensitive_text(value)
    return value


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
