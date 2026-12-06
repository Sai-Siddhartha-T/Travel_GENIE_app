import asyncio
import os
from pathlib import Path
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from app.schemas.attraction import AttractionSearchResult


def test_discovery_over_stdio() -> None:
    asyncio.run(check_discovery())


async def check_discovery() -> None:
    env: dict[str, str] = {}
    for key in ("PYTHONPATH", "PATH", "SYSTEMROOT", "SystemRoot", "TEMP", "TMP"):
        if key in os.environ and key.upper() not in {k.upper() for k in env}:
            env[key] = os.environ[key]
    env.update(
        {
            "ATTRACTION_PROVIDER": "mock",
            "ROUTES_PROVIDER": "mock",
            "LANGSMITH_TRACING": "false",
            "LANGCHAIN_TRACING_V2": "false",
        }
    )
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", "app.tools.attraction_server"],
                                   env=env, cwd=Path(__file__).resolve().parents[1])
    async with asyncio.timeout(45), Client(params) as client:
        tools = (await client.list_tools()).tools
        assert {tool.name for tool in tools} == {"search_attractions", "get_attraction_details",
                                                 "get_attractions_nearby", "get_attraction_opening_hours", "compute_route", "compute_route_matrix",
                                                 "geocode_address", "search_hotels", "enrich_attraction_details", "search_restaurants", "search_intercity_transport"}
        points = [{"latitude": 17.3616, "longitude": 78.4747}, {"latitude": 17.3713, "longitude": 78.4804}]
        route = await client.call_tool("compute_route", {"origin": points[0], "destination": points[1], "travel_mode": "WALK"})
        assert route.structured_content["source"] == "mock_fixture"
        matrix = await client.call_tool("compute_route_matrix", {"request": {"origins": points, "destinations": points, "travel_mode": "WALK"}})
        assert matrix.structured_content["rows"][0][1]["distance_meters"] == 1500
        detail = await client.call_tool("get_attraction_details", {"place_id": "hyd_001"})
        assert detail.structured_content["name"] == "Charminar"
        hours = await client.call_tool("get_attraction_opening_hours", {"place_id": "hyd_001"})
        assert hours.structured_content["opening_hours"] is None
        nearby = await client.call_tool("get_attractions_nearby", {
            "center": {"latitude": 17.3616, "longitude": 78.4747}, "radius": 100})
        assert [p["place_id"] for p in nearby.structured_content["attractions"]] == ["hyd_001"]
        tools = [tool for tool in tools if tool.name == "search_attractions"]
        assert tools[0].output_schema
        assert "mock" in tools[0].description
        all_ids = ["hyd_001", "hyd_002", "hyd_003"]
        for city, interests, expected in [
            ("Hyderabad", [], all_ids), (" HYDERABAD ", [" museum "], ["hyd_003"]),
            ("Hyderabad", ["Historical", "unknown"], all_ids[:2]),
            ("Hyderabad", ["unknown"], all_ids), ("Pune", [], []),
        ]:
            reply = await client.call_tool("search_attractions", {
                "destination": city, "interests": interests,
            })
            assert not reply.is_error
            result = AttractionSearchResult.model_validate(reply.structured_content)
            assert result.is_mock and result.destination == city
            assert [item.place_id for item in result.attractions] == expected
            assert all(item.source == "mock_fixture" and
                       item.opening_hours_status == "not_verified" for item in result.attractions)

        invalid = await client.call_tool("search_attractions", {"interests": []})
        assert invalid.is_error


