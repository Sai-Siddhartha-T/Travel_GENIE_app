"""Transactional HITL decision recording and workflow-state transitions."""

from datetime import datetime, timezone
import hashlib
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.agent_execution import AgentExecution
from app.db.models.human_decision import HumanDecision
from app.db.models.trip import Trip
from app.db.models.trip_attraction import TripAttraction
from app.db.models.trip_transport import TripTransportCandidate
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun
from app.schemas.attraction import Attraction
from app.schemas.itinerary import ItineraryProposal
from app.schemas.route import Point
from app.schemas.transport import BusCandidate, FlightCandidate, TrainCandidate
from app.schemas.travel import HotelOrigin
from app.schemas.workflow import DecisionRequest
from app.services.enrichment import AttractionEnrichmentError, enrich_attraction
from app.services.itinerary import (
    ModificationInfeasibleError,
    _parse_modification_operations,
    content_hash,
    modify_proposal,
    validate_proposal,
)
from app.services.route_coverage import RouteCoverageError, ensure_directed_route_coverage
from app.services.transport_transfers import estimate_terminal_transfers
from app.services.version_store import store_itinerary_version


class DecisionError(Exception):
    """A rejected human decision with an API-safe error code."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 409,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def workflow_snapshot(run: WorkflowRun) -> dict:
    """Return the authoritative workflow fields owned by LangGraph."""
    return {
        "workflow_id": str(run.workflow_id),
        "trip_id": str(run.trip_id),
        "status": run.status,
        "approval_status": run.approval_status,
        "itinerary_version": run.itinerary_version,
        "content_hash": run.content_hash,
        "proposal": run.proposal,
        "final_itinerary": run.final_itinerary,
        "human_feedback": run.human_feedback,
    }


def _decision_request_hash(decision: DecisionRequest) -> str:
    payload = decision.model_dump(mode="json", exclude={"idempotency_key"})
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


async def record_decision(
    session: AsyncSession,
    workflow_id: UUID,
    decision: DecisionRequest,
    *,
    allow_existing: bool = False,
    manage_transaction: bool = True,
) -> dict:
    """Record a human decision atomically and update authoritative state.

    The workflow row is locked for the duration of the transaction. Decisions
    are append-only and keyed by (workflow_id, itinerary_version), so a duplicate
    decision can never be applied twice.
    """
    if manage_transaction:
        async with session.begin():
            return await _record_decision_in_tx(
                session, workflow_id, decision, allow_existing=allow_existing
            )
    return await _record_decision_in_tx(
        session, workflow_id, decision, allow_existing=allow_existing
    )


async def _record_decision_in_tx(
    session: AsyncSession,
    workflow_id: UUID,
    decision: DecisionRequest,
    *,
    allow_existing: bool = False,
) -> dict:
    run = await session.get(WorkflowRun, workflow_id, with_for_update=True)
    if run is None:
        raise DecisionError("workflow_not_found", "Workflow not found", 404)

    trip = await session.get(Trip, run.trip_id)
    if trip is None or trip.workflow_id != workflow_id:
        raise DecisionError(
            "workflow_trip_mismatch",
            "Workflow is not bound to its authoritative trip",
            500,
        )

    req_hash = _decision_request_hash(decision)
    if decision.idempotency_key is not None and not allow_existing:
        prior_rows = (
            await session.scalars(
                select(HumanDecision).where(HumanDecision.workflow_id == workflow_id)
            )
        ).all()
        for row in prior_rows:
            if (row.decision or {}).get("idempotency_key") == decision.idempotency_key:
                stored_hash = (row.decision or {}).get("request_hash")
                if stored_hash == req_hash:
                    return (row.decision or {}).get("result_snapshot") or workflow_snapshot(run)
                raise DecisionError(
                    "idempotency_key_conflict",
                    "Idempotency key was already used with a different decision payload",
                    409,
                )

    existing = await session.get(
        HumanDecision, (workflow_id, decision.itinerary_version)
    )
    if existing is not None:
        if (
            allow_existing
            and existing.decision.get("decision") == decision.decision
            and existing.decision.get("feedback", "") == decision.feedback
            and existing.decision.get("content_hash") == decision.content_hash
        ):
            if decision.decision == "approve":
                run.status = "completed"
                run.approval_status = "approved"
                run.final_itinerary = run.proposal
                trip.status = "approved"
            elif decision.decision == "reject":
                run.status = "rejected"
                run.approval_status = "rejected"
                trip.status = "rejected"
            else:
                run.status = "awaiting_review"
                run.approval_status = "pending"
                trip.status = "proposal_pending"
            run.updated_at = datetime.now(timezone.utc)
            trip.updated_at = run.updated_at
            registry = await session.get(
                WorkflowRegistry, workflow_id, with_for_update=True
            )
            if registry is not None:
                registry.lifecycle_status = run.status
                registry.updated_at = run.updated_at
            return workflow_snapshot(run)
        raise DecisionError(
            "duplicate_decision",
            "A decision already exists for this itinerary version",
        )

    if run.status != "awaiting_review" or run.approval_status != "pending":
        raise DecisionError(
            "invalid_workflow_state",
            f"Workflow is not awaiting review (status={run.status}, "
            f"approval_status={run.approval_status})",
        )
    if decision.itinerary_version != run.itinerary_version:
        raise DecisionError(
            "stale_itinerary_version",
            f"Decision targets version {decision.itinerary_version}, but the "
            f"current version is {run.itinerary_version}",
        )
    if decision.content_hash != run.content_hash:
        raise DecisionError(
            "content_hash_mismatch",
            "Decision content hash does not match the pending itinerary",
        )
    if not run.proposal:
        raise DecisionError(
            "invalid_workflow_state", "Workflow has no pending itinerary proposal"
        )

    if decision.decision == "modify":
        execution = await session.scalar(
            select(AgentExecution).where(
                AgentExecution.workflow_id == workflow_id,
                AgentExecution.node == "attraction_research",
                AgentExecution.status == "completed",
            )
        )
        attractions: list[Attraction] = []
        if execution is not None and isinstance(execution.output, dict):
            attractions = [
                Attraction.model_validate(item)
                for item in (execution.output.get("attractions") or [])
            ]
        if not attractions:
            rows = (
                await session.scalars(
                    select(TripAttraction).where(TripAttraction.workflow_id == workflow_id)
                )
            ).all()
            attractions = [
                Attraction(
                    place_id=row.place_id,
                    name=row.name,
                    latitude=row.latitude,
                    longitude=row.longitude,
                    category=row.category,
                    opening_hours_status=row.opening_status,
                    source=row.source,
                )
                for row in rows
            ]
        try:
            raw_mod_input = (
                decision.modifications
                if decision.modifications is not None
                else decision.feedback
            )
            known_by_id = {a.place_id: a for a in attractions}
            operations = _parse_modification_operations(raw_mod_input)
            extra_points: list[Point] = []
            if operations is not None:
                resolved_ops = []
                for op in operations:
                    if op.operation == "add" and (
                        not op.place_id
                        or op.place_id not in known_by_id
                        or op.query
                    ):
                        enriched, is_new = await enrich_attraction(
                            place_id=op.place_id,
                            query=op.query,
                            destination=trip.destination,
                            existing_attractions=attractions,
                            user_visit_minutes=op.visit_minutes,
                        )
                        if is_new and enriched.place_id not in known_by_id:
                            attractions.append(enriched)
                            known_by_id[enriched.place_id] = enriched
                            session.add(
                                TripAttraction(
                                    workflow_id=workflow_id,
                                    destination=trip.destination,
                                    place_id=enriched.place_id,
                                    name=enriched.name,
                                    latitude=enriched.latitude,
                                    longitude=enriched.longitude,
                                    category=enriched.category,
                                    opening_status=enriched.opening_hours_status,
                                    source=enriched.source,
                                )
                            )
                        extra_points.append(
                            Point(latitude=enriched.latitude, longitude=enriched.longitude)
                        )
                        op = op.model_copy(update={"place_id": enriched.place_id, "query": None})
                    elif op.operation == "replace" and (
                        not op.replacement_place_id
                        or op.replacement_place_id not in known_by_id
                        or op.replacement_query
                    ):
                        enriched, is_new = await enrich_attraction(
                            place_id=op.replacement_place_id,
                            query=op.replacement_query,
                            destination=trip.destination,
                            existing_attractions=attractions,
                            user_visit_minutes=op.visit_minutes,
                        )
                        if is_new and enriched.place_id not in known_by_id:
                            attractions.append(enriched)
                            known_by_id[enriched.place_id] = enriched
                            session.add(
                                TripAttraction(
                                    workflow_id=workflow_id,
                                    destination=trip.destination,
                                    place_id=enriched.place_id,
                                    name=enriched.name,
                                    latitude=enriched.latitude,
                                    longitude=enriched.longitude,
                                    category=enriched.category,
                                    opening_status=enriched.opening_hours_status,
                                    source=enriched.source,
                                )
                            )
                        extra_points.append(
                            Point(latitude=enriched.latitude, longitude=enriched.longitude)
                        )
                        op = op.model_copy(
                            update={
                                "replacement_place_id": enriched.place_id,
                                "replacement_query": None,
                            }
                        )
                    elif op.operation == "set_hotel" and op.hotel is not None:
                        if op.hotel.has_coordinates and op.hotel.point is not None:
                            extra_points.append(op.hotel.point)
                    resolved_ops.append(op)
                mod_payload = resolved_ops
            else:
                mod_payload = decision.feedback

            current_prop = ItineraryProposal.model_validate(run.proposal)
            route_points: list[Point] = []
            hotel = current_prop.hotel_origin or current_prop.request.hotel
            if isinstance(hotel, HotelOrigin) and hotel.has_coordinates and hotel.point is not None:
                route_points.append(hotel.point)
            for visit in current_prop.visits:
                route_points.append(Point(latitude=visit.latitude, longitude=visit.longitude))
            route_points.extend(extra_points)

            proposal_for_mod = run.proposal
            if extra_points:
                covered_routes = await ensure_directed_route_coverage(
                    current_prop.routes,
                    route_points,
                    current_prop.request.travel_mode,
                )
                proposal_for_mod = {
                    **run.proposal,
                    "routes": [r.model_dump(mode="json") for r in covered_routes],
                }

            # Recalculate terminal transfer routes & durations when hotel changes and transport is selected.
            if current_prop.request.transport_timeline is not None and isinstance(mod_payload, list):
                new_hotel_op = next(
                    (op for op in mod_payload if op.operation == "set_hotel" and op.hotel is not None),
                    None,
                )
                if new_hotel_op is not None and new_hotel_op.hotel is not None:
                    tl = current_prop.request.transport_timeline
                    selected_tc = None
                    if tl.outbound.selected_candidate_id is not None:
                        selected_tc = await session.get(
                            TripTransportCandidate, tl.outbound.selected_candidate_id
                        )
                    if selected_tc is None:
                        selected_tc = await session.scalar(
                            select(TripTransportCandidate)
                            .where(
                                TripTransportCandidate.trip_id == trip.id,
                                TripTransportCandidate.status == "selected",
                            )
                            .order_by(TripTransportCandidate.updated_at.desc())
                            .limit(1)
                        )
                    if selected_tc is not None:
                        from pydantic import TypeAdapter
                        from typing import Union

                        cand_obj = TypeAdapter(
                            Union[FlightCandidate, TrainCandidate, BusCandidate]
                        ).validate_python(selected_tc.payload)
                        transfer_est = await estimate_terminal_transfers(
                            cand_obj,
                            destination=trip.destination,
                            hotel=new_hotel_op.hotel,
                        )
                        selected_tc.transfer_estimate = transfer_est.model_dump(mode="json")
                        selected_tc.updated_at = datetime.now(timezone.utc)
                        if transfer_est.status == "complete" and transfer_est.legs:
                            out_mins = int(round((transfer_est.legs[0].duration_seconds or 0) / 60))
                            ret_mins = (
                                int(round((transfer_est.legs[1].duration_seconds or 0) / 60))
                                if len(transfer_est.legs) > 1
                                else out_mins
                            )
                            updated_tl = tl.model_copy(
                                update={
                                    "transfer_duration_minutes": out_mins,
                                    "return_transfer_duration_minutes": ret_mins,
                                }
                            )
                        else:
                            updated_tl = tl.model_copy(
                                update={
                                    "transfer_duration_minutes": None,
                                    "return_transfer_duration_minutes": None,
                                }
                            )
                        tl_dump = updated_tl.model_dump(mode="json")
                        req_copy = {**proposal_for_mod["request"], "transport_timeline": tl_dump}
                        proposal_for_mod = {**proposal_for_mod, "request": req_copy}
                        opt_req_copy = proposal_for_mod.get("optimization_request")
                        if isinstance(opt_req_copy, dict) and isinstance(opt_req_copy.get("trip"), dict):
                            proposal_for_mod["optimization_request"] = {
                                **opt_req_copy,
                                "trip": {**opt_req_copy["trip"], "transport_timeline": tl_dump},
                            }

            new_proposal = modify_proposal(proposal_for_mod, mod_payload, attractions)
            validate_proposal(ItineraryProposal.model_validate(new_proposal))
        except (AttractionEnrichmentError, RouteCoverageError) as exc:
            raise DecisionError(
                exc.code,
                exc.message,
                422,
                details=exc.details,
            ) from exc
        except ModificationInfeasibleError as exc:
            raise DecisionError(
                "infeasible_modification",
                str(exc),
                422,
                details={
                    "status": exc.status,
                    "warnings": exc.warnings,
                    "alternatives": exc.alternatives,
                    "missing_route_pairs": exc.missing_route_pairs,
                },
            ) from exc
        except ValueError as exc:
            raise DecisionError("invalid_modification", str(exc), 422) from exc
        new_hash = content_hash(new_proposal)
        await store_itinerary_version(session, new_proposal, new_hash)
        run.itinerary_version = new_proposal["itinerary_version"]
        run.content_hash = new_hash
        run.proposal = new_proposal
        run.status = "decision_pending_resume"
        run.approval_status = "pending"
        feedback_entry = (
            decision.feedback
            if decision.feedback.strip()
            else ", ".join(op.operation for op in (decision.modifications or []))
        )
        run.human_feedback = [*run.human_feedback, feedback_entry]
        trip_status = "decision_pending_resume"
    elif decision.decision == "approve":
        run.approval_status = "approved"
        run.status = "decision_pending_resume"
        trip_status = "decision_pending_resume"
    else:
        run.approval_status = "rejected"
        run.status = "decision_pending_resume"
        feedback_entry = (
            decision.feedback
            if decision.feedback.strip()
            else ", ".join(op.operation for op in (decision.modifications or []))
        )
        run.human_feedback = [*run.human_feedback, feedback_entry]
        trip_status = "decision_pending_resume"

    trip.status = trip_status
    trip.updated_at = datetime.now(timezone.utc)

    run.updated_at = datetime.now(timezone.utc)
    snapshot = workflow_snapshot(run)
    stored_decision = decision.model_dump(mode="json")
    stored_decision["request_hash"] = req_hash
    stored_decision["result_snapshot"] = snapshot
    session.add(
        HumanDecision(
            workflow_id=workflow_id,
            itinerary_version=decision.itinerary_version,
            decision=stored_decision,
            resume_status="pending",
        )
    )
    registry = await session.get(
        WorkflowRegistry, workflow_id, with_for_update=True
    )
    if registry is not None:
        registry.lifecycle_status = "decision_pending_resume"
        registry.recovery_status = "pending"
        registry.recovery_metadata = {
            **(registry.recovery_metadata or {}),
            "last_error_code": None,
        }
        registry.updated_at = run.updated_at
    return snapshot
