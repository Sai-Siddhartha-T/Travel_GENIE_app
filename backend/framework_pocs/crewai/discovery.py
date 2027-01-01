import asyncio
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult

from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest

BACKEND = Path(__file__).resolve().parents[2]
SERVER = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
TOOL = "search_attractions"


def parse_result(response: CallToolResult, destination: str) -> AttractionSearchResult:
    if response.isError:
        raise ValueError("Attraction server reported a tool error")
    payload = response.structuredContent
    if not isinstance(payload, dict) or payload.get("is_mock") is not True:
        raise ValueError("Missing explicit mock provenance")
    found = AttractionSearchResult.model_validate(payload)
    if found.destination != destination or any(a.source != "mock_fixture" for a in found.attractions):
        raise ValueError("Unexpected attraction destination or source")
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
    params = StdioServerParameters(
        command=str(python),
        args=["-m", "app.tools.attraction_server"],
        cwd=BACKEND,
        env=_MOCK_MCP_ENV,
    )
    try:
        async with asyncio.timeout(30), stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            tool = next((item for item in tools if item.name == TOOL), None)
            if tool is None or not {"destination", "interests"} <= set(tool.inputSchema.get("required", [])):
                raise ValueError("Missing attraction search tool or required inputs")
            reply = await session.call_tool(TOOL, {"destination": trip.destination, "interests": trip.interests})
        return parse_result(reply, trip.destination)
    except Exception as exc:
        raise RuntimeError(f"Attraction discovery failed using {python}: {exc}") from exc
