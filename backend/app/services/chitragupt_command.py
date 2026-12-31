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
import time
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
from app.services.chitragupt_brain import (
    ask_unified_brain,
    build_full_trip_knowledge_context,
    format_knowledge_block,
)
from app.services.chitragupt_emotion import EmotionSignal, analyze_emotion
from app.services.chitragupt_live import build_chitragupt_system_instruction
from app.services.chitragupt_memory import (
    extract_and_store_memories_from_text,
    get_behavior_summary,
    get_past_bookings_context,
    recall_relevant_memories,
    record_behavior_event,
    record_intent_signal,
)
from app.services.chitragupt_screen_tools import (
    LANGUAGE_ALIASES,
    sanitize_screen_state,
)
from app.services.chitragupt_tools import (
    TOOL_REGISTRY,
    execute_chitragupt_tool,
)
from app.services.conversation import submit_user_message
from app.services.thinking_level_selector import (
    select_thinking_level,
    to_generate_content_thinking_level,
)
from app.workflows.runtime import WorkflowRuntime

logger = logging.getLogger("travel_genie.chitragupt.command")

from app.data.destinations import FIFTY_DESTINATIONS

_KNOWN_CITIES = list(
    dict.fromkeys(
        [d.name for d in FIFTY_DESTINATIONS]
        + [a.title() for d in FIFTY_DESTINATIONS for a in d.aliases if len(a) >= 4]
    )
)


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
        m = re.search(rf"\b{label}\s*(?:budget)?\s*(?:is|of|:)?\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)", text, flags=re.IGNORECASE)
        if m:
            raw_num = m.group(1).replace(",", "")
            if raw_num.isdigit():
                val = int(raw_num)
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
        "PLAN & LAUNCH CHECKPOINT-BY-CHECKPOINT AUTONOMOUS RULES:\n"
        "- If starting a trip from City A to City B on Discover OS (no draft yet, or cities changing), call `select_discover_cities(origin, destination, auto_launch=True)` so the user sees both cities select live on Discover OS and Launch Trip OS open /plan at Dates.\n"
        "- Walk checkpoints ONE natural question at a time when details are missing:\n"
        "  dates -> travellers -> travel_budget (+ mode or cost_efficient) -> hotel_budget (+ best_rated/budget_friendly) -> food_budget (+ best options) -> misc_budget -> places (user list OR `auto_fill_places`) -> review.\n"
        "- STRICT CHECKPOINT STOP RULE: When the user answers ONLY the current checkpoint (e.g., '3000' for misc_budget, '5000' for food_budget, '3' for travellers), call ONLY `update_plan_draft` for that single field, STOP, and ask the next checkpoint question (after `misc_budget` ALWAYS stop at Step 5 Places; after `auto_fill_places` ALWAYS stop at Step 6 Review and ask whether to Create trip, Download it, or Change any step). ONLY chain `launch_plan_and_orchestrate` automatically if the user gave ALL trip details in one single command OR explicitly said 'create trip' / 'launch it' / 'complete all steps'.\n"
        "- If user says 'most cost-efficient' / 'budget friendly' travel mode -> pass `transport_strategy='cost_efficient'`.\n"
        "- If user says 'best hotel' / 'better rating' -> pass `hotel_strategy='best_rated'`.\n"
        "- If user says 'choose best places' / 'auto fill places' -> call `auto_fill_places(advance_to_review=True)`.\n"
        "- If user says 'download it' / 'download plan' -> call `download_plan`.\n"
        "- If user says 'change dates / travellers / travel mode / hotel / food / misc / places' -> call `jump_to_checkpoint` (and `update_plan_draft` if new value given).\n"
        "- If user says 'create trip' / 'launch' (or provides ALL details in one single command) -> call `launch_plan_and_orchestrate`.\n"
        "- NEVER invent missing dates! Support all 12 Gemini Live 1 languages & code-switching."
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

    # 0. Ola live ride booking (ask destination if missing; HITL confirm BEFORE opening Ola!)
    if any(w in lower for w in ("book ola", "ola cab", "book a cab", "get an ola", "call ola", "ola ride", "book cab")):
        to_m = re.search(r"\b(?:to|drop(?:\s+at)?|towards)\s+([a-zA-Z0-9\s,'-]{2,80})$", text.strip(), flags=re.IGNORECASE)
        if to_m:
            drop = to_m.group(1).strip().rstrip(".,!")
            cat = "auto" if "auto" in lower else ("economy_suv" if "suv" in lower else ("compact" if "mini" in lower else "economy_sedan"))
            plan.append(("prepare_ola_ride", {"drop_name": drop, "category": cat, "when": "now"}))
        else:
            plan.append(("ask_ola_destination", {}))
        return plan

    # 0b. Direct 5-page trip workspace controls (Day-by-Day, Route Insights, Mobility, Assistant, Approvals)
    day_m = re.search(r"\bday\s*(\d{1,2})\b", lower)
    if day_m and any(w in lower for w in ("show", "open", "go to", "switch", "view")):
        plan.append(("focus_itinerary_view", {"day": int(day_m.group(1))}))
        return plan
    if any(p in lower for p in ("route insight", "route planner", "total distance", "driving time", "how far are my stops")):
        plan.append(("get_route_insights", {}))
        return plan
    if any(p in lower for p in ("open assistant", "conversation history", "go to assistant")):
        plan.append(("navigate_page", {"page": "assistant"}))
        return plan

    # 0c. Live Screen Awareness & Universal Micro-Control commands (all pages, modes, 12 languages, 50 cities)
    if any(p in lower for p in ("what's on my screen", "whats on my screen", "what is on my screen", "read my screen", "see my screen", "current screen")):
        plan.append(("get_screen_state", {}))
        return plan

    if any(p in lower for p in ("swap cities", "swap origin", "reverse cities", "switch origin and destination")):
        plan.append(("trigger_ui_control", {"control": "swap_cities"}))
        return plan

    if any(p in lower for p in ("browse cities", "show all cities", "open city list", "open cities")):
        plan.append(("trigger_ui_control", {"control": "open_browse_cities"}))
        return plan
    if any(p in lower for p in ("close city list", "close cities", "hide city list")):
        plan.append(("trigger_ui_control", {"control": "close_browse_cities"}))
        return plan

    if any(p in lower for p in ("switch language", "change language", "set language", "speak in ", "language to ")):
        for alias_k in sorted(LANGUAGE_ALIASES.keys(), key=len, reverse=True):
            if re.search(rf"\b{re.escape(alias_k)}\b", lower):
                plan.append(("set_ui_language", {"language": alias_k}))
                return plan

    if any(p in lower for p in ("explore one city", "within city mode", "within-city mode", "single city mode")):
        dest_one = next((c for c in _KNOWN_CITIES if re.search(rf"\b{re.escape(c.casefold())}\b", lower)), None)
        plan.append(("set_planning_mode", {"mode": "within_city", "destination": dest_one}))
        return plan
    if any(p in lower for p in ("multi city mode", "multi-city mode", "multi destination mode", "multi-destination mode")):
        plan.append(("set_planning_mode", {"mode": "multi_destination"}))
        return plan
    if any(p in lower for p in ("city to city mode", "city-to-city mode")):
        plan.append(("set_planning_mode", {"mode": "city_to_city"}))
        return plan

    # Explicit "set Pune to Hyderabad" / "change route to Pune to Hyderabad"
    if has_city_pair and any(p in lower for p in ("set ", "change ", "switch ", "select ", "put ")) and not dep_s and not budget and not pax and "compare" not in lower:
        plan.append(("select_discover_cities", {"origin": origin, "destination": dest, "auto_launch": True}))
        return plan

    # Single-city origin/destination patch on any page ("change destination to Hyderabad", "set origin to Mumbai")
    single_dest_m = re.search(r"\b(?:set|change|switch|update)\s+(?:my\s+)?(origin|destination|starting\s+city)\s+(?:to|as)\s+([a-z][a-z\s]{1,30}?)(?:[.,!]|$)", lower)
    if single_dest_m:
        from app.data.destinations import resolve_destination as _rd_s
        sp_s = _rd_s(single_dest_m.group(2).strip())
        if sp_s is not None:
            f_key = "origin" if single_dest_m.group(1).startswith(("origin", "starting")) else "destination"
            plan.append(("patch_screen_field", {"field": f_key, "value": sp_s.name}))
            return plan

    # 0. Interactive Plan & Launch quick commands: Download, Auto-Fill Places, Jump to Edit Checkpoint, Create Trip
    if any(p in lower for p in ("download it", "download plan", "download my plan", "save plan json", "export plan")):
        plan.append(("download_plan", {}))
        return plan

    if any(p in lower for p in ("auto fill", "autofill", "choose places", "best places", "pick best places", "choose best places", "fill places")):
        plan.append(("auto_fill_places", {"destination": draft.get("destination") or dest, "advance_to_review": True}))
        return plan

    if any(p in lower for p in ("change ", "edit ", "update ", "switch ", "modify ")):
        cp_map = (
            ("date", "dates"), ("traveller", "travellers"), ("traveler", "travellers"), ("people", "travellers"),
            ("travel mode", "travel_budget"), ("transport", "travel_budget"), ("flight", "travel_budget"),
            ("train", "travel_budget"), ("bus", "travel_budget"), ("hotel", "hotel_budget"),
            ("food", "food_budget"), ("cafe", "food_budget"), ("misc", "misc_budget"),
            ("place", "places"), ("city", "cities"), ("cities", "cities"),
        )
        matched_cp = next((cp for kw, cp in cp_map if kw in lower), None)
        if matched_cp and draft:
            plan.append(("jump_to_checkpoint", {"checkpoint": matched_cp}))
            edit_updates: dict[str, Any] = {"active_checkpoint": matched_cp}
            if dep_s:
                edit_updates["departure_date"] = dep_s
            if ret_s:
                edit_updates["return_date"] = ret_s
            if pax is not None:
                edit_updates["travellers"] = pax
            if mode is not None:
                edit_updates["intercity_mode"] = mode
            if budget is not None:
                bkey = matched_cp + "_inr" if matched_cp.endswith("_budget") else "total_budget_inr"
                edit_updates[bkey] = budget
            if len(edit_updates) > 1:
                plan.append(("update_plan_draft", edit_updates))
            return plan

    # Explicit "create trip" when draft ready
    if any(p in lower for p in ("create trip", "launch trip", "launch it", "confirm and launch", "create the trip")) and draft.get("origin") and draft.get("destination") and draft.get("departure_date") and draft.get("return_date"):
        plan.append(("launch_plan_and_orchestrate", {}))
        return plan

    # Active-trip replanning & progress commands
    if any(p in lower for p in ("replan", "remaining days", "remaining itinerary", "change my remaining", "update remaining")):
        rem_b = _extract_budget_inr(text)
        ext_m = re.search(r"extend\D{0,12}(\d{1,2})\s*day", lower)
        sh_m = re.search(r"shorten\D{0,12}(\d{1,2})\s*day", lower)
        delta_d = int(ext_m.group(1)) if ext_m else (-int(sh_m.group(1)) if sh_m else None)
        day_m = re.search(r"\bday\s*(\d{1,2})\b", lower)
        if trip is not None and day_m and "remaining" not in lower and delta_d is None:
            plan.append(("replan_selected_day", {"day": int(day_m.group(1)), "instruction": text, "remaining_budget_inr": rem_b}))
            return plan
        if trip is not None and "skip " in lower:
            skip_city = next((c for c in _KNOWN_CITIES if c.casefold() in lower), None)
            if skip_city:
                plan.append(("replan_remaining_destinations", {"instruction": text, "skip_destination": skip_city, "remaining_budget_inr": rem_b}))
                return plan
        if trip is not None:
            plan.append(("replan_remaining_days", {"instruction": text, "remaining_budget_inr": rem_b, "extend_or_shorten_days": delta_d}))
            return plan

    if trip is not None and any(p in lower for p in ("what changed", "compare plan", "compare version", "previous itinerary")):
        plan.append(("compare_itinerary_versions", {"from_version": 1}))
        return plan

    if trip is not None and "restore" in lower and ("version" in lower or "plan" in lower or "original" in lower):
        vm = re.search(r"v(?:ersion)?\s*(\d+)", lower)
        plan.append(("restore_itinerary_version", {"version": int(vm.group(1)) if vm else 1}))
        return plan

    if trip is not None and any(p in lower for p in ("trip progress", "my progress", "remaining budget")):
        plan.append(("calculate_remaining_trip_budget" if "budget" in lower else "get_trip_progress", {}))
        return plan

    # Multi-destination editing commands (add / remove / reorder / update duration) on active trip
    if trip is not None:
        m_add = re.search(r"\badd\s+([a-z][a-z\s]{1,28}?)(?:\s+after\s+([a-z][a-z\s]{1,28}))?(?:\s+for\s+(\d{1,2})\s*days?)?(?:[.,]|$)", lower)
        if m_add and "activity" not in lower and "place" not in lower and "stop" not in lower:
            add_raw = m_add.group(1).strip()
            after_raw = m_add.group(2).strip() if m_add.group(2) else None
            stay_d = int(m_add.group(3)) if m_add.group(3) else 2
            from app.data.destinations import resolve_destination as _rd
            sp_add = _rd(add_raw)
            if sp_add is not None:
                sp_after = _rd(after_raw) if after_raw else None
                plan.append((
                    "add_destination_to_trip",
                    {
                        "destination": sp_add.name,
                        "stay_days": stay_d,
                        "after_destination": sp_after.name if sp_after else None,
                    },
                ))
                return plan

        m_rem = re.search(r"\b(?:remove|drop|delete)\s+([a-z][a-z\s]{1,28}?)(?:\s+and\s+extend\s+(?:my\s+)?([a-z][a-z\s]{1,28}?)(?:\s+stay)?\s+by\s+(\d{1,2})\s*days?)?(?:[.,]|$)", lower)
        if m_rem and "activity" not in lower and "museum" not in lower and "stop" not in lower:
            from app.data.destinations import resolve_destination as _rd
            sp_rem = _rd(m_rem.group(1).strip())
            if sp_rem is not None:
                sp_ext = _rd(m_rem.group(2).strip()) if m_rem.group(2) else None
                plan.append((
                    "remove_destination_from_trip",
                    {
                        "destination": sp_rem.name,
                        "extend_destination": sp_ext.name if sp_ext else None,
                        "extra_days": int(m_rem.group(3)) if m_rem.group(3) else 0,
                    },
                ))
                return plan

        m_dur = re.search(r"\b(?:spend|stay|change)\s+(?:(\d{1,2})\s*days?\s+in\s+([a-z][a-z\s]{1,28})|([a-z][a-z\s]{1,28}?)(?:\s+stay)?\s+to\s+(\d{1,2})\s*days?)", lower)
        if m_dur:
            from app.data.destinations import resolve_destination as _rd
            days_val = int(m_dur.group(1) or m_dur.group(4))
            city_raw = (m_dur.group(2) or m_dur.group(3) or "").strip()
            sp_dur = _rd(city_raw)
            if sp_dur is not None:
                plan.append(("update_destination_duration", {"destination": sp_dur.name, "stay_days": days_val}))
                return plan

        m_done = re.search(r"\b(?:finished|completed|done with|mark)\s+([a-z0-9][a-z0-9\s'-]{2,40}?)(?:\s+as\s+(?:done|completed|complete))?(?:\s+on\s+day\s+(\d{1,2}))?(?:[.,]|$)", lower)
        if m_done and any(w in lower for w in ("finished", "completed", "done", "complete")):
            place_nm = m_done.group(1).strip()
            if place_nm not in ("the first", "first", "day", "trip", "it", "this"):
                plan.append(("mark_activity_completed", {"place_name": place_nm.title(), "day": int(m_done.group(2)) if m_done.group(2) else 1}))
                return plan

        m_skip = re.search(r"\bskip\s+([a-z0-9][a-z0-9\s'-]{2,40}?)(?:\s+on\s+day\s+(\d{1,2}))?(?:[.,]|$)", lower)
        if m_skip and "next destination" not in lower and "destination" not in lower:
            place_nm = m_skip.group(1).strip()
            from app.data.destinations import resolve_destination as _rd
            if _rd(place_nm) is None:
                plan.append(("mark_activity_skipped", {"place_name": place_nm.title(), "day": int(m_skip.group(2)) if m_skip.group(2) else 1}))
                return plan

        if any(w in lower for w in ("reorder", "swap ")):
            from app.data.destinations import resolve_destination as _rd
            found_order: list[tuple[int, str]] = []
            seen_ids: set[str] = set()
            for c in sorted(_KNOWN_CITIES, key=len, reverse=True):
                cl = c.casefold()
                if re.search(rf"\b{re.escape(cl)}\b", lower):
                    sp = _rd(c)
                    if sp and sp.id not in seen_ids:
                        seen_ids.add(sp.id)
                        found_order.append((lower.index(cl), sp.name))
            found_order.sort(key=lambda pair: pair[0])
            if len(found_order) >= 2:
                plan.append(("reorder_trip_destinations", {"destinations_order": [x[1] for x in found_order]}))
                return plan

    # Multi-destination command (3+ distinct cities mentioned in one utterance)
    ordered_cities: list[str] = []
    seen_low: set[str] = set()
    for c in sorted(_KNOWN_CITIES, key=len, reverse=True):
        cl = c.casefold()
        if re.search(rf"\b{re.escape(cl)}\b", lower) and cl not in seen_low:
            pos = lower.index(cl)
            seen_low.add(cl)
            ordered_cities.append((pos, c))  # type: ignore[arg-type]
    ordered_cities.sort(key=lambda pair: pair[0])  # type: ignore[index]
    uniq_names = [pair[1] for pair in ordered_cities]  # type: ignore[index]
    # Deduplicate aliases resolving to same destination ID
    from app.data.destinations import resolve_destination as _rd
    deduped_dests: list[str] = []
    deduped_ids: set[str] = set()
    for nm in uniq_names:
        sp = _rd(nm)
        key = sp.id if sp else nm.casefold()
        if key not in deduped_ids:
            deduped_ids.add(key)
            deduped_dests.append(sp.name if sp else nm)

    if len(deduped_dests) >= 3 and any(w in lower for w in ("plan", "trip", "journey", "cover", "covering", "itinerary", "multi")):
        plan.append(("create_multi_destination_trip", {"destinations": deduped_dests, "total_budget": float(budget or 35000), "travellers": int(pax or 2)}))
        return plan

    # Single-city Within-City command (exactly 1 city + explore/sightseeing/within-city phrasing)
    if len(deduped_dests) == 1 and not has_city_pair and any(p in lower for p in ("explore ", "sightseeing", "within city", "within-city", "day trip in", "days in ", "weekend in ")):
        days_m = re.search(r"(\d{1,2})[\s-]*days?", lower)
        plan.append((
            "create_within_city_trip",
            {
                "destination": deduped_dests[0],
                "days": int(days_m.group(1)) if days_m else (2 if "weekend" in lower else 3),
                "budget": float(budget or 15000),
                "travellers": int(pax or 2),
            },
        ))
        return plan

    # Discover OS city selection -> auto-launch into Plan & Launch Dates checkpoint
    is_start_route_intent = (
        has_city_pair
        and any(w in lower for w in ("plan", "book", "trip", "itinerary", "travel", "start", "yaatra", "safar", "chalo"))
        and not dep_s
        and not budget
        and not pax
        and "compare" not in lower
    )
    if is_start_route_intent:
        plan.append(("select_discover_cities", {"origin": origin, "destination": dest, "auto_launch": True}))
        return plan

    # Multi-turn Plan & Launch draft filling & autonomous orchestration
    budget_splits = _extract_budget_splits(text)
    constraints = _extract_constraints(text)
    solo_amount_m = re.search(r"(?:rs\.?|inr|₹)?\s*(\d[\d,]{2,6})\b", lower)
    solo_amount = int(solo_amount_m.group(1).replace(",", "")) if (solo_amount_m and not dep_s) else None
    solo_num_m = re.fullmatch(r"\s*(\d{1,2})\s*", lower)
    active_cp = draft.get("next_checkpoint") or draft.get("active_checkpoint")

    # Handle bare conversational replies matching the current checkpoint (e.g. "3" for travellers, "6000" for travel budget!)
    wants_launch_now = any(w in lower for w in ("launch", "create trip", "complete all", "go ahead"))
    if active_cp == "travellers" and (pax is not None or solo_num_m) and budget is None and mode is None and not wants_launch_now and not budget_splits:
        val = pax if pax is not None else int(solo_num_m.group(1))
        plan.append(("update_plan_draft", {"travellers": val}))
        return plan
    if active_cp in ("travel_budget", "hotel_budget", "food_budget", "misc_budget") and (budget is not None or solo_amount is not None) and not wants_launch_now and not budget_splits:
        amt = budget if budget is not None else solo_amount
        upd: dict[str, Any] = {f"{active_cp}_inr": amt}
        if mode is not None:
            upd["intercity_mode"] = mode
        if any(p in lower for p in ("cost efficient", "cost-efficient", "budget friendly", "budget-friendly", "cheapest", "most efficient")):
            upd["transport_strategy"] = "cost_efficient"
        if any(p in lower for p in ("best rating", "better rating", "best hotel", "highest rated", "best rated")):
            upd["hotel_strategy"] = "best_rated"
        if constraints:
            upd["constraints"] = constraints
        plan.append(("update_plan_draft", upd))
        return plan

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
        if any(p in lower for p in ("cost efficient", "cost-efficient", "cheapest")):
            updates["transport_strategy"] = "cost_efficient"
        if any(p in lower for p in ("best rating", "better rating", "best hotel", "best rated")):
            updates["hotel_strategy"] = "best_rated"

        if updates and ("compare" not in lower or has_city_pair or dep_s or "launch" in lower or "book" in lower or "plan" in lower):
            plan.append(("update_plan_draft", updates))
            merged_dep = updates.get("departure_date") or draft.get("departure_date")
            merged_ret = updates.get("return_date") or draft.get("return_date")
            merged_pax = updates.get("travellers") or draft.get("travellers")
            merged_bud = updates.get("total_budget_inr") or draft.get("total_budget_inr") or (
                all(k in {**draft, **updates} for k in ("travel_budget", "hotel_budget", "food_budget", "misc_budget"))
            )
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
    screen_state: dict[str, Any] | None = None,
) -> ChitraguptCommandResponse:
    """Run an autonomous multi-step command with live screen awareness, auto thinking-level selection, memory, emotion awareness & HITL safety."""
    started_at = time.perf_counter()
    clean_screen = sanitize_screen_state(screen_state) if screen_state else None
    owner_profile_id = cg_session.owner_profile_id or (
        trip.owner_profile_id if trip and trip.owner_profile_id else (f"trip:{trip.id}" if trip else f"guest:{cg_session.id}")
    )
    if not cg_session.owner_profile_id:
        cg_session.owner_profile_id = owner_profile_id
    auth_trip_ids = [trip.id] if trip is not None else None

    emotion = analyze_emotion(text)
    thinking_decision = select_thinking_level(
        text,
        has_active_trip=trip is not None,
        history=list(cg_session.conversation_turns_json or []),
        plan_draft=dict(cg_session.plan_draft_json or {}),
    )
    logger.info(
        "chitragupt_thinking_selected",
        extra={
            "session_id": str(cg_session.id),
            "thinking_level": thinking_decision.thinking_level,
            "task_type": thinking_decision.task_type,
            "complexity_score": thinking_decision.complexity_score,
            "confidence": thinking_decision.confidence,
            "requires_optimization": thinking_decision.requires_optimization,
            "reason": thinking_decision.reason,
        },
    )
    saved_keys = await extract_and_store_memories_from_text(
        session,
        profile_id=owner_profile_id,
        text=text,
        trip_id=trip.id if trip else None,
        source=source,
    )
    recalled = await recall_relevant_memories(session, profile_id=owner_profile_id, query=text, limit=8)
    past_bookings = await get_past_bookings_context(
        session, profile_id=owner_profile_id, authorized_trip_ids=auth_trip_ids, limit=8
    )
    behavior = await get_behavior_summary(session, profile_id=owner_profile_id, limit=20)
    full_knowledge = await build_full_trip_knowledge_context(
        session, query=text, profile_id=owner_profile_id, trip=trip, run=run
    )

    await record_intent_signal(
        session,
        profile_id=owner_profile_id,
        intent=thinking_decision.task_type,
        text_preview=text,
        emotion_label=emotion.label,
        urgency_level=emotion.urgency,
        session_id=cg_session.id,
        trip_id=trip.id if trip else None,
    )

    await record_behavior_event(
        session,
        profile_id=owner_profile_id,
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
        screen_state=clean_screen,
    )
    mem_block = _build_memory_context_block(
        memories=recalled,
        past_bookings=past_bookings,
        behavior=behavior,
        emotion=emotion,
        plan_draft=dict(cg_session.plan_draft_json or {}),
    )
    knowledge_block = format_knowledge_block(full_knowledge)
    full_system_instruction = (
        f"{base_sys}\n\nMEMORY & CONTEXT:\n{mem_block}"
        + (f"\n\nFULL OS KNOWLEDGE (LIVE ITINERARY, ROUTES, HABITS & PAST PLANS):\n{knowledge_block}" if knowledge_block else "")
        + "\n\nLIVE OLA & WORLD KNOWLEDGE RULES:\n"
        "- If user says 'book ola' WITHOUT a destination, call `ask_ola_destination`.\n"
        "- If user says 'book ola to <destination>', call `prepare_ola_ride` (HITL confirmation card pops up before opening Ola!).\n"
        "- For any outside-world question (weather, visas, news, history, best time, trivia), call `search_world_knowledge` (uses live SerpApi + Gemini/Groq/Ollama).\n"
        "- For route distances, leg timings, or insights, call `get_route_insights`.\n"
        "- To switch Day 1..N or focus a stop on the live Day-by-Day Itinerary map & card, call `focus_itinerary_view`."
    )

    executed_tools: list[ChitraguptExecutedToolItem] = []
    ui_actions: list[ChitraguptUIAction] = []
    pending_confirmation: dict[str, Any] | None = None
    final_reply = ""
    engine: str = "fallback_planner"
    brain_provider: str = "gemini"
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
            config_kwargs: dict[str, Any] = {
                "system_instruction": full_system_instruction,
                "tools": [types.Tool(function_declarations=decls)],
                "temperature": 0.25,
                "max_output_tokens": 900 if thinking_decision.thinking_level == "high" else 700,
            }
            try:
                gc_level = to_generate_content_thinking_level(thinking_decision.thinking_level)
                config_kwargs["thinking_config"] = types.ThinkingConfig(
                    thinking_level=getattr(types.ThinkingLevel, gc_level, types.ThinkingLevel.MEDIUM)
                )
            except Exception:
                logger.warning("thinking_config_unsupported_fallback", extra={"level": thinking_decision.thinking_level})
            config = types.GenerateContentConfig(**config_kwargs)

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
                        if attempt == 0 and "thinking" in msg and config.thinking_config is not None:
                            logger.warning("model_rejected_thinking_config_retrying", extra={"model": model_name, "level": thinking_decision.thinking_level})
                            config_kwargs.pop("thinking_config", None)
                            config = types.GenerateContentConfig(**config_kwargs)
                            continue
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
                        screen_state=clean_screen,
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
                screen_state=clean_screen,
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
                elif any(e.tool_name == "download_plan" for e in executed_tools):
                    final_reply = f"{prefix}Downloading your current Plan & Launch itinerary JSON now!"
                elif any(e.tool_name == "auto_fill_places" for e in executed_tools):
                    final_reply = (
                        f"{prefix}Done! I auto-filled the best places in **{draft_state.get('destination', '')}** across all days "
                        f"and moved to **Review**. Say **Create trip** to launch, **Download it**, or tell me anything to change!"
                    )
                elif any(e.tool_name == "jump_to_checkpoint" for e in executed_tools):
                    cp = str(draft_state.get("active_checkpoint") or "dates").replace("_", " ")
                    final_reply = f"{prefix}Opened the **{cp}** checkpoint — tell me the new details you'd like!"
                elif any(e.tool_name == "get_screen_state" and e.status == "succeeded" for e in executed_tools):
                    sc_item = next((e for e in executed_tools if e.tool_name == "get_screen_state"), None)
                    sc = (sc_item.result or {}).get("screen_state", {}) if sc_item else {}
                    pg = sc.get("page") or sc.get("route") or "unknown"
                    pm = str(sc.get("planning_mode") or "city_to_city").replace("_", " ")
                    o_c = sc.get("origin") or "unset"
                    d_c = sc.get("destination") or "unset"
                    stp = f", Step {int(sc['wizard_step']) + 1} ({sc.get('wizard_step_label', '')})" if sc.get("wizard_step") is not None else ""
                    final_reply = f"{prefix}On your screen right now: **{pg}** ({pm}), route **{o_c} → {d_c}**{stp}."
                elif any(e.tool_name == "set_ui_language" and e.status == "succeeded" for e in executed_tools):
                    lg = next((e for e in executed_tools if e.tool_name == "set_ui_language"), None)
                    final_reply = f"{prefix}Switched the app language to **{(lg.result or {}).get('language_name', 'selected language')}**."
                elif any(e.tool_name == "set_planning_mode" and e.status == "succeeded" for e in executed_tools):
                    pm_item = next((e for e in executed_tools if e.tool_name == "set_planning_mode"), None)
                    pm_lbl = str((pm_item.result or {}).get("planning_mode", "")).replace("_", " ")
                    final_reply = f"{prefix}Switched planning mode to **{pm_lbl}**."
                elif any(e.tool_name == "select_discover_cities" for e in executed_tools):
                    final_reply = (
                        f"{prefix}Selected **{draft_state.get('origin', '')} → {draft_state.get('destination', '')}** on Discover OS "
                        f"and launched Plan & Launch. **What dates are you planning for?**"
                    )
                elif missing and any(e.tool_name == "update_plan_draft" for e in executed_tools):
                    cp = str(draft_state.get("next_checkpoint") or "")
                    cp_prompts = {
                        "dates": "What departure and return dates are you planning for?",
                        "travellers": "How many travellers are joining?",
                        "travel_budget": "What is your **travel mode budget** in INR? (You can specify flight, train, bus, cab — or say pick the most cost-efficient mode.)",
                        "hotel_budget": f"Got it! Selected **{((draft_state.get('selected_transport') or {}).get('title') or draft_state.get('intercity_mode', 'transport'))}**. Now, what is your **hotel staying budget** in INR? (Say 'best rated' if you want me to pick the best hotel inside your budget.)",
                        "food_budget": f"Picked **{((draft_state.get('selected_hotel') or {}).get('name') or 'hotel')}** inside budget. What is your **food & cafes budget** in INR?",
                        "misc_budget": "Great, saved top cafes & restaurants! What is your **miscellaneous budget** in INR (local cabs, tickets, buffer)?",
                        "places": "Would you like to name specific places day-wise, or should I **AI Auto-Fill** the best places for your planned days?",
                        "review": "All checkpoints are complete! Say **Create trip** to launch optimization, **Download it**, or ask me to edit any step.",
                    }
                    final_reply = f"{prefix}{cp_prompts.get(cp, 'Let me know the next detail to continue!')}"
                else:
                    summaries = "; ".join(f"{e.tool_name.replace('_', ' ')} ({e.status})" for e in executed_tools)
                    final_reply = f"{prefix}Done. I executed: {summaries}."
                if saved_keys:
                    final_reply += f" I also saved {len(saved_keys)} preference(s) to my memory."
            elif saved_keys:
                final_reply = f"{prefix}I've remembered your preferences ({', '.join(saved_keys)}) for future trips."
            else:
                # Route open-ended / outside-world / general questions to unified Multi-LLM Brain (Gemini -> Groq -> Ollama + SerpApi)
                answer, used_provider, _web = await ask_unified_brain(
                    question=text,
                    system_instruction=full_system_instruction,
                    use_web_search=any(w in text.lower() for w in ("weather", "visa", "news", "best time", "festival", "open today", "who is", "what is", "why ", "how ", "history")),
                )
                brain_provider = used_provider
                final_reply = f"{prefix}{answer}"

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

    elapsed_ms = int((time.perf_counter() - started_at) * 1000)
    logger.info(
        "chitragupt_command_completed",
        extra={
            "session_id": str(cg_session.id),
            "engine": engine,
            "thinking_level": thinking_decision.thinking_level,
            "task_type": thinking_decision.task_type,
            "tools_count": len(executed_tools),
            "duration_ms": elapsed_ms,
        },
    )

    return ChitraguptCommandResponse(
        session_id=cg_session.id,
        session_access_token=session_access_token,
        reply=final_reply,
        engine="gemini_agentic" if engine == "gemini_agentic" else "fallback_planner",
        brain_provider=brain_provider,
        emotion=emotion.to_dict(),
        thinking=thinking_decision.to_public_metadata(status="completed"),
        recalled_memories_count=len(recalled),
        saved_memory_keys=saved_keys,
        executed_tools=executed_tools,
        ui_actions=ui_actions,
        pending_confirmation=pending_confirmation,
        plan_draft=dict(cg_session.plan_draft_json or {}),
        trip_id=active_trip.id if active_trip else None,
        screen_state_summary=clean_screen,
    )
