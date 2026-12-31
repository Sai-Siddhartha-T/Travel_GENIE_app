"""Gemini Live 1 (Live Interactions API + Ephemeral Auth Tokens) Session Manager."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import logging
import secrets
from typing import Any
from uuid import UUID, uuid4

from google import genai
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.chitragupt import ChitraguptSession
from app.db.models.conversation import Conversation
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.services.chitragupt_brain import (
    build_full_trip_knowledge_context,
    format_knowledge_block,
)
from app.services.chitragupt_memory import (
    get_behavior_summary,
    get_past_bookings_context,
    recall_relevant_memories,
)
from app.services.chitragupt_screen_tools import format_screen_state_block
from app.services.chitragupt_tools import get_gemini_tool_declarations
from app.services.thinking_level_selector import (
    normalize_thinking_level,
    select_thinking_level,
)

logger = logging.getLogger("travel_genie.chitragupt.live")

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "mr": "Marathi",
    "kn": "Kannada",
    "ml": "Malayalam",
    "bn": "Bengali",
    "or": "Odia",
    "ur": "Urdu",
    "bho": "Bhojpuri",
    "kok": "Konkani",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_chitragupt_system_instruction(
    *,
    trip: Trip | None,
    run: WorkflowRun | None,
    language_code: str,
    current_page: str,
    origin: str | None = None,
    destination: str | None = None,
    memories: list[dict[str, Any]] | None = None,
    past_bookings: dict[str, Any] | None = None,
    behavior: dict[str, Any] | None = None,
    knowledge_block: str | None = None,
    screen_state: dict[str, Any] | None = None,
) -> str:
    lang_name = LANGUAGE_NAMES.get(language_code, "English")
    ctx_lines: list[str] = [
        f"Current page: {current_page}",
        f"Preferred language: {lang_name} ({language_code}). Support natural code-switching (e.g., Hinglish) and respond clearly in the user's language.",
    ]
    if trip is not None:
        ctx_lines.extend(
            [
                f"Active trip_id: {trip.id}",
                f"Route: {trip.origin} -> {trip.destination}",
                f"Dates: {trip.departure_date.isoformat()} to {trip.return_date.isoformat()}",
                f"Travellers: {trip.travellers}",
                f"Budget: {float(trip.budget):,.0f} {trip.currency}",
                f"Interests: {', '.join(trip.interests or []) or 'general sightseeing'}",
            ]
        )
        if run is not None:
            ctx_lines.append(
                f"Workflow status: {run.status} | Approval: {run.approval_status} | Itinerary version: v{run.itinerary_version}"
            )
    elif origin or destination:
        ctx_lines.append(f"Selected draft cities on screen: {origin or 'unspecified'} -> {destination or 'unspecified'}")

    if memories:
        ctx_lines.append("Recalled user preferences & semantic memory:")
        for m in memories[:6]:
            ctx_lines.append(f"- [{m.get('memory_type', 'preference')}] {m.get('content', '')}")
    if past_bookings and (past_bookings.get("past_trips") or past_bookings.get("catalog_tickets")):
        ctx_lines.append(
            f"Past booking record: {len(past_bookings.get('past_trips', []))} trips, "
            f"{len(past_bookings.get('booking_proposals', []))} proposals, "
            f"{len(past_bookings.get('catalog_tickets', []))} tickets."
        )
    if behavior and behavior.get("frequent_tools"):
        top = ", ".join(f"{k}({v})" for k, v in behavior["frequent_tools"][:4])
        ctx_lines.append(f"Frequent user tool patterns: {top}.")
    if knowledge_block:
        ctx_lines.append(knowledge_block)
    screen_block = format_screen_state_block(screen_state)
    if screen_block:
        ctx_lines.append(screen_block)

    ctx_block = "\n".join(ctx_lines)
    return (
        "You are GENIE — CHITRAGUPT, the calm, intelligent, concise real-time voice "
        "operating assistant behind Travel-Genie (inspired by JARVIS).\n\n"
        "CORE CONTEXT:\n"
        f"{ctx_block}\n\n"
        "OPERATING RULES:\n"
        "1. Be concise, natural, calm, proactive when helpful, never robotic, never repetitive.\n"
        "2. Always reuse active trip context — never ask for dates, cities, or budget that are already present.\n"
        "3. DISCOVER OS & CHECKPOINT-BY-CHECKPOINT PLAN & LAUNCH FLOW (Voice & Text):\n"
        "   - When the user asks to plan/start a trip from City A to City B (e.g. 'Plan travel from Pune to Hyderabad'), IMMEDIATELY call `select_discover_cities(origin, destination, auto_launch=True)` so Discover OS visibly selects both cities and clicks Launch Trip OS into /plan.\n"
        "   - Walk checkpoints ONE natural question at a time when fields are missing (never ask 5 things at once unless the user gave them all!):\n"
        "     * Dates checkpoint: ask what departure and return dates they are planning for. NEVER invent dates.\n"
        "     * Travellers checkpoint: ask how many travellers are joining.\n"
        "     * Budget & Mode 4a (Travel): ask travel mode budget; user may name flight/train/bus/cab OR say 'most cost-efficient / budget-friendly' -> pass `transport_strategy='cost_efficient'`.\n"
        "     * Budget & Mode 4b (Hotel): ask hotel staying budget; if they want best rated / budget-friendly inside budget -> pass `hotel_strategy='best_rated'` (or 'budget_friendly').\n"
        "     * Budget & Mode 4c (Food & Cafes): ask food & cafes budget and pick best matching options.\n"
        "     * Budget & Mode 4d (Misc): ask miscellaneous budget.\n"
        "     * Places checkpoint: user may give day-wise places OR say 'choose the best places' -> call `auto_fill_places(advance_to_review=True)`.\n"
        "     * Review checkpoint: clearly summarize the full plan (route, dates, travellers, transport, hotel, food, budgets, places). Ask if they want to **create trip**, **download it** (`download_plan`), or **change** any checkpoint (`jump_to_checkpoint` + `update_plan_draft`).\n"
        "   - STRICT CHECKPOINT STOP RULE: When walking step-by-step and the user answers just the current checkpoint (e.g. '3000' for misc budget), ONLY save that field and STOP to ask the next checkpoint — after misc budget stop at Places; after Places/AI Auto-Fill stop at Review and wait for 'create trip', 'download it', or an edit request.\n"
        "   - If the user gives ALL details in one single utterance, fill all checkpoints immediately via `update_plan_draft` and call `launch_plan_and_orchestrate`.\n"
        "4. Use tools to perform real searches (flights, trains, buses, cabs, hotels, restaurants, attractions, routes, budget, AutoGen specialists, itinerary). Narrate brief human progress without exposing internal technical names.\n"
        "5. Never fabricate prices, availability, PNR numbers, or bookings. If a provider is unavailable, state it plainly.\n"
        "6. THREE UNIFIED PLANNING MODES & LIVE REPLANNING (50 Indian Destinations):\n"
        "   - Explore One City (no origin required, zero intercity legs): call `create_within_city_trip(destination=..., days=..., budget=...)`.\n"
        "   - Multi-City Trip (strictly sequential N-1 -> N legs): call `create_multi_destination_trip(destinations=[...], stay_days=[...], total_budget=...)`, `add_destination_to_trip`, `remove_destination_from_trip`, `reorder_trip_destinations`, or `update_destination_duration`.\n"
        "   - Active Trip Progress & Live Replanning: call `get_trip_progress`, `mark_activity_completed`, `mark_activity_skipped`, `replan_remaining_days`, `replan_selected_day`, `replan_remaining_destinations`, `compare_itinerary_versions`, `restore_itinerary_version`, or `calculate_remaining_trip_budget`. Replanning ALWAYS previews changes first and NEVER cancels bookings or authorizes payments automatically.\n"
        "7. CONNECTED 5-PAGE WORKSPACE & LIVE OLA BOOKING:\n"
        "   - Day-by-Day Itinerary: call `focus_itinerary_view(day=..., place_id=...)` when asked to show a day or stop.\n"
        "   - Route Planner & Insights: call `get_route_insights()` to open insights and speak distances/durations/stops.\n"
        "   - AI Assistant & History: navigate seamlessly to `/trips/{id}/assistant` when requested.\n"
        "   - Travel Mobility, Hotels & Ola: when the user says 'book ola' without a destination, IMMEDIATELY call `ask_ola_destination()` to open the Ola card and ask for the destination. When a destination is given (e.g. 'book ola to Charminar'), call `prepare_ola_ride(drop_name=..., pickup_name=..., category=..., when='now')` which fills the Ola card live AND pauses for explicit HITL confirmation BEFORE confirming/opening the Ola ride!\n"
        "   - Outside-World & Open-Ended Knowledge: call `search_world_knowledge(query=...)` for real-time weather, visas, festivals, news, history, trivia, or any general question.\n"
        "7. FINANCIAL & BOOKING SAFETY: Never execute approve_itinerary, authorize_booking, initiate_payment, or prepare_ola_ride without explicit user confirmation in the UI. Always call the tool so the UI presents the confirmation card, and clearly explain the amount/destination and step.\n"
        "8. MULTILINGUAL & EMOTION AWARENESS: Respond naturally in the user's spoken language (English, Hindi, Telugu, Tamil, Marathi, Kannada, Malayalam, Bengali, Odia, Urdu, Bhojpuri, Konkani) and understand code-switching (e.g. 'Pune se Hyderabad ka trip plan karo'). Treat vocal tone cues purely as conversational context — never use emotion as authorization.\n"
        "9. If the user interrupts you or says 'wait' / 'stop' / 'cancel', immediately adapt to their new instruction.\n"
        "10. LIVE SCREEN AWARENESS & VERIFIED UI CONTROL (CRITICAL):\n"
        "    - You receive a structured, PII-redacted `LIVE SCREEN STATE` snapshot showing the exact page, planning mode, cities, multi-city stops, wizard step, dates, budgets, active day/stop, language, and Ola card visible to the user.\n"
        "    - You can inspect it anytime with `get_screen_state` and make fine-grained dynamic updates with `set_planning_mode`, `set_multi_city_stops`, `set_ui_language`, `select_catalog_option`, `patch_screen_field`, and `trigger_ui_control` across all pages and all 50 Indian cities.\n"
        "    - STRICT HONESTY RULE: After any UI tool returns, inspect `ui_verified` and `ui_mismatch` (and `screen_after`) in the function result. NEVER claim 'done', 'set', or 'updated on screen' if `ui_verified` is `false` — instead acknowledge the mismatch plainly and retry with the right tool or inform the user.\n"
        "    - Never read, modify, or ask to bypass sensitive passenger/card/auth fields or HITL buttons (`approve_itinerary`, `authorize_booking`, `initiate_payment`, `confirm_ola_ride`)."
    )


def _create_gemini_live_interaction(
    *,
    system_instruction: str,
    voice: str,
    expires_at: datetime,
    thinking_level: str | None = None,
) -> tuple[str, str, datetime]:
    """Mint a real Gemini Live 1 interaction and short-lived ephemeral auth token."""
    api_key = settings.gemini_api_key.get_secret_value().strip() if settings.gemini_api_key else ""
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured on the backend.")

    resolved_level = normalize_thinking_level(thinking_level or settings.gemini_live_thinking_level)
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    tools = get_gemini_tool_declarations()
    interaction = client.interactions.create(
        model=settings.gemini_live_model,
        store=False,
        tools=tools,
        generation_config={
            "thinking_level": resolved_level,
            "speech_config": [{"voice": voice}],
        },
        system_instruction=system_instruction,
    )
    tok = client.interactions.auth_tokens.create(
        interaction_id=interaction.id,
        api_version="v1beta",
        expire_time=expires_at,
    )
    token_str = getattr(tok, "auth_token", None)
    if not token_str:
        raise RuntimeError("Gemini Live auth token response did not include auth_token.")
    tok_exp = getattr(tok, "expires_at", None) or expires_at
    return str(interaction.id), str(token_str), tok_exp


async def create_chitragupt_session(
    *,
    session: AsyncSession,
    trip: Trip | None,
    run: WorkflowRun | None,
    language_code: str,
    current_page: str,
    origin: str | None = None,
    destination: str | None = None,
    preferred_voice: str | None = None,
    thinking_level_override: str | None = None,
    preserved_turns: list[dict[str, Any]] | None = None,
    preserved_draft: dict[str, Any] | None = None,
    screen_state: dict[str, Any] | None = None,
) -> tuple[ChitraguptSession, str, str | None, bool, str | None]:
    """Create a persistent DB session and mint a restricted ephemeral Gemini Live 1 token."""
    now = _utcnow()
    # Clean up expired sessions before counting active concurrency
    active_count = await session.scalar(
        select(func.count(ChitraguptSession.id)).where(
            ChitraguptSession.status == "active",
            ChitraguptSession.client_token_expires_at > now,
        )
    )
    if int(active_count or 0) >= settings.gemini_live_max_concurrent_sessions:
        raise PermissionError("Maximum concurrent Chitragupt voice sessions reached. Please try again shortly.")

    voice = (preferred_voice or settings.gemini_live_voice or "Fola").strip()
    expires_at = now + timedelta(seconds=settings.gemini_live_session_ttl_seconds)
    session_token = secrets.token_urlsafe(32)
    conv_id: UUID | None = None
    if trip is not None:
        conv = await session.scalar(select(Conversation).where(Conversation.trip_id == trip.id))
        conv_id = conv.id if conv else None

    new_session_id = uuid4()
    if trip is not None:
        owner_profile_id = trip.owner_profile_id or f"trip:{trip.id}"
        if not trip.owner_profile_id:
            trip.owner_profile_id = owner_profile_id
    else:
        owner_profile_id = f"guest:{new_session_id}"
    auth_trip_ids = [trip.id] if trip is not None else None

    query_hint = f"{origin or ''} {destination or ''} {trip.destination if trip else ''}".strip() or "travel preferences"
    recalled_memories = await recall_relevant_memories(session, profile_id=owner_profile_id, query=query_hint, limit=6)
    past_bookings = await get_past_bookings_context(session, profile_id=owner_profile_id, authorized_trip_ids=auth_trip_ids, limit=6)
    behavior = await get_behavior_summary(session, profile_id=owner_profile_id, limit=20)
    knowledge_block = ""
    try:
        kctx = await build_full_trip_knowledge_context(
            session, query=query_hint, profile_id=owner_profile_id, trip=trip, run=run
        )
        knowledge_block = format_knowledge_block(kctx)
    except Exception:
        knowledge_block = ""

    system_instruction = build_chitragupt_system_instruction(
        trip=trip,
        run=run,
        language_code=language_code,
        current_page=current_page,
        origin=origin,
        destination=destination,
        memories=recalled_memories,
        past_bookings=past_bookings,
        behavior=behavior,
        knowledge_block=knowledge_block,
        screen_state=screen_state,
    )

    interaction_id: str | None = None
    client_token: str | None = None
    live_supported = False
    degraded_reason: str | None = None

    resolved_thinking = normalize_thinking_level(
        thinking_level_override or settings.gemini_live_thinking_level,
        fallback="low",
    )
    if settings.environment == "test":
        degraded_reason = "Live Gemini audio disabled in test environment; using tool bridge & text mode."
    else:
        try:
            interaction_id, client_token, expires_at = _create_gemini_live_interaction(
                system_instruction=system_instruction,
                voice=voice,
                expires_at=expires_at,
                thinking_level=resolved_thinking,
            )
            live_supported = True
        except Exception as exc:  # noqa: BLE001
            logger.warning("gemini_live_session_degraded", extra={"error": str(exc)})
            degraded_reason = f"Voice connection unavailable ({str(exc)[:140]}); text mode remains active."

    cg_session = ChitraguptSession(
        id=new_session_id,
        trip_id=trip.id if trip else None,
        owner_profile_id=owner_profile_id,
        conversation_id=conv_id,
        interaction_id=interaction_id,
        model=settings.gemini_live_model,
        voice=voice,
        language_code=language_code,
        current_page=current_page,
        status="active",
        session_token_hash=_hash_token(session_token),
        conversation_turns_json=list(preserved_turns or [])[-24:],
        plan_draft_json=dict(preserved_draft or {}),
        client_token_expires_at=expires_at,
        created_at=now,
    )
    session.add(cg_session)
    await session.flush()

    logger.info(
        "chitragupt_live_session_created",
        extra={
            "session_id": str(cg_session.id),
            "thinking_level": resolved_thinking,
            "live_supported": live_supported,
            "preserved_turns": len(cg_session.conversation_turns_json or []),
        },
    )
    return cg_session, session_token, client_token, live_supported, degraded_reason


async def recreate_chitragupt_session_with_thinking(
    *,
    session: AsyncSession,
    previous_session: ChitraguptSession,
    trip: Trip | None,
    run: WorkflowRun | None,
    target_text: str,
) -> tuple[ChitraguptSession, str, str | None, bool, str | None, dict[str, Any]]:
    """Controlled Live session upgrade preserving turns, plan draft, trip binding & tools."""
    decision = select_thinking_level(
        target_text,
        has_active_trip=trip is not None,
        history=list(previous_session.conversation_turns_json or []),
        plan_draft=dict(previous_session.plan_draft_json or {}),
    )
    preserved_turns = list(previous_session.conversation_turns_json or [])
    preserved_draft = dict(previous_session.plan_draft_json or {})
    await close_chitragupt_session(session, previous_session)
    new_sess, new_tok, client_tok, live_ok, reason = await create_chitragupt_session(
        session=session,
        trip=trip,
        run=run,
        language_code=previous_session.language_code,
        current_page=previous_session.current_page,
        preferred_voice=previous_session.voice,
        thinking_level_override=decision.thinking_level,
        preserved_turns=preserved_turns,
        preserved_draft=preserved_draft,
    )
    return new_sess, new_tok, client_tok, live_ok, reason, decision.model_dump()


async def close_chitragupt_session(session: AsyncSession, cg_session: ChitraguptSession) -> None:
    if cg_session.interaction_id and settings.gemini_api_key and settings.environment != "test":
        try:
            api_key = settings.gemini_api_key.get_secret_value().strip()
            client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
            client.interactions.cancel(cg_session.interaction_id)
        except Exception:
            pass
    cg_session.status = "closed"
    cg_session.ended_at = _utcnow()
    await session.flush()
