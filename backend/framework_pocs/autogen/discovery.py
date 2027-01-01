import asyncio
import json
import os
from pathlib import Path

from autogen_ext.tools.mcp import McpWorkbench, StdioServerParams
from autogen_core.tools import ToolResult
from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest

BACKEND = Path(__file__).resolve().parents[2]
SERVER = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
TOOL = "search_attractions"


def parse_result(reply: ToolResult, destination: str) -> AttractionSearchResult:
    if reply.is_error:
        raise ValueError("Attraction tool reported an error: " + reply.to_text())
    payload = json.loads(reply.to_text())
    if not isinstance(payload, dict) or payload.get("is_mock") is not True:
        raise ValueError("Missing explicit mock provenance")
    found = AttractionSearchResult.model_validate(payload)
    if found.destination != destination or any(a.source != "mock_fixture" for a in found.attractions):
        raise ValueError("Unexpected destination or attraction provenance")
    return found


_MOCK_MCP_ENV = {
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


async def discover(trip: TravelRequest, python: Path = SERVER) -> AttractionSearchResult:
    if not python.is_file():
        raise RuntimeError(f"Attraction discovery failed: missing server interpreter {python}")
    params = StdioServerParams(
        command=str(python),
        args=["-m", "app.tools.attraction_server"],
        cwd=BACKEND,
        env=_MOCK_MCP_ENV,
    )
    try:
        async with asyncio.timeout(30), McpWorkbench(params) as bench:
            tools = await bench.list_tools()
            tool = next((t for t in tools if t["name"] == TOOL), None)
            if tool is None or not {"destination", "interests"} <= set(tool["parameters"]["required"]):
                raise ValueError("Missing attraction tool or required parameters")
            reply = await bench.call_tool(TOOL, {"destination": trip.destination, "interests": trip.interests})
            return parse_result(reply, trip.destination)
    except Exception as exc:
        raise RuntimeError(f"Attraction discovery failed: {exc}") from exc
