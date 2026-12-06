"""Natural-language itinerary modification extraction (Milestone 7.5)."""

import re
from typing import Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.llm.contracts import LLMProvider, LLMRequest
from app.llm.exceptions import LLMProviderError
from app.llm.registry import default_registry
from app.schemas.attraction import Attraction
from app.schemas.modification import ItineraryModification


class ModificationExtractionError(RuntimeError):
    """Raised when the configured LLM provider fails during extraction."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ModificationExtractionResult(BaseModel):
    """Strict structured output from NL modification extraction."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "clarification_needed", "rejected"]
    operations: list[ItineraryModification] = Field(default_factory=list)
    clarification_question: str | None = None
    ambiguity_reason: str | None = None
    summary: str | None = None


def _norm(text: str) -> str:
    return " ".join(text.strip().casefold().split())


def _resolve_trip_attraction(
    ref: str,
    known_visits: Sequence[dict],
    known_attractions: Sequence[Attraction],
) -> tuple[str | None, list[str]]:
    """Resolve a natural-language attraction reference against trip stops/attractions.

    Returns ``(resolved_place_id, matching_names)``. If multiple distinct
    attractions match, returns ``(None, matching_names)`` so the caller can
    ask for clarification.
    """
    candidates: dict[str, str] = {}
    for v in known_visits:
        pid = v.get("place_id")
        name = v.get("name")
        if isinstance(pid, str) and isinstance(name, str):
            candidates[pid] = name
    for a in known_attractions:
        candidates.setdefault(a.place_id, a.name)

    cleaned = re.sub(r"^(the|a|an)\s+", "", _norm(ref))
    if not cleaned:
        return None, []

    # Exact place_id or exact normalized name
    for pid, name in candidates.items():
        if pid.casefold() == cleaned or _norm(name) == cleaned:
            return pid, [name]

    # Substring / token match
    matches: list[tuple[str, str]] = []
    for pid, name in candidates.items():
        n_name = _norm(name)
        if cleaned in n_name or all(tok in n_name.split() for tok in cleaned.split()):
            matches.append((pid, name))

    if len(matches) == 1:
        return matches[0][0], [matches[0][1]]
    if len(matches) > 1:
        return None, [name for _, name in matches]
    return None, []


def _format_summary(ops: list[ItineraryModification], name_by_id: dict[str, str]) -> str:
    parts: list[str] = []
    for op in ops:
        label = name_by_id.get(op.place_id or "", op.place_id or op.query or "attraction")
        if op.operation == "add":
            day_str = f" on Day {op.day}" if op.day is not None else ""
            dur_str = f" for {op.visit_minutes} minutes" if op.visit_minutes is not None else ""
            pin_str = " (pinned)" if op.pin else ""
            parts.append(f"Add {op.query or label}{day_str}{dur_str}{pin_str}")
        elif op.operation == "remove":
            parts.append(f"Remove {label}")
        elif op.operation == "replace":
            rep_label = name_by_id.get(
                op.replacement_place_id or "",
                op.replacement_place_id or op.replacement_query or "replacement",
            )
            parts.append(f"Replace {label} with {rep_label}")
        elif op.operation == "set_duration":
            parts.append(f"Set visit duration for {label} to {op.visit_minutes} minutes")
        elif op.operation == "move_day":
            parts.append(f"Move {label} to Day {op.day}")
        elif op.operation == "update_preferences":
            prefs = []
            if op.preferred_start is not None:
                hh, mm = divmod(op.preferred_start, 60)
                prefs.append(f"preferred start {hh:02d}:{mm:02d}")
            if op.priority is not None:
                prefs.append(f"priority {op.priority}")
            if op.pin is True:
                prefs.append("pinned")
            elif op.pin is False:
                prefs.append("unpinned")
            parts.append(f"Update preferences for {label} ({', '.join(prefs) or 'preferences'})")
        elif op.operation == "update_constraints":
            cons = []
            if op.max_daily_travel_minutes is not None:
                cons.append(f"max daily travel {op.max_daily_travel_minutes} min")
            if op.transition_buffer_minutes is not None:
                cons.append(f"break buffer {op.transition_buffer_minutes} min")
            if op.default_visit_minutes is not None:
                cons.append(f"default visit {op.default_visit_minutes} min")
            if op.day_start is not None or op.day_end is not None:
                cons.append("daily window")
            parts.append(f"Update scheduling constraints ({', '.join(cons)})")
    return "; ".join(parts)


def _validate_and_finalize(
    result: ModificationExtractionResult,
    *,
    trip_days: int,
    known_visits: Sequence[dict],
    known_attractions: Sequence[Attraction],
) -> ModificationExtractionResult:
    if result.status != "ready":
        return result
    if not result.operations:
        return ModificationExtractionResult(
            status="clarification_needed",
            clarification_question="What specific itinerary change would you like to make?",
        )

    name_by_id: dict[str, str] = {
        v["place_id"]: v["name"]
        for v in known_visits
        if isinstance(v, dict) and v.get("place_id") and v.get("name")
    }
    for a in known_attractions:
        name_by_id.setdefault(a.place_id, a.name)

    validated_ops: list[ItineraryModification] = []
    for op in result.operations:
        if op.day is not None and not (1 <= op.day <= trip_days):
            return ModificationExtractionResult(
                status="rejected",
                ambiguity_reason=f"Day {op.day} is outside the {trip_days}-day trip window (1..{trip_days}).",
                clarification_question=f"Please choose a day between 1 and {trip_days}.",
            )
        if op.operation in ("remove", "replace", "set_duration", "move_day", "update_preferences"):
            if not op.place_id:
                return ModificationExtractionResult(
                    status="clarification_needed",
                    clarification_question=f"Which attraction should I apply `{op.operation}` to?",
                )
            if op.place_id not in name_by_id:
                resolved_id, matches = _resolve_trip_attraction(
                    op.place_id, known_visits, known_attractions
                )
                if len(matches) > 1:
                    return ModificationExtractionResult(
                        status="clarification_needed",
                        ambiguity_reason="multiple_matching_attractions",
                        clarification_question=(
                            f"Which attraction do you mean? Multiple stops match: {', '.join(matches)}."
                        ),
                    )
                if resolved_id is None:
                    return ModificationExtractionResult(
                        status="clarification_needed",
                        ambiguity_reason="attraction_not_in_trip",
                        clarification_question=(
                            f"I could not find '{op.place_id}' in your trip stops. Which stop do you mean?"
                        ),
                    )
                op = op.model_copy(update={"place_id": resolved_id})
        elif op.operation == "add" and op.place_id and op.place_id not in name_by_id:
            # Never allow LLM to invent an unknown place_id; convert to query
            op = op.model_copy(update={"query": op.query or op.place_id, "place_id": None})

        validated_ops.append(op)

    summary = result.summary or _format_summary(validated_ops, name_by_id)
    return ModificationExtractionResult(
        status="ready",
        operations=validated_ops,
        summary=summary,
    )


def _deterministic_extract(
    content: str,
    *,
    trip_days: int,
    known_visits: Sequence[dict],
    known_attractions: Sequence[Attraction],
) -> ModificationExtractionResult:
    text = content.strip()
    low = text.casefold()

    # Check invalid day or duration numbers explicitly
    day_match = re.search(r"\bday\s+(-?\d+)\b", low)
    if day_match:
        day_num = int(day_match.group(1))
        if not (1 <= day_num <= trip_days):
            return ModificationExtractionResult(
                status="rejected",
                ambiguity_reason=f"Day {day_num} is outside the {trip_days}-day trip window (1..{trip_days}).",
                clarification_question=f"Please choose a day between 1 and {trip_days}.",
            )

    dur_match = re.search(r"\b(-?\d+)\s*(?:minutes|mins|min)\b", low)
    if dur_match:
        mins = int(dur_match.group(1))
        if not (1 <= mins <= 1440):
            return ModificationExtractionResult(
                status="rejected",
                ambiguity_reason=f"Duration {mins} minutes must be between 1 and 1440.",
                clarification_question="Please specify a duration between 1 and 1440 minutes.",
            )

    # 1. update_constraints
    if any(k in low for k in ("max daily travel", "daily travel limit", "travel limit", "break buffer", "rest break", "transition buffer")):
        kwargs: dict = {"operation": "update_constraints"}
        if "travel" in low and dur_match:
            kwargs["max_daily_travel_minutes"] = int(dur_match.group(1))
        if any(k in low for k in ("buffer", "break")) and dur_match:
            kwargs["transition_buffer_minutes"] = int(dur_match.group(1))
        if len(kwargs) == 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question="How many minutes should I set for the scheduling constraint?",
            )
        op = ItineraryModification.model_validate(kwargs)
        return _validate_and_finalize(
            ModificationExtractionResult(status="ready", operations=[op]),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 2. move_day: "move <X> to day <N>" or "change <X> to day <N>"
    move_m = re.search(r"(?:move|reschedule|shift)\s+(.+?)\s+to\s+day\s+(\d+)", text, re.IGNORECASE)
    if move_m:
        ref = move_m.group(1).strip()
        day = int(move_m.group(2))
        pid, matches = _resolve_trip_attraction(ref, known_visits, known_attractions)
        if len(matches) > 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="multiple_matching_attractions",
                clarification_question=f"Which attraction do you mean? There are {len(matches)} matching stops: {', '.join(matches)}.",
            )
        if pid is None:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="attraction_not_in_trip",
                clarification_question=f"Which stop in your itinerary did you want to move to Day {day}?",
            )
        return _validate_and_finalize(
            ModificationExtractionResult(
                status="ready",
                operations=[ItineraryModification(operation="move_day", place_id=pid, day=day)],
            ),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 3. set_duration: "set/change duration of <X> to <N> minutes"
    dur_op_m = re.search(
        r"(?:set|change|update)\s+(?:the\s+)?(?:visit\s+)?duration\s+(?:of|for)\s+(.+?)\s+to\s+(\d+)\s*(?:minutes|mins|min)",
        text,
        re.IGNORECASE,
    )
    if dur_op_m:
        ref = dur_op_m.group(1).strip()
        mins = int(dur_op_m.group(2))
        pid, matches = _resolve_trip_attraction(ref, known_visits, known_attractions)
        if len(matches) > 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="multiple_matching_attractions",
                clarification_question=f"Which attraction do you mean? Matching stops: {', '.join(matches)}.",
            )
        if pid is None:
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question=f"Which stop in your itinerary should I set to {mins} minutes?",
            )
        return _validate_and_finalize(
            ModificationExtractionResult(
                status="ready",
                operations=[ItineraryModification(operation="set_duration", place_id=pid, visit_minutes=mins)],
            ),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 4. replace: "replace <X> with <Y>"
    rep_m = re.search(r"replace\s+(.+?)\s+with\s+(.+)", text, re.IGNORECASE)
    if rep_m:
        old_ref = rep_m.group(1).strip()
        new_ref = rep_m.group(2).strip().rstrip(".")
        old_pid, matches = _resolve_trip_attraction(old_ref, known_visits, known_attractions)
        if len(matches) > 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="multiple_matching_attractions",
                clarification_question=f"Which attraction do you want to replace? Matching stops: {', '.join(matches)}.",
            )
        if old_pid is None:
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question=f"Which stop in your itinerary should I replace with '{new_ref}'?",
            )
        new_pid, _ = _resolve_trip_attraction(new_ref, known_visits, known_attractions)
        op = ItineraryModification(
            operation="replace",
            place_id=old_pid,
            replacement_place_id=new_pid,
            replacement_query=None if new_pid else new_ref,
        )
        return _validate_and_finalize(
            ModificationExtractionResult(status="ready", operations=[op]),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 5. remove: "remove/drop <X>"
    rem_m = re.search(r"(?:remove|drop|delete)\s+(.+)", text, re.IGNORECASE)
    if rem_m:
        ref = rem_m.group(1).strip().rstrip(".")
        if not ref or ref.casefold() in ("it", "this", "an attraction", "a stop"):
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question="Which attraction would you like to remove from the itinerary?",
            )
        pid, matches = _resolve_trip_attraction(ref, known_visits, known_attractions)
        if len(matches) > 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="multiple_matching_attractions",
                clarification_question=f"Which attraction do you mean? Matching stops: {', '.join(matches)}.",
            )
        if pid is None:
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question=f"I could not find '{ref}' in your itinerary. Which stop would you like to remove?",
            )
        return _validate_and_finalize(
            ModificationExtractionResult(
                status="ready",
                operations=[ItineraryModification(operation="remove", place_id=pid)],
            ),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 6. update_preferences: "pin <X>", "unpin <X>", "prefer <X> at HH:MM"
    pin_m = re.search(r"\b(pin|unpin)\s+(.+)", text, re.IGNORECASE)
    if pin_m:
        verb = pin_m.group(1).casefold()
        ref = pin_m.group(2).strip().rstrip(".")
        pid, matches = _resolve_trip_attraction(ref, known_visits, known_attractions)
        if len(matches) > 1:
            return ModificationExtractionResult(
                status="clarification_needed",
                ambiguity_reason="multiple_matching_attractions",
                clarification_question=f"Which attraction do you mean? Matching stops: {', '.join(matches)}.",
            )
        if pid is None:
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question=f"Which stop in your itinerary should I {verb}?",
            )
        return _validate_and_finalize(
            ModificationExtractionResult(
                status="ready",
                operations=[
                    ItineraryModification(
                        operation="update_preferences",
                        place_id=pid,
                        pin=(verb == "pin"),
                    )
                ],
            ),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    # 7. add: "add <X> [to day N] [for M minutes]"
    add_m = re.search(r"add\s+(.+)", text, re.IGNORECASE)
    if add_m:
        raw_target = add_m.group(1).strip().rstrip(".")
        if not raw_target or raw_target.casefold() in ("an attraction", "a place", "a stop", "something"):
            return ModificationExtractionResult(
                status="clarification_needed",
                clarification_question="Which attraction would you like to add to your itinerary?",
            )
        day_num = int(day_match.group(1)) if day_match else None
        mins = int(dur_match.group(1)) if dur_match else None
        clean_name = re.sub(r"\s+(?:on|to)\s+day\s+-?\d+", "", raw_target, flags=re.IGNORECASE)
        clean_name = re.sub(r"\s+for\s+-?\d+\s*(?:minutes|mins|min)\b", "", clean_name, flags=re.IGNORECASE).strip()
        pid, _ = _resolve_trip_attraction(clean_name, known_visits, known_attractions)
        op = ItineraryModification(
            operation="add",
            place_id=pid,
            query=None if pid else clean_name,
            day=day_num,
            visit_minutes=mins,
            pin=day_num is not None,
        )
        return _validate_and_finalize(
            ModificationExtractionResult(status="ready", operations=[op]),
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    return ModificationExtractionResult(
        status="clarification_needed",
        clarification_question=(
            "Could you clarify the itinerary change you want (e.g. add a stop, remove a stop, "
            "move a stop to another day, or change a visit duration)?"
        ),
    )


async def extract_modification_operations(
    user_content: str,
    *,
    trip_days: int,
    known_visits: Sequence[dict],
    known_attractions: Sequence[Attraction] = (),
    llm_provider: LLMProvider | None = None,
) -> ModificationExtractionResult:
    """Translate a natural-language modification request into validated operations.

    Uses ``generate_structured()`` when a live LLM provider is configured or
    explicitly injected, and preserves a deterministic offline path when
    ``settings.llm_provider == "mock"``. Never mutates database records and
    never silently falls back to mock when a live provider fails.
    """
    provider = llm_provider
    if provider is None and settings.llm_provider != "mock":
        provider = default_registry.resolve(settings.llm_provider)

    if provider is None:
        return _deterministic_extract(
            user_content,
            trip_days=trip_days,
            known_visits=known_visits,
            known_attractions=known_attractions,
        )

    stops_desc = ", ".join(
        f"{v.get('name')} (place_id={v.get('place_id')}, day={v.get('day')})"
        for v in known_visits
        if isinstance(v, dict)
    ) or "None"
    sys_prompt = (
        "You translate travel itinerary modification requests into strict JSON matching "
        "ModificationExtractionResult. Supported operations: add, remove, replace, "
        "set_duration, move_day, update_preferences, update_constraints. "
        f"Trip duration is {trip_days} days (valid days: 1..{trip_days}). "
        f"Current itinerary stops: {stops_desc}. "
        "Never invent place_ids, coordinates, opening hours, or route metrics. "
        "If an attraction reference is ambiguous or missing parameters, return "
        "status='clarification_needed' with clarification_question."
    )
    try:
        _, parsed = await provider.generate_structured(
            LLMRequest(system_instruction=sys_prompt, user_input=user_content),
            ModificationExtractionResult,
        )
    except (LLMProviderError, ValidationError) as exc:
        raise ModificationExtractionError(
            "modification_extraction_failed",
            f"Unable to parse modification request via LLM provider: {exc}",
        ) from exc

    return _validate_and_finalize(
        parsed,
        trip_days=trip_days,
        known_visits=known_visits,
        known_attractions=known_attractions,
    )
