import os
from pathlib import Path

from agent_framework import MCPStdioTool
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.types import CallToolResult

from app.schemas.attraction import AttractionSearchResult
from app.schemas.travel import TravelRequest

BACKEND = Path(__file__).resolve().parents[2]
SERVER_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
TOOL = "search_attractions"


def parse_result(reply: CallToolResult) -> str:
    if reply.is_error:
        raise ValueError("Attraction server reported a tool error")
    result = AttractionSearchResult.model_validate(reply.structured_content)
    if not result.is_mock or any(item.source != "mock_fixture" for item in result.attractions):
        raise ValueError("Missing mock provenance")
    return result.model_dump_json()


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


async def discover(trip: TravelRequest, python: Path = SERVER_PYTHON) -> AttractionSearchResult:
    params = StdioServerParameters(
        command=str(python),
        args=["-m", "app.tools.attraction_server"],
        cwd=BACKEND,
        env=_MOCK_MCP_ENV,
    )
    try:
        async with Client(params, read_timeout_seconds=20) as client:
            tools = (await client.list_tools()).tools
            tool = next((item for item in tools if item.name == TOOL), None)
            if tool is None or not {"destination", "interests"} <= set(tool.input_schema.get("properties", {})):
                raise ValueError("Missing attraction search input schema")
            if not {"attractions", "destination", "is_mock"} <= set((tool.output_schema or {}).get("properties", {})):
                raise ValueError("Missing structured attraction output schema")
            async with MCPStdioTool(name="discovery", mcp_client=client, load_prompts=False,
                                    allowed_tools=[TOOL], parse_tool_results=parse_result) as adapter:
                raw = await adapter.call_tool(TOOL, destination=trip.destination, interests=trip.interests)
                result = AttractionSearchResult.model_validate_json(raw)
                if result.destination != trip.destination:
                    raise ValueError("Attraction response destination mismatch")
                return result
    except Exception as exc:
        raise RuntimeError(f"Attraction discovery failed using {python}: {exc}") from exc
