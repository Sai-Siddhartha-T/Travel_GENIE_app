"""Unified Multi-LLM Brain & Live World Knowledge Layer for GENIE — CHITRAGUPT.

Connects ALL configured backend LLM providers (Gemini -> Groq -> Ollama) via the
existing ``default_registry`` plus live outside-world search (SerpApi Google
Search) and complete trip/route/past-plan/habit context so Chitragupt can answer
anything accurately and never goes silent when one provider is unavailable.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.llm.contracts import LLMRequest
from app.llm.registry import default_registry
from app.services.chitragupt_memory import (
    compute_user_habit_profile,
    get_past_bookings_context,
    recall_relevant_memories,
)

logger = logging.getLogger("travel_genie.chitragupt.brain")


def get_brain_readiness() -> dict[str, Any]:
    """Return configured LLM providers & real-time search readiness without exposing secrets."""
    has_gemini = bool(settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip())
    has_groq = bool(settings.groq_api_key and settings.groq_api_key.get_secret_value().strip())
    has_serpapi = bool(settings.serpapi_api_key and settings.serpapi_api_key.get_secret_value().strip())
    return {
        "providers": {
            "gemini": {"configured": has_gemini, "role": "primary_agentic_and_live_voice"},
            "groq": {"configured": has_groq, "role": "fast_reasoning_fallback"},
            "ollama": {"configured": bool(settings.ollama_base_url), "base_url": settings.ollama_base_url, "role": "local_private_fallback"},
        },
        "registered_adapters": default_registry.list_providers(),
        "realtime_world_search": {
            "provider": "serpapi_google",
            "configured": has_serpapi,
        },
    }


def _provider_priority_order(override: list[str] | None = None) -> list[str]:
    if override:
        return override
    order: list[str] = []
    if settings.gemini_api_key and settings.gemini_api_key.get_secret_value().strip():
        order.append("gemini")
    if settings.groq_api_key and settings.groq_api_key.get_secret_value().strip():
        order.append("groq")
    if settings.ollama_base_url:
        order.append("ollama")
    return order or ["mock"]


async def fetch_realtime_world_knowledge(query: str, *, max_results: int = 4) -> dict[str, Any]:
    """Query live outside-world facts via SerpApi Google Search when configured."""
    clean_q = (query or "").strip()
    if not clean_q:
        return {"source": "none", "query": clean_q, "snippets": []}
    if settings.environment == "test":
        return {
            "source": "offline_test",
            "query": clean_q,
            "snippets": [f"Real-time search ready for '{clean_q}' (disabled in automated test mode)."],
        }
    api_key = settings.serpapi_api_key.get_secret_value().strip() if settings.serpapi_api_key else ""
    if not api_key:
        return {"source": "llm_knowledge_only", "query": clean_q, "snippets": []}

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://serpapi.com/search.json",
                params={"engine": "google", "q": clean_q, "api_key": api_key, "num": max_results},
            )
            if resp.status_code != 200:
                return {"source": "serpapi_unavailable", "status_code": resp.status_code, "query": clean_q, "snippets": []}
            data = resp.json()
            snippets: list[str] = []
            ab = data.get("answer_box") or {}
            if isinstance(ab, dict):
                for k in ("answer", "snippet", "result", "temperature"):
                    if ab.get(k):
                        snippets.append(f"Answer: {ab[k]}")
            kg = data.get("knowledge_graph") or {}
            if isinstance(kg, dict) and kg.get("description"):
                snippets.append(f"Summary: {kg['description']}")
            for item in (data.get("organic_results") or [])[:max_results]:
                title = item.get("title") or ""
                snip = item.get("snippet") or ""
                if snip:
                    snippets.append(f"{title}: {snip}")
            return {
                "source": "serpapi_google",
                "query": clean_q,
                "snippets": snippets[:6],
            }
    except Exception as exc:  # noqa: BLE001
        logger.warning("world_knowledge_search_failed", extra={"error": str(exc)[:120]})
        return {"source": "serpapi_error", "query": clean_q, "snippets": []}


async def ask_unified_brain(
    *,
    question: str,
    system_instruction: str,
    provider_order: list[str] | None = None,
    use_web_search: bool = False,
    timeout_seconds: float = 15.0,
) -> tuple[str, str, dict[str, Any]]:
    """Answer any question via Gemini -> Groq -> Ollama failover (+ optional live web context)."""
    web_ctx: dict[str, Any] = {}
    enriched_q = question
    if use_web_search:
        web_ctx = await fetch_realtime_world_knowledge(question)
        if web_ctx.get("snippets"):
            joined = "\n".join(f"- {s}" for s in web_ctx["snippets"])
            enriched_q = f"{question}\n\nLIVE OUTSIDE-WORLD SEARCH CONTEXT:\n{joined}"

    order = _provider_priority_order(provider_order)
    for name in order:
        try:
            provider = default_registry.resolve(name)
            resp = await provider.generate(
                LLMRequest(
                    system_instruction=system_instruction,
                    user_input=enriched_q,
                    temperature=0.3,
                    max_output_tokens=600,
                    timeout_seconds=timeout_seconds,
                )
            )
            if resp.content and resp.content.strip():
                logger.info(
                    "chitragupt_brain_answered",
                    extra={"provider": name, "model": resp.model, "latency_ms": resp.latency_ms},
                )
                return resp.content.strip(), name, web_ctx
        except Exception as exc:  # noqa: BLE001
            logger.warning("chitragupt_brain_provider_failed", extra={"provider": name, "error": str(exc)[:120]})
            continue

    return (
        "I checked my connected AI engines but they are temporarily busy. Please try again in a moment!",
        "fallback_offline",
        web_ctx,
    )


async def extract_trip_route_insights(
    session: AsyncSession,
    trip: Trip | None,
    run: WorkflowRun | None = None,
) -> dict[str, Any]:
    """Extract live Day-by-Day Itinerary & Route Planner insights for the active trip."""
    if trip is None:
        return {"has_trip": False, "visits": [], "routes": [], "summary": "No active trip selected."}
    if run is None:
        run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
    if run is None:
        return {"has_trip": True, "visits": [], "routes": [], "summary": "Workflow not initialized yet."}

    iv = await session.scalar(
        select(ItineraryVersion)
        .where(ItineraryVersion.workflow_id == run.workflow_id)
        .order_by(desc(ItineraryVersion.version))
    )
    proposal = dict(iv.proposal or {}) if iv and iv.proposal else {}
    visits = list(proposal.get("visits") or [])
    routes = list(proposal.get("routes") or [])
    total_km = 0.0
    total_mins = 0.0
    for r in routes:
        if isinstance(r, dict):
            dist_m = r.get("distance_meters") or 0
            dur_s = r.get("duration_seconds") or 0
            total_km += float(dist_m) / 1000.0
            total_mins += float(dur_s) / 60.0
    return {
        "has_trip": True,
        "trip_id": str(trip.id),
        "route": f"{trip.origin} -> {trip.destination}",
        "dates": f"{trip.departure_date.isoformat()} to {trip.return_date.isoformat()}",
        "travellers": trip.travellers,
        "budget_inr": float(trip.budget),
        "workflow_status": run.status,
        "approval_status": run.approval_status,
        "itinerary_version": run.itinerary_version,
        "visits_count": len(visits),
        "routes_count": len(routes),
        "total_route_distance_km": round(total_km, 1),
        "total_route_duration_min": round(total_mins, 1),
        "visits": [
            {
                "day": v.get("day"),
                "name": v.get("name"),
                "category": v.get("category"),
                "start_time": v.get("start_time"),
                "end_time": v.get("end_time"),
                "duration_minutes": v.get("duration_minutes"),
            }
            for v in visits[:20]
            if isinstance(v, dict)
        ],
        "routes": [
            {
                "from": r.get("origin_place_id") or r.get("from_place_id"),
                "to": r.get("destination_place_id") or r.get("to_place_id"),
                "distance_km": round(float(r.get("distance_meters") or 0) / 1000.0, 2),
                "duration_min": round(float(r.get("duration_seconds") or 0) / 60.0, 1),
            }
            for r in routes[:15]
            if isinstance(r, dict)
        ],
    }


async def build_full_trip_knowledge_context(
    session: AsyncSession,
    *,
    query: str,
    profile_id: str,
    trip: Trip | None,
    run: WorkflowRun | None = None,
) -> dict[str, Any]:
    """Assemble complete context strictly scoped to profile_id + authorized trip."""
    auth_ids = [trip.id] if trip is not None else None
    route_insights = await extract_trip_route_insights(session, trip, run)
    past = await get_past_bookings_context(session, profile_id=profile_id, authorized_trip_ids=auth_ids, limit=8)
    memories = await recall_relevant_memories(session, profile_id=profile_id, query=query, limit=8)
    habits = await compute_user_habit_profile(session, profile_id=profile_id, authorized_trip_ids=auth_ids)
    return {
        "route_insights": route_insights,
        "past_bookings": past,
        "memories": memories,
        "habits": habits,
    }


def format_knowledge_block(ctx: dict[str, Any]) -> str:
    """Format full knowledge context concisely for Gemini Live 1 & multi-LLM prompts."""
    lines: list[str] = []
    ri = ctx.get("route_insights") or {}
    if ri.get("has_trip") and ri.get("visits"):
        lines.append(
            f"ACTIVE ITINERARY & ROUTE INSIGHTS ({ri.get('route')}, v{ri.get('itinerary_version')}, "
            f"{ri.get('visits_count')} stops, {ri.get('total_route_distance_km')} km, "
            f"{ri.get('total_route_duration_min')} min driving):"
        )
        for v in ri["visits"][:12]:
            lines.append(f"  - Day {v.get('day')}: {v.get('name')} ({v.get('category')}, {v.get('duration_minutes')} min)")
    habits = ctx.get("habits") or {}
    if habits:
        lines.append(
            f"LEARNED USER HABITS & INTENT PROFILE: "
            f"preferred_mode={habits.get('preferred_mode')}, avg_budget_inr={habits.get('avg_budget_inr')}, "
            f"top_destinations={habits.get('frequent_destinations')[:4]}, "
            f"diet_habits={habits.get('diet_habits')}, "
            f"top_intents={habits.get('top_intents')[:4]}, "
            f"emotion_trend={habits.get('dominant_emotion')}."
        )
    past = ctx.get("past_bookings") or {}
    if past.get("past_trips") or past.get("catalog_tickets"):
        lines.append(
            f"PAST TRAVEL PLANS: {len(past.get('past_trips', []))} trips, "
            f"{len(past.get('catalog_tickets', []))} issued tickets/vouchers."
        )
        for pt in past.get("past_trips", [])[:4]:
            lines.append(f"  * {pt['route']} ({pt['dates']}, {pt['travellers']} pax, ₹{int(pt['budget_inr']):,})")
    return "\n".join(lines)
