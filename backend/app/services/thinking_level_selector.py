"""Automatic Complexity-Based Thinking-Level Orchestration for GENIE — CHITRAGUPT.

Deterministically classifies every incoming request using intent, active trip/draft
context, constraint count, cross-step dependencies, optimization needs, and
multi-city / conflict indicators — WITHOUT adding an extra LLM call per turn
and WITHOUT deciding based solely on message length.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger("travel_genie.chitragupt.thinking")

ThinkingLevelStr = Literal["minimal", "low", "medium", "high"]
SUPPORTED_THINKING_LEVELS: tuple[ThinkingLevelStr, ...] = (
    "minimal",
    "low",
    "medium",
    "high",
)

UI_LABELS: dict[ThinkingLevelStr, str] = {
    "minimal": "Quick response",
    "low": "Quick response",
    "medium": "Standard reasoning",
    "high": "Deep planning",
}

from app.data.destinations import FIFTY_DESTINATIONS

_KNOWN_CITIES = tuple(
    dict.fromkeys(
        [d.id.casefold() for d in FIFTY_DESTINATIONS]
        + [d.name.casefold() for d in FIFTY_DESTINATIONS]
        + [a.casefold() for d in FIFTY_DESTINATIONS for a in d.aliases if len(a) >= 4]
        + ["kerala", "ladakh"]
    )
)

_GREETINGS = frozenset({
    "hi", "hello", "hey", "namaste", "hola", "hii", "heyy",
    "good morning", "good afternoon", "good evening",
    "how are you", "who are you", "what can you do",
})

_ACKNOWLEDGEMENTS = frozenset({
    "ok", "okay", "sure", "thanks", "thank you", "got it", "great",
    "cool", "nice", "yes", "yep", "yeah", "no", "nope", "alright",
    "understood", "sounds good", "perfect", "fine", "done",
})


class ThinkingLevelDecision(BaseModel):
    """Structured internal classification result (never exposes chain-of-thought)."""

    thinking_level: ThinkingLevelStr = "medium"
    complexity_score: float = Field(ge=0.0, le=1.0)
    task_type: str
    requires_optimization: bool = False
    reason: str
    confidence: float = Field(ge=0.0, le=1.0)
    ui_label: str = "Standard reasoning"
    should_recreate_live_session: bool = False

    def to_public_metadata(self, *, status: str = "completed") -> dict[str, Any]:
        """Safe metadata for frontend status badges (no internal reasoning trace)."""
        return {
            "thinking_level": self.thinking_level,
            "task_type": self.task_type,
            "ui_label": self.ui_label,
            "status": status,
        }


def normalize_thinking_level(raw: str | None, *, fallback: ThinkingLevelStr | None = None) -> ThinkingLevelStr:
    """Validate and normalize a lowercase thinking level for Live Interactions API."""
    if fallback in SUPPORTED_THINKING_LEVELS:
        safe_fallback: ThinkingLevelStr = fallback  # type: ignore[assignment]
    elif settings.chitragupt_default_thinking_level in SUPPORTED_THINKING_LEVELS:
        safe_fallback = settings.chitragupt_default_thinking_level  # type: ignore[assignment]
    else:
        safe_fallback = "medium"
    if not raw:
        return safe_fallback
    norm = str(raw).strip().lower()
    if norm in SUPPORTED_THINKING_LEVELS:
        return norm  # type: ignore[return-value]
    logger.warning("unsupported_thinking_level_fallback", extra={"requested": norm, "fallback": safe_fallback})
    return safe_fallback


def to_generate_content_thinking_level(level: str | None) -> str:
    """Map lowercase Live Interactions level to uppercase GenerateContent ThinkingLevel."""
    return normalize_thinking_level(level).upper()


_LOW_BUDGET_RES = (
    re.compile(r"\b(?:under|below|max|within)[ \t]*₹[ \t]*([0-9,]+)\b"),
    re.compile(r"\b(?:under|below|max|within)[ \t]+([0-9,]+)\b"),
)


def _has_low_budget_phrase(lower: str) -> bool:
    for rx in _LOW_BUDGET_RES:
        for m in rx.finditer(lower):
            digits = m.group(1).replace(",", "")
            if digits.isdigit() and 500 <= int(digits) <= 2999:
                return True
    return False


def _detect_conflicts(lower: str) -> list[str]:
    conflicts: list[str] = []
    if any(w in lower for w in ("luxury", "5 star", "5-star", "five star")) and (
        _has_low_budget_phrase(lower)
        or "super cheap" in lower
        or "dirt cheap" in lower
        or "tiny budget" in lower
    ):
        conflicts.append("luxury_vs_low_budget")
    if ("flight" in lower or "fly" in lower) and any(
        w in lower for w in ("no flight", "avoid flight", "don't fly", "no flying", "without flying")
    ):
        conflicts.append("contradictory_flight_constraint")
    if "no overnight" in lower and ("overnight train" in lower or "overnight bus" in lower):
        conflicts.append("contradictory_overnight_constraint")
    if any(w in lower for w in ("conflict", "contradict", "impossible", "tight schedule", "both cheap and luxury", "cheapest luxury")):
        conflicts.append("explicit_conflict_signal")
    if ("morning" in lower and "no morning" in lower) or ("direct" in lower and "layover" in lower):
        conflicts.append("schedule_conflict")
    return conflicts


def _count_constraints(lower: str) -> int:
    hits = 0
    for pattern in (
        r"(?:under|below|within|max|budget)\s*₹?\s*[\d,]+",
        r"(?:veg|vegetarian|vegan|jain)",
        r"(?:family|kids|children|senior|elderly|wheelchair)",
        r"(?:no overnight|avoid overnight|avoid bus|no bus)",
        r"(?:ac train|3a|2a|direct|non-stop|window seat|lower berth)",
        r"(?:relaxed|low walking|packed|early start|late start|morning only|breakfast)",
        r"(?:4-?star|5-?star|boutique|value hotel|near center|near beach|heritage)",
    ):
        if re.search(pattern, lower):
            hits += 1
    return hits


def _decision(
    level: ThinkingLevelStr,
    complexity_score: float,
    task_type: str,
    requires_optimization: bool,
    reason: str,
    confidence: float,
) -> ThinkingLevelDecision:
    return ThinkingLevelDecision(
        thinking_level=level,
        complexity_score=complexity_score,
        task_type=task_type,
        requires_optimization=requires_optimization,
        reason=reason,
        confidence=confidence,
        ui_label=UI_LABELS[level],
        should_recreate_live_session=False,
    )


def _classify_high_complexity(
    lower: str,
    cities_mentioned: set[str],
    conflicts: list[str],
    constraint_count: int,
) -> ThinkingLevelDecision | None:
    if conflicts:
        return _decision(
            "high", 0.92, "conflicting_constraints", True,
            f"Conflicting travel constraints detected ({', '.join(conflicts)})", 0.93,
        )
    is_multi_city = len(cities_mentioned) >= 3 or any(
        p in lower for p in ("multi-city", "multi city", "multiple cities", "3 cities", "three cities", "4 cities", "four cities")
    )
    if is_multi_city:
        return _decision(
            "high", 0.94, "multi_city_optimization", True,
            f"Multi-city itinerary optimization ({len(cities_mentioned)} cities referenced)", 0.95,
        )
    if any(p in lower for p in ("restructure", "replan everything", "rebuild the whole", "overhaul", "reorganize entire", "redo the entire")):
        return _decision(
            "high", 0.88, "trip_restructuring", True,
            "Major trip restructuring and dependent replanning requested", 0.9,
        )
    combined_modes = sum(
        1 for grp in (
            ("flight", "flights", "fly"),
            ("train", "trains", "rail", "irctc"),
            ("bus", "buses", "volvo"),
            ("hotel", "hotels", "stay"),
            ("attraction", "attractions", "places", "itinerary", "sightseeing"),
            ("transfer", "transfers", "cab", "ola"),
        )
        if any(tok in lower for tok in grp)
    )
    if combined_modes >= 4 and (constraint_count >= 2 or "optimi" in lower or "schedule" in lower):
        return _decision(
            "high", 0.86, "complex_multi_modal_optimization", True,
            f"Complex combination of {combined_modes} travel domains with {constraint_count} constraints", 0.89,
        )
    return None


def _classify_minimal_turn(
    lower: str,
    words: list[str],
    *,
    has_task_keyword: bool,
    draft_active: bool,
    draft_has_missing: bool,
    has_active_trip: bool,
) -> ThinkingLevelDecision | None:
    if (lower in _GREETINGS or lower in _ACKNOWLEDGEMENTS) and not (draft_has_missing and re.search(r"\d", lower)):
        task = "greeting" if lower in _GREETINGS else "acknowledgement"
        return _decision(
            "minimal", 0.08, task, False,
            "Simple greeting or acknowledgement with no tool or optimization dependency", 0.97,
        )
    if not has_task_keyword and not draft_active and not has_active_trip and len(words) <= 6 and any(
        p in lower for p in ("who ", "what time", "how's it", "are you there", "repeat that", "say again", "bye", "goodnight")
    ):
        return _decision(
            "minimal", 0.14, "conversational_followup", False,
            "Lightweight conversational query requiring low-latency reply", 0.88,
        )
    return None


def _classify_active_followup(
    lower: str,
    recent_text: str,
    *,
    draft_has_missing: bool,
) -> ThinkingLevelDecision | None:
    if any(w in lower for w in ("cheaper", "less expensive", "tighter", "earlier", "later", "swap", "another", "change")):
        return _decision(
            "medium", 0.64, "itinerary_modification", True,
            "Context-aware modification follow-up on active trip or plan draft", 0.86,
        )
    if draft_has_missing and (
        re.search(r"\d{4}-\d{2}-\d{2}", lower)
        or re.search(r"\b\d{1,2}\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", lower)
    ):
        return _decision(
            "medium", 0.58, "plan_slot_fill", False,
            "Date slot-fill continuing an active Plan & Launch orchestration draft", 0.9,
        )
    if "multi-city" in recent_text or "conflict" in recent_text:
        return _decision(
            "high", 0.82, "complex_followup", True,
            "Follow-up continuing an active high-complexity optimization conversation", 0.82,
        )
    return None


def _classify_medium_turn(
    lower: str,
    constraint_count: int,
    *,
    has_active_trip: bool,
) -> ThinkingLevelDecision | None:
    if any(p in lower for p in ("compare", "side by side", "vs ", "versus", "which is better")):
        return _decision(
            "medium", 0.62, "comparison", False,
            "Comparing multiple transport or hotel options against budget/preferences", 0.9,
        )
    mod_kw = ("modify", "remove ", "drop ", "move ", "reschedule", "add ", "swap ", "replace ", "shift ", "make it cheaper", "less expensive", "adjust budget")
    if any(p in lower for p in mod_kw) and (has_active_trip or any(k in lower for k in ("itinerary", "day ", "museum", "budget"))):
        return _decision(
            "medium", 0.68, "itinerary_modification", True,
            "Itinerary or budget modification with dependent scheduling constraints", 0.9,
        )
    gen_kw = ("plan ", "launch", "create itinerary", "full itinerary", "complete all", "generate itinerary", "book a trip", "book from")
    if any(p in lower for p in gen_kw) or (
        re.search(r"\b\d+(?:[ \t]*-[ \t]*|[ \t]*)day\b", lower)
        and any(w in lower for w in ("trip", "itinerary", "tour", "travel"))
    ):
        return _decision(
            "medium", 0.72, "itinerary_generation", True,
            f"Full itinerary generation/orchestration ({constraint_count} constraints detected)", 0.91,
        )
    if any(p in lower for p in ("allocate", "split budget", "cost breakdown", "budget breakdown", "recalculate budget", "analyze budget", "specialist")):
        return _decision(
            "medium", 0.63, "budget_allocation", True,
            "Budget allocation or specialist analysis across trip categories", 0.88,
        )
    if any(p in lower for p in ("approve", "authorize", "initiate payment", "booking proposal", "pay ")):
        return _decision(
            "medium", 0.6, "booking_action", False,
            "Authorization/booking workflow requiring careful HITL safety checks", 0.92,
        )
    if constraint_count >= 2:
        return _decision(
            "medium", 0.66, "constrained_search", False,
            f"Request combines {constraint_count} constraints requiring balanced filtering", 0.85,
        )
    return None


def _classify_low_turn(lower: str) -> ThinkingLevelDecision | None:
    rules: tuple[tuple[tuple[str, ...], float, str, str, float], ...] = (
        (("hotel", "hotels", "stay", "resort", "lodge"), 0.28, "hotel_search", "Straightforward hotel lookup/filtering without multi-day optimization", 0.9),
        (("restaurant", "restaurants", "cafe", "cafes", "food", "dining", "eat"), 0.26, "restaurant_search", "Simple restaurant or cafe discovery query", 0.9),
        (("flight", "flights", "train", "trains", "bus", "buses", "cab", "ola", "rail", "irctc"), 0.31, "transport_query", "Straightforward transport option lookup", 0.89),
        (("attraction", "attractions", "places to visit", "sightseeing", "destination", "explore", "discover", "cities", "visit "), 0.25, "destination_discovery", "Simple destination or attraction discovery query", 0.88),
        (("past booking", "my tickets", "my bookings", "remember", "recall", "show itinerary", "my itinerary", "status", "open ", "go to "), 0.24, "lookup_or_navigation", "Direct read/lookup or UI navigation action", 0.87),
    )
    for keywords, score, task_type, reason, confidence in rules:
        if any(kw in lower for kw in keywords):
            return _decision("low", score, task_type, False, reason, confidence)
    return None


def _canonical_city_token(city: str) -> str:
    if city == "bangalore":
        return "bengaluru"
    if city == "mysore":
        return "mysuru"
    return city


def _extract_turn_context(
    lower: str,
    history: list[dict[str, Any]] | None,
    plan_draft: dict[str, Any] | None,
) -> tuple[set[str], list[str], int, str, bool, bool]:
    cities = {
        _canonical_city_token(c)
        for c in _KNOWN_CITIES
        if re.search(rf"\b{re.escape(c)}\b", lower)
    }
    conflicts = _detect_conflicts(lower)
    constraint_count = _count_constraints(lower)
    recent_text = " ".join(str(h.get("text") or h.get("content") or "").lower() for h in list(history or [])[-6:])
    draft_active = bool(plan_draft and (plan_draft.get("origin") or plan_draft.get("destination")))
    draft_has_missing = bool(plan_draft and plan_draft.get("missing_fields"))
    return cities, conflicts, constraint_count, recent_text, draft_active, draft_has_missing


_TASK_KEYWORDS: tuple[str, ...] = (
    "trip", "itinerary", "flight", "train", "bus", "cab", "ola", "hotel", "stay",
    "cafe", "restaurant", "food", "attraction", "place", "budget", "cost", "book",
    "pay", "approve", "day ", "swap", "move", "remove", "add ", "compare", "plan",
    "launch", "cheaper", "expensive", "remember", "memory", "past", "ticket", "pnr",
    "destination", "where", "find", "search", "show", "open", "route", "optimi",
)


def select_thinking_level(
    text: str,
    *,
    has_active_trip: bool = False,
    history: list[dict[str, Any]] | None = None,
    plan_draft: dict[str, Any] | None = None,
    explicit_override: str | None = None,
) -> ThinkingLevelDecision:
    """Deterministically select minimal / low / medium / high thinking level."""
    if not settings.chitragupt_auto_thinking:
        lvl = normalize_thinking_level(settings.chitragupt_default_thinking_level)
        return _decision(lvl, 0.5, "configured_default", False, "Automatic thinking selection disabled via CHITRAGUPT_AUTO_THINKING=false", 1.0)
    if explicit_override:
        lvl = normalize_thinking_level(explicit_override)
        return _decision(
            lvl, {"minimal": 0.1, "low": 0.3, "medium": 0.6, "high": 0.9}[lvl],
            "explicit_override", lvl in ("medium", "high"), f"Explicit validated override: {lvl}", 1.0,
        )

    lower = (text or "").strip().lower().rstrip("!.?,;:")
    cities, conflicts, constraint_count, recent_text, draft_active, draft_has_missing = _extract_turn_context(
        lower, history, plan_draft
    )
    has_task_keyword = any(w in lower for w in _TASK_KEYWORDS)

    candidates = (
        _classify_high_complexity(lower, cities, conflicts, constraint_count),
        _classify_minimal_turn(
            lower, lower.split(),
            has_task_keyword=has_task_keyword, draft_active=draft_active,
            draft_has_missing=draft_has_missing, has_active_trip=has_active_trip,
        ),
        (
            _classify_active_followup(lower, recent_text, draft_has_missing=draft_has_missing)
            if (not has_task_keyword and (has_active_trip or draft_active))
            else None
        ),
        _classify_medium_turn(lower, constraint_count, has_active_trip=has_active_trip),
        _classify_low_turn(lower),
    )
    for decision in candidates:
        if decision is not None:
            return decision

    fallback_lvl = normalize_thinking_level(settings.chitragupt_default_thinking_level, fallback="medium")
    return _decision(
        fallback_lvl, 0.5, "ambiguous_request", False,
        "Ambiguous or unclassified request — defaulting safely to medium thinking", 0.55,
    )
