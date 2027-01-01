"""Travel-Genie Trip & Replan Companion — Antigravity MCP App Server (mcp 2.x).

Exposes:
- Resource ``ui://travel-genie/companion.html`` (``text/html;profile=mcp-app``)
- Tool ``open_trip_companion`` (aux_pane + global entrypoints, all args optional for {})
- Model + App tools wrapping the authoritative 50-destination registry and FastAPI backend
- App-only tool ``app_lookup_destination`` (hidden from model, callable by UI)

Never embeds secrets or fabricates live provider quotes.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.data.destinations import (  # noqa: E402
    FIFTY_DESTINATIONS,
    estimate_leg_transport,
    resolve_destination,
    serialize_destination,
)

APP_URI = "ui://travel-genie/companion.html"
API_BASE = os.environ.get("TRAVEL_GENIE_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
DEFAULT_HTML_PATH = Path(__file__).resolve().parent / "dist" / "companion.html"

COMPANION_META = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Travel-Genie"},
            {"type": "global", "title": "Travel-Genie"},
        ]
    },
}
APP_ONLY_META = {"ui": {"visibility": ["app"]}}

mcp = MCPServer("travel-genie-companion")


def _all_destinations_payload() -> list[dict[str, Any]]:
    return [serialize_destination(d) for d in FIFTY_DESTINATIONS]


def _fetch_backend_parity() -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=2.5) as client:
            r = client.get(f"{API_BASE}/api/v1/destinations/parity")
            if r.is_success:
                return r.json()
    except Exception:
        return None
    return None


@mcp.resource(
    APP_URI,
    name="Travel-Genie Companion App",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def companion_html() -> str:
    html_path = Path(os.environ.get("TRAVEL_GENIE_APP_HTML", str(DEFAULT_HTML_PATH)))
    if not html_path.exists():
        raise FileNotFoundError(
            f"Built MCP App HTML missing at {html_path}. Run `npm install && npm run build` inside mcp_app/ui."
        )
    content = html_path.read_text(encoding="utf-8")
    if len(content.encode("utf-8")) >= 10 * 1024 * 1024:
        raise ValueError("MCP App HTML exceeds 10 MiB limit.")
    return content


@mcp.tool(
    name="open_trip_companion",
    title="Travel-Genie",
    description="Open the interactive Travel-Genie Companion showing all 50 Indian destinations, sequential route leg estimates, and backend parity status.",
    meta=COMPANION_META,
)
def open_trip_companion(
    region: str | None = None,
    origin: str | None = None,
    destination: str | None = None,
) -> CallToolResult:
    items = _all_destinations_payload()
    if region:
        reg_low = region.strip().casefold()
        items = [d for d in items if d["region"].casefold() == reg_low]

    leg_preview: dict[str, Any] | None = None
    if origin and destination:
        s1 = resolve_destination(origin)
        s2 = resolve_destination(destination)
        if s1 and s2:
            leg_preview = estimate_leg_transport(s1, s2)

    parity = _fetch_backend_parity()
    structured = {
        "count": len(items),
        "total_registry_count": len(FIFTY_DESTINATIONS),
        "backend_online": parity is not None,
        "coverage_counts": (parity or {}).get("coverage_counts", {}),
        "leg_preview": leg_preview,
        "destinations": items[:50],
    }
    summary = f"Loaded Travel-Genie Companion ({len(items)} Indian destinations; backend {'online' if parity else 'offline — showing canonical registry'})."
    return CallToolResult(
        content=[TextContent(type="text", text=summary)],
        structured_content=structured,
    )


@mcp.tool(
    name="estimate_multi_city_route",
    title="Estimate Multi-City Journey",
    description="Compute strictly sequential N-1 -> N intercity legs for an ordered list of Indian destinations.",
)
def estimate_multi_city_route(destinations: list[str]) -> CallToolResult:
    if len(destinations) < 2:
        return CallToolResult(
            content=[TextContent(type="text", text="Provide at least two destinations.")],
            structured_content={"valid": False, "legs": [], "missing": []},
        )
    resolved = []
    missing = []
    for raw in destinations:
        sp = resolve_destination(raw)
        if sp is None:
            missing.append(raw)
        else:
            resolved.append(sp)
    legs = [
        estimate_leg_transport(resolved[i - 1], resolved[i])
        for i in range(1, len(resolved))
    ]
    route_label = " → ".join(s.name for s in resolved)
    payload = {
        "valid": len(missing) == 0 and len(resolved) >= 2,
        "route_label": route_label,
        "missing": missing,
        "legs": legs,
    }
    return CallToolResult(
        content=[TextContent(type="text", text=f"Sequential route: {route_label} ({len(legs)} leg(s))." if legs else f"Could not resolve route ({missing}).")],
        structured_content=payload,
    )


@mcp.tool(
    name="app_lookup_destination",
    title="Lookup Destination Detail",
    description="App-only tool returning landmarks and coverage details for one destination.",
    meta=APP_ONLY_META,
)
def app_lookup_destination(destination_id: str) -> CallToolResult:
    sp = resolve_destination(destination_id)
    if sp is None:
        return CallToolResult(
            content=[TextContent(type="text", text=f"Unknown destination: {destination_id}")],
            structured_content={"found": False},
        )
    data = serialize_destination(sp)
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps({"id": sp.id, "name": sp.name}))],
        structured_content={"found": True, **data},
    )


@mcp.tool(
    name="get_agent_stack_status",
    title="Get Agent Stack Status",
    description="Return sanitized readiness for A2A, MCP, OpenTelemetry, LangSmith/Langfuse, sandbox, browser, and durable events.",
)
def get_agent_stack_status() -> CallToolResult:
    try:
        with httpx.Client(timeout=2.5) as client:
            r = client.get(f"{API_BASE}/api/v1/observability/status")
            if r.is_success:
                data = r.json()
                return CallToolResult(
                    content=[TextContent(type="text", text="Agent stack status retrieved from backend.")],
                    structured_content={"backend_online": True, **data},
                )
    except Exception:
        pass
    return CallToolResult(
        content=[TextContent(type="text", text="Backend offline; MCP companion server itself is healthy.")],
        structured_content={"backend_online": False, "mcp_companion": "healthy"},
    )


if __name__ == "__main__":
    mcp.run()
