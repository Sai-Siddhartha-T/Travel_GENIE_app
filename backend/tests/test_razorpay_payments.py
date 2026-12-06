"""Deterministic tests for Milestone 8.1: Razorpay Test-Mode Payment Integration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import json
from typing import Callable
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select

from app.db.engine import async_session_factory
from app.db.models.booking import BookingProposal, PaymentAttempt, RefundRecord
from app.db.models.trip import Trip
from app.db.models.user import User
from app.db.models.workflow_run import WorkflowRun
from app.main import app
from app.providers.razorpay import (
    RazorpayClient,
    RazorpayConfig,
    RazorpayError,
    load_razorpay_config,
    validate_currency_and_amount,
    verify_razorpay_checkout_signature,
)
from app.schemas.booking import (
    BookingAuthorizationRequest,
    BookingProposalCreateRequest,
)
from app.services.booking_foundation import (
    BookingError,
    authorize_booking_proposal,
    create_booking_proposal,
)
from app.services.booking_webhooks import ingest_provider_webhook
from app.services.razorpay_payments import (
    create_razorpay_order_for_proposal,
    reconcile_razorpay_payment,
    reconcile_razorpay_refund,
    request_razorpay_refund,
    verify_razorpay_checkout_completion,
)

TEST_KEY_ID = "rzp_test_1234567890abcd"
TEST_KEY_SECRET = "test_secret_not_real_1234"
TEST_WEBHOOK_SECRET = "whsec_rzp_test_1234"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _make_config() -> RazorpayConfig:
    return RazorpayConfig(
        mode="test",
        key_id=TEST_KEY_ID,
        key_secret=TEST_KEY_SECRET,
        webhook_secret=TEST_WEBHOOK_SECRET,
        base_url="https://api.razorpay.com/v1",
        timeout_seconds=5.0,
    )


def _make_client(handler: Callable[[httpx.Request], httpx.Response]) -> RazorpayClient:
    return RazorpayClient(_make_config(), transport=httpx.MockTransport(handler), max_safe_retries=1)


def _sign_checkout(order_id: str, payment_id: str, secret: str = TEST_KEY_SECRET) -> str:
    return hmac.new(
        secret.encode("utf-8"), f"{order_id}|{payment_id}".encode("utf-8"), hashlib.sha256
    ).hexdigest()


async def _seed_authorized_proposal(
    session, *, total_paise: int = 250000, currency: str = "INR"
):
    user = User(email=f"rzp-test-{uuid4()}@example.com")
    session.add(user)
    await session.flush()
    wf_id = uuid4()
    trip = Trip(
        user_id=user.id,
        workflow_id=wf_id,
        status="planning",
        origin="Mumbai",
        destination="Goa",
        departure_date=_utcnow().date() + timedelta(days=15),
        return_date=_utcnow().date() + timedelta(days=18),
        travellers=2,
        interests=[],
        budget=Decimal("50000.00"),
        currency=currency,
    )
    session.add(trip)
    await session.flush()
    session.add(WorkflowRun(workflow_id=wf_id, trip_id=trip.id, status="planning"))
    await session.flush()

    proposal = await create_booking_proposal(
        session,
        trip.id,
        BookingProposalCreateRequest(
            candidate_ref="hotel-rzp-1",
            candidate_category="hotel",
            provider_id="mock_hotel",
            proposal_payload={"title": "Test Beach Hotel", "nights": 3},
            currency=currency,
            total_payable_paise=total_paise,
            ttl_seconds=900,
        ),
    )
    _, auth, _ = await authorize_booking_proposal(
        session,
        trip.id,
        proposal.id,
        BookingAuthorizationRequest(
            proposal_hash=proposal.proposal_hash,
            user_authorization_ref="user-auth-ref-1",
            idempotency_key=f"auth-{uuid4()}",
        ),
    )
    return trip, proposal, auth


def test_razorpay_config_security_and_amount_validation() -> None:
    with pytest.raises(RazorpayError) as missing_exc:
        load_razorpay_config(mode="test", allow_live_mode=False, key_id="", key_secret="")
    assert missing_exc.value.code == "missing_razorpay_credentials"

    with pytest.raises(RazorpayError) as live_exc:
        load_razorpay_config(
            mode="live",
            allow_live_mode=False,
            key_id="rzp_live_123",
            key_secret="sec",
        )
    assert live_exc.value.code == "live_mode_blocked"

    with pytest.raises(RazorpayError) as prefix_exc:
        load_razorpay_config(
            mode="test",
            allow_live_mode=False,
            key_id="rzp_live_123",
            key_secret="sec",
        )
    assert prefix_exc.value.code == "invalid_test_key_prefix"

    with pytest.raises(RazorpayError) as cur_exc:
        validate_currency_and_amount("USD", 5000)
    assert cur_exc.value.code == "unsupported_currency"

    with pytest.raises(RazorpayError) as amt_exc:
        validate_currency_and_amount("INR", 50)
    assert amt_exc.value.code == "invalid_amount"


def test_order_creation_idempotency_expiry_hash_mismatch_and_timeout() -> None:
    async def _run() -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(
                200,
                json={"id": "order_test_001", "status": "created", "amount": 250000, "currency": "INR"},
            )

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, auth = await _seed_authorized_proposal(session)

                # Create order
                p1, checkout1 = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip.id,
                    proposal_id=proposal.id,
                    idempotency_key="ord-idem-1",
                    razorpay_client=client,
                )
                assert p1.payment_status == "pending"
                assert checkout1.order_id == "order_test_001"
                assert checkout1.key_id == TEST_KEY_ID
                assert checkout1.mode == "test"
                assert TEST_KEY_SECRET not in checkout1.model_dump_json()

                # Idempotent retry does NOT create a second order
                p2, checkout2 = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip.id,
                    proposal_id=proposal.id,
                    idempotency_key="ord-idem-1",
                    razorpay_client=client,
                )
                assert p2.id == p1.id
                assert checkout2.order_id == "order_test_001"
                assert calls == 1

                # Proposal hash mismatch rejected
                proposal.proposal_hash = "f" * 64
                await session.flush()
                with pytest.raises(BookingError) as hash_exc:
                    await create_razorpay_order_for_proposal(
                        session,
                        trip_id=trip.id,
                        proposal_id=proposal.id,
                        idempotency_key="ord-idem-2",
                        razorpay_client=client,
                    )
                assert hash_exc.value.code == "proposal_hash_mismatch"

                # Expiry rejected
                proposal.expires_at = _utcnow() - timedelta(minutes=1)
                await session.flush()
                with pytest.raises(BookingError) as exp_exc:
                    await create_razorpay_order_for_proposal(
                        session,
                        trip_id=trip.id,
                        proposal_id=proposal.id,
                        idempotency_key="ord-idem-3",
                        razorpay_client=client,
                    )
                assert exp_exc.value.code == "proposal_expired"

                # Timeout on create_order marks PaymentAttempt uncertain
                trip2, prop2, _ = await _seed_authorized_proposal(session)

                def timeout_handler(request: httpx.Request) -> httpx.Response:
                    raise httpx.ReadTimeout("timeout", request=request)

                with pytest.raises(BookingError) as to_exc:
                    await create_razorpay_order_for_proposal(
                        session,
                        trip_id=trip2.id,
                        proposal_id=prop2.id,
                        idempotency_key="ord-timeout-1",
                        razorpay_client=_make_client(timeout_handler),
                    )
                assert to_exc.value.code == "razorpay_timeout"
                uncertain_p = (
                    await session.execute(
                        select(PaymentAttempt).where(PaymentAttempt.booking_proposal_id == prop2.id)
                    )
                ).scalar_one()
                assert uncertain_p.payment_status == "uncertain"

    asyncio.run(_run())


def test_checkout_signature_verification_and_reconciliation() -> None:
    assert verify_razorpay_checkout_signature(
        order_id="order_1",
        payment_id="pay_1",
        signature=_sign_checkout("order_1", "pay_1"),
        key_secret=TEST_KEY_SECRET,
    )
    assert not verify_razorpay_checkout_signature(
        order_id="order_1",
        payment_id="pay_1",
        signature="wrong_sig",
        key_secret=TEST_KEY_SECRET,
    )

    async def _run() -> None:
        state = {"payment_status": "authorized"}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path.endswith("/orders"):
                return httpx.Response(200, json={"id": "order_chk_1", "status": "created"})
            if request.method == "GET" and request.url.path.endswith("/payments/pay_chk_1"):
                return httpx.Response(
                    200,
                    json={"id": "pay_chk_1", "order_id": "order_chk_1", "status": state["payment_status"]},
                )
            if request.method == "GET" and request.url.path.endswith("/orders/order_chk_1/payments"):
                return httpx.Response(
                    200,
                    json={
                        "items": [
                            {
                                "id": "pay_chk_1",
                                "order_id": "order_chk_1",
                                "amount": 250000,
                                "currency": "INR",
                                "status": state["payment_status"],
                            }
                        ]
                    },
                )
            return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "description": "not found"}})

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session)
                payment, checkout = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip.id,
                    proposal_id=proposal.id,
                    idempotency_key="chk-1",
                    razorpay_client=client,
                )

                # Invalid signature rejected
                with pytest.raises(BookingError) as bad_sig:
                    await verify_razorpay_checkout_completion(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        razorpay_order_id=checkout.order_id,
                        razorpay_payment_id="pay_chk_1",
                        razorpay_signature="bad_signature",
                        razorpay_client=client,
                    )
                assert bad_sig.value.code == "invalid_checkout_signature"

                # Valid signature, but Razorpay still reports 'authorized' -> NOT marked 'captured'
                verified = await verify_razorpay_checkout_completion(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    razorpay_order_id=checkout.order_id,
                    razorpay_payment_id="pay_chk_1",
                    razorpay_signature=_sign_checkout(checkout.order_id, "pay_chk_1"),
                    razorpay_client=client,
                )
                assert verified.payment_status == "authorized"

                # Reconcile once Razorpay transitions to captured
                state["payment_status"] = "captured"
                rec = await reconcile_razorpay_payment(
                    session, payment_attempt_id=payment.id, razorpay_client=client
                )
                assert rec.status == "reconciled"
                assert payment.payment_status == "captured"

    asyncio.run(_run())


def test_razorpay_webhooks_out_of_order_and_captured_protection() -> None:
    async def _run() -> None:
        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session)
                payment = PaymentAttempt(
                    booking_proposal_id=proposal.id,
                    payment_provider="razorpay",
                    provider_payment_ref="pay_wh_1",
                    amount_paise=proposal.total_payable_paise,
                    currency="INR",
                    payment_status="pending",
                    idempotency_key="wh-pay-1",
                    provider_response_metadata={"razorpay_order_id": "order_wh_1"},
                )
                session.add(payment)
                await session.flush()

                def send_wh(event: str, entity: dict, event_id: str):
                    raw = json.dumps(
                        {"event": event, "payload": {"payment": {"entity": entity}}}
                    ).encode("utf-8")
                    sig = hmac.new(TEST_WEBHOOK_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
                    return ingest_provider_webhook(
                        session,
                        provider="razorpay",
                        raw_body=raw,
                        signature_header=sig,
                        webhook_secret=TEST_WEBHOOK_SECRET,
                        event_id_header=event_id,
                    )

                # payment.captured
                r1 = await send_wh(
                    "payment.captured",
                    {"id": "pay_wh_1", "order_id": "order_wh_1", "status": "captured"},
                    "evt_rzp_cap_1",
                )
                assert r1.duplicate is False
                await session.refresh(payment)
                assert payment.payment_status == "captured"

                # Duplicate delivery
                r_dup = await send_wh(
                    "payment.captured",
                    {"id": "pay_wh_1", "order_id": "order_wh_1", "status": "captured"},
                    "evt_rzp_cap_1",
                )
                assert r_dup.duplicate is True

                # Late payment.failed must NOT overwrite captured payment
                await send_wh(
                    "payment.failed",
                    {"id": "pay_wh_1", "order_id": "order_wh_1", "status": "failed"},
                    "evt_rzp_fail_late",
                )
                await session.refresh(payment)
                assert payment.payment_status == "captured"

    asyncio.run(_run())


def test_partial_refunds_idempotency_and_uncertain_refund_recovery() -> None:
    async def _run() -> None:
        refund_calls = 0
        mode = {"behavior": "processed"}

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal refund_calls
            if request.method == "POST" and "/refund" in request.url.path:
                refund_calls += 1
                if mode["behavior"] == "timeout":
                    raise httpx.ReadTimeout("timeout", request=request)
                body = json.loads(request.content.decode("utf-8"))
                return httpx.Response(
                    200,
                    json={"id": f"rfnd_{refund_calls}", "status": mode["behavior"], "amount": body["amount"]},
                )
            if request.method == "GET" and "/refunds/" in request.url.path:
                rid = request.url.path.rsplit("/", 1)[-1]
                return httpx.Response(200, json={"id": rid, "status": "processed"})
            return httpx.Response(404)

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session, total_paise=200000)
                payment = PaymentAttempt(
                    booking_proposal_id=proposal.id,
                    payment_provider="razorpay",
                    provider_payment_ref="pay_rfnd_1",
                    amount_paise=200000,
                    currency="INR",
                    payment_status="captured",
                    idempotency_key="pay-rfnd-1",
                )
                session.add(payment)
                await session.flush()

                # Partial refund 50000 paise
                rf1 = await request_razorpay_refund(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    refund_amount_paise=50000,
                    reason="partial_cancel",
                    idempotency_key="rfnd-k-1",
                    razorpay_client=client,
                )
                assert rf1.refund_status == "succeeded"
                assert payment.payment_status == "partially_refunded"

                # Idempotent replay
                rf1_dup = await request_razorpay_refund(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    refund_amount_paise=50000,
                    reason="partial_cancel",
                    idempotency_key="rfnd-k-1",
                    razorpay_client=client,
                )
                assert rf1_dup.id == rf1.id
                assert refund_calls == 1

                # Over-refund rejected
                with pytest.raises(BookingError) as over_exc:
                    await request_razorpay_refund(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        refund_amount_paise=160000,
                        reason="too_much",
                        idempotency_key="rfnd-k-over",
                        razorpay_client=client,
                    )
                assert over_exc.value.code == "invalid_refund_amount"

                # Uncertain timeout -> reconcile recovery
                mode["behavior"] = "timeout"
                rf_to = await request_razorpay_refund(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    refund_amount_paise=150000,
                    reason="remaining_refund",
                    idempotency_key="rfnd-k-to",
                    razorpay_client=client,
                )
                assert rf_to.refund_status == "uncertain"

                # Simulate provider ref discovered via webhook/ops, then reconcile
                rf_to.provider_refund_ref = "rfnd_recovered_1"
                await session.flush()
                rec = await reconcile_razorpay_refund(
                    session, refund_id=rf_to.id, razorpay_client=client
                )
                assert rec.status == "reconciled"
                assert rf_to.refund_status == "succeeded"
                assert payment.payment_status == "refunded"

    asyncio.run(_run())


def test_razorpay_rest_endpoints_end_to_end_mocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/orders"):
            return httpx.Response(200, json={"id": "order_api_1", "status": "created"})
        if request.method == "GET" and request.url.path.endswith("/payments/pay_api_1"):
            return httpx.Response(
                200,
                json={
                    "id": "pay_api_1",
                    "order_id": "order_api_1",
                    "amount": 150000,
                    "currency": "INR",
                    "status": "captured",
                },
            )
        if request.method == "POST" and request.url.path.endswith("/refund"):
            return httpx.Response(200, json={"id": "rfnd_api_1", "status": "processed"})
        return httpx.Response(404)

    app.state.razorpay_client = _make_client(handler)
    try:
        with TestClient(app) as client:
            trip_resp = client.post(
                "/api/trips",
                json={
                    "origin": "Delhi",
                    "destination": "Goa",
                    "departure_date": str((_utcnow() + timedelta(days=12)).date()),
                    "return_date": str((_utcnow() + timedelta(days=15)).date()),
                    "travellers": 2,
                    "budget": 50000,
                    "currency": "INR",
                },
            )
            assert trip_resp.status_code in (200, 201, 202), trip_resp.text
            trip_data = trip_resp.json()
            trip_id = trip_data["trip_id"]
            headers = {"X-Trip-Access-Token": trip_data["access_token"]}

            prop_resp = client.post(
                f"/api/trips/{trip_id}/booking/proposals",
                json={
                    "candidate_ref": "h-api-1",
                    "candidate_category": "hotel",
                    "provider_id": "mock_hotel",
                    "proposal_payload": {"title": "API Test Hotel"},
                    "currency": "INR",
                    "total_payable_paise": 150000,
                },
                headers=headers,
            )
            assert prop_resp.status_code == 201, prop_resp.text
            proposal = prop_resp.json()

            auth_resp = client.post(
                f"/api/trips/{trip_id}/booking/proposals/{proposal['id']}/authorize",
                json={
                    "proposal_hash": proposal["proposal_hash"],
                    "user_authorization_ref": "user-sig-api-1",
                    "idempotency_key": "auth-api-1",
                },
                headers=headers,
            )
            assert auth_resp.status_code == 200, auth_resp.text

            ord_resp = client.post(
                f"/api/trips/{trip_id}/booking/proposals/{proposal['id']}/payments/razorpay/order",
                json={"idempotency_key": "ord-api-1"},
                headers=headers,
            )
            assert ord_resp.status_code == 201, ord_resp.text
            checkout = ord_resp.json()
            assert checkout["order_id"] == "order_api_1"
            assert checkout["key_id"] == TEST_KEY_ID
            assert TEST_KEY_SECRET not in ord_resp.text

            sig = _sign_checkout(checkout["order_id"], "pay_api_1")
            ver_resp = client.post(
                f"/api/trips/{trip_id}/booking/payments/razorpay/verify",
                json={
                    "payment_attempt_id": checkout["payment_attempt_id"],
                    "razorpay_order_id": checkout["order_id"],
                    "razorpay_payment_id": "pay_api_1",
                    "razorpay_signature": sig,
                },
                headers=headers,
            )
            assert ver_resp.status_code == 200, ver_resp.text
            assert ver_resp.json()["payment_status"] == "captured"

            rf_resp = client.post(
                f"/api/trips/{trip_id}/booking/payments/{checkout['payment_attempt_id']}/refunds",
                json={
                    "amount_paise": 50000,
                    "reason": "test_partial",
                    "idempotency_key": "rfnd-api-1",
                },
                headers=headers,
            )
            assert rf_resp.status_code == 201, rf_resp.text
            assert rf_resp.json()["refund_status"] == "succeeded"

            rf_get = client.get(
                f"/api/trips/{trip_id}/booking/refunds/{rf_resp.json()['id']}",
                headers=headers,
            )
            assert rf_get.status_code == 200, rf_get.text
    finally:
        if hasattr(app.state, "razorpay_client"):
            delattr(app.state, "razorpay_client")


def test_checkout_verification_order_amount_currency_and_tamper_rejection() -> None:
    """Covers tests 1, 2, 3, and 4: valid match, order_id mismatch, amount/currency mismatch, tamper rejection."""
    from pydantic import ValidationError
    from app.schemas.booking import RazorpayCheckoutVerifyRequest

    # 4. Browser-submitted amount/status tampering rejected by strict schema
    with pytest.raises(ValidationError):
        RazorpayCheckoutVerifyRequest(
            payment_attempt_id=uuid4(),
            razorpay_order_id="order_x",
            razorpay_payment_id="pay_x",
            razorpay_signature="sig_x",
            amount=100,  # type: ignore[call-arg]
        )

    async def _run() -> None:
        fetched_entity = {
            "id": "pay_v_1",
            "order_id": "order_v_1",
            "amount": 250000,
            "currency": "INR",
            "status": "captured",
        }

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path.endswith("/orders"):
                return httpx.Response(200, json={"id": "order_v_1", "status": "created"})
            if request.method == "GET" and request.url.path.endswith("/payments/pay_v_1"):
                return httpx.Response(200, json=fetched_entity)
            return httpx.Response(404)

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session, total_paise=250000)
                payment, checkout = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip.id,
                    proposal_id=proposal.id,
                    idempotency_key="v-1",
                    razorpay_client=client,
                )
                sig = _sign_checkout(checkout.order_id, "pay_v_1")

                # 2. Valid signature, but fetched payment belongs to a DIFFERENT order
                fetched_entity["order_id"] = "order_OTHER"
                with pytest.raises(BookingError) as ord_exc:
                    await verify_razorpay_checkout_completion(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        razorpay_order_id=checkout.order_id,
                        razorpay_payment_id="pay_v_1",
                        razorpay_signature=sig,
                        razorpay_client=client,
                    )
                assert ord_exc.value.code == "payment_order_mismatch"
                assert payment.payment_status == "pending"

                # 3a. Valid signature, but fetched payment amount mismatches
                fetched_entity["order_id"] = "order_v_1"
                fetched_entity["amount"] = 100
                with pytest.raises(BookingError) as amt_exc:
                    await verify_razorpay_checkout_completion(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        razorpay_order_id=checkout.order_id,
                        razorpay_payment_id="pay_v_1",
                        razorpay_signature=sig,
                        razorpay_client=client,
                    )
                assert amt_exc.value.code == "payment_amount_mismatch"
                assert payment.payment_status == "pending"

                # 3b. Valid signature, but fetched payment currency mismatches
                fetched_entity["amount"] = 250000
                fetched_entity["currency"] = "USD"
                with pytest.raises(BookingError) as cur_exc:
                    await verify_razorpay_checkout_completion(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        razorpay_order_id=checkout.order_id,
                        razorpay_payment_id="pay_v_1",
                        razorpay_signature=sig,
                        razorpay_client=client,
                    )
                assert cur_exc.value.code == "payment_currency_mismatch"

                # 1. Exact match -> captured
                fetched_entity["currency"] = "INR"
                verified = await verify_razorpay_checkout_completion(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    razorpay_order_id=checkout.order_id,
                    razorpay_payment_id="pay_v_1",
                    razorpay_signature=sig,
                    razorpay_client=client,
                )
                assert verified.payment_status == "captured"
                assert verified.provider_payment_ref == "pay_v_1"

    asyncio.run(_run())


def test_multiple_payment_attempts_and_failed_then_success_reconciliation() -> None:
    """Covers tests 5 and 6: multiple attempts under one order, failed attempt followed by captured."""
    async def _run() -> None:
        order_payments = [
            {
                "id": "pay_fail_1",
                "order_id": "order_multi_1",
                "amount": 250000,
                "currency": "INR",
                "status": "failed",
                "created_at": 1700000100,
            },
            {
                "id": "pay_ok_2",
                "order_id": "order_multi_1",
                "amount": 250000,
                "currency": "INR",
                "status": "captured",
                "created_at": 1700000200,
            },
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and request.url.path.endswith("/orders"):
                return httpx.Response(200, json={"id": "order_multi_1", "status": "created"})
            if request.method == "GET" and request.url.path.endswith("/orders/order_multi_1/payments"):
                return httpx.Response(200, json={"items": order_payments})
            return httpx.Response(404)

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session, total_paise=250000)
                payment, _ = await create_razorpay_order_for_proposal(
                    session,
                    trip_id=trip.id,
                    proposal_id=proposal.id,
                    idempotency_key="multi-1",
                    razorpay_client=client,
                )
                # Even if an earlier failed attempt ref was recorded, reconciliation checks order payments
                payment.provider_payment_ref = "pay_fail_1"
                await session.flush()

                res = await reconcile_razorpay_payment(
                    session, payment_attempt_id=payment.id, razorpay_client=client
                )
                assert res.status == "reconciled"
                assert payment.payment_status == "captured"
                assert payment.provider_payment_ref == "pay_ok_2"
                assert len(payment.provider_response_metadata["reconciled_attempts"]) == 2

    asyncio.run(_run())


def test_refund_webhooks_invalid_transitions_and_uncertain_reservation() -> None:
    """Covers tests 10, 11, and 13: invalid refund transition, duplicate refund webhook, uncertain reservation."""
    async def _run() -> None:
        refund_fetch_status = {"status": "failed"}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST" and "/refund" in request.url.path:
                raise httpx.ReadTimeout("timeout", request=request)
            if request.method == "GET" and "/refunds/" in request.url.path:
                return httpx.Response(
                    200, json={"id": "rfnd_unc_1", "status": refund_fetch_status["status"]}
                )
            return httpx.Response(404)

        client = _make_client(handler)

        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session, total_paise=200000)
                payment = PaymentAttempt(
                    booking_proposal_id=proposal.id,
                    payment_provider="razorpay",
                    provider_payment_ref="pay_rf_wh_1",
                    amount_paise=200000,
                    currency="INR",
                    payment_status="captured",
                    idempotency_key="pay-rf-wh-1",
                )
                session.add(payment)
                await session.flush()

                # 13. Uncertain refund reserves 120000 paise -> requesting 100000 more fails
                rf_unc = await request_razorpay_refund(
                    session,
                    trip_id=trip.id,
                    payment_attempt_id=payment.id,
                    refund_amount_paise=120000,
                    reason="uncertain_test",
                    idempotency_key="rf-unc-1",
                    razorpay_client=client,
                )
                assert rf_unc.refund_status == "uncertain"

                with pytest.raises(BookingError) as bal_exc:
                    await request_razorpay_refund(
                        session,
                        trip_id=trip.id,
                        payment_attempt_id=payment.id,
                        refund_amount_paise=100000,
                        reason="exceeds_while_uncertain",
                        idempotency_key="rf-unc-2",
                        razorpay_client=client,
                    )
                assert bal_exc.value.code == "invalid_refund_amount"

                # Reconcile uncertain -> failed releases the 120000 reservation
                rf_unc.provider_refund_ref = "rfnd_unc_1"
                await session.flush()
                rec = await reconcile_razorpay_refund(
                    session, refund_id=rf_unc.id, razorpay_client=client
                )
                assert rec.status == "failed"
                assert rf_unc.refund_status == "failed"

                # Now create a processing refund and test webhooks 10 & 11
                rf_ok = RefundRecord(
                    payment_attempt_id=payment.id,
                    provider_refund_ref="rfnd_wh_ok_1",
                    refund_amount_paise=100000,
                    currency="INR",
                    refund_status="processing",
                    reason="partial",
                    idempotency_key="rf-wh-ok-1",
                )
                session.add(rf_ok)
                await session.flush()

                def send_rf_wh(event: str, status: str, event_id: str):
                    raw = json.dumps(
                        {
                            "event": event,
                            "payload": {"refund": {"entity": {"id": "rfnd_wh_ok_1", "status": status}}},
                        }
                    ).encode("utf-8")
                    sig = hmac.new(TEST_WEBHOOK_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
                    return ingest_provider_webhook(
                        session,
                        provider="razorpay",
                        raw_body=raw,
                        signature_header=sig,
                        webhook_secret=TEST_WEBHOOK_SECRET,
                        event_id_header=event_id,
                    )

                r1 = await send_rf_wh("refund.processed", "processed", "evt_rf_proc_1")
                assert r1.duplicate is False
                await session.refresh(rf_ok)
                assert rf_ok.refund_status == "succeeded"

                # 11. Duplicate refund webhook
                r_dup = await send_rf_wh("refund.processed", "processed", "evt_rf_proc_1")
                assert r_dup.duplicate is True

                # 10. Invalid refund transition (failed after succeeded) ignored monotonically
                await send_rf_wh("refund.failed", "failed", "evt_rf_fail_late")
                await session.refresh(rf_ok)
                assert rf_ok.refund_status == "succeeded"

    asyncio.run(_run())


def test_conflicting_order_idempotency_and_concurrent_operations() -> None:
    """Covers tests 9, 12, 14, and 15: conflicting idempotency, concurrent orders, concurrent refunds, concurrent webhook+verify."""
    async def _run() -> None:
        order_calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal order_calls
            if request.method == "POST" and request.url.path.endswith("/orders"):
                order_calls += 1
                return httpx.Response(200, json={"id": f"order_conc_{order_calls}", "status": "created"})
            if request.method == "GET" and request.url.path.endswith("/payments/pay_conc_1"):
                return httpx.Response(
                    200,
                    json={
                        "id": "pay_conc_1",
                        "order_id": "order_conc_1",
                        "amount": 200000,
                        "currency": "INR",
                        "status": "captured",
                    },
                )
            if request.method == "POST" and "/refund" in request.url.path:
                body = json.loads(request.content.decode("utf-8"))
                return httpx.Response(
                    200, json={"id": f"rfnd_{uuid4().hex[:8]}", "status": "processed", "amount": body["amount"]}
                )
            return httpx.Response(404)

        client = _make_client(handler)

        # Seed proposal
        async with async_session_factory() as session:
            async with session.begin():
                trip, proposal, _ = await _seed_authorized_proposal(session, total_paise=200000)
                trip_id = trip.id
                proposal_id = proposal.id

        # 15. Concurrent order creation with the same idempotency key
        async def create_order_task():
            async with async_session_factory() as s:
                async with s.begin():
                    return await create_razorpay_order_for_proposal(
                        s,
                        trip_id=trip_id,
                        proposal_id=proposal_id,
                        idempotency_key="conc-ord-key",
                        razorpay_client=client,
                    )

        res_a, res_b = await asyncio.gather(create_order_task(), create_order_task())
        assert res_a[1].order_id == res_b[1].order_id == "order_conc_1"
        assert order_calls == 1
        payment_id = res_a[0].id

        # 14. Conflicting idempotency-key reuse after proposal total changes
        async with async_session_factory() as session:
            async with session.begin():
                prop_row = await session.get(BookingProposal, proposal_id)
                assert prop_row is not None
                old_paise = prop_row.total_payable_paise
                prop_row.total_payable_paise = 300000
                await session.flush()
                with pytest.raises(BookingError) as conflict_exc:
                    await create_razorpay_order_for_proposal(
                        session,
                        trip_id=trip_id,
                        proposal_id=proposal_id,
                        idempotency_key="conc-ord-key",
                        razorpay_client=client,
                    )
                assert conflict_exc.value.code == "idempotency_key_conflict"
                prop_row.total_payable_paise = old_paise

        # 9. Concurrent webhook and checkout verification
        sig = _sign_checkout("order_conc_1", "pay_conc_1")
        raw_wh = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_conc_1",
                            "order_id": "order_conc_1",
                            "status": "captured",
                        }
                    }
                },
            }
        ).encode("utf-8")
        wh_sig = hmac.new(TEST_WEBHOOK_SECRET.encode("utf-8"), raw_wh, hashlib.sha256).hexdigest()

        async def verify_task():
            async with async_session_factory() as s:
                async with s.begin():
                    return await verify_razorpay_checkout_completion(
                        s,
                        trip_id=trip_id,
                        payment_attempt_id=payment_id,
                        razorpay_order_id="order_conc_1",
                        razorpay_payment_id="pay_conc_1",
                        razorpay_signature=sig,
                        razorpay_client=client,
                    )

        async def webhook_task():
            async with async_session_factory() as s:
                async with s.begin():
                    return await ingest_provider_webhook(
                        s,
                        provider="razorpay",
                        raw_body=raw_wh,
                        signature_header=wh_sig,
                        webhook_secret=TEST_WEBHOOK_SECRET,
                        event_id_header="evt_conc_cap_1",
                    )

        await asyncio.gather(verify_task(), webhook_task())
        async with async_session_factory() as session:
            p_final = await session.get(PaymentAttempt, payment_id)
            assert p_final is not None
            assert p_final.payment_status == "captured"

        # 12. Concurrent partial refund requests exceeding balance (150k + 150k vs 200k)
        async def refund_task(idem_key: str):
            async with async_session_factory() as s:
                async with s.begin():
                    try:
                        await request_razorpay_refund(
                            s,
                            trip_id=trip_id,
                            payment_attempt_id=payment_id,
                            refund_amount_paise=150000,
                            reason="conc_refund",
                            idempotency_key=idem_key,
                            razorpay_client=client,
                        )
                        return "ok"
                    except BookingError as exc:
                        return exc.code

        rf_outcomes = await asyncio.gather(refund_task("conc-rf-1"), refund_task("conc-rf-2"))
        assert sorted(rf_outcomes) == ["invalid_refund_amount", "ok"]

    asyncio.run(_run())
