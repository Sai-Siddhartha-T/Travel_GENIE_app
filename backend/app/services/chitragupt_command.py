"""Autonomous Multi-Step Command Engine for GENIE — CHITRAGUPT.

Executes typed (and voice-fallback) natural-language commands through a real
Gemini function-calling loop (up to 6 chained tool calls) backed by:
- The 26-tool authoritative Chitragupt registry
- Persistent semantic memory, user behavior log, and past-bookings recall
- Contextual emotion/urgency/tone adaptation (never used as authorization)
- Strict 3-stage HITL confirmation gates for sensitive booking/payment actions
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
import json
import logging
import re
from typing import Any
from uuid import UUID, uuid4

from google import genai
from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import settings
from app.db.models.chitragupt import ChitraguptSession
from app.db.models.conversation import ConversationMessage
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.schemas.chitragupt import (
    ChitraguptCommandResponse,
    ChitraguptExecutedToolItem,
    ChitraguptUIAction,
)
from app.schemas.conversation import ConversationMessageCreateRequest
from app.services.chitragupt_emotion import EmotionSignal, analyze_emotion
from app.services.chitragupt_live import build_chitragupt_system_instruction
from app.services.chitragupt_memory import (
    extract_and_store_memories_from_text,
    get_behavior_summary,
    get_past_bookings_context,
    recall_relevant_memories,
    record_behavior_event,
)
from app.services.chitragupt_tools import (
    TOOL_REGISTRY,
    execute_chitragupt_tool,
)
from app.services.conversation import submit_user_message
from app.workflows.runtime import WorkflowRuntime

logger = logging.getLogger("travel_genie.chitragupt.command")

_KNOWN_CITIES = [
    "Pune", "Hyderabad", "Chennai", "Goa", "Kolkata", "Bengaluru", "Jaipur",
    "Kochi", "Udaipur", "Mumbai", "Varanasi", "Delhi", "Agra", "Amritsar",
    "Rishikesh", "Shimla", "Darjeeling", "Mysuru", "Ahmedabad", "Jodhpur",
]


def _gemini_function_declarations_v1() -> list[types.FunctionDeclaration]:
    decls: list[types.FunctionDeclaration] = []
    for spec in TOOL_REGISTRY.values():
        raw = spec.gemini_declaration()
        decls.append(
            types.FunctionDeclaration(
                name=raw["name"],
                description=raw["description"],
                parameters_json_schema=raw["parameters"],
            )
        )
    return decls


def _extract_route(text: str, trip: Trip | None) -> tuple[str, str]:
    found: list[str] = []
    lower = text.lower()
    for city in _KNOWN_CITIES:
        if city.lower() in lower:
            found.append(city)
    if len(found) >= 2:
        # Respect textual order ("from X to Y")
        found.sort(key=lambda c: lower.index(c.lower()))
        return found[0], found[1]
    if len(found) == 1:
        origin = trip.origin if trip else "Pune"
        return (origin if origin.lower() != found[0].lower() else "Delhi"), found[0]
    return (trip.origin if trip else "Pune"), (trip.destination if trip else "Goa")


def _extract_budget_inr(text: str) -> int | None:
    m = re.search(r"(?:under|below|budget|within|max|₹)\s*₹?\s*([\d,]{3,7})", text, flags=re.IGNORECASE)
    if m:
        return int(m.group(1).replace(",", ""))
    return None


def _extract_dates(text: str) -> tuple[str | None, str | None]:
    """Parse ISO dates or natural dates like '15 Jan to 18 Jan 2027' / 'Jan 15 to Jan 18'."""
    iso = re.findall(r"\d{4}-\d{2}-\d{2}", text)
    if len(iso) >= 2:
        return iso[0], iso[1]
    months = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6,
        "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    }
    year_m = re.search(r"\b(202[6-9]|203[0-5])\b", text)
    default_year = int(year_m.group(1)) if year_m else (date.today().year + (1 if date.today().month >= 11 else 0))
    matches = re.findall(
        r"\b(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
        text.lower(),
    )
    if len(matches) < 2:
        matches_rev = re.findall(
            r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(\d{1,2})\b",
            text.lower(),
        )
        matches = [(d, m) for m, d in matches_rev]
    if len(matches) >= 2:
        try:
            d1 = date(default_year, months[matches[0][1]], int(matches[0][0]))
            d2 = date(default_year, months[matches[1][1]], int(matches[1][0]))
            if d2 <= d1:
                d2 = date(default_year + 1, d2.month, d2.day)
            return d1.isoformat(), d2.isoformat()
        except ValueError:
            pass
    if len(iso) == 1:
        return iso[0], None
    return None, None


def _extract_budget_splits(text: str) -> dict[str, int]:
    """Extract explicit 4-way Plan & Launch budgets like 'travel ₹10,000, hotel ₹12,000, food ₹9,000, misc ₹5,000'."""
    splits: dict[str, int] = {}
    for label, key in (
        (r"travel", "travel_budget_inr"),
        (r"(?:hotel|stay)", "hotel_budget_inr"),
        (r"(?:food|dining|cafe[s]?)", "food_budget_inr"),
        (r"(?:misc|miscellaneous|local)", "misc_budget_inr"),
    ):
        m = re.search(rf"{label}\s*(?:budget)?\s*(?:is|of|:)?\s*₹?\s*([\d,]+)", text, flags=re.IGNORECASE)
        if m:
            val = int(m.group(1).replace(",", ""))
            if 500 <= val <= 500000:
                splits[key] = val
    return splits


def _extract_constraints(text: str) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    if "middle class" in lower or "middle-class" in lower:
        found.append("middle_class_family")
    if "family" in lower or "kids" in lower or "children" in lower:
        found.append("family_friendly")
    if "pure veg" in lower or "vegetarian" in lower or "veg dining" in lower:
        found.append("pure_veg")
    if "no overnight bus" in lower or "avoid overnight bus" in lower:
        found.append("no_overnight_bus")
    if "ac train" in lower or "3a" in lower or "2a" in lower:
        found.append("ac_train")
    if "relaxed" in lower or "low walking" in lower or "comfortable pace" in lower:
        found.append("relaxed_pace")
    if "breakfast" in lower:
        found.append("breakfast_included")
    return found


def _extract_mode(text: str) -> str | None:
    lower = text.lower()
    if any(w in lower for w in ("flight", "air", "plane", "fly")):
        return "FLIGHT"
    if any(w in lower for w in ("train", "rail", "irctc")):
        return "RAIL"
    if any(w in lower for w in ("bus", "volvo", "sleeper coach")):
        return "BUS"
    if any(w in lower for w in ("cab", "ola", "drive", "car")):
        return "DRIVE"
    return None


def _build_memory_context_block(
    *,
    memories: list[dict[str, Any]],
    past_bookings: dict[str, Any],
    behavior: dict[str, Any],
    emotion: EmotionSignal,
    plan_draft: dict[str, Any] | None = None,
) -> str:
    lines: list[str] = [
        f"CURRENT CONVERSATIONAL TONE CUE: label={emotion.label}, urgency={emotion.urgency}.",
        f"STYLE DIRECTIVE: {emotion.style_directive}",
    ]
    if plan_draft:
        lines.append(
            f"CURRENT PLAN & LAUNCH DRAFT: {json.dumps({k: v for k, v in plan_draft.items() if k != 'day_places'}, default=str)}"
        )
        missing = plan_draft.get("missing_fields") or []
        if missing:
            lines.append(f"MISSING REQUIRED DRAFT FIELDS: {', '.join(missing)} (NEVER invent dates!).")
    lines.append(
        "PLAN & LAUNCH AUTONOMOUS ORCHESTRATION RULES:\n"
        "- If the user asks to plan or book a trip (e.g., 'Book from Shimla to Amritsar'), ALWAYS call update_plan_draft immediately with every detail known so the live /plan wizard opens and fills step-by-step.\n"
        "- If departure_date or return_date is missing, DO NOT invent dates — ask concisely for the exact dates (and any other missing fields like travellers/budget/mode).\n"
        "- Once origin, destination, departure_date, return_date, travellers, and total_budget_inr are all known, autonomously call update_plan_draft AND launch_plan_and_orchestrate to execute the full multi-agent pipeline (LangGraph + OR-Tools + AutoGen specialists + catalog selection + booking proposal). Then clearly summarize every step executed and ask for explicit HITL confirmation before booking authorization/payment."
    )
    if memories:
        lines.append("RECALLED USER SEMANTIC MEMORIES:")
        for m in memories[:8]:
            lines.append(f"- [{m['memory_type']}] {m['content']}")
    if past_bookings.get("past_trips") or past_bookings.get("catalog_tickets"):
        lines.append(
            f"PAST RECORD: {len(past_bookings.get('past_trips', []))} trips, "
            f"{len(past_bookings.get('booking_proposals', []))} booking proposals, "
            f"{len(past_bookings.get('catalog_tickets', []))} issued tickets/vouchers."
        )
        for t in past_bookings.get("catalog_tickets", [])[:3]:
            lines.append(
                f"  * Ticket PNR={t.get('travel_pnr') or 'pending'} ({t.get('travel_mode')} {t.get('provider')}), "
                f"Hotel={t.get('hotel_name')} ({t.get('hotel_confirmation_code') or 'pending'}), ₹{t.get('total_amount_inr')}"
            )
    if behavior.get("frequent_tools"):
        top = ", ".join(f"{k}({v})" for k, v in behavior["frequent_tools"][:4])
        lines.append(f"RECENT BEHAVIOR PATTERNS: frequent tools [{top}].")
    return "\n".join(lines)


async def _fallback_plan_tools(
    text: str,
    trip: Trip | None,
    session: AsyncSession,
    cg_session: ChitraguptSession | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """Deterministic multi-step tool planner used when Gemini API is offline or in test mode."""
    lower = text.lower()
    origin, dest = _extract_route(text, trip)
    budget = _extract_budget_inr(text)
    dep_s, ret_s = _extract_dates(text)
    pax_m = re.search(
        r"(\d+)\s*(?:family\s*members?|members?|people|persons|travellers|travelers|pax|guests)",
        lower,
    )
    pax = int(pax_m.group(1)) if pax_m else None
    mode = _extract_mode(text)
    draft = dict(cg_session.plan_draft_json or {}) if cg_session else {}
    has_city_pair = sum(1 for c in _KNOWN_CITIES if c.lower() in lower) >= 2
    plan: list[tuple[str, dict[str, Any]]] = []

    if any(w in lower for w in ("past booking", "previous booking", "my tickets", "my bookings", "booking history", "past trips")):
        plan.append(("get_past_bookings", {}))
    if any(w in lower for w in ("what do you remember", "recall", "stored memory")):
        plan.append(("recall_user_memories", {"query": text, "limit": 8}))

    # Multi-turn Plan & Launch draft filling & autonomous orchestration
    budget_splits = _extract_budget_splits(text)
    constraints = _extract_constraints(text)
    is_plan_or_book_intent = (
        any(w in lower for w in ("book", "plan", "launch", "start trip", "complete all", "go ahead", "proceed"))
        or bool(dep_s and ret_s)
        or (bool(draft) and any(x is not None for x in (pax, budget, mode, dep_s)))
    )
    if is_plan_or_book_intent and not ("authorize" in lower and "booking" in lower):
        updates: dict[str, Any] = {}
        if has_city_pair:
            updates["origin"] = origin
            updates["destination"] = dest
        elif draft.get("origin"):
            updates["origin"] = draft["origin"]
            updates["destination"] = draft.get("destination")
        elif any(w in lower for w in ("book", "plan")) and dest:
            updates["origin"] = origin
            updates["destination"] = dest
        if dep_s:
            updates["departure_date"] = dep_s
        if ret_s:
            updates["return_date"] = ret_s
        if pax is not None:
            updates["travellers"] = pax
        if budget is not None:
            updates["total_budget_inr"] = budget
        if budget_splits:
            updates.update(budget_splits)
        if constraints:
            updates["constraints"] = constraints
        if mode is not None:
            updates["intercity_mode"] = mode

        if updates and ("compare" not in lower or has_city_pair or dep_s or "launch" in lower or "book" in lower or "plan" in lower):
            plan.append(("update_plan_draft", updates))
            merged_dep = updates.get("departure_date") or draft.get("departure_date")
            merged_ret = updates.get("return_date") or draft.get("return_date")
            merged_pax = updates.get("travellers") or draft.get("travellers")
            merged_bud = updates.get("total_budget_inr") or draft.get("total_budget_inr")
            merged_orig = updates.get("origin") or draft.get("origin")
            merged_dest = updates.get("destination") or draft.get("destination")
            if all((merged_orig, merged_dest, merged_dep, merged_ret, merged_pax, merged_bud)):
                if any(w in lower for w in ("launch", "book", "complete", "go ahead", "proceed", "create", "plan")):
                    plan.append(("launch_plan_and_orchestrate", updates))
            return plan[:6]

    if "compare" in lower and any(w in lower for w in ("flight", "train", "bus", "transport")):
        plan.append(("compare_transport_options", {"origin": origin, "destination": dest, "max_price_inr": budget}))
    else:
        if "flight" in lower:
            plan.append(("search_flights", {"origin": origin, "destination": dest, "max_price_inr": budget}))
        if "train" in lower or "rail" in lower or "irctc" in lower:
            plan.append(("search_trains", {"origin": origin, "destination": dest, "max_price_inr": budget}))
        if "bus" in lower:
            plan.append(("search_buses", {"origin": origin, "destination": dest, "max_price_inr": budget}))
    if "cab" in lower or "ola" in lower:
        plan.append(("search_cabs", {"pickup_name": f"{origin} Home", "drop_name": f"{origin} Airport"}))
    if "hotel" in lower or "stay" in lower:
        tool = "compare_hotels" if "compare" in lower else "search_hotels"
        plan.append((tool, {"city": dest, "max_nightly_inr": budget}))
    if any(w in lower for w in ("cafe", "restaurant", "food", "eat")):
        plan.append(("search_restaurants", {"destination": dest, "max_budget_per_day_inr": budget, "vegetarian_only": "veg" in lower}))
    if any(w in lower for w in ("attraction", "places to visit", "sightseeing")):
        plan.append(("search_attractions", {"destination": dest}))
    if any(w in lower for w in ("cost", "budget breakdown", "how much", "expense", "itinerary cost")) and trip:
        plan.append(("recalculate_budget", {}))
    if any(w in lower for w in ("specialist", "autogen", "budget analysis", "analyze budget")) and trip:
        plan.append(("run_specialist_analysis", {"specialist_kind": "budget_analysis", "focus_note": text[:160]}))
    if "show itinerary" in lower or "my itinerary" in lower:
        if trip:
            plan.append(("get_itinerary", {}))
    if "authorize" in lower and "booking" in lower and trip:
        from app.db.models.booking import BookingProposal
        prop = await session.scalar(
            select(BookingProposal).where(BookingProposal.trip_id == trip.id).order_by(BookingProposal.created_at.desc())
        )
        if prop is not None:
            plan.append(("authorize_booking", {"proposal_id": str(prop.id), "summary": text[:120]}))
    elif "approve" in lower and "itinerary" in lower and trip:
        plan.append(("approve_itinerary", {"feedback": "Approved via Chitragupt"}))
    elif "pay" in lower and "payment" in lower and trip:
        from app.db.models.booking import BookingProposal
        prop = await session.scalar(
            select(BookingProposal).where(BookingProposal.trip_id == trip.id).order_by(BookingProposal.created_at.desc())
        )
        if prop is not None:
            plan.append(("initiate_payment", {"proposal_id": str(prop.id), "amount_inr": round(prop.total_payable_paise / 100)}))
    if any(w in lower for w in ("open route", "route planner", "go to route")):
        plan.append(("navigate_page", {"page": "routes"}))
    elif any(w in lower for w in ("open mobility", "go to mobility")):
        plan.append(("navigate_page", {"page": "mobility"}))
    elif any(w in lower for w in ("open approval", "go to approval", "approve page")):
        plan.append(("navigate_page", {"page": "approvals"}))

    return plan[:6]


async def execute_chitragupt_command(
    *,
    session: AsyncSession,
    cg_session: ChitraguptSession,
    session_access_token: str,
    text: str,
    trip: Trip | None,
    run: WorkflowRun | None,
    runtime: WorkflowRuntime | None,
    current_page: str,
    language_code: str,
    source: str = "text",
    origin: str | None = None,
    destination: str | None = None,
) -> ChitraguptCommandResponse:
    """Run an autonomous multi-step command with memory, emotion awareness, and HITL safety."""
    emotion = analyze_emotion(text)
    saved_keys = await extract_and_store_memories_from_text(
        session,
        text=text,
        trip_id=trip.id if trip else None,
        source=source,
    )
    recalled = await recall_relevant_memories(session, query=text, limit=8)
    past_bookings = await get_past_bookings_context(session, limit=8)
    behavior = await get_behavior_summary(session, limit=20)

    await record_behavior_event(
        session,
        event_type="command",
        session_id=cg_session.id,
        trip_id=trip.id if trip else None,
        emotion_label=emotion.label,
        urgency_level=emotion.urgency,
        payload={"source": source, "page": current_page, "text_preview": text[:160]},
    )

    base_sys = build_chitragupt_system_instruction(
        trip=trip,
        run=run,
        language_code=language_code,
        current_page=current_page,
        origin=origin,
        destination=destination,
    )
    mem_block = _build_memory_context_block(
        memories=recalled,
        past_bookings=past_bookings,
        behavior=behavior,
        emotion=emotion,
        plan_draft=dict(cg_session.plan_draft_json or {}),
    )
    full_system_instruction = f"{base_sys}\n\nMEMORY & CONTEXT:\n{mem_block}"

    executed_tools: list[ChitraguptExecutedToolItem] = []
    ui_actions: list[ChitraguptUIAction] = []
    pending_confirmation: dict[str, Any] | None = None
    final_reply = ""
    engine: str = "fallback_planner"
    active_trip = trip

    # Try real Gemini multi-step function-calling loop when not in offline test mode
    api_key = settings.gemini_api_key.get_secret_value().strip() if settings.gemini_api_key else ""
    if settings.environment != "test" and api_key:
        try:
            client = genai.Client(api_key=api_key)
            decls = _gemini_function_declarations_v1()
            model_name = (
                settings.llm_model
                if settings.llm_model and settings.llm_model != "deterministic-mock"
                else "gemini-3.5-flash-lite"
            )
            # Load rolling multi-turn conversation history so slot-filling persists across turns
            contents: list[types.Content] = []
            for turn in list(cg_session.conversation_turns_json or [])[-16:]:
                role = "model" if turn.get("role") == "assistant" else "user"
                turn_text = str(turn.get("text") or "").strip()
                if turn_text:
                    contents.append(types.Content(role=role, parts=[types.Part.from_text(text=turn_text)]))
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=text)]))
            config = types.GenerateContentConfig(
                system_instruction=full_system_instruction,
                tools=[types.Tool(function_declarations=decls)],
                temperature=0.25,
                max_output_tokens=700,
            )

            for step_idx in range(6):
                resp = None
                last_exc: Exception | None = None
                for attempt in range(2):
                    try:
                        resp = client.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=config,
                        )
                        break
                    except Exception as call_exc:  # noqa: BLE001
                        last_exc = call_exc
                        msg = str(call_exc).lower()
                        if attempt == 0 and ("503" in msg or "unavailable" in msg or "429" in msg or "overloaded" in msg):
                            await asyncio.sleep(0.8)
                            continue
                        raise
                if resp is None and last_exc is not None:
                    raise last_exc
                assert resp is not None
                engine = "gemini_agentic"
                candidate = resp.candidates[0] if resp.candidates else None
                parts = list(candidate.content.parts or []) if candidate and candidate.content else []
                fn_calls = [p.function_call for p in parts if getattr(p, "function_call", None)]

                if not fn_calls:
                    text_parts = [p.text for p in parts if getattr(p, "text", None)]
                    final_reply = " ".join(text_parts).strip()
                    break

                contents.append(types.Content(role="model", parts=parts))
                tool_response_parts: list[types.Part] = []

                hitl_paused = False
                for fc in fn_calls:
                    tname = str(fc.name or "")
                    targs = dict(fc.args or {})
                    call_id = f"cmd-{step_idx}-{uuid4().hex[:6]}"
                    tool_res = await execute_chitragupt_tool(
                        session=session,
                        cg_session=cg_session,
                        tool_call_id=call_id,
                        tool_name=tname,
                        raw_arguments=targs,
                        trip=active_trip,
                        runtime=runtime,
                        idempotency_key=call_id,
                    )
                    if tool_res.ui_action.type == "bind_trip" and tool_res.ui_action.trip_id:
                        active_trip = await session.get(Trip, UUID(tool_res.ui_action.trip_id))
                    executed_tools.append(
                        ChitraguptExecutedToolItem(
                            audit_id=tool_res.audit_id,
                            tool_name=tname,
                            status=tool_res.status,
                            summary=tool_res.error or tool_res.confirmation_prompt or f"{tname} {tool_res.status}",
                            result=tool_res.result,
                        )
                    )
                    if tool_res.ui_action.type != "none":
                        ui_actions.append(tool_res.ui_action)
                    if tool_res.status == "awaiting_confirmation" and tool_res.confirmation_token:
                        pending_confirmation = {
                            "auditId": str(tool_res.audit_id),
                            "toolCallId": call_id,
                            "toolName": tname,
                            "prompt": tool_res.confirmation_prompt or f"Confirm {tname}?",
                            "summary": tool_res.confirmation_summary or {},
                            "confirmationToken": tool_res.confirmation_token,
                        }
                        launch_item = next(
                            (e for e in executed_tools if e.tool_name == "launch_plan_and_orchestrate" and e.status == "succeeded"),
                            None,
                        )
                        conf_prompt = tool_res.confirmation_prompt or f"Please confirm {tname.replace('_', ' ')} to proceed."
                        if launch_item and launch_item.result.get("launched"):
                            lr = launch_item.result
                            sel_t = lr.get("selected_transport") or {}
                            sel_h = lr.get("selected_hotel") or {}
                            final_reply = (
                                f"Orchestrated **{lr['origin']} → {lr['destination']}** "
                                f"({lr['departure_date']} to {lr['return_date']}, {lr['travellers']} travellers).\n"
                                f"- **Transport:** {sel_t.get('title', 'Selected')} (₹{sel_t.get('priceInr', 0):,})\n"
                                f"- **Hotel:** {sel_h.get('name', 'Selected')} (₹{sel_h.get('totalStayInr', 0):,})\n"
                                f"- **Package Total:** **₹{lr['package_total_inr']:,}** (within ₹{int(lr['total_budget_inr']):,} budget)\n\n"
                                f"{conf_prompt}"
                            )
                        else:
                            final_reply = conf_prompt
                        hitl_paused = True

                    tool_response_parts.append(
                        types.Part.from_function_response(
                            name=tname,
                            response={"status": tool_res.status, "result": tool_res.result, "error": tool_res.error},
                        )
                    )

                if hitl_paused:
                    break
                contents.append(types.Content(role="user", parts=tool_response_parts))
        except Exception as exc:  # noqa: BLE001
            logger.warning("chitragupt_command_gemini_fallback", extra={"error": str(exc)})
            engine = "fallback_planner"

    # Deterministic fallback planner if Gemini is offline, rate-limited (503/429), or mid-loop interrupted
    if not final_reply:
        already_launched = any(e.tool_name == "launch_plan_and_orchestrate" and e.status == "succeeded" for e in executed_tools)
        draft_now = dict(cg_session.plan_draft_json or {})
        wants_launch = any(w in text.lower() for w in ("launch", "complete all", "go ahead", "proceed", "book"))
        if not executed_tools:
            engine = "fallback_planner"
            planned = await _fallback_plan_tools(text, active_trip, session, cg_session=cg_session)
        elif (
            not already_launched
            and not pending_confirmation
            and draft_now.get("ready_to_launch")
            and wants_launch
            and any(e.tool_name == "update_plan_draft" for e in executed_tools)
        ):
            engine = "fallback_planner"
            planned = [("launch_plan_and_orchestrate", {})]
        else:
            planned = []

        for idx, (tname, targs) in enumerate(planned):
            call_id = f"fb-{idx}-{uuid4().hex[:6]}"
            tool_res = await execute_chitragupt_tool(
                session=session,
                cg_session=cg_session,
                tool_call_id=call_id,
                tool_name=tname,
                raw_arguments=targs,
                trip=active_trip,
                runtime=runtime,
                idempotency_key=call_id,
            )
            if tool_res.ui_action.type == "bind_trip" and tool_res.ui_action.trip_id:
                active_trip = await session.get(Trip, UUID(tool_res.ui_action.trip_id))
            executed_tools.append(
                ChitraguptExecutedToolItem(
                    audit_id=tool_res.audit_id,
                    tool_name=tname,
                    status=tool_res.status,
                    summary=tool_res.error or tool_res.confirmation_prompt or f"{tname} {tool_res.status}",
                    result=tool_res.result,
                )
            )
            if tool_res.ui_action.type != "none":
                ui_actions.append(tool_res.ui_action)
            if tool_res.status == "awaiting_confirmation" and tool_res.confirmation_token:
                pending_confirmation = {
                    "auditId": str(tool_res.audit_id),
                    "toolCallId": call_id,
                    "toolName": tname,
                    "prompt": tool_res.confirmation_prompt or f"Confirm {tname}?",
                    "summary": tool_res.confirmation_summary or {},
                    "confirmationToken": tool_res.confirmation_token,
                }
                final_reply = tool_res.confirmation_prompt or f"Please confirm {tname.replace('_', ' ')}."
                break

        if not final_reply:
            prefix = (
                "Got it — handling that right away. "
                if emotion.label in ("hurried", "frustrated")
                else "Understood! "
                if emotion.label == "excited"
                else ""
            )
            if executed_tools:
                draft_state = dict(cg_session.plan_draft_json or {})
                missing = draft_state.get("missing_fields") or []
                launched_item = next((e for e in executed_tools if e.tool_name == "launch_plan_and_orchestrate" and e.status == "succeeded"), None)
                if launched_item and launched_item.result.get("launched"):
                    lr = launched_item.result
                    sel_t = lr.get("selected_transport") or {}
                    sel_h = lr.get("selected_hotel") or {}
                    final_reply = (
                        f"{prefix}Done! I completed all Plan & Launch steps and launched multi-agent orchestration for "
                        f"**{lr['origin']} → {lr['destination']}** ({lr['departure_date']} to {lr['return_date']}, "
                        f"{lr['travellers']} travellers). Selected **{sel_t.get('title', 'transport')}** + "
                        f"**{sel_h.get('name', 'hotel')}** (package total: **₹{lr['package_total_inr']:,}**). "
                        f"Your day-by-day itinerary is now live. Would you like me to approve the itinerary, authorize the booking, and proceed to payment?"
                    )
                elif missing and any(e.tool_name == "update_plan_draft" for e in executed_tools):
                    nice_missing = ", ".join(m.replace("_", " ").replace(" inr", "") for m in missing)
                    final_reply = (
                        f"{prefix}I've opened Plan & Launch and filled in **{draft_state.get('origin', '')} → "
                        f"{draft_state.get('destination', '')}**. To continue, please tell me: {nice_missing}."
                    )
                else:
                    summaries = "; ".join(f"{e.tool_name.replace('_', ' ')} ({e.status})" for e in executed_tools)
                    final_reply = f"{prefix}Done. I executed: {summaries}."
                if saved_keys:
                    final_reply += f" I also saved {len(saved_keys)} preference(s) to my memory."
            elif saved_keys:
                final_reply = f"{prefix}I've remembered your preferences ({', '.join(saved_keys)}) for future trips."
            else:
                final_reply = (
                    f"{prefix}I'm ready to act. Tell me to plan a trip, search/compare flights, trains, buses, hotels, "
                    "or cafes, check past bookings, run a budget analysis, or remember your preferences."
                )

    # Persist both turns in unified PostgreSQL conversation history when trip exists
    if active_trip is not None:
        try:
            u_res = await submit_user_message(
                session,
                active_trip.id,
                ConversationMessageCreateRequest(content=text, idempotency_key=f"cg-cmd-u-{uuid4().hex[:10]}"),
            )
            u_msg = await session.get(ConversationMessage, u_res.message_id)
            if u_msg is not None:
                u_msg.status = "completed"
                u_msg.metadata_json = {**(u_msg.metadata_json or {}), "source": source, "emotion": emotion.label}
            a_res = await submit_user_message(
                session,
                active_trip.id,
                ConversationMessageCreateRequest(content=final_reply, idempotency_key=f"cg-cmd-a-{uuid4().hex[:10]}"),
            )
            a_msg = await session.get(ConversationMessage, a_res.message_id)
            if a_msg is not None:
                a_msg.role = "assistant"
                a_msg.status = "completed"
                a_msg.metadata_json = {
                    **(a_msg.metadata_json or {}),
                    "source": source,
                    "engine": engine,
                    "tools": [t.tool_name for t in executed_tools],
                }
            cg_session.conversation_id = u_res.conversation_id
        except Exception:
            pass

    # Persist rolling multi-turn conversation history on ChitraguptSession (works even before trip_id exists!)
    turns = list(cg_session.conversation_turns_json or [])
    turns.append({"role": "user", "text": text[:1200]})
    turns.append({"role": "assistant", "text": final_reply[:1600]})
    cg_session.conversation_turns_json = turns[-24:]
    flag_modified(cg_session, "conversation_turns_json")
    await session.flush()

    return ChitraguptCommandResponse(
        session_id=cg_session.id,
        session_access_token=session_access_token,
        reply=final_reply,
        engine="gemini_agentic" if engine == "gemini_agentic" else "fallback_planner",
        emotion=emotion.to_dict(),
        recalled_memories_count=len(recalled),
        saved_memory_keys=saved_keys,
        executed_tools=executed_tools,
        ui_actions=ui_actions,
        pending_confirmation=pending_confirmation,
        plan_draft=dict(cg_session.plan_draft_json or {}),
        trip_id=active_trip.id if active_trip else None,
    )
