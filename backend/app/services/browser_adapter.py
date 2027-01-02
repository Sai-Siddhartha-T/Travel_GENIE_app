"""Pluggable cloud browser control adapter ('Hands' boundary).

Defaults safely to deep-link handoff (never claims to automate third-party portals
without explicit credentials & consent). Optional Browserbase adapter reports
configured=False honestly until BROWSERBASE_API_KEY, BROWSERBASE_PROJECT_ID, and
the `browserbase` SDK are configured.
"""

from __future__ import annotations

import importlib.util
from typing import Any, Protocol
from urllib.parse import urlparse

from app.core.config import settings


class BrowserAdapterError(RuntimeError):
    """Raised when browser automation handoff is blocked or unconfigured."""


class BrowserProvider(Protocol):
    def status(self) -> dict[str, Any]: ...
    def prepare_handoff(self, target_url: str, context: dict[str, Any] | None = None) -> dict[str, Any]: ...


class DeepLinkBrowserAdapter:
    """Safe default handoff emitting validated https/deep-link URLs for user confirmation."""

    def status(self) -> dict[str, Any]:
        return {
            "provider": "deep_link",
            "configured": True,
            "mode": "user_initiated_handoff",
            "session_recording": False,
        }

    def prepare_handoff(self, target_url: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        parsed = urlparse(target_url)
        if parsed.scheme not in ("https", "http", "olacabs"):
            raise BrowserAdapterError(f"Unsupported handoff URL scheme: {parsed.scheme!r}")
        return {
            "provider": "deep_link",
            "handoff_url": target_url,
            "automated_click": False,
            "requires_user_action": True,
            "context_keys": sorted((context or {}).keys()),
        }


class BrowserbaseAdapter:
    """Optional Browserbase cloud browser adapter for legacy portals lacking APIs."""

    def __init__(self) -> None:
        self._enabled = bool(settings.browserbase_enabled)
        self._has_key = bool(
            settings.browserbase_api_key and settings.browserbase_api_key.get_secret_value().strip()
        )
        self._has_project = bool(settings.browserbase_project_id and settings.browserbase_project_id.strip())
        self._has_pkg = importlib.util.find_spec("browserbase") is not None

    def status(self) -> dict[str, Any]:
        configured = self._enabled and self._has_key and self._has_project and self._has_pkg
        state = "configured" if configured else ("disabled" if not self._enabled else "degraded")
        return {
            "provider": "browserbase",
            "enabled": self._enabled,
            "state": state,
            "configured": configured,
            "key_configured": self._has_key,
            "project_configured": self._has_project,
            "sdk_installed": self._has_pkg,
            "session_recording": True,
        }

    def prepare_handoff(self, target_url: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self._enabled:
            raise BrowserAdapterError("Browserbase is disabled (set BROWSERBASE_ENABLED=true)")
        if not (self._has_key and self._has_project and self._has_pkg):
            raise BrowserAdapterError(
                "Browserbase is not configured (requires BROWSERBASE_API_KEY, BROWSERBASE_PROJECT_ID, and browserbase package)"
            )
        raise BrowserAdapterError("Browserbase live session execution requires explicit opt-in HITL authorization")


def get_browser_provider() -> BrowserProvider:
    if settings.browser_provider == "browserbase":
        return BrowserbaseAdapter()
    return DeepLinkBrowserAdapter()
