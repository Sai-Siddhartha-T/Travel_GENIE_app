"""Stage A verification tests for PostgreSQL persistence."""

import asyncio
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.health import check_database
from app.db.models.agent_execution import AgentExecution
from app.db.models.human_decision import HumanDecision
from app.db.models.itinerary_version import ItineraryVersion
from app.db.models.planned_visit import PlannedVisit
from app.db.models.trip import Trip
from app.db.models.trip_attraction import TripAttraction
from app.db.models.user import User
from app.db.models.workflow_registry import WorkflowRegistry
from app.db.models.workflow_run import WorkflowRun


def test_stage_a_database_connection_and_health() -> None:
    engine = create_engine(Settings().database_test_sync_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            assert connection.execute(text("SELECT 1")).scalar() == 1
    finally:
        engine.dispose()

    result = asyncio.run(check_database())
    assert result["status"] == "ok"


def test_database_health_fails_without_application_schema() -> None:
    engine = create_async_engine(
        Settings().database_test_url,
        connect_args={"options": "-csearch_path=missing_schema"},
    )

    async def case() -> None:
        try:
            with pytest.raises(RuntimeError, match="schema"):
                await check_database(engine)
        finally:
            await engine.dispose()

    asyncio.run(case())


def test_stage_a_trip_workflow_version_decision_roundtrip(db_engine) -> None:
    with Session(db_engine, expire_on_commit=False) as session, session.begin():
        user = User(email="stage-a-test@example.com")
        session.add(user)
        session.flush()

        trip = Trip(
            user_id=user.id,
            workflow_id=uuid4(),
            status="proposal_pending",
            origin="Pune",
            destination="Hyderabad",
            departure_date=date(2027, 1, 10),
            return_date=date(2027, 1, 12),
            travellers=2,
            interests=[],
            budget=Decimal("30000"),
            currency="INR",
        )
        session.add(trip)
        session.flush()

        workflow = WorkflowRun(
            workflow_id=trip.workflow_id,
            trip_id=trip.id,
            status="proposal_pending",
            itinerary_version=1,
            content_hash="a" * 64,
            approval_status="pending",
        )
        session.add(workflow)

        version = ItineraryVersion(
            workflow_id=workflow.workflow_id,
            version=1,
            content_hash="a" * 64,
            proposal={"visits": [], "estimated_total_cost": None, "clarifying_questions": []},
        )
        session.add(version)

        attraction = TripAttraction(
            workflow_id=workflow.workflow_id,
            destination="Hyderabad",
            place_id="hyd_001",
            name="Charminar",
            latitude=17.3616,
            longitude=78.4747,
            category="Historical",
            opening_status="not_verified",
            source="mock_fixture",
        )
        session.add(attraction)

        visit = PlannedVisit(
            workflow_id=workflow.workflow_id,
            version=1,
            day=1,
            place_id="hyd_001",
            start_time=None,
            duration_minutes=120,
            estimated_cost=Decimal("100"),
        )
        session.add(visit)

        decision = HumanDecision(
            workflow_id=workflow.workflow_id,
            itinerary_version=1,
            decision={
                "workflow_id": str(workflow.workflow_id),
                "itinerary_version": 1,
                "content_hash": "a" * 64,
                "decision": "approve",
                "feedback": "",
            },
        )
        session.add(decision)

        execution = AgentExecution(
            execution_key=f"{workflow.workflow_id}:stage-a",
            workflow_id=workflow.workflow_id,
            node="research",
            status="completed",
            input={"destination": "Hyderabad"},
            output={"attractions": []},
            model="test-model",
            request_count=1,
        )
        session.add(execution)

    with Session(db_engine) as session:
        persisted_trip = session.get(Trip, trip.id)
        assert persisted_trip is not None
        assert persisted_trip.destination == "Hyderabad"
        assert persisted_trip.workflow_id == workflow.workflow_id

        run = session.get(WorkflowRun, workflow.workflow_id)
        assert run is not None
        assert run.status == "proposal_pending"
        assert run.approval_status == "pending"

        version_row = session.get(ItineraryVersion, (workflow.workflow_id, 1))
        assert version_row is not None
        assert version_row.content_hash == "a" * 64

        attraction_row = session.get(TripAttraction, attraction.id)
        assert attraction_row is not None
        assert attraction_row.source == "mock_fixture"

        visit_row = session.get(PlannedVisit, (workflow.workflow_id, 1, 1, "hyd_001"))
        assert visit_row is not None
        assert visit_row.duration_minutes == 120

        decision_row = session.get(HumanDecision, (workflow.workflow_id, 1))
        assert decision_row is not None
        assert decision_row.decision["decision"] == "approve"

        execution_row = session.get(AgentExecution, execution.id)
        assert execution_row is not None
        assert execution_row.status == "completed"


def test_stage_a_transaction_rollback(db_engine) -> None:
    try:
        with Session(db_engine) as session, session.begin():
            session.add(User(email="stage-a-rollback@example.com"))
            session.flush()
            raise RuntimeError("intentional rollback")
    except RuntimeError:
        pass

    with Session(db_engine) as session:
        assert session.query(User).filter_by(email="stage-a-rollback@example.com").count() == 0


def test_trip_workflow_foreign_key_is_deferred_and_enforced(db_engine) -> None:
    with db_engine.connect() as connection:
        constraint = connection.execute(
            text(
                """
                SELECT condeferrable, condeferred
                FROM pg_constraint
                WHERE conname = 'fk_trips_workflow_id'
                """
            )
        ).one()
    assert constraint.condeferrable is True
    assert constraint.condeferred is True

    workflow_id = uuid4()
    with Session(db_engine, expire_on_commit=False) as session, session.begin():
        user = User(email=f"deferred-fk-{workflow_id}@example.com")
        session.add(user)
        session.flush()
        trip = Trip(
            user_id=user.id,
            workflow_id=workflow_id,
            status="registered",
            origin="Pune",
            destination="Hyderabad",
            departure_date=date(2027, 1, 10),
            return_date=date(2027, 1, 12),
            travellers=2,
            interests=[],
            budget=Decimal("30000"),
            currency="INR",
        )
        session.add(trip)
        session.flush()
        session.add(
            WorkflowRun(
                workflow_id=workflow_id,
                trip_id=trip.id,
                status="registered",
            )
        )
        trip_id = trip.id

    with Session(db_engine) as session:
        trip = session.get(Trip, trip_id)
        trip.workflow_id = uuid4()
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_workflow_registry_table_is_created_by_migration(db_engine) -> None:
    with db_engine.connect() as connection:
        count = connection.execute(
            text("SELECT count(*) FROM workflow_registry")
        ).scalar_one()
    assert count == 0


def test_workflow_registry_migration_backfills_existing_trip_workflow(db_engine) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie_test",
    )
    command.downgrade(config, "0005")
    workflow_id = uuid4()
    request_payload = {
        "origin": "Pune",
        "destination": "Hyderabad",
        "departure_date": "2027-01-10",
        "return_date": "2027-01-12",
        "travellers": 2,
        "interests": ["Museum"],
        "budget": 30000,
        "currency": "INR",
    }

    try:
        trip_id = uuid4()
        user_id = uuid4()
        with Session(db_engine, expire_on_commit=False) as session, session.begin():
            # Insert using SQL matching the 0005 schema (before 0015 added trip_mode, etc.)
            session.execute(
                text(
                    "INSERT INTO users (id, email, created_at, updated_at) "
                    "VALUES (:id, :email, NOW(), NOW())"
                ),
                {"id": user_id, "email": f"migration-{workflow_id}@example.com"},
            )
            session.execute(
                text(
                    "INSERT INTO trips (id, user_id, workflow_id, status, origin, destination, "
                    "departure_date, return_date, travellers, interests, budget, currency, "
                    "access_token_hash, created_at, updated_at) "
                    "VALUES (:id, :user_id, :workflow_id, :status, :origin, :destination, "
                    ":departure_date, :return_date, :travellers, CAST(:interests AS jsonb), :budget, "
                    ":currency, :access_token_hash, NOW(), NOW())"
                ),
                {
                    "id": trip_id,
                    "user_id": user_id,
                    "workflow_id": workflow_id,
                    "status": "proposal_pending",
                    "origin": request_payload["origin"],
                    "destination": request_payload["destination"],
                    "departure_date": date.fromisoformat(request_payload["departure_date"]),
                    "return_date": date.fromisoformat(request_payload["return_date"]),
                    "travellers": request_payload["travellers"],
                    "interests": json.dumps(request_payload["interests"]),
                    "budget": Decimal(str(request_payload["budget"])),
                    "currency": request_payload["currency"],
                    "access_token_hash": "a" * 64,
                },
            )
            session.execute(
                text(
                    "INSERT INTO workflow_runs (workflow_id, trip_id, status, itinerary_version, "
                    "approval_status, created_at, updated_at) "
                    "VALUES (:workflow_id, :trip_id, :status, 1, :approval_status, NOW(), NOW())"
                ),
                {
                    "workflow_id": workflow_id,
                    "trip_id": trip_id,
                    "status": "awaiting_review",
                    "approval_status": "pending",
                },
            )

        command.upgrade(config, "head")
        with Session(db_engine) as session:
            trip = session.get(Trip, trip_id)
            run = session.get(WorkflowRun, workflow_id)
            registry = session.get(WorkflowRegistry, workflow_id)
            assert trip is not None and run is not None and registry is not None
            assert registry.trip_id == trip_id
            assert registry.checkpoint_thread_id == str(workflow_id)
            assert registry.initial_state["request"] == request_payload
            assert registry.lifecycle_status == "awaiting_review"
            assert registry.recovery_status == "pending"
    finally:
        command.upgrade(config, "head")
