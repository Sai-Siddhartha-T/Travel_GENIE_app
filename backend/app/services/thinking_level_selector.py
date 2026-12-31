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
    safe_fallback: ThinkingLevelStr = (
        fallback
        if fallback in SUPPORTED_THINKING_LEVELS
        else (
            settings.chitragupt_default_thinking_level
            if settings.chitragupt_default_thinking_level in SUPPORTED_THINKING_LEVELS
            else "medium"
        )
    )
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


def _detect_conflicts(lower: str) -> list[str]:
    conflicts: list[str] = []
    if any(w in lower for w in ("luxury", "5 star", "5-star", "five star")) and (
        re.search(r"(?:under|below|max|within)\s*₹?\s*(?:[1-2],?\d{3}|[5-9]\d{2})\b", lower)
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
        return ThinkingLevelDecision(
            thinking_level=lvl,
            complexity_score=0.5,
            task_type="configured_default",
            requires_optimization=False,
            reason="Automatic thinking selection disabled via CHITRAGUPT_AUTO_THINKING=false",
            confidence=1.0,
            ui_label=UI_LABELS[lvl],
            should_recreate_live_session=False,
        )

    if explicit_override:
        lvl = normalize_thinking_level(explicit_override)
        return ThinkingLevelDecision(
            thinking_level=lvl,
            complexity_score={"minimal": 0.1, "low": 0.3, "medium": 0.6, "high": 0.9}[lvl],
            task_type="explicit_override",
            requires_optimization=lvl in ("medium", "high"),
            reason=f"Explicit validated override: {lvl}",
            confidence=1.0,
            ui_label=UI_LABELS[lvl],
            should_recreate_live_session=False,
        )

    clean = (text or "").strip()
    lower = clean.lower().rstrip("!.?,;:")
    words = lower.split()

    cities_mentioned = {
        "bengaluru" if c == "bangalore" else ("mysuru" if c == "mysore" else c)
        for c in _KNOWN_CITIES
        if re.search(rf"\b{re.escape(c)}\b", lower)
    }
    conflicts = _detect_conflicts(lower)
    constraint_count = _count_constraints(lower)
    recent_history = list(history or [])[-6:]
    recent_text = " ".join(str(h.get("text") or h.get("content") or "").lower() for h in recent_history)
    draft_active = bool(plan_draft and (plan_draft.get("origin") or plan_draft.get("destination")))
    draft_has_missing = bool(plan_draft and plan_draft.get("missing_fields"))

    # 1. HIGH — Multi-city optimization, conflicting constraints, major restructuring, complex combo
    is_multi_city = (
        len(cities_mentioned) >= 3
        or any(p in lower for p in ("multi-city", "multi city", "multiple cities", "3 cities", "three cities", "4 cities", "four cities"))
    )
    is_restructure = any(
        p in lower
        for p in ("restructure", "replan everything", "rebuild the whole", "overhaul", "reorganize entire", "redo the entire")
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
    is_complex_combo = combined_modes >= 4 and (constraint_count >= 2 or "optimi" in lower or "schedule" in lower)

    if conflicts:
        return ThinkingLevelDecision(
            thinking_level="high",
            complexity_score=0.92,
            task_type="conflicting_constraints",
            requires_optimization=True,
            reason=f"Conflicting travel constraints detected ({', '.join(conflicts)})",
            confidence=0.93,
            ui_label=UI_LABELS["high"],
            should_recreate_live_session=False,
        )
    if is_multi_city:
        return ThinkingLevelDecision(
            thinking_level="high",
            complexity_score=0.94,
            task_type="multi_city_optimization",
            requires_optimization=True,
            reason=f"Multi-city itinerary optimization ({len(cities_mentioned)} cities referenced)",
            confidence=0.95,
            ui_label=UI_LABELS["high"],
            should_recreate_live_session=False,
        )
    if is_restructure:
        return ThinkingLevelDecision(
            thinking_level="high",
            complexity_score=0.88,
            task_type="trip_restructuring",
            requires_optimization=True,
            reason="Major trip restructuring and dependent replanning requested",
            confidence=0.9,
            ui_label=UI_LABELS["high"],
            should_recreate_live_session=False,
        )
    if is_complex_combo:
        return ThinkingLevelDecision(
            thinking_level="high",
            complexity_score=0.86,
            task_type="complex_multi_modal_optimization",
            requires_optimization=True,
            reason=f"Complex combination of {combined_modes} travel domains with {constraint_count} constraints",
            confidence=0.89,
            ui_label=UI_LABELS["high"],
            should_recreate_live_session=False,
        )

    # 2. MINIMAL — Pure greetings, acknowledgements, simple conversational turns (no task keywords & not filling draft)
    has_task_keyword = any(
        w in lower
        for w in (
            "trip", "itinerary", "flight", "train", "bus", "cab", "ola", "hotel", "stay",
            "cafe", "restaurant", "food", "attraction", "place", "budget", "cost", "book",
            "pay", "approve", "day ", "swap", "move", "remove", "add ", "compare", "plan",
            "launch", "cheaper", "expensive", "remember", "memory", "past", "ticket", "pnr",
            "destination", "where", "find", "search", "show", "open", "route", "optimi",
        )
    )
    if (lower in _GREETINGS or lower in _ACKNOWLEDGEMENTS) and not (draft_has_missing and re.search(r"\d", lower)):
        return ThinkingLevelDecision(
            thinking_level="minimal",
            complexity_score=0.08,
            task_type="greeting" if lower in _GREETINGS else "acknowledgement",
            requires_optimization=False,
            reason="Simple greeting or acknowledgement with no tool or optimization dependency",
            confidence=0.97,
            ui_label=UI_LABELS["minimal"],
            should_recreate_live_session=False,
        )
    if not has_task_keyword and not draft_active and not has_active_trip and len(words) <= 6 and any(
        p in lower for p in ("who ", "what time", "how's it", "are you there", "repeat that", "say again", "bye", "goodnight")
    ):
        return ThinkingLevelDecision(
            thinking_level="minimal",
            complexity_score=0.14,
            task_type="conversational_followup",
            requires_optimization=False,
            reason="Lightweight conversational query requiring low-latency reply",
            confidence=0.88,
            ui_label=UI_LABELS["minimal"],
            should_recreate_live_session=False,
        )

    # 3. Context-aware elevation for short follow-ups inside an active trip / optimization / draft flow
    if not has_task_keyword and (has_active_trip or draft_active):
        if any(w in lower for w in ("cheaper", "less expensive", "tighter", "earlier", "later", "swap", "another", "change")):
            return ThinkingLevelDecision(
                thinking_level="medium",
                complexity_score=0.64,
                task_type="itinerary_modification",
                requires_optimization=True,
                reason="Context-aware modification follow-up on active trip or plan draft",
                confidence=0.86,
                ui_label=UI_LABELS["medium"],
                should_recreate_live_session=False,
            )
        if draft_has_missing and (re.search(r"\d{4}-\d{2}-\d{2}", lower) or re.search(r"\b\d{1,2}\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", lower)):
            return ThinkingLevelDecision(
                thinking_level="medium",
                complexity_score=0.58,
                task_type="plan_slot_fill",
                requires_optimization=False,
                reason="Date slot-fill continuing an active Plan & Launch orchestration draft",
                confidence=0.9,
                ui_label=UI_LABELS["medium"],
                should_recreate_live_session=False,
            )
        if "multi-city" in recent_text or "conflict" in recent_text:
            return ThinkingLevelDecision(
                thinking_level="high",
                complexity_score=0.82,
                task_type="complex_followup",
                requires_optimization=True,
                reason="Follow-up continuing an active high-complexity optimization conversation",
                confidence=0.82,
                ui_label=UI_LABELS["high"],
                should_recreate_live_session=False,
            )

    # 4. MEDIUM — Full itinerary generation, day-wise modification, comparisons, budget allocation, multi-constraint, booking
    if any(p in lower for p in ("compare", "side by side", "vs ", "versus", "which is better")):
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.62,
            task_type="comparison",
            requires_optimization=False,
            reason="Comparing multiple transport or hotel options against budget/preferences",
            confidence=0.9,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )
    if any(p in lower for p in ("modify", "remove ", "drop ", "move ", "reschedule", "add ", "swap ", "replace ", "shift ", "make it cheaper", "less expensive", "adjust budget")) and (has_active_trip or "itinerary" in lower or "day " in lower or "museum" in lower or "budget" in lower):
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.68,
            task_type="itinerary_modification",
            requires_optimization=True,
            reason="Itinerary or budget modification with dependent scheduling constraints",
            confidence=0.9,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )
    if any(p in lower for p in ("plan ", "launch", "create itinerary", "full itinerary", "complete all", "generate itinerary", "book a trip", "book from")) or (
        re.search(r"\b\d+\s*-?\s*day\b", lower) and any(w in lower for w in ("trip", "itinerary", "tour", "travel"))
    ):
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.72,
            task_type="itinerary_generation",
            requires_optimization=True,
            reason=f"Full itinerary generation/orchestration ({constraint_count} constraints detected)",
            confidence=0.91,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )
    if any(p in lower for p in ("allocate", "split budget", "cost breakdown", "budget breakdown", "recalculate budget", "analyze budget", "specialist")):
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.63,
            task_type="budget_allocation",
            requires_optimization=True,
            reason="Budget allocation or specialist analysis across trip categories",
            confidence=0.88,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )
    if any(p in lower for p in ("approve", "authorize", "initiate payment", "booking proposal", "pay ")):
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.6,
            task_type="booking_action",
            requires_optimization=False,
            reason="Authorization/booking workflow requiring careful HITL safety checks",
            confidence=0.92,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )
    if constraint_count >= 2:
        return ThinkingLevelDecision(
            thinking_level="medium",
            complexity_score=0.66,
            task_type="constrained_search",
            requires_optimization=False,
            reason=f"Request combines {constraint_count} constraints requiring balanced filtering",
            confidence=0.85,
            ui_label=UI_LABELS["medium"],
            should_recreate_live_session=False,
        )

    # 5. LOW — Simple discovery, hotel/restaurant/attraction/transport searches, straightforward filters
    if any(w in lower for w in ("hotel", "hotels", "stay", "resort", "lodge")):
        return ThinkingLevelDecision(
            thinking_level="low",
            complexity_score=0.28,
            task_type="hotel_search",
            requires_optimization=False,
            reason="Straightforward hotel lookup/filtering without multi-day optimization",
            confidence=0.9,
            ui_label=UI_LABELS["low"],
            should_recreate_live_session=False,
        )
    if any(w in lower for w in ("restaurant", "restaurants", "cafe", "cafes", "food", "dining", "eat")):
        return ThinkingLevelDecision(
            thinking_level="low",
            complexity_score=0.26,
            task_type="restaurant_search",
            requires_optimization=False,
            reason="Simple restaurant or cafe discovery query",
            confidence=0.9,
            ui_label=UI_LABELS["low"],
            should_recreate_live_session=False,
        )
    if any(w in lower for w in ("flight", "flights", "train", "trains", "bus", "buses", "cab", "ola", "rail", "irctc")):
        return ThinkingLevelDecision(
            thinking_level="low",
            complexity_score=0.31,
            task_type="transport_query",
            requires_optimization=False,
            reason="Straightforward transport option lookup",
            confidence=0.89,
            ui_label=UI_LABELS["low"],
            should_recreate_live_session=False,
        )
    if any(w in lower for w in ("attraction", "attractions", "places to visit", "sightseeing", "destination", "explore", "discover", "cities", "visit ")):
        return ThinkingLevelDecision(
            thinking_level="low",
            complexity_score=0.25,
            task_type="destination_discovery",
            requires_optimization=False,
            reason="Simple destination or attraction discovery query",
            confidence=0.88,
            ui_label=UI_LABELS["low"],
            should_recreate_live_session=False,
        )
    if any(w in lower for w in ("past booking", "my tickets", "my bookings", "remember", "recall", "show itinerary", "my itinerary", "status", "open ", "go to ")):
        return ThinkingLevelDecision(
            thinking_level="low",
            complexity_score=0.24,
            task_type="lookup_or_navigation",
            requires_optimization=False,
            reason="Direct read/lookup or UI navigation action",
            confidence=0.87,
            ui_label=UI_LABELS["low"],
            should_recreate_live_session=False,
        )

    # 6. Safe fallback: MEDIUM whenever classification is ambiguous or uncertain
    return ThinkingLevelDecision(
        thinking_level=normalize_thinking_level(settings.chitragupt_default_thinking_level, fallback="medium"),
        complexity_score=0.5,
        task_type="ambiguous_request",
        requires_optimization=False,
        reason="Ambiguous or unclassified request — defaulting safely to medium thinking",
        confidence=0.55,
        ui_label=UI_LABELS[normalize_thinking_level(settings.chitragupt_default_thinking_level, fallback="medium")],
        should_recreate_live_session=False,
    )
