"""Tests for Milestone 8.0: Booking Transaction Foundation (PostgreSQL-backed, offline)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models.booking import (
    BookingAuthorization,
    BookingOutboxEvent,
    PaymentAttempt,
    ProviderWebhookEvent,
)
from app.db.models.trip import Trip
from app.db.models.user import User
from app.db.models.workflow_run import WorkflowRun
from app.main import app
from app.schemas.booking import (
    BookingAuthorizationRequest,
    BookingProposalCreateRequest,
)
from app.services.booking_foundation import (
    PROPOSAL_TRANSITIONS,
    BookingError,
    assert_transition,
    authorize_booking_proposal,
    create_booking_proposal,
    get_booking_status_summary,
    invalidate_proposal_on_change,
    revoke_booking_proposal,
)
from app.services.booking_outbox import ExecutionOutcome, process_pending_outbox_events
from app.services.booking_reconciliation import (
    ReconciliationProbeResult,
    create_refund_for_failed_or_cancelled_booking,
    reconcile_booking_attempt,
    reconcile_refund_record,
)
from app.services.booking_webhooks import ingest_provider_webhook


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def _seed_trip(session) -> Trip:
    user = User(email=f"booking-test-{uuid4()}@example.com")
    session.add(user)
    await session.flush()
    wf_id = uuid4()
    trip = Trip(
        user_id=user.id,
        workflow_id=wf_id,
        status="planning",
        origin="Delhi",
        destination="Goa",
        departure_date=_utcnow().date() + timedelta(days=10),
        return_date=_utcnow().date() + timedelta(days=14),
        travellers=2,
        interests=[],
        budget=Decimal("50000.00"),
        currency="INR",
    )
    session.add(trip)
    await session.flush()
    session.add(WorkflowRun(workflow_id=wf_id, trip_id=trip.id, status="planning"))
    await session.flush()
    return trip


def _sample_proposal_req(
    *,
    total_paise: int = 1250000,
    ttl_seconds: int = 900,
) -> BookingProposalCreateRequest:
    return BookingProposalCreateRequest(
        candidate_ref="hotel-123",
        candidate_category="hotel",
        provider_id="mock_hotel",
        provider_product_id="room-deluxe-1",
        proposal_payload={
            "title": "Seaside Resort Goa",
            "check_in": "2026-12-15",
            "check_out": "2026-12-19",
            "cancellation_policy": {"refundable": True, "free_until_hours": 24},
        },
        currency="INR",
        total_payable_paise=total_paise,
        ttl_seconds=ttl_seconds,
    )


class _StubExecutionAdapter:
    def __init__(self, outcomes: list[ExecutionOutcome]) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    async def execute_booking_attempt(self, *, attempt, proposal, payload) -> ExecutionOutcome:
        self.calls += 1
        return self._outcomes.pop(0)


class _StubReconciliationAdapter:
    def __init__(
        self,
        *,
        booking_result: ReconciliationProbeResult | None = None,
        refund_result: ReconciliationProbeResult | None = None,
    ) -> None:
        self._booking_result = booking_result or ReconciliationProbeResult(outcome="still_pending")
        self._refund_result = refund_result or ReconciliationProbeResult(outcome="still_pending")

    async def lookup_booking_status(self, attempt) -> ReconciliationProbeResult:
        return self._booking_result

    async def lookup_payment_status(self, payment) -> ReconciliationProbeResult:
        return ReconciliationProbeResult(outcome="unsupported")

    async def lookup_refund_status(self, refund) -> ReconciliationProbeResult:
        return self._refund_result


def test_proposal_hash_authorize_idempotency_and_mutation_invalidation() -> None:
    async def _run() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                trip = await _seed_trip(session)

                proposal = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                assert proposal.status == "pending_authorization"
                assert len(proposal.proposal_hash) == 64

                # Mismatched hash must be rejected
                with pytest.raises(BookingError) as exc_info:
                    await authorize_booking_proposal(
                        session,
                        trip.id,
                        proposal.id,
                        BookingAuthorizationRequest(
                            proposal_hash="0" * 64,
                            user_authorization_ref="user-confirm-1",
                            idempotency_key="auth-bad-hash",
                        ),
                    )
                assert exc_info.value.code == "proposal_hash_mismatch"

                # Valid authorization creates exactly one BookingAuthorization, BookingAttempt, and OutboxEvent
                auth_req = BookingAuthorizationRequest(
                    proposal_hash=proposal.proposal_hash,
                    user_authorization_ref="user-confirm-1",
                    idempotency_key="auth-key-1",
                )
                prop1, auth1, attempt1 = await authorize_booking_proposal(
                    session, trip.id, proposal.id, auth_req
                )
                assert prop1.status == "executing"
                assert auth1.status == "consumed"
                assert attempt1.execution_status == "created"

                # Idempotent replay with same key & hash returns identical objects without duplicates
                prop2, auth2, attempt2 = await authorize_booking_proposal(
                    session, trip.id, proposal.id, auth_req
                )
                assert auth2.id == auth1.id
                assert attempt2.id == attempt1.id

                # Different idempotency key on already-authorized proposal is rejected
                with pytest.raises(BookingError) as dup_exc:
                    await authorize_booking_proposal(
                        session,
                        trip.id,
                        proposal.id,
                        BookingAuthorizationRequest(
                            proposal_hash=proposal.proposal_hash,
                            user_authorization_ref="user-confirm-2",
                            idempotency_key="auth-key-2",
                        ),
                    )
                assert dup_exc.value.code == "invalid_proposal_state"

                outbox_rows = (
                    await session.execute(
                        select(BookingOutboxEvent).where(
                            BookingOutboxEvent.booking_proposal_id == proposal.id
                        )
                    )
                ).scalars().all()
                assert len(outbox_rows) == 1

                # Price change invalidates proposal
                updated_prop = await invalidate_proposal_on_change(
                    session,
                    trip.id,
                    proposal.id,
                    reason_status="price_changed",
                    new_total_payable_paise=1500000,
                )
                assert updated_prop.status == "price_changed"

    asyncio.run(_run())


def test_proposal_expiry_and_revoke_and_invalid_transition() -> None:
    with pytest.raises(BookingError) as trans_exc:
        assert_transition(PROPOSAL_TRANSITIONS, "cancelled", "authorized", "BookingProposal")
    assert trans_exc.value.code == "invalid_state_transition"

    async def _run() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                trip = await _seed_trip(session)

                expired_prop = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                expired_prop.expires_at = _utcnow() - timedelta(minutes=1)
                await session.flush()

                with pytest.raises(BookingError) as exp_exc:
                    await authorize_booking_proposal(
                        session,
                        trip.id,
                        expired_prop.id,
                        BookingAuthorizationRequest(
                            proposal_hash=expired_prop.proposal_hash,
                            user_authorization_ref="user-confirm-exp",
                            idempotency_key="auth-expired",
                        ),
                    )
                assert exp_exc.value.code == "proposal_expired"

                prop = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                revoked = await revoke_booking_proposal(session, trip.id, prop.id, "user_changed_mind")
                assert revoked.status == "rejected"
                with pytest.raises(BookingError):
                    await authorize_booking_proposal(
                        session,
                        trip.id,
                        prop.id,
                        BookingAuthorizationRequest(
                            proposal_hash=prop.proposal_hash,
                            user_authorization_ref="user-confirm-rev",
                            idempotency_key="auth-after-revoke",
                        ),
                    )

    asyncio.run(_run())


def test_outbox_execution_retry_duplicate_and_uncertain_timeout_reconciliation() -> None:
    async def _run() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                trip = await _seed_trip(session)

                # Case 1: Transient failure -> retry -> confirmed + duplicate skip
                prop1 = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                _, _, attempt1 = await authorize_booking_proposal(
                    session,
                    trip.id,
                    prop1.id,
                    BookingAuthorizationRequest(
                        proposal_hash=prop1.proposal_hash,
                        user_authorization_ref="u-1",
                        idempotency_key="k-retry-confirm",
                    ),
                )
                adapter1 = _StubExecutionAdapter(
                    [
                        ExecutionOutcome(status="failed_transient", error_classification="http_503"),
                        ExecutionOutcome(
                            status="confirmed",
                            provider_reference="BK-999",
                            confirmation_details={"pnr": "BK-999"},
                        ),
                    ]
                )
                res1 = await process_pending_outbox_events(session, adapter=adapter1, max_attempts=3)
                assert res1["retried"] == 1
                assert attempt1.execution_status == "submitted"

                res2 = await process_pending_outbox_events(session, adapter=adapter1, max_attempts=3)
                assert res2["processed"] == 1
                assert attempt1.execution_status == "confirmed"
                assert attempt1.provider_reference == "BK-999"

                # Inject duplicate outbox event for already-confirmed attempt -> skipped
                dup_event = BookingOutboxEvent(
                    booking_proposal_id=prop1.id,
                    event_type="booking.execute_intent",
                    idempotency_key="dup-outbox-key-1",
                    payload={"booking_attempt_id": str(attempt1.id)},
                    status="pending",
                )
                session.add(dup_event)
                await session.flush()
                res3 = await process_pending_outbox_events(session, adapter=adapter1)
                assert res3["skipped_duplicate"] == 1
                assert adapter1.calls == 2

                # Case 2: uncertain_timeout never retries and blocks auto-refund
                prop2 = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                _, _, attempt2 = await authorize_booking_proposal(
                    session,
                    trip.id,
                    prop2.id,
                    BookingAuthorizationRequest(
                        proposal_hash=prop2.proposal_hash,
                        user_authorization_ref="u-2",
                        idempotency_key="k-timeout",
                    ),
                )
                payment2 = PaymentAttempt(
                    booking_proposal_id=prop2.id,
                    booking_attempt_id=attempt2.id,
                    payment_provider="razorpay",
                    amount_paise=prop2.total_payable_paise,
                    currency="INR",
                    payment_status="captured",
                    idempotency_key="pay-k-timeout",
                )
                session.add(payment2)
                await session.flush()

                adapter2 = _StubExecutionAdapter(
                    [ExecutionOutcome(status="uncertain_timeout", error_classification="timeout")]
                )
                res_timeout = await process_pending_outbox_events(session, adapter=adapter2)
                assert res_timeout["uncertain"] == 1
                assert attempt2.execution_status == "uncertain_timeout"

                # Refund MUST be blocked while uncertain_timeout
                with pytest.raises(BookingError) as refund_block:
                    await create_refund_for_failed_or_cancelled_booking(
                        session,
                        payment_attempt_id=payment2.id,
                        booking_attempt_id=attempt2.id,
                        refund_amount_paise=prop2.total_payable_paise,
                        reason="test",
                        idempotency_key="rfnd-blocked-1",
                    )
                assert refund_block.value.code == "booking_outcome_uncertain"

                # Unsupported reconciliation when adapter=None
                unsup = await reconcile_booking_attempt(session, attempt_id=attempt2.id, adapter=None)
                assert unsup.status == "unsupported"
                assert unsup.manual_reconciliation_required is True
                assert attempt2.execution_status == "uncertain_timeout"

                # Reconcile to failed -> refund now allowed -> reconcile refund to succeeded
                rec_fail = await reconcile_booking_attempt(
                    session,
                    attempt_id=attempt2.id,
                    adapter=_StubReconciliationAdapter(
                        booking_result=ReconciliationProbeResult(
                            outcome="failed", reason="inventory_sold_out"
                        )
                    ),
                )
                assert rec_fail.status == "failed"

                refund = await create_refund_for_failed_or_cancelled_booking(
                    session,
                    payment_attempt_id=payment2.id,
                    booking_attempt_id=attempt2.id,
                    refund_amount_paise=prop2.total_payable_paise,
                    reason="inventory_sold_out",
                    idempotency_key="rfnd-allowed-1",
                )
                assert refund.refund_status == "requested"

                rec_ref = await reconcile_refund_record(
                    session,
                    refund_id=refund.id,
                    adapter=_StubReconciliationAdapter(
                        refund_result=ReconciliationProbeResult(
                            outcome="confirmed", provider_ref="rfnd_123"
                        )
                    ),
                )
                assert rec_ref.status == "reconciled"
                assert refund.refund_status == "succeeded"

                summary = await get_booking_status_summary(session, trip.id, prop1.id)
                assert summary["record"].provider_reference == "BK-999"

    asyncio.run(_run())


def test_webhook_hmac_dedup_sanitization_and_monotonic_updates() -> None:
    secret = "whsec_test_secret_123"

    async def _run() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                trip = await _seed_trip(session)

                prop = await create_booking_proposal(session, trip.id, _sample_proposal_req())
                payment = PaymentAttempt(
                    booking_proposal_id=prop.id,
                    payment_provider="razorpay",
                    amount_paise=prop.total_payable_paise,
                    currency="INR",
                    payment_status="created",
                    idempotency_key="pay-wh-1",
                )
                session.add(payment)
                await session.flush()

                body_captured = json.dumps(
                    {
                        "event_id": "evt_cap_1",
                        "event_type": "payment.captured",
                        "payment_attempt_id": str(payment.id),
                        "provider_payment_ref": "pay_rzp_1",
                        "status": "captured",
                        "card_number": "4111111111111111",
                    }
                ).encode("utf-8")
                sig_captured = hmac.new(secret.encode("utf-8"), body_captured, hashlib.sha256).hexdigest()

                # Bad signature rejected
                with pytest.raises(BookingError) as sig_exc:
                    await ingest_provider_webhook(
                        session,
                        provider="razorpay",
                        raw_body=body_captured,
                        signature_header="bad_sig",
                        webhook_secret=secret,
                    )
                assert sig_exc.value.code == "invalid_webhook_signature"

                # Valid signature processes and redacts card_number
                resp1 = await ingest_provider_webhook(
                    session,
                    provider="razorpay",
                    raw_body=body_captured,
                    signature_header=f"sha256={sig_captured}",
                    webhook_secret=secret,
                )
                assert resp1.processing_status == "processed"
                assert resp1.duplicate is False
                await session.refresh(payment)
                assert payment.payment_status == "captured"

                wh_row = (
                    await session.execute(
                        select(ProviderWebhookEvent).where(
                            ProviderWebhookEvent.provider_event_id == "evt_cap_1"
                        )
                    )
                ).scalar_one()
                assert wh_row.sanitized_metadata["card_number"] == "[REDACTED]"

                # Duplicate event returns duplicate=True
                resp_dup = await ingest_provider_webhook(
                    session,
                    provider="razorpay",
                    raw_body=body_captured,
                    signature_header=sig_captured,
                    webhook_secret=secret,
                )
                assert resp_dup.duplicate is True

                # Out-of-order older status ('authorized' after 'captured') does NOT regress payment
                body_older = json.dumps(
                    {
                        "event_id": "evt_auth_old",
                        "event_type": "payment.authorized",
                        "payment_attempt_id": str(payment.id),
                        "status": "authorized",
                    }
                ).encode("utf-8")
                sig_older = hmac.new(secret.encode("utf-8"), body_older, hashlib.sha256).hexdigest()
                await ingest_provider_webhook(
                    session,
                    provider="razorpay",
                    raw_body=body_older,
                    signature_header=sig_older,
                    webhook_secret=secret,
                )
                await session.refresh(payment)
                assert payment.payment_status == "captured"

    asyncio.run(_run())


def test_booking_rest_endpoints_access_control_and_no_raw_card_storage(monkeypatch) -> None:
    monkeypatch.setenv("BOOKING_WEBHOOK_SECRET_RAZORPAY", "whsec_api_1")
    with TestClient(app) as client:
        # Create trip via API
        trip_resp = client.post(
            "/api/trips",
            json={
                "origin": "Delhi",
                "destination": "Jaipur",
                "departure_date": str((_utcnow() + timedelta(days=20)).date()),
                "return_date": str((_utcnow() + timedelta(days=23)).date()),
                "travellers": 2,
                "budget": 40000,
                "currency": "INR",
            },
        )
        assert trip_resp.status_code in (200, 201, 202), trip_resp.text
        trip_data = trip_resp.json()
        trip_id = trip_data["trip_id"]
        owner_headers = {}
        token = trip_data.get("access_token") or trip_data.get("guest_access_token")
        if token:
            owner_headers["X-Trip-Access-Token"] = token

        # Reject raw card/CVV fields in proposal payload
        bad_prop = client.post(
            f"/api/trips/{trip_id}/booking/proposals",
            json={
                "candidate_ref": "h1",
                "candidate_category": "hotel",
                "provider_id": "mock_hotel",
                "proposal_payload": {"title": "Palace Hotel", "cvv": "123"},
                "currency": "INR",
                "total_payable_paise": 100000,
            },
            headers=owner_headers,
        )
        assert bad_prop.status_code == 422

        # Create valid proposal
        prop_resp = client.post(
            f"/api/trips/{trip_id}/booking/proposals",
            json={
                "candidate_ref": "h1",
                "candidate_category": "hotel",
                "provider_id": "mock_hotel",
                "proposal_payload": {"title": "Palace Hotel"},
                "currency": "INR",
                "total_payable_paise": 100000,
            },
            headers=owner_headers,
        )
        assert prop_resp.status_code == 201, prop_resp.text
        proposal = prop_resp.json()

        # Cross-user access rejected
        forbidden = client.get(
            f"/api/trips/{trip_id}/booking/proposals/{proposal['id']}",
            headers={"X-Trip-Access-Token": "wrong-token"},
        )
        assert forbidden.status_code in (403, 404)

        # Authorize & fetch status
        auth_resp = client.post(
            f"/api/trips/{trip_id}/booking/proposals/{proposal['id']}/authorize",
            json={
                "proposal_hash": proposal["proposal_hash"],
                "user_authorization_ref": "user-sig-1",
                "idempotency_key": "rest-auth-1",
            },
            headers=owner_headers,
        )
        assert auth_resp.status_code == 200, auth_resp.text

        status_resp = client.get(
            f"/api/trips/{trip_id}/booking/proposals/{proposal['id']}/status",
            headers=owner_headers,
        )
        assert status_resp.status_code == 200, status_resp.text
        assert len(status_resp.json()["attempts"]) == 1

        # Webhook endpoint validates HMAC
        wh_body = json.dumps({"event_id": "evt_api_1", "event_type": "booking.ping"}).encode("utf-8")
        wh_sig = hmac.new(b"whsec_api_1", wh_body, hashlib.sha256).hexdigest()
        wh_ok = client.post(
            "/api/webhooks/booking/razorpay",
            content=wh_body,
            headers={"X-Booking-Signature": wh_sig, "Content-Type": "application/json"},
        )
        assert wh_ok.status_code == 200, wh_ok.text
        assert wh_ok.json()["processing_status"] == "processed"
