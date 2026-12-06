"""MCP attraction discovery for the bounded AutoGen subsystem.

Uses the standardized MCP stdio interface exposed by the existing attraction
server. No external network calls are made.
"""

import asyncio
import os
import sys
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from app.core.config import settings
from app.schemas.attraction import AttractionSearchResult

BACKEND_DIR = Path(__file__).resolve().parents[2]
TOOL_NAME = "search_attractions"


class DiscoveryError(RuntimeError):
    """Raised when the MCP attraction server cannot return valid data."""


def _subprocess_env() -> dict[str, str]:
    env: dict[str, str] = {
        "ENVIRONMENT": settings.environment,
        "ATTRACTION_PROVIDER": settings.attraction_provider,
        "ROUTES_PROVIDER": settings.routes_provider,
        "PLACES_CACHE_TTL_SECONDS": str(settings.places_cache_ttl_seconds),
    }
    if settings.serpapi_api_key is not None:
        raw_serp = settings.serpapi_api_key.get_secret_value().strip()
        if raw_serp:
            env["SERPAPI_API_KEY"] = raw_serp
    if settings.google_maps_api_key is not None:
        raw_key = settings.google_maps_api_key.get_secret_value().strip()
        if raw_key:
            env["GOOGLE_MAPS_API_KEY"] = raw_key
    if settings.ors_api_key is not None:
        raw_ors = settings.ors_api_key.get_secret_value().strip()
        if raw_ors:
            env["ORS_API_KEY"] = raw_ors
    if "PYTHONPATH" in os.environ:
        env["PYTHONPATH"] = os.environ["PYTHONPATH"]
    return env


async def discover_attractions(
    destination: str,
    interests: list[str],
    category: str | None = None,
) -> AttractionSearchResult:
    """Call the attraction MCP server and validate its structured result."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.tools.attraction_server"],
        cwd=BACKEND_DIR,
        env=_subprocess_env(),
    )
    arguments: dict[str, object] = {
        "destination": destination,
        "interests": interests,
    }
    if category is not None:
        arguments["category"] = category

    try:
        async with asyncio.timeout(settings.mcp_timeout_seconds), Client(params) as client:
            reply = await client.call_tool(TOOL_NAME, arguments)
    except Exception as exc:  # transport / timeout / protocol failure
        raise DiscoveryError(f"Attraction MCP call failed: {exc}") from exc

    if reply.is_error:
        raise DiscoveryError(f"Attraction MCP tool reported an error: {reply.to_text()}")
    if not isinstance(reply.structured_content, dict):
        raise DiscoveryError("Attraction MCP tool returned no structured content")

    try:
        result = AttractionSearchResult.model_validate(reply.structured_content)
    except Exception as exc:
        raise DiscoveryError(f"Attraction MCP result failed validation: {exc}") from exc

    if result.destination != destination:
        raise DiscoveryError(
            f"Attraction MCP result destination '{result.destination}' does not match '{destination}'"
        )
    if settings.environment == "test" and settings.attraction_provider == "mock":
        if not result.is_mock:
            raise DiscoveryError("Attraction MCP result must preserve mock provenance")
        if any(item.source != "mock_fixture" for item in result.attractions):
            raise DiscoveryError("Attraction MCP result contains non-fixture provenance")
    elif settings.attraction_provider == "google":
        if result.is_mock:
            raise DiscoveryError("Attraction MCP result must preserve google_places provenance")
        if any(item.source != "google_places" for item in result.attractions):
            raise DiscoveryError("Attraction MCP result contains non-google provenance")
    return result

