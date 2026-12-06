"""LangGraph conversational orchestration for trip-aware reasoning (Milestone 5.2)."""

from datetime import datetime, timezone
import re
from typing import Protocol, TypedDict
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.specialists import (
    SpecialistKind,
    SpecialistRequest,
    project_context,
    run_bounded_specialist,
    validate_result,
)
from app.db.models.conversation import Conversation, ConversationMessage
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.pending_modification import PendingModification
from app.db.models.trip import Trip
from app.db.models.trip_attraction import TripAttraction
from app.db.models.workflow_run import WorkflowRun
from app.core.config import settings
from app.llm.contracts import LLMProvider, LLMRequest
from app.llm.registry import default_registry
from app.schemas.attraction import Attraction
from app.schemas.conversation import (
    ActionRequest,
    IntentClassification,
    MessageType,
    TripContextSummary,
)
from app.schemas.hospitality import HotelSearchCriteria, RestaurantSearchCriteria
from app.schemas.modification import ItineraryModification
from app.schemas.route import Point
from app.schemas.transport import TransportMode, TransportSearchCriteria
from app.schemas.travel import HotelOrigin, TravelRequest
from app.services.hospitality_store import (
    list_hospitality_candidates,
    upsert_hospitality_candidates,
)
from app.services.hotel_intelligence import discover_hotels, rank_hotels
from app.services.nl_modification import (
    ModificationExtractionError,
    extract_modification_operations,
)
from app.services.restaurant_intelligence import discover_restaurants, rank_restaurants
from app.services.transport_intelligence import search_intercity_transport
from app.services.transport_store import upsert_transport_candidates
from app.tools.providers import ProviderError
from app.services.pending_modifications import (
    PendingModificationError,
    cancel_pending_modification,
    confirm_and_execute_pending_modification,
    create_pending_modification,
)


class ConversationGraphState(TypedDict, total=False):
    trip_id: str
    conversation_id: str
    user_message_id: str
    user_content: str
    trip_context: dict | None
    history: list[dict]
    proposal: dict
    interests: list[str]
    known_attractions: list[dict]
    trip_days: int
    workflow_id: str | None
    content_hash: str | None
    classification: dict | None
    assistant_reply: str
    assistant_message_type: MessageType
    assistant_metadata: dict
    error: str | None


class IntentClassifier(Protocol):
    async def classify(
        self, content: str, context: TripContextSummary, history: list[dict]
    ) -> IntentClassification: ...


class DeterministicIntentClassifier:
    """Offline deterministic classifier; replaceable by LLM adapters in Milestone 5.4."""

    async def classify(
        self, content: str, context: TripContextSummary, history: list[dict]
    ) -> IntentClassification:
        text = content.strip().lower()
        if any(w in text for w in ("book ", "payment", "pay ", "reserve ", "uber", "ola")):
            return IntentClassification(intent="unsupported_request", confidence=0.9)
        if any(
            w in text
            for w in (
                "add ",
                "remove ",
                "drop ",
                "delete ",
                "replace ",
                "move ",
                "reschedule ",
                "shift ",
                "set duration",
                "change duration",
                "pin ",
                "unpin ",
                "max daily travel",
                "break buffer",
                "rest break",
                "transition buffer",
                "change ",
                "modify ",
                "adjust ",
                "reoptimize",
                "keep the budget",
                "budget below",
                "budget under",
            )
        ):
            if "budget" in text:
                budget_m = re.search(r"(?:below|under|to|around|₹)\s*₹?\s*([\d,]+)", text)
                if budget_m:
                    return IntentClassification(
                        intent="trip_modification_request",
                        confidence=0.85,
                        action_request=ActionRequest(
                            action="adjust_budget",
                            parameters={
                                "new_budget_inr": float(budget_m.group(1).replace(",", ""))
                            },
                            missing_parameters=[],
                        ),
                    )
                return IntentClassification(
                    intent="trip_modification_request",
                    confidence=0.85,
                    action_request=ActionRequest(
                        action="adjust_budget",
                        missing_parameters=["new_budget_inr"],
                    ),
                )
            if "add " in text:
                return IntentClassification(
                    intent="trip_modification_request",
                    confidence=0.85,
                    action_request=ActionRequest(
                        action="add_attraction",
                        missing_parameters=["place_id"],
                    ),
                )
            return IntentClassification(
                intent="trip_modification_request",
                confidence=0.8,
                action_request=ActionRequest(action="reoptimize"),
            )
        if any(w in text for w in ("budget", "cost", "price", "afford", "inr", "spend")):
            return IntentClassification(intent="budget_question", confidence=0.9)
        if any(w in text for w in ("status", "workflow", "approval", "approved", "pending")):
            return IntentClassification(intent="workflow_status", confidence=0.9)
        if any(w in text for w in ("schedule", "time", "open", "hours", "when")):
            return IntentClassification(intent="schedule_question", confidence=0.85)
        if any(w in text for w in ("itinerary", "plan", "day ", "days", "visit")):
            return IntentClassification(intent="itinerary_question", confidence=0.85)
        if any(w in text for w in ("attraction", "place", "museum", "fort", "charminar")):
            return IntentClassification(intent="attraction_information", confidence=0.85)
        if any(w in text for w in ("destination", "city", "weather")):
            return IntentClassification(intent="destination_information", confidence=0.8)
        if any(w in text for w in ("trip", "origin", "traveller", "date")):
            return IntentClassification(intent="trip_information", confidence=0.85)
        return IntentClassification(intent="clarification_required", confidence=0.6)


def _generate_grounded_reply(
    cls: IntentClassification, ctx: TripContextSummary
) -> tuple[str, MessageType]:
    intent = cls.intent
    if intent == "unsupported_request":
        return (
            "Booking, payments, and external reservations are not supported in this milestone. "
            "I can explain your persisted itinerary, budget, or workflow status.",
            "text",
        )
    if intent == "trip_modification_request":
        act = cls.action_request
        if act and act.missing_parameters:
            return (
                f"To prepare a `{act.action}` request, please clarify: {', '.join(act.missing_parameters)}. "
                "Note: direct itinerary mutations require OR-Tools re-optimization and HITL approval.",
                "clarification",
            )
        return (
            "Itinerary modifications cannot be executed directly from chat without OR-Tools "
            "re-optimization and HITL approval.",
            "action_suggestion",
        )
    if intent == "budget_question":
        return (
            f"Your group budget is ₹{ctx.budget:,.0f} {ctx.currency} for {ctx.travellers} travellers "
            f"(budget fit: {ctx.budget_fit}). Exact attraction/transport/hotel prices are unknown unless supplied.",
            "text",
        )
    if intent == "workflow_status":
        return (
            f"Workflow status is `{ctx.workflow_status}` (approval: `{ctx.approval_status}`, "
            f"itinerary version: {ctx.itinerary_version}).",
            "text",
        )
    if intent in ("itinerary_question", "schedule_question", "attraction_information"):
        if ctx.visits_count == 0:
            return (
                f"No itinerary visits are persisted yet for {ctx.origin} → {ctx.destination} "
                f"(workflow status: {ctx.workflow_status}).",
                "text",
            )
        warn_note = f" Warnings: {'; '.join(ctx.warnings[:2])}." if ctx.warnings else ""
        return (
            f"Itinerary v{ctx.itinerary_version} for {ctx.origin} → {ctx.destination} has "
            f"{ctx.visits_count} planned stops: {', '.join(ctx.visit_names)}.{warn_note}",
            "text",
        )
    if intent in ("trip_information", "destination_information"):
        return (
            f"Trip: {ctx.origin} → {ctx.destination} from {ctx.departure_date} to {ctx.return_date} "
            f"for {ctx.travellers} travellers.",
            "text",
        )
    return (
        f"Could you clarify what you would like to know about your {ctx.origin} → {ctx.destination} trip "
        "(e.g., itinerary, schedule, budget, or workflow status)?",
        "clarification",
    )


_SPECIALIST_BY_INTENT: dict[str, SpecialistKind] = {
    "destination_information": "destination_research",
    "attraction_information": "destination_research",
    "itinerary_question": "itinerary_analysis",
    "schedule_question": "itinerary_analysis",
    "budget_question": "budget_analysis",
}


_CONFIRM_PHRASES = frozenset(
    {
        "confirm",
        "yes confirm",
        "yes, confirm",
        "confirm changes",
        "apply",
        "apply changes",
        "yes apply",
        "yes, apply",
        "approve changes",
        "proceed with changes",
    }
)
_REJECT_PHRASES = frozenset(
    {"cancel", "no", "reject", "never mind", "nevermind", "discard", "stop"}
)


_UUID_RE = re.compile(
    r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)


def _norm_utterance(text: str) -> str:
    return " ".join(text.strip().casefold().rstrip(".!").split())


def _is_explicit_confirmation(text: str) -> tuple[bool, UUID | None]:
    norm = _norm_utterance(text)
    if norm in _CONFIRM_PHRASES:
        return True, None
    m = re.match(r"^(?:confirm|apply)\s+" + _UUID_RE.pattern + r"$", norm)
    if m:
        return True, UUID(m.group(1))
    return False, None


def _is_explicit_rejection(text: str) -> tuple[bool, UUID | None]:
    norm = _norm_utterance(text)
    if norm in _REJECT_PHRASES:
        return True, None
    m = re.match(r"^(?:cancel|reject|discard)\s+" + _UUID_RE.pattern + r"$", norm)
    if m:
        return True, UUID(m.group(1))
    return False, None


def build_conversation_graph(
    classifier: IntentClassifier | None = None,
    llm_provider: LLMProvider | None = None,
):
    active_classifier = classifier or DeterministicIntentClassifier()

    async def classify_node(state: ConversationGraphState) -> dict:
        ctx = TripContextSummary.model_validate(state["trip_context"])
        cls = await active_classifier.classify(
            state["user_content"], ctx, state.get("history", [])
        )
        return {"classification": cls.model_dump(mode="json")}

    async def respond_node(state: ConversationGraphState) -> dict:
        ctx = TripContextSummary.model_validate(state["trip_context"])
        cls = IntentClassification.model_validate(state["classification"])
        if cls.intent == "trip_modification_request":
            proposal = state.get("proposal") or {}
            visits = proposal.get("visits", []) if isinstance(proposal, dict) else []
            known_attractions = [
                Attraction.model_validate(a)
                for a in (state.get("known_attractions") or [])
            ]
            try:
                extracted = await extract_modification_operations(
                    state["user_content"],
                    trip_days=int(state.get("trip_days") or 1),
                    known_visits=visits,
                    known_attractions=known_attractions,
                    llm_provider=llm_provider,
                )
            except ModificationExtractionError as exc:
                return {
                    "assistant_reply": (
                        f"I could not process that modification request right now ({exc.code}). "
                        "Please try again."
                    ),
                    "assistant_message_type": "text",
                    "assistant_metadata": {
                        "intent": cls.intent,
                        "extraction_error": exc.code,
                    },
                }

            if extracted.status in ("clarification_needed", "rejected"):
                msg = (
                    extracted.clarification_question
                    or extracted.ambiguity_reason
                    or "Could you clarify the itinerary change you would like to make?"
                )
                if extracted.ambiguity_reason and extracted.clarification_question:
                    if extracted.ambiguity_reason not in extracted.clarification_question:
                        msg = f"{extracted.ambiguity_reason} {extracted.clarification_question}"
                return {
                    "assistant_reply": msg,
                    "assistant_message_type": "clarification",
                    "assistant_metadata": {
                        "intent": cls.intent,
                        "pending_clarification": {
                            "original_request": state["user_content"],
                            "reason": extracted.ambiguity_reason,
                        },
                    },
                }

            ops_json = [op.model_dump(mode="json") for op in extracted.operations]
            summary = extracted.summary or "Apply requested itinerary changes"
            wf_id = state.get("workflow_id")
            c_hash = state.get("content_hash")
            return {
                "assistant_reply": (
                    f"Proposed itinerary change (v{ctx.itinerary_version}): {summary}. "
                    "Reply 'confirm' to apply and re-optimize, or 'cancel' to discard."
                ),
                "assistant_message_type": "action_suggestion",
                "assistant_metadata": {
                    "intent": cls.intent,
                    "pending_modification": {
                        "workflow_id": wf_id,
                        "itinerary_version": ctx.itinerary_version,
                        "content_hash": c_hash,
                        "operations": ops_json,
                        "summary": summary,
                        "status": "pending_confirmation",
                    },
                },
            }

        if llm_provider is not None or settings.environment != "test":
            raw_content = state["user_content"]
            model_pref = "auto"
            model_match = re.match(r"^\[MODEL:(auto|gemini|groq|ollama)\]\s*", raw_content, re.IGNORECASE)
            if model_match:
                model_pref = model_match.group(1).lower()
                raw_content = raw_content[model_match.end():].strip()

            history_lines = [
                f"{m.get('role', 'user').upper()}: {str(m.get('content', ''))[:400]}"
                for m in (state.get("history") or [])[-8:]
            ]
            history_block = "\n".join(history_lines)
            system_prompt = (
                "You are Travel-Genie AI, a versatile, helpful ChatGPT-style assistant. "
                "Answer ANY question the user asks—whether about their trip, local food, transport, or completely general topics "
                "(coding, science, writing, math, or everyday questions). "
                "Use the trip context and any RAG document excerpts when relevant.\n"
                f"Active Trip Context: {ctx.origin} to {ctx.destination}, {ctx.departure_date} to {ctx.return_date}, "
                f"{ctx.travellers} travellers, budget ₹{ctx.budget:,.0f} {ctx.currency}, "
                f"stops: {', '.join(ctx.visit_names[:10]) or 'TBD'}."
            )
            user_prompt = (
                f"Recent conversation:\n{history_block}\n\nUser question:\n{raw_content}"
                if history_block
                else raw_content
            )
            req = LLMRequest(
                system_instruction=system_prompt,
                user_input=user_prompt,
                temperature=0.5,
                max_output_tokens=1024,
            )

            candidates: list[LLMProvider] = []
            if llm_provider is not None:
                candidates.append(llm_provider)
            else:
                order = (
                    [model_pref, "gemini", "groq", "ollama"]
                    if model_pref in ("gemini", "groq", "ollama")
                    else ["gemini", "groq", "ollama"]
                )
                seen_names: set[str] = set()
                for name in order:
                    if name in seen_names:
                        continue
                    seen_names.add(name)
                    try:
                        candidates.append(default_registry.resolve(name))
                    except Exception:
                        continue

            for prov in candidates:
                try:
                    llm_res = await prov.generate(req)
                    if llm_res.content and llm_res.content.strip():
                        return {
                            "assistant_reply": llm_res.content.strip(),
                            "assistant_message_type": "text",
                            "assistant_metadata": {
                                "intent": cls.intent,
                                "provider": llm_res.provider,
                                "model": llm_res.model,
                            },
                        }
                except Exception:
                    continue

        specialist_kind = _SPECIALIST_BY_INTENT.get(cls.intent)
        if specialist_kind is not None:
            try:
                request = SpecialistRequest(
                    trip_id=state.get("trip_id", ctx.trip_id),
                    specialist=specialist_kind,
                    user_question=state["user_content"],
                    context=project_context(
                        specialist_kind,
                        ctx,
                        state.get("proposal", {}),
                        state.get("interests", []),
                    ),
                )
                spec_res = validate_result(
                    request, await run_bounded_specialist(request)
                )
            except Exception:
                # Any specialist failure is contained here. The grounded
                # deterministic reply below is the only fallback, and malformed
                # specialist output is never returned as a successful answer.
                spec_res = None
            if spec_res is not None and spec_res.error is None:
                unknown_note = (
                    f" Unknowns: {'; '.join(spec_res.unknowns)}"
                    if spec_res.unknowns
                    else ""
                )
                return {
                    "assistant_reply": f"{spec_res.findings}{unknown_note}",
                    "assistant_message_type": "text",
                    "assistant_metadata": {"intent": cls.intent},
                }
        reply, msg_type = _generate_grounded_reply(cls, ctx)
        return {
            "assistant_reply": reply,
            "assistant_message_type": msg_type,
            "assistant_metadata": {"intent": cls.intent},
        }

    builder = StateGraph(ConversationGraphState)
    builder.add_node("classify", classify_node)
    builder.add_node("respond", respond_node)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "respond")
    builder.add_edge("respond", END)
    return builder.compile()


async def run_conversation_turn(
    session: AsyncSession,
    trip_id: UUID,
    conversation_id: UUID,
    user_message_id: UUID,
    user_content: str,
    classifier: IntentClassifier | None = None,
    llm_provider: LLMProvider | None = None,
) -> tuple[str, UUID | None]:
    """Load trip context, run the conversational LangGraph, and persist the assistant reply."""
    trip = await session.get(Trip, trip_id)
    if trip is None:
        raise ValueError(f"Trip {trip_id} not found")

    run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip_id))
    latest_iv = None
    if run is not None and run.itinerary_version > 0:
        latest_iv = await session.get(ItineraryVersion, (run.workflow_id, run.itinerary_version))

    proposal = latest_iv.proposal if latest_iv else {}
    visits = proposal.get("visits", []) if isinstance(proposal, dict) else []
    warnings = proposal.get("optimization_warnings", []) if isinstance(proposal, dict) else []

    ctx = TripContextSummary(
        trip_id=trip.id,
        origin=trip.origin,
        destination=trip.destination,
        departure_date=str(trip.departure_date),
        return_date=str(trip.return_date),
        travellers=trip.travellers,
        budget=float(trip.budget),
        currency=trip.currency,
        workflow_status=run.status if run else trip.status,
        approval_status=run.approval_status if run else "pending",
        itinerary_version=run.itinerary_version if run else 0,
        visits_count=len(visits),
        visit_names=[v.get("name", "") for v in visits if isinstance(v, dict)],
        warnings=list(warnings) if isinstance(warnings, list) else [],
        budget_fit=proposal.get("budget_fit", "unknown") if isinstance(proposal, dict) else "unknown",
        is_mock_data=bool(proposal.get("is_mock_data", True)) if isinstance(proposal, dict) else True,
    )

    recent_rows = (
        await session.scalars(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.sequence_number.desc())
            .limit(10)
        )
    ).all()
    ordered_rows = list(reversed(recent_rows))
    history = [
        {"role": r.role, "content": r.content, "sequence_number": r.sequence_number}
        for r in ordered_rows
    ]
    trip_days = max(1, (trip.return_date - trip.departure_date).days + 1)

    attraction_rows = []
    if run is not None:
        attraction_rows = (
            await session.scalars(
                select(TripAttraction).where(TripAttraction.workflow_id == run.workflow_id)
            )
        ).all()
    known_attractions_dicts = [
        Attraction(
            place_id=row.place_id,
            name=row.name,
            latitude=row.latitude,
            longitude=row.longitude,
            category=row.category,
            opening_hours_status=row.opening_status,
            source=row.source,
        ).model_dump(mode="json")
        for row in attraction_rows
    ]

    user_msg = await session.get(ConversationMessage, user_message_id)
    active_pending_rows = list(
        (
            await session.scalars(
                select(PendingModification)
                .where(
                    PendingModification.conversation_id == conversation_id,
                    PendingModification.status == "pending",
                )
                .order_by(PendingModification.created_at.desc())
            )
        ).all()
    )
    try:
        assistant_reply: str | None = None
        assistant_type: MessageType = "text"
        assistant_meta: dict = {}

        is_confirm, explicit_confirm_id = _is_explicit_confirmation(user_content)
        is_reject, explicit_reject_id = _is_explicit_rejection(user_content)

        if is_confirm and (explicit_confirm_id is not None or active_pending_rows):
            if explicit_confirm_id is None and len(active_pending_rows) > 1:
                options = ", ".join(
                    f"{pm.id} ({pm.proposal_summary})" for pm in active_pending_rows
                )
                assistant_reply = (
                    f"Multiple pending modification proposals exist. "
                    f"Please specify which proposal ID to confirm (e.g. 'confirm <id>'): {options}"
                )
                assistant_type = "clarification"
                assistant_meta = {
                    "intent": "trip_modification_confirmation_required",
                    "proposal_status": "confirmation_required",
                }
            else:
                target_id = (
                    explicit_confirm_id
                    if explicit_confirm_id is not None
                    else active_pending_rows[0].id
                )
                try:
                    res = await confirm_and_execute_pending_modification(
                        session, target_id, trip_id=trip_id, raise_on_failure=True
                    )
                    assistant_reply = (
                        f"Modification applied: {res['proposal_summary']}. "
                        f"Itinerary is now v{res['result_itinerary_version']} and awaiting your review."
                    )
                    assistant_type = "text"
                    assistant_meta = {
                        "intent": "trip_modification_confirmed",
                        "proposal_id": res["id"],
                        "proposal_status": "executed",
                        "pending_modification_status": "applied",
                        "applied_version": res["result_itinerary_version"],
                        "applied_content_hash": res["result_content_hash"],
                    }
                except PendingModificationError as exc:
                    assistant_reply = (
                        f"Could not apply the modification ({exc.code}): {exc.message}"
                    )
                    assistant_type = "clarification" if exc.code == "proposal_stale" else "text"
                    assistant_meta = {
                        "intent": "trip_modification_failed",
                        "proposal_id": str(target_id),
                        "proposal_status": exc.code.replace("proposal_", "")
                        if exc.code.startswith("proposal_")
                        else "failed",
                        "pending_modification_status": "failed",
                        "error_code": exc.code,
                        "error_details": exc.details,
                    }
        elif is_reject and (explicit_reject_id is not None or active_pending_rows):
            target_id = (
                explicit_reject_id
                if explicit_reject_id is not None
                else active_pending_rows[0].id
            )
            try:
                pm = await cancel_pending_modification(
                    session, target_id, trip_id=trip_id
                )
                assistant_reply = (
                    f"Modification proposal {pm.id} cancelled. Your itinerary remains at v{ctx.itinerary_version} unchanged."
                )
                assistant_type = "text"
                assistant_meta = {
                    "intent": "trip_modification_cancelled",
                    "proposal_id": str(pm.id),
                    "proposal_status": "cancelled",
                    "pending_modification_status": "cancelled",
                }
            except PendingModificationError as exc:
                assistant_reply = exc.message
                assistant_meta = {"error_code": exc.code}
        elif active_pending_rows and _norm_utterance(user_content) in ("ok", "okay", "sure", "fine", "yes"):
            pm = active_pending_rows[0]
            assistant_reply = (
                f"Please reply 'confirm {pm.id}' (or 'confirm') to apply the proposed changes ({pm.proposal_summary}), "
                "or 'cancel' to discard them."
            )
            assistant_type = "clarification"
            assistant_meta = {
                "intent": "trip_modification_confirmation_required",
                "proposal_id": str(pm.id),
                "proposal_status": "confirmation_required",
            }

        if assistant_reply is None:
            low_q = user_content.strip().casefold()
            is_booking_req = any(w in low_q for w in ("book ", "payment", "pay ", "reserve "))
            if not is_booking_req and any(
                w in low_q for w in ("hotel", "hotels", "restaurant", "restaurants", "food budget", "meal budget")
            ):
                travel_req = TravelRequest(
                    origin=trip.origin,
                    destination=trip.destination,
                    departure_date=trip.departure_date,
                    return_date=trip.return_date,
                    travellers=trip.travellers,
                    interests=trip.interests,
                    budget=float(trip.budget),
                    currency=trip.currency,
                )
                visit_list = proposal.get("visits", []) if isinstance(proposal, dict) else []
                anchor_pts = [
                    Point(latitude=v["latitude"], longitude=v["longitude"])
                    for v in visit_list
                    if isinstance(v, dict)
                    and v.get("latitude") is not None
                    and v.get("longitude") is not None
                ]
                if "food budget" in low_q or "meal budget" in low_q:
                    bb = proposal.get("budget_breakdown") if isinstance(proposal, dict) else None
                    meal_item = None
                    if isinstance(bb, dict):
                        for item in bb.get("items") or []:
                            if isinstance(item, dict) and item.get("category") == "meals":
                                meal_item = item
                                break
                    if meal_item and meal_item.get("amount_paise") is not None:
                        amt_inr = meal_item["amount_paise"] / 100
                        prov = meal_item.get("provenance", "estimated")
                        assistant_reply = (
                            f"Meal budget estimate is ₹{amt_inr:,.0f} {trip.currency} ({prov})."
                        )
                    else:
                        assistant_reply = (
                            f"Meal costs are currently unknown for {trip.origin} → {trip.destination}. "
                            "Supply meal estimates or discover restaurants to compare meal price levels."
                        )
                    assistant_type = "text"
                    assistant_meta = {"intent": "budget_question"}
                elif "restaurant" in low_q:
                    day_m = re.search(r"\bday\s+(\d+)\b", low_q)
                    day_num = int(day_m.group(1)) if day_m else None
                    day_pts = [
                        Point(latitude=v["latitude"], longitude=v["longitude"])
                        for v in visit_list
                        if isinstance(v, dict)
                        and v.get("latitude") is not None
                        and v.get("longitude") is not None
                        and (day_num is None or v.get("day") == day_num)
                    ] or anchor_pts
                    veg_only = "vegetarian" in low_q or "veg " in low_q
                    rcrit = RestaurantSearchCriteria(
                        day=day_num,
                        vegetarian_only=veg_only,
                    )
                    try:
                        rcands = await discover_restaurants(
                            rcrit,
                            trip=travel_req,
                            center=day_pts[0] if day_pts else None,
                        )
                        rranked = rank_restaurants(
                            rcands, anchor_points=day_pts, criteria=rcrit
                        )
                        if rcands and run is not None:
                            await upsert_hospitality_candidates(
                                session,
                                trip_id=trip_id,
                                workflow_id=run.workflow_id,
                                candidate_type="restaurant",
                                candidates=rcands,
                                status="recommended" if rranked else "discovered",
                            )
                        if rranked:
                            top_lines = "; ".join(
                                f"{r.candidate.name} ({r.explanation})" for r in rranked[:3]
                            )
                            assistant_reply = f"Top restaurant options: {top_lines}."
                        else:
                            assistant_reply = (
                                "No matching restaurants were found with verified criteria for that request."
                            )
                    except ProviderError as exc:
                        assistant_reply = f"Restaurant discovery failed ({exc})."
                    assistant_type = "text"
                    assistant_meta = {"intent": "restaurant_discovery"}
                elif "replace" in low_q and "hotel" in low_q and run is not None and run.content_hash:
                    existing_h = await list_hospitality_candidates(
                        session, trip_id, candidate_type="hotel"
                    )
                    from app.schemas.hospitality import HotelCandidate

                    cands = [HotelCandidate.model_validate(r.payload) for r in existing_h]
                    if not cands:
                        try:
                            cands = await discover_hotels(
                                HotelSearchCriteria(), trip=travel_req
                            )
                            if cands:
                                await upsert_hospitality_candidates(
                                    session,
                                    trip_id=trip_id,
                                    workflow_id=run.workflow_id,
                                    candidate_type="hotel",
                                    candidates=cands,
                                    status="compared",
                                )
                        except ProviderError:
                            cands = []
                    hranked = rank_hotels(cands, trip=travel_req, anchor_points=anchor_pts)
                    if "cheaper" in low_q:
                        priced = [r for r in hranked if r.comparable_nightly_paise is not None]
                        if priced:
                            hranked = sorted(priced, key=lambda r: r.comparable_nightly_paise or 0)
                    if hranked:
                        chosen = hranked[0].candidate
                        nightly = hranked[0].comparable_nightly_paise
                        hotel_origin = HotelOrigin(
                            name=chosen.name,
                            hotel_ref=chosen.hotel_id,
                            latitude=chosen.latitude,
                            longitude=chosen.longitude,
                            address=chosen.address,
                            check_in_date=chosen.check_in_date,
                            check_out_date=chosen.check_out_date,
                            provenance="verified_provider",
                            estimated_nightly_cost_paise=nightly,
                            cost_provenance="quoted" if nightly is not None else "unknown",
                        )
                        op = ItineraryModification(operation="set_hotel", hotel=hotel_origin)
                        summary = f"Replace hotel with {chosen.name}"
                        pm = await create_pending_modification(
                            session,
                            conversation_id=conversation_id,
                            workflow_id=run.workflow_id,
                            trip_id=trip_id,
                            operations=[op.model_dump(mode="json")],
                            proposal_summary=summary,
                            itinerary_version=run.itinerary_version,
                            content_hash=run.content_hash,
                            idempotency_key=f"msg-{user_message_id}",
                        )
                        assistant_reply = (
                            f"Proposed itinerary change (v{ctx.itinerary_version}, proposal {pm.id}): "
                            f"{summary}. Reply 'confirm {pm.id}' to apply and re-optimize, or 'cancel' to discard."
                        )
                        assistant_type = "action_suggestion"
                        assistant_meta = {
                            "intent": "trip_modification_request",
                            "proposal_id": str(pm.id),
                            "proposal_status": pm.status,
                            "expires_at": pm.expires_at.isoformat(),
                        }
                    else:
                        assistant_reply = "No comparable hotel candidates are available to replace the current hotel."
                        assistant_type = "clarification"
                        assistant_meta = {"intent": "hotel_discovery"}
                elif "hotel" in low_q and not any(
                    w in low_q for w in ("changed", "recalculate", "reoptimize")
                ):
                    price_m = re.search(r"(?:under|below|max)\s*₹?\s*([\d,]+)", low_q)
                    max_inr = float(price_m.group(1).replace(",", "")) if price_m else None
                    hcrit = HotelSearchCriteria(max_nightly_price_inr=max_inr)
                    try:
                        hcands = await discover_hotels(hcrit, trip=travel_req)
                        hranked = rank_hotels(
                            hcands, trip=travel_req, anchor_points=anchor_pts, criteria=hcrit
                        )
                        if hcands and run is not None:
                            await upsert_hospitality_candidates(
                                session,
                                trip_id=trip_id,
                                workflow_id=run.workflow_id,
                                candidate_type="hotel",
                                candidates=hcands,
                                status="recommended" if hranked else "discovered",
                            )
                        if hranked:
                            top_lines = "; ".join(
                                f"{r.candidate.name} ({r.explanation})" for r in hranked[:3]
                            )
                            assistant_reply = f"Top hotel options: {top_lines}."
                        else:
                            assistant_reply = "No hotel options were returned for that query."
                    except ProviderError as exc:
                        assistant_reply = f"Hotel discovery failed ({exc})."
                    assistant_type = "text"
                    assistant_meta = {"intent": "hotel_discovery"}
            elif not is_booking_req and any(
                w in low_q
                for w in (
                    "flight",
                    "flights",
                    "train",
                    "trains",
                    "bus",
                    "buses",
                    "most time at my destination",
                )
            ):
                travel_req = TravelRequest(
                    origin=trip.origin,
                    destination=trip.destination,
                    departure_date=trip.departure_date,
                    return_date=trip.return_date,
                    travellers=trip.travellers,
                    interests=trip.interests,
                    budget=float(trip.budget),
                    currency=trip.currency,
                )
                modes: list[TransportMode] = []
                if "flight" in low_q:
                    modes.append("flight")
                if "train" in low_q:
                    modes.append("train")
                if "bus" in low_q:
                    modes.append("bus")
                if not modes:
                    modes = ["flight", "train", "bus"]
                price_m = re.search(r"(?:under|below|max)\s*₹?\s*([\d,]+)", low_q)
                max_fare = float(price_m.group(1).replace(",", "")) if price_m else None
                dep_pref = "overnight" if "overnight" in low_q else "any"
                direct_only = "direct" in low_q or "nonstop" in low_q
                t_crit = TransportSearchCriteria(
                    modes=modes,
                    max_fare_inr=max_fare,
                    departure_preference=dep_pref,  # type: ignore[arg-type]
                    direct_only=direct_only,
                )
                t_res = await search_intercity_transport(t_crit, trip=travel_req)
                opts = list(t_res.ranked_options)
                if "cheapest" in low_q:
                    opts.sort(
                        key=lambda o: (
                            o.total_fare_paise if o.total_fare_paise is not None else 10**12,
                            o.candidate.duration_minutes,
                        )
                    )
                elif "most time at my destination" in low_q:
                    opts.sort(key=lambda o: o.candidate.arrival_time)
                cands_to_save = [o.candidate for o in opts]
                if cands_to_save and run is not None:
                    await upsert_transport_candidates(
                        session,
                        trip_id=trip_id,
                        workflow_id=run.workflow_id,
                        candidates=cands_to_save,
                        status="recommended",
                    )
                if opts:
                    top_lines = "; ".join(o.explanation for o in opts[:3])
                    assistant_reply = (
                        f"Top intercity transport options ({trip.origin} → {trip.destination}): {top_lines}."
                    )
                else:
                    status_summary = ", ".join(
                        f"{s.mode}: {s.status}" for s in t_res.category_statuses
                    )
                    assistant_reply = (
                        f"No matching transport options found ({status_summary})."
                    )
                assistant_type = "text"
                assistant_meta = {"intent": "transport_discovery"}

        if assistant_reply is None:
            graph = build_conversation_graph(
                classifier=classifier, llm_provider=llm_provider
            )
            result = await graph.ainvoke(
                {
                    "trip_id": str(trip_id),
                    "conversation_id": str(conversation_id),
                    "user_message_id": str(user_message_id),
                    "user_content": user_content,
                    "trip_context": ctx.model_dump(mode="json"),
                    "history": history,
                    "proposal": proposal,
                    "interests": trip.interests,
                    "known_attractions": known_attractions_dicts,
                    "trip_days": trip_days,
                    "workflow_id": str(run.workflow_id) if run else None,
                    "content_hash": run.content_hash if run else None,
                }
            )
            assistant_reply = result["assistant_reply"]
            assistant_type = result.get("assistant_message_type", "text")
            assistant_meta = result.get("assistant_metadata") or {
                "intent": (result.get("classification") or {}).get("intent")
            }

            pending_data = assistant_meta.get("pending_modification")
            if isinstance(pending_data, dict) and run is not None:
                pm = await create_pending_modification(
                    session,
                    conversation_id=conversation_id,
                    workflow_id=run.workflow_id,
                    trip_id=trip_id,
                    operations=pending_data["operations"],
                    proposal_summary=pending_data["summary"],
                    itinerary_version=int(pending_data["itinerary_version"]),
                    content_hash=str(pending_data["content_hash"]),
                    idempotency_key=f"msg-{user_message_id}",
                )
                pending_data["id"] = str(pm.id)
                assistant_meta["proposal_id"] = str(pm.id)
                assistant_meta["proposal_status"] = pm.status
                assistant_meta["expires_at"] = pm.expires_at.isoformat()
                assistant_reply = (
                    f"Proposed itinerary change (v{ctx.itinerary_version}, proposal {pm.id}): "
                    f"{pm.proposal_summary}. Reply 'confirm {pm.id}' to apply and re-optimize, "
                    "or 'cancel' to discard."
                )

        now = datetime.now(timezone.utc)
        max_seq = await session.scalar(
            select(func.coalesce(func.max(ConversationMessage.sequence_number), 0)).where(
                ConversationMessage.conversation_id == conversation_id
            )
        )
        assistant_msg = ConversationMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_reply,
            message_type=assistant_type,
            status="completed",
            metadata_json=assistant_meta,
            sequence_number=int(max_seq or 0) + 1,
            created_at=now,
        )
        session.add(assistant_msg)
        if user_msg is not None:
            user_msg.status = "completed"
        conv = await session.get(Conversation, conversation_id)
        if conv is not None:
            conv.updated_at = now
            conv.last_message_at = now
        await session.flush()
        return "completed", assistant_msg.id
    except Exception:
        if user_msg is not None:
            user_msg.status = "failed"
            await session.flush()
        return "failed", None
