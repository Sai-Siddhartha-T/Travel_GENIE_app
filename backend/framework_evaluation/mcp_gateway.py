from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from pydantic import ValidationError

from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest
from .reliability import ToolCallGuard

BACKEND = Path(__file__).resolve().parents[1]
SERVER_PYTHON = BACKEND / ".venv" / (
    "Scripts/python.exe" if os.name == "nt" else "bin/python"
)


async def discover(
    request: dict[str, Any], *, python: Path = SERVER_PYTHON
) -> AttractionSearchResult:
    trip = TravelRequest.model_validate(request)
    if not python.is_file():
        raise RuntimeError("MCP server interpreter is unavailable")
    mcp_env = {
        "ENVIRONMENT": "test",
        "ATTRACTION_PROVIDER": "mock",
        "ROUTES_PROVIDER": "mock",
        "HOTEL_PROVIDER": "mock",
        "RESTAURANT_PROVIDER": "mock",
        "TRANSPORT_PROVIDER": "mock",
        "GEOCODING_PROVIDER": "mock",
        "SERPAPI_API_KEY": "",
        "GOOGLE_MAPS_API_KEY": "",
    }
    params = StdioServerParameters(
        command=str(python),
        args=["-m", "app.tools.attraction_server"],
        cwd=BACKEND,
        env=mcp_env,
    )
    try:
        async with asyncio.timeout(30), Client(params, read_timeout_seconds=25) as client:
            tools = (await client.list_tools()).tools
            tool = next((candidate for candidate in tools if candidate.name == "search_attractions"), None)
            if tool is None:
                raise ValueError("search_attractions is unavailable")
            properties = tool.input_schema.get("properties", {})
            if not {"destination", "interests"} <= set(properties):
                raise ValueError("MCP tool input schema is incompatible")
            result = await client.call_tool(
                "search_attractions",
                {"destination": trip.destination, "interests": trip.interests},
            )
        if result.is_error:
            raise RuntimeError("MCP server returned a tool error")
        parsed = AttractionSearchResult.model_validate(result.structured_content)
        if parsed.destination != trip.destination:
            raise ValueError("MCP response destination mismatch")
        if not parsed.is_mock or any(item.source != "mock_fixture" for item in parsed.attractions):
            raise ValueError("MCP response is missing mock-fixture provenance")
        return parsed
    except (TimeoutError, asyncio.TimeoutError):
        raise
    except (ValidationError, ValueError, RuntimeError):
        raise
    except Exception as exc:
        raise RuntimeError("MCP discovery failed") from exc


async def discover_once(
    request: dict[str, Any],
    call_id: str,
    guard: ToolCallGuard[AttractionSearchResult],
) -> AttractionSearchResult:
    return await guard.invoke_once(call_id, lambda: discover(request))
