"""Universal Live Screen-Awareness & Safe Micro-Control Tools for GENIE — CHITRAGUPT.

Provides structured, PII-redacted live UI state awareness (never screenshots,
never OS capture, never raw credentials or passenger PII) and 7 universal
screen-control tools that let Chitragupt inspect and dynamically operate every
page, planning mode, section, form field, language, and all 50 Indian cities.

All sensitive financial/booking/HITL actions remain strictly gated behind
``approve_itinerary``, ``authorize_booking``, ``initiate_payment``, and
``prepare_ola_ride``.
"""

from __future__ import annotations

from contextvars import ContextVar
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.destinations import resolve_destination
from app.db.models.chitragupt import ChitraguptSession
from app.db.models.trip import Trip
from app.schemas.chitragupt import ChitraguptUIAction

# Request-scoped live screen snapshot (cleared automatically in execute_chitragupt_tool finally)
_CURRENT_SCREEN_STATE: ContextVar[dict[str, Any] | None] = ContextVar(
    "chitragupt_current_screen_state", default=None
)

# Strictly redact PII, auth, and payment secrets in any screen state payload
_SENSITIVE_KEY_RE = re.compile(
    r"(id_?number|aadhaar|passport|pan\b|card_?number|cvv|cvc|expiry|password|"
    r"secret|token|api_?key|authorization|bearer|phone|mobile|contact_?number|"
    r"email|otp|upi|account_?number|ifsc|razorpay_?signature)",
    re.IGNORECASE,
)

# Fields that patch_screen_field is explicitly allowed to mutate
ALLOWED_SCREEN_FIELDS: dict[str, str] = {
    "origin": "city",
    "destination": "city",
    "within_city": "city",
    "within_city_days": "int",
    "within_city_travellers": "int",
    "within_city_budget": "number",
    "within_city_must_see": "str",
    "within_city_start_date": "str",
    "departure_date": "str",
    "return_date": "str",
    "travellers": "int",
    "travel_budget": "number",
    "hotel_budget": "number",
    "food_budget": "number",
    "misc_budget": "number",
    "intercity_mode": "mode",
    "step": "int",
    "search_query": "str",
    "category_filter": "str",
    "selected_day": "int",
    "selected_place_id": "str",
    "flight_search_query": "str",
    "ola_pickup": "str",
    "ola_drop": "str",
    "ola_category": "str",
    "ola_when": "ola_when",
    "ola_pickup_time": "str",
    "replan_scope": "str",
    "replan_instruction": "str",
    "replan_budget": "number",
    "replan_skip_dest": "city",
    "feedback_note": "str",
}

ALLOWED_UI_CONTROLS: frozenset[str] = frozenset(
    {
        "swap_cities",
        "toggle_browse_cities",
        "open_browse_cities",
        "close_browse_cities",
        "launch_trip_os",
        "wizard_back",
        "wizard_continue",
        "toggle_replan_form",
        "open_replan_form",
        "close_replan_form",
        "toggle_version_history",
        "open_approvals",
        "open_mobility",
        "open_routes",
        "open_assistant",
        "open_itinerary",
        "edit_itinerary",
        "download_plan",
        "auto_fill_places",
        "gps_nearby_food",
        "focus_ola_card",
        "open_plan_page",
        "open_discover_page",
    }
)

BLOCKED_HITL_CONTROLS: frozenset[str] = frozenset(
    {
        "approve_itinerary",
        "authorize_booking",
        "initiate_payment",
        "pay_now",
        "complete_payment",
        "confirm_ola_ride",
        "confirm_booking",
        "submit_booking_payment",
    }
)

LANGUAGE_ALIASES: dict[str, tuple[str, str]] = {
    "en": ("en", "English"),
    "english": ("en", "English"),
    "hi": ("hi", "Hindi"),
    "hindi": ("hi", "Hindi"),
    "hinglish": ("hi", "Hindi"),
    "te": ("te", "Telugu"),
    "telugu": ("te", "Telugu"),
    "ta": ("ta", "Tamil"),
    "tamil": ("ta", "Tamil"),
    "mr": ("mr", "Marathi"),
    "marathi": ("mr", "Marathi"),
    "kn": ("kn", "Kannada"),
    "kannada": ("kn", "Kannada"),
    "ml": ("ml", "Malayalam"),
    "malayalam": ("ml", "Malayalam"),
    "bn": ("bn", "Bengali"),
    "bengali": ("bn", "Bengali"),
    "bangla": ("bn", "Bengali"),
    "or": ("or", "Odia"),
    "odia": ("or", "Odia"),
    "oriya": ("or", "Odia"),
    "ur": ("ur", "Urdu"),
    "urdu": ("ur", "Urdu"),
    "bho": ("bho", "Bhojpuri"),
    "bhojpuri": ("bho", "Bhojpuri"),
    "kok": ("kok", "Konkani"),
    "konkani": ("kok", "Konkani"),
}


def sanitize_screen_state(raw: dict[str, Any] | None, *, _depth: int = 0) -> dict[str, Any]:
    """Deep-sanitize client-reported LiveScreenState (strips PII/secrets & bounds size)."""
    if not isinstance(raw, dict) or _depth > 5:
        return {}
    out: dict[str, Any] = {}
    for idx, (k, v) in enumerate(raw.items()):
        if idx >= 50:
            break
        key = str(k)[:80]
        if _SENSITIVE_KEY_RE.search(key):
            continue
        out[key] = _sanitize_value(v, _depth + 1)
    return out


def _sanitize_value(val: Any, depth: int) -> Any:
    if val is None or isinstance(val, (bool, int, float)):
        return val
    if isinstance(val, str):
        return val[:240]
    if depth > 5:
        return None
    if isinstance(val, dict):
        return sanitize_screen_state(val, _depth=depth)
    if isinstance(val, (list, tuple)):
        return [_sanitize_value(x, depth + 1) for x in list(val)[:40]]
    return str(val)[:240]


def set_current_screen_state(raw: dict[str, Any] | None):
    cleaned = sanitize_screen_state(raw) if raw else None
    return _CURRENT_SCREEN_STATE.set(cleaned)


def reset_current_screen_state(token: Any) -> None:
    _CURRENT_SCREEN_STATE.reset(token)


def get_current_screen_state() -> dict[str, Any] | None:
    return _CURRENT_SCREEN_STATE.get()


def resolve_language_code(raw: str | None) -> tuple[str, str] | None:
    if not raw:
        return None
    q = str(raw).strip().casefold()
    q = q.split("-")[0] if "-" in q and q.split("-")[0] in LANGUAGE_ALIASES else q
    return LANGUAGE_ALIASES.get(q)


def format_screen_state_block(screen_state: dict[str, Any] | None) -> str:
    """Compact structured live screen summary injected into Live 1 & command prompts."""
    clean = sanitize_screen_state(screen_state)
    if not clean:
        return ""
    lines = ["LIVE SCREEN STATE (authoritative UI currently visible to user):"]
    if clean.get("route") or clean.get("page"):
        lines.append(f"- Page: {clean.get('page', 'unknown')} | Route: {clean.get('route', '/')}")
    if clean.get("planning_mode"):
        lines.append(f"- Planning mode: {clean.get('planning_mode')}")
    if clean.get("origin") or clean.get("destination"):
        lines.append(
            f"- Displayed cities: {clean.get('origin') or 'unset'} -> {clean.get('destination') or 'unset'}"
        )
    if clean.get("multi_city_stops"):
        stops = clean["multi_city_stops"]
        if isinstance(stops, list):
            labels = [
                f"{s.get('destination', s) if isinstance(s, dict) else s}"
                for s in stops[:10]
            ]
            lines.append(f"- Multi-city stops ({len(labels)}): {' -> '.join(labels)}")
    if clean.get("wizard_step") is not None:
        human_step = int(clean["wizard_step"]) + 1
        lines.append(
            f"- Plan wizard step: Step {human_step} of 6 ({clean.get('wizard_step_label') or ''}) [0-based index={clean.get('wizard_step')}]"
        )
    if clean.get("language_code"):
        lines.append(f"- UI language: {clean.get('language_code')}")
    if clean.get("active_trip_id"):
        lines.append(f"- Route trip_id: {clean.get('active_trip_id')}")
    if clean.get("selected_day") is not None:
        lines.append(f"- Selected itinerary day: Day {clean.get('selected_day')}")
    if clean.get("selected_place_id"):
        lines.append(f"- Selected stop: {clean.get('selected_place_id')}")
    if clean.get("visible_budgets"):
        lines.append(f"- Visible budgets: {json.dumps(clean['visible_budgets'], default=str)}")
    if clean.get("visible_dates"):
        lines.append(f"- Visible dates: {json.dumps(clean['visible_dates'], default=str)}")
    if clean.get("travellers") is not None:
        lines.append(f"- Visible travellers: {clean.get('travellers')}")
    if clean.get("intercity_mode"):
        lines.append(f"- Visible travel mode: {clean.get('intercity_mode')}")
    if clean.get("selected_option_ids"):
        lines.append(f"- Selected options: {json.dumps(clean['selected_option_ids'], default=str)}")
    if clean.get("ola_state"):
        lines.append(f"- Ola card state: {json.dumps(clean['ola_state'], default=str)}")
    if clean.get("drawer_open") is not None:
        lines.append(f"- Browse cities drawer open: {bool(clean.get('drawer_open'))}")
    if clean.get("replan_form_open") is not None:
        lines.append(f"- Replan form open: {bool(clean.get('replan_form_open'))}")
    if clean.get("history_open") is not None:
        lines.append(f"- Version history open: {bool(clean.get('history_open'))}")
    if clean.get("filled_field_names"):
        lines.append(f"- Redacted filled booking fields: {clean.get('filled_field_names')}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Pydantic Tool Arg Models
# ---------------------------------------------------------------------------


class EmptyScreenArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")


class SetPlanningModeArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    mode: Literal["city_to_city", "within_city", "multi_destination"]
    destination: str | None = Field(default=None, max_length=120)
    origin: str | None = Field(default=None, max_length=120)
    open_plan_page: bool = False


class SetMultiCityStopsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    stops: list[str] = Field(min_length=2, max_length=10)
    stay_days: list[int] | None = None
    open_plan_page: bool = False


class SetUiLanguageArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    language: str = Field(min_length=2, max_length=32)


class SelectCatalogOptionArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    option_kind: Literal["transport", "hotel", "food", "place", "mode"]
    value: str = Field(min_length=1, max_length=160)
    day: int | None = Field(default=None, ge=1, le=30)


class PatchScreenFieldArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    field: str = Field(min_length=1, max_length=80)
    value: Any


class TriggerUiControlArgs(BaseModel):
    model_config = ConfigDict(extra="ignore")
    control: str = Field(min_length=1, max_length=80)


# ---------------------------------------------------------------------------
# Tool Handlers
# ---------------------------------------------------------------------------


async def _h_get_screen_state(
    _args: EmptyScreenArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: Any,
    cg_session: ChitraguptSession,
):
    snap = get_current_screen_state() or {}
    if not snap:
        snap = {
            "page": "plan" if (cg_session.current_page or "").startswith("/plan") else (
                "discover" if (cg_session.current_page or "/") == "/" else "trip"
            ),
            "route": cg_session.current_page or "/",
            "language_code": cg_session.language_code,
            "active_trip_id": str(trip.id) if trip else None,
            "origin": (cg_session.plan_draft_json or {}).get("origin") or (trip.origin if trip else None),
            "destination": (cg_session.plan_draft_json or {}).get("destination") or (trip.destination if trip else None),
        }
    return (
        {"screen_state": snap, "ui_verified": True},
        ChitraguptUIAction(type="none"),
        f"Read live screen state ({snap.get('page', 'unknown')}: {snap.get('origin') or '?'} -> {snap.get('destination') or '?'})",
    )


async def _h_set_planning_mode(
    args: SetPlanningModeArgs,
    _session: AsyncSession,
    _trip: Trip | None,
    _rt: Any,
    _cg_session: ChitraguptSession,
):
    orig = resolve_destination(args.origin).name if args.origin and resolve_destination(args.origin) else args.origin
    dest = resolve_destination(args.destination).name if args.destination and resolve_destination(args.destination) else args.destination
    snap = get_current_screen_state() or {}
    current_page = str(snap.get("route") or "/")
    on_plan = args.open_plan_page or current_page.startswith("/plan")
    target_path = None
    if args.open_plan_page and not current_page.startswith("/plan"):
        qp = [f"mode={args.mode}"]
        if orig:
            qp.append(f"origin={orig}")
        if dest:
            qp.append(f"destination={dest}")
        target_path = f"/plan?{'&'.join(qp)}"
    payload: dict[str, Any] = {"mode": args.mode}
    if orig:
        payload["origin"] = orig
    if dest:
        payload["destination"] = dest
    expected: dict[str, Any] = {"planning_mode": args.mode}
    if on_plan:
        expected["page"] = "plan"
    if dest:
        expected["destination"] = dest
    return (
        {"planning_mode": args.mode, "origin": orig, "destination": dest},
        ChitraguptUIAction(
            type="set_planning_mode",
            path=target_path,
            origin=orig,
            destination=dest,
            payload=payload,
            expected_screen_state=expected,
        ),
        f"Switched planning mode to {args.mode.replace('_', ' ')}",
    )


async def _h_set_multi_city_stops(
    args: SetMultiCityStopsArgs,
    _session: AsyncSession,
    _trip: Trip | None,
    _rt: Any,
    _cg_session: ChitraguptSession,
):
    resolved_stops: list[dict[str, Any]] = []
    unresolved: list[str] = []
    for idx, raw in enumerate(args.stops):
        spec = resolve_destination(raw)
        if spec is None:
            unresolved.append(raw)
            continue
        days = 2
        if args.stay_days and idx < len(args.stay_days):
            days = max(1, min(14, int(args.stay_days[idx])))
        resolved_stops.append(
            {
                "id": spec.id,
                "destination": spec.name,
                "stay_days": days,
                "transport_mode_in": None if idx == 0 else "RAIL",
            }
        )
    if unresolved:
        raise ValueError(f"Unsupported destination(s): {', '.join(unresolved)}. Pick from the 50 Indian destinations.")
    if len(resolved_stops) < 2:
        raise ValueError("Multi-city mode requires at least 2 valid destinations.")

    target_path = None
    if args.open_plan_page:
        encoded = ",".join(f"{s['destination']}:{s['stay_days']}" for s in resolved_stops)
        target_path = f"/plan?mode=multi_destination&stops={encoded}"

    return (
        {"planning_mode": "multi_destination", "stops": resolved_stops},
        ChitraguptUIAction(
            type="set_multi_city_stops",
            path=target_path,
            payload={"mode": "multi_destination", "stops": resolved_stops},
            expected_screen_state={
                "planning_mode": "multi_destination",
                "multi_city_count": len(resolved_stops),
            },
        ),
        f"Set {len(resolved_stops)} multi-city stops: {' -> '.join(s['destination'] for s in resolved_stops)}",
    )


async def _h_set_ui_language(
    args: SetUiLanguageArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: Any,
    cg_session: ChitraguptSession,
):
    found = resolve_language_code(args.language)
    if not found:
        supported = ", ".join(sorted({v[1] for v in LANGUAGE_ALIASES.values()}))
        raise ValueError(f"Language '{args.language}' is not supported. Supported: {supported}.")
    code, label = found
    cg_session.language_code = code
    await session.flush()
    return (
        {"language_code": code, "language_name": label},
        ChitraguptUIAction(
            type="set_language",
            payload={"language_code": code, "language_name": label},
            expected_screen_state={"language_code": code},
        ),
        f"Switched UI language to {label} ({code})",
    )


async def _h_select_catalog_option(
    args: SelectCatalogOptionArgs,
    _session: AsyncSession,
    _trip: Trip | None,
    _rt: Any,
    _cg_session: ChitraguptSession,
):
    clean_val = args.value.strip()
    payload: dict[str, Any] = {
        "option_kind": args.option_kind,
        "value": clean_val,
    }
    if args.day is not None:
        payload["day"] = args.day
    return (
        payload,
        ChitraguptUIAction(
            type="select_ui_option",
            day=args.day,
            payload=payload,
            expected_screen_state={"selected_option_kind": args.option_kind},
        ),
        f"Selected {args.option_kind} option: {clean_val}",
    )


async def _h_patch_screen_field(
    args: PatchScreenFieldArgs,
    session: AsyncSession,
    _trip: Trip | None,
    _rt: Any,
    cg_session: ChitraguptSession,
):
    field_key = args.field.strip().lower()
    if _SENSITIVE_KEY_RE.search(field_key):
        raise ValueError(
            f"Field '{field_key}' is sensitive and cannot be modified by Chitragupt. Please enter it directly."
        )
    if field_key not in ALLOWED_SCREEN_FIELDS:
        raise ValueError(
            f"Field '{field_key}' is not in the safe screen-control allowlist."
        )

    ftype = ALLOWED_SCREEN_FIELDS[field_key]
    val: Any = args.value
    if ftype == "city":
        spec = resolve_destination(str(val))
        if spec is None:
            raise ValueError(f"Unknown destination '{val}'. Please choose from our 50 Indian cities.")
        val = spec.name
    elif ftype == "int":
        val = max(0, int(val))
    elif ftype == "number":
        val = max(0, float(val))
    elif ftype == "mode":
        norm = str(val).strip().upper()
        alias = {"AIR": "FLIGHT", "PLANE": "FLIGHT", "TRAIN": "RAIL", "RAILWAY": "RAIL", "CAB": "DRIVE", "CAR": "DRIVE"}
        norm = alias.get(norm, norm)
        if norm not in ("FLIGHT", "RAIL", "BUS", "DRIVE"):
            raise ValueError(f"Unsupported travel mode '{val}'.")
        val = norm
    elif ftype == "ola_when":
        val = "now" if str(val).strip().lower() == "now" else "later"
    else:
        val = str(val)[:240]

    # Mirror draft-bound fields onto cg_session.plan_draft_json so state stays aligned
    draft_fields = {
        "origin", "destination", "departure_date", "return_date",
        "travellers", "travel_budget", "hotel_budget", "food_budget",
        "misc_budget", "intercity_mode", "step",
    }
    if field_key in draft_fields:
        from sqlalchemy.orm.attributes import flag_modified
        import time

        draft = dict(cg_session.plan_draft_json or {})
        old_orig = draft.get("origin")
        old_dest = draft.get("destination")
        draft[field_key] = val
        if (field_key == "origin" and old_orig and old_orig != val) or (
            field_key == "destination" and old_dest and old_dest != val
        ):
            draft.pop("launched_trip_id", None)
            draft.pop("proposal_id", None)
        draft["_rev"] = int(time.time() * 1000)
        cg_session.plan_draft_json = draft
        flag_modified(cg_session, "plan_draft_json")
        await session.flush()

    expected: dict[str, Any] = {}
    if field_key in ("origin", "destination", "intercity_mode"):
        expected[field_key] = val
    elif field_key == "travellers":
        expected["travellers"] = val
    elif field_key == "selected_day":
        expected["selected_day"] = val
    elif field_key == "step":
        expected["wizard_step"] = val

    return (
        {"field": field_key, "value": val},
        ChitraguptUIAction(
            type="patch_screen_form",
            origin=val if field_key == "origin" else None,
            destination=val if field_key == "destination" else None,
            day=val if field_key == "selected_day" else None,
            payload={"field": field_key, "value": val},
            expected_screen_state=expected or None,
        ),
        f"Updated screen field {field_key} to {val}",
    )


async def _h_trigger_ui_control(
    args: TriggerUiControlArgs,
    _session: AsyncSession,
    trip: Trip | None,
    _rt: Any,
    _cg_session: ChitraguptSession,
):
    ctrl = args.control.strip().lower().replace("-", "_").replace(" ", "_")
    if ctrl in BLOCKED_HITL_CONTROLS:
        raise ValueError(
            f"Control '{ctrl}' requires explicit human confirmation in the UI and cannot be auto-clicked."
        )
    if ctrl not in ALLOWED_UI_CONTROLS:
        raise ValueError(f"UI control '{ctrl}' is not recognized or allowed.")

    target_path: str | None = None
    expected: dict[str, Any] | None = None
    if ctrl == "open_discover_page":
        target_path = "/"
        expected = {"page": "discover"}
    elif ctrl == "open_plan_page":
        target_path = "/plan"
        expected = {"page": "plan"}
    elif ctrl in ("open_itinerary", "open_mobility", "open_routes", "open_assistant", "open_approvals") and trip:
        sec = ctrl.removeprefix("open_")
        target_path = f"/trips/{trip.id}/{sec}"
        expected = {"page": sec}
    elif ctrl == "edit_itinerary":
        target_path = (
            f"/plan?origin={trip.origin}&destination={trip.destination}" if trip else "/plan"
        )
        expected = {"page": "plan"}
    elif ctrl in ("open_browse_cities", "close_browse_cities"):
        expected = {"drawer_open": ctrl == "open_browse_cities"}
    elif ctrl in ("open_replan_form", "close_replan_form"):
        expected = {"replan_form_open": ctrl == "open_replan_form"}

    return (
        {"control": ctrl, "path": target_path},
        ChitraguptUIAction(
            type="trigger_ui_control",
            path=target_path,
            payload={"control": ctrl},
            expected_screen_state=expected,
        ),
        f"Triggered UI control: {ctrl.replace('_', ' ')}",
    )


def get_screen_tool_defs() -> list[dict[str, Any]]:
    """Return specs compatible with chitragupt_tools.ToolSpec registration."""
    return [
        dict(
            name="get_screen_state",
            description=(
                "Inspect the live structured state currently visible on the user's screen "
                "(page, planning mode, origin/destination, multi-city stops, wizard step, dates, budgets, language, active day/stop, Ola card). "
                "Never contains sensitive PII or secrets."
            ),
            args_model=EmptyScreenArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_get_screen_state,
        ),
        dict(
            name="set_planning_mode",
            description="Switch the active planning mode on Discover OS (/) or Plan & Launch (/plan): city_to_city, within_city, or multi_destination.",
            args_model=SetPlanningModeArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_set_planning_mode,
        ),
        dict(
            name="set_multi_city_stops",
            description="Set ordered multi-city stops (2 to 10 destinations from all 50 supported Indian cities) on Discover OS or Plan & Launch.",
            args_model=SetMultiCityStopsArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_set_multi_city_stops,
        ),
        dict(
            name="set_ui_language",
            description="Switch the Travel-Genie UI language across all 12 supported languages (en, hi, te, ta, mr, kn, ml, bn, or, ur, bho, kok).",
            args_model=SetUiLanguageArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_set_ui_language,
        ),
        dict(
            name="select_catalog_option",
            description="Select a visible option card (transport, hotel, food, place, or mode) on the current screen by name, id, or rank ('first', 'second', 'cheapest', 'best rated').",
            args_model=SelectCatalogOptionArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_select_catalog_option,
        ),
        dict(
            name="patch_screen_field",
            description=(
                "Safely update a visible non-sensitive UI field on any page/section "
                "(origin, destination, within_city, dates, travellers, budgets, intercity_mode, step, search_query, "
                "category_filter, selected_day, ola_pickup, ola_drop, ola_category, ola_when, replan_* fields, feedback_note). "
                "Never accepts sensitive PII, card, or auth fields."
            ),
            args_model=PatchScreenFieldArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_patch_screen_field,
        ),
        dict(
            name="trigger_ui_control",
            description=(
                "Trigger a safe UI button/toggle (swap_cities, toggle_browse_cities, launch_trip_os, wizard_back, "
                "wizard_continue, toggle_replan_form, toggle_version_history, edit_itinerary, download_plan, "
                "auto_fill_places, gps_nearby_food, open_itinerary/mobility/routes/assistant/approvals). "
                "Strictly blocks HITL approve/authorize/payment controls."
            ),
            args_model=TriggerUiControlArgs,
            requires_trip=False,
            requires_confirmation=False,
            blocking=False,
            handler=_h_trigger_ui_control,
        ),
    ]
