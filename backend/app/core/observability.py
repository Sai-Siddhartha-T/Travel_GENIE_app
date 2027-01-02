"""Unified observability: native OpenTelemetry (1.45.x), opt-in LangSmith, opt-in Langfuse.

Every exported span attribute is recursively PII-redacted before storage or export.
The application and test suite work fully offline without external tracing services.
"""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
import logging
import os
import threading
import time
from typing import Any, Iterator
from uuid import uuid4

from opentelemetry import trace

try:
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
    from opentelemetry.sdk.trace.export import (
        SimpleSpanProcessor,
        SpanExporter,
        SpanExportResult,
    )

    _HAS_OTEL_SDK = True
except ImportError:  # pragma: no cover - fallback when opentelemetry-sdk is absent
    Resource = None  # type: ignore[assignment]
    ReadableSpan = Any  # type: ignore[assignment,misc]
    TracerProvider = None  # type: ignore[assignment]
    SimpleSpanProcessor = None  # type: ignore[assignment]
    SpanExporter = object  # type: ignore[assignment,misc]
    SpanExportResult = None  # type: ignore[assignment]
    _HAS_OTEL_SDK = False

from app.core.config import settings
from app.core.logging import redact_pii_recursive

logger = logging.getLogger("travel_genie.observability")

_MAX_RING_SPANS = 200
_RING_LOCK = threading.Lock()
_SPAN_RING: deque[dict[str, Any]] = deque(maxlen=_MAX_RING_SPANS)
_OTEL_CONFIGURED = False


class RingBufferSpanExporter(SpanExporter):  # type: ignore[valid-type,misc]
    """In-memory bounded span exporter storing PII-redacted spans for live diagnostics."""

    def export(self, spans: Any) -> Any:
        with _RING_LOCK:
            for span in spans:
                try:
                    _SPAN_RING.append(_serialize_span(span))
                except Exception:
                    continue
        return SpanExportResult.SUCCESS if SpanExportResult is not None else None

    def shutdown(self) -> None:
        return None


def _serialize_span(span: Any) -> dict[str, Any]:
    ctx = span.get_span_context()
    start_ns = span.start_time or 0
    end_ns = span.end_time or start_ns
    duration_ms = round(max(0, end_ns - start_ns) / 1_000_000.0, 2)
    raw_attrs = dict(span.attributes or {})
    safe_attrs = redact_pii_recursive(raw_attrs)
    status_name = span.status.status_code.name if span.status else "UNSET"
    return {
        "trace_id": format(ctx.trace_id, "032x") if ctx else "",
        "span_id": format(ctx.span_id, "016x") if ctx else "",
        "parent_span_id": format(span.parent.span_id, "016x") if span.parent else None,
        "name": span.name,
        "status": status_name,
        "duration_ms": duration_ms,
        "started_at": datetime.fromtimestamp(start_ns / 1e9, tz=timezone.utc).isoformat()
        if start_ns
        else datetime.now(timezone.utc).isoformat(),
        "attributes": safe_attrs if isinstance(safe_attrs, dict) else {},
    }


def _append_fallback_span(
    name: str, status: str, duration_ms: float, safe_attrs: dict[str, Any]
) -> None:
    with _RING_LOCK:
        _SPAN_RING.append(
            {
                "trace_id": uuid4().hex,
                "span_id": uuid4().hex[:16],
                "parent_span_id": None,
                "name": name,
                "status": status,
                "duration_ms": duration_ms,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "attributes": safe_attrs,
            }
        )


def get_recent_traces(limit: int = 50) -> list[dict[str, Any]]:
    capped = max(1, min(limit, _MAX_RING_SPANS))
    with _RING_LOCK:
        items = list(_SPAN_RING)
    items.reverse()
    return items[:capped]


def clear_trace_ring() -> None:
    with _RING_LOCK:
        _SPAN_RING.clear()


def configure_otel() -> None:
    """Initialize OpenTelemetry TracerProvider with redacted ring-buffer exporter."""
    global _OTEL_CONFIGURED
    if not settings.otel_enabled or _OTEL_CONFIGURED:
        return
    if not _HAS_OTEL_SDK or TracerProvider is None or Resource is None or SimpleSpanProcessor is None:
        logger.warning(
            "otel_sdk_unavailable",
            extra={"reason": "opentelemetry-sdk not installed; using in-memory span fallback"},
        )
        _OTEL_CONFIGURED = True
        return
    provider = TracerProvider(
        resource=Resource.create({"service.name": settings.otel_service_name})
    )
    provider.add_span_processor(SimpleSpanProcessor(RingBufferSpanExporter()))

    if settings.otel_exporter_otlp_endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # type: ignore[import-not-found]
                OTLPSpanExporter,
            )
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            otlp = OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
            provider.add_span_processor(BatchSpanProcessor(otlp))
            logger.info("otel_otlp_exporter_enabled")
        except ImportError:
            logger.warning(
                "otel_otlp_exporter_unavailable",
                extra={"reason": "opentelemetry-exporter-otlp not installed"},
            )

    try:
        trace.set_tracer_provider(provider)
    except Exception:
        pass
    _OTEL_CONFIGURED = True
    logger.info("otel_tracing_enabled", extra={"project": settings.otel_service_name})


def get_tracer(name: str = "travel_genie") -> trace.Tracer:
    if settings.otel_enabled and not _OTEL_CONFIGURED:
        configure_otel()
    return trace.get_tracer(name)


@contextmanager
def traced_span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[trace.Span]:
    """Emit a PII-redacted OpenTelemetry span around any sync or async step."""
    tracer = get_tracer()
    safe_attrs = redact_pii_recursive(attributes or {})
    if not isinstance(safe_attrs, dict):
        safe_attrs = {}
    t0 = time.monotonic()
    with tracer.start_as_current_span(name) as span:
        for k, v in safe_attrs.items():
            if v is None:
                continue
            if isinstance(v, (str, bool, int, float)):
                span.set_attribute(str(k), v)
            else:
                span.set_attribute(str(k), str(v))
        status_label = "OK"
        try:
            yield span
            span.set_status(trace.StatusCode.OK)
        except Exception as exc:
            status_label = "ERROR"
            span.set_status(trace.StatusCode.ERROR, type(exc).__name__)
            span.set_attribute("error.type", type(exc).__name__)
            safe_attrs["error.type"] = type(exc).__name__
            raise
        finally:
            dur = round((time.monotonic() - t0) * 1000.0, 2)
            span.set_attribute("duration_ms", dur)
            if not _HAS_OTEL_SDK:
                _append_fallback_span(name, status_label, dur, safe_attrs)


def configure_langfuse() -> bool:
    """Validate optional Langfuse config (never logs keys)."""
    if not settings.langfuse_enabled:
        return False
    pub = settings.langfuse_public_key.get_secret_value().strip() if settings.langfuse_public_key else ""
    sec = settings.langfuse_secret_key.get_secret_value().strip() if settings.langfuse_secret_key else ""
    if not pub or not sec:
        logger.warning("langfuse_disabled", extra={"reason": "LANGFUSE_PUBLIC_KEY/SECRET_KEY missing"})
        return False
    try:
        import langfuse  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        logger.warning("langfuse_disabled", extra={"reason": "langfuse package not installed"})
        return False
    logger.info("langfuse_enabled", extra={"project": settings.langfuse_host})
    return True


def observability_status() -> dict[str, Any]:
    """Safe, secret-free status snapshot for diagnostics API and UI."""
    langsmith_installed = False
    langfuse_installed = False
    try:
        import langsmith  # noqa: F401

        langsmith_installed = True
    except ImportError:
        pass
    try:
        import langfuse  # type: ignore[import-not-found]  # noqa: F401

        langfuse_installed = True
    except ImportError:
        pass
    has_lf_keys = bool(
        settings.langfuse_public_key
        and settings.langfuse_public_key.get_secret_value().strip()
        and settings.langfuse_secret_key
        and settings.langfuse_secret_key.get_secret_value().strip()
    )
    with _RING_LOCK:
        buffered_spans = len(_SPAN_RING)
    return {
        "otel": {
            "enabled": settings.otel_enabled,
            "configured": _OTEL_CONFIGURED,
            "service_name": settings.otel_service_name,
            "otlp_endpoint_configured": bool(settings.otel_exporter_otlp_endpoint),
            "buffered_spans": buffered_spans,
            "pii_redaction": "recursive_dict_list_text",
        },
        "langsmith": {
            "installed": langsmith_installed,
            "enabled": bool(settings.langsmith_tracing and settings.langsmith_api_key),
            "project": settings.langsmith_project,
        },
        "langfuse": {
            "installed": langfuse_installed,
            "enabled": bool(settings.langfuse_enabled and has_lf_keys and langfuse_installed),
            "keys_configured": has_lf_keys,
            "host": settings.langfuse_host,
        },
    }


def configure_tracing() -> None:
    """Configure OTel + optional LangSmith + optional Langfuse."""
    configure_otel()
    configure_langfuse()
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
