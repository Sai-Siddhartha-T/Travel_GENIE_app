"""Razorpay Test-Mode payment order, checkout verification, reconciliation, and refund services."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.booking import (
    BookingAuthorization,
    BookingProposal,
    PaymentAttempt,
    RefundRecord,
)
from app.providers.razorpay import (
    RazorpayClient,
    RazorpayError,
    validate_currency_and_amount,
)
from app.schemas.booking import (
    RazorpayCheckoutConfigOut,
    ReconciliationResult,
)
from app.services.booking_foundation import (
    PAYMENT_ATTEMPT_TRANSITIONS,
    REFUND_TRANSITIONS,
    BookingError,
    assert_transition,
    record_audit_event,
)

# Refund statuses that reserve against the payment's refundable balance.
# 'failed' is excluded so failed/reconciled-failed refunds release their reservation.
_RESERVED_REFUND_STATUSES = frozenset({"requested", "processing", "succeeded", "uncertain"})

_STATUS_PRECEDENCE = {
    "captured": 4,
    "authorized": 3,
    "created": 2,
    "failed": 1,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _validate_razorpay_entity_matches_payment(
    payment: PaymentAttempt,
    entity: dict[str, Any],
    *,
    expected_order_id: str | None = None,
) -> None:
    """Verify fetched Razorpay payment order_id, amount, and currency match server-stored state."""
    entity_order_id = entity.get("order_id")
    if expected_order_id is not None:
        if not entity_order_id or str(entity_order_id) != expected_order_id:
            raise BookingError(
                "payment_order_mismatch",
                "Fetched Razorpay payment does not belong to the expected Razorpay order.",
                status_code=400,
            )

    entity_amount = entity.get("amount")
    if entity_amount is not None:
        if int(entity_amount) != payment.amount_paise:
            raise BookingError(
                "payment_amount_mismatch",
                f"Fetched payment amount ({entity_amount}) does not match expected ({payment.amount_paise}).",
                status_code=400,
            )

    entity_currency = entity.get("currency")
    if entity_currency is not None:
        if str(entity_currency).upper() != payment.currency.upper():
            raise BookingError(
                "payment_currency_mismatch",
                f"Fetched payment currency ({entity_currency}) does not match expected ({payment.currency}).",
                status_code=400,
            )


async def create_razorpay_order_for_proposal(
    session: AsyncSession,
    *,
    trip_id: UUID,
    proposal_id: UUID,
    idempotency_key: str,
    razorpay_client: RazorpayClient,
    actor: str = "user",
) -> tuple[PaymentAttempt, RazorpayCheckoutConfigOut]:
    """Create (or idempotently return) a Razorpay Test-Mode order for an authorized proposal."""
    # Row lock on BookingProposal serializes concurrent order creation for the same proposal.
    proposal = await session.get(BookingProposal, proposal_id, with_for_update=True)
    if proposal is None or proposal.trip_id != trip_id:
        raise BookingError("booking_proposal_not_found", "BookingProposal not found", status_code=404)

    now = _utcnow()
    if proposal.expires_at <= now:
        raise BookingError("proposal_expired", "Booking proposal has expired", status_code=409)

    if proposal.status not in {"authorized", "executing"}:
        raise BookingError(
            "proposal_not_authorized",
            f"Booking proposal in status '{proposal.status}' is not authorized for payment.",
            status_code=409,
        )

    auth = (
        await session.execute(
            select(BookingAuthorization)
            .where(BookingAuthorization.booking_proposal_id == proposal.id)
            .order_by(BookingAuthorization.created_at.desc())
            .limit(1)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if auth is None or auth.status not in {"authorized", "consumed"}:
        raise BookingError(
            "authorization_required",
            "Active or consumed BookingAuthorization is required before creating a payment order.",
            status_code=409,
        )
    if auth.proposal_hash != proposal.proposal_hash:
        raise BookingError(
            "proposal_hash_mismatch",
            "BookingAuthorization proposal_hash does not match current proposal.",
            status_code=409,
        )
    if auth.expires_at <= now:
        raise BookingError("authorization_expired", "BookingAuthorization has expired", status_code=409)

    try:
        validate_currency_and_amount(proposal.currency, proposal.total_payable_paise)
    except RazorpayError as exc:
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    existing = (
        await session.execute(
            select(PaymentAttempt)
            .where(
                PaymentAttempt.booking_proposal_id == proposal.id,
                PaymentAttempt.idempotency_key == idempotency_key,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()

    if existing is not None:
        meta = existing.provider_response_metadata or {}
        existing_order_id = meta.get("razorpay_order_id")
        stored_hash = meta.get("proposal_hash")
        if (
            existing.amount_paise != proposal.total_payable_paise
            or existing.currency != proposal.currency
            or (stored_hash is not None and stored_hash != proposal.proposal_hash)
        ):
            raise BookingError(
                "idempotency_key_conflict",
                "Idempotency key was already used with a different proposal hash, amount, or currency.",
                status_code=409,
            )
        if existing_order_id and existing.payment_status != "failed":
            return existing, _build_checkout_out(existing, str(existing_order_id), razorpay_client)

    payment = existing or PaymentAttempt(
        booking_proposal_id=proposal.id,
        payment_provider="razorpay",
        amount_paise=proposal.total_payable_paise,
        currency=proposal.currency,
        payment_status="created",
        idempotency_key=idempotency_key,
        provider_response_metadata={"proposal_hash": proposal.proposal_hash},
    )
    if existing is None:
        session.add(payment)
        await session.flush()

    receipt = f"tg_{str(payment.id).replace('-', '')[:32]}"
    try:
        order = await razorpay_client.create_order(
            amount_paise=proposal.total_payable_paise,
            currency=proposal.currency,
            receipt=receipt,
            notes={
                "trip_id": str(trip_id),
                "proposal_id": str(proposal.id),
                "payment_attempt_id": str(payment.id),
            },
        )
    except RazorpayError as exc:
        if exc.is_timeout:
            assert_transition(
                PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "uncertain", "PaymentAttempt"
            )
            payment.payment_status = "uncertain"
        else:
            assert_transition(
                PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "failed", "PaymentAttempt"
            )
            payment.payment_status = "failed"
        payment.updated_at = _utcnow()
        await session.flush()
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    order_id = str(order.get("id") or "")
    if not order_id:
        raise BookingError(
            "razorpay_invalid_response", "Razorpay order response missing id", status_code=502
        )

    assert_transition(PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "pending", "PaymentAttempt")
    payment.payment_status = "pending"
    payment.provider_response_metadata = {
        **(payment.provider_response_metadata or {}),
        "razorpay_order_id": order_id,
        "proposal_hash": proposal.proposal_hash,
        "order_status": order.get("status", "created"),
        "mode": razorpay_client.config.mode,
    }
    payment.updated_at = _utcnow()
    await session.flush()

    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="payment_attempt",
        entity_id=payment.id,
        actor=actor,
        action="payment.razorpay_order_created",
        metadata={
            "razorpay_order_id": order_id,
            "amount_paise": payment.amount_paise,
            "currency": payment.currency,
            "mode": razorpay_client.config.mode,
        },
    )
    return payment, _build_checkout_out(payment, order_id, razorpay_client)


async def verify_razorpay_checkout_completion(
    session: AsyncSession,
    *,
    trip_id: UUID,
    payment_attempt_id: UUID,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    razorpay_client: RazorpayClient,
    actor: str = "user",
) -> PaymentAttempt:
    """Verify Razorpay checkout signature server-side and reconcile authoritative payment status."""
    payment = await session.get(PaymentAttempt, payment_attempt_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, payment.booking_proposal_id, with_for_update=True)
    if proposal is None or proposal.trip_id != trip_id:
        raise BookingError(
            "payment_attempt_not_found", "PaymentAttempt not found for trip", status_code=404
        )

    stored_order_id = (payment.provider_response_metadata or {}).get("razorpay_order_id")
    if not stored_order_id or str(stored_order_id) != razorpay_order_id:
        raise BookingError(
            "order_id_mismatch",
            "Checkout order_id does not match the server-stored Razorpay order.",
            status_code=400,
        )

    if not razorpay_client.verify_checkout_signature(
        order_id=str(stored_order_id),
        payment_id=razorpay_payment_id,
        signature=razorpay_signature,
    ):
        await record_audit_event(
            session,
            trip_id=trip_id,
            entity_type="payment_attempt",
            entity_id=payment.id,
            actor=actor,
            action="payment.checkout_signature_rejected",
            metadata={"razorpay_order_id": stored_order_id, "razorpay_payment_id": razorpay_payment_id},
        )
        raise BookingError(
            "invalid_checkout_signature",
            "Razorpay checkout signature verification failed.",
            status_code=401,
        )

    # Never trust browser callback alone: fetch authoritative status from Razorpay.
    try:
        rzp_payment = await razorpay_client.fetch_payment(razorpay_payment_id)
    except RazorpayError as exc:
        if exc.is_timeout:
            if payment.payment_status not in {
                "captured",
                "refund_pending",
                "partially_refunded",
                "refunded",
                "uncertain",
            }:
                assert_transition(
                    PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "uncertain", "PaymentAttempt"
                )
                payment.payment_status = "uncertain"
                payment.provider_payment_ref = razorpay_payment_id
                payment.updated_at = _utcnow()
                await session.flush()
            return payment
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    _validate_razorpay_entity_matches_payment(
        payment, rzp_payment, expected_order_id=str(stored_order_id)
    )
    _apply_razorpay_payment_entity(payment, rzp_payment)
    await session.flush()

    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="payment_attempt",
        entity_id=payment.id,
        actor=actor,
        action="payment.checkout_verified",
        metadata={
            "razorpay_payment_id": razorpay_payment_id,
            "payment_status": payment.payment_status,
        },
    )
    return payment


async def reconcile_razorpay_payment(
    session: AsyncSession,
    *,
    payment_attempt_id: UUID,
    razorpay_client: RazorpayClient,
    actor: str = "reconciler",
) -> ReconciliationResult:
    """Reconcile a PaymentAttempt via Razorpay order payments and/or payment lookup."""
    payment = await session.get(PaymentAttempt, payment_attempt_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, payment.booking_proposal_id)
    if proposal is None:
        raise BookingError("booking_proposal_not_found", "BookingProposal not found", status_code=404)

    if payment.payment_status in {"captured", "partially_refunded", "refunded"}:
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="reconciled",
            message=f"Payment already in state '{payment.payment_status}'",
        )

    order_id = (payment.provider_response_metadata or {}).get("razorpay_order_id")
    observed_attempts: list[dict[str, Any]] = []

    try:
        if order_id:
            payments = await razorpay_client.fetch_order_payments(str(order_id))
            if not payments and payment.provider_payment_ref:
                single = await razorpay_client.fetch_payment(payment.provider_payment_ref)
                payments = [single]
        elif payment.provider_payment_ref:
            payments = [await razorpay_client.fetch_payment(payment.provider_payment_ref)]
        else:
            return ReconciliationResult(
                entity_type="payment_attempt",
                entity_id=payment.id,
                status="unsupported",
                manual_reconciliation_required=True,
                message="Neither provider_payment_ref nor razorpay_order_id is recorded.",
            )
    except RazorpayError as exc:
        if exc.is_timeout:
            if payment.payment_status not in {
                "captured",
                "refund_pending",
                "partially_refunded",
                "refunded",
                "uncertain",
            }:
                assert_transition(
                    PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "uncertain", "PaymentAttempt"
                )
                payment.payment_status = "uncertain"
                payment.updated_at = _utcnow()
                await session.flush()
            return ReconciliationResult(
                entity_type="payment_attempt",
                entity_id=payment.id,
                status="uncertain",
                manual_reconciliation_required=True,
                message=exc.message,
            )
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    if not payments:
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="still_pending",
            message="Order created; no payment attempts recorded at Razorpay yet.",
        )

    # Filter to valid matching attempts for this order/amount/currency
    matching: list[dict[str, Any]] = []
    for p in payments:
        try:
            _validate_razorpay_entity_matches_payment(
                payment, p, expected_order_id=str(order_id) if order_id else None
            )
            matching.append(p)
            observed_attempts.append(
                {
                    "id": p.get("id"),
                    "status": p.get("status"),
                    "created_at": p.get("created_at"),
                }
            )
        except BookingError:
            continue

    if not matching:
        raise BookingError(
            "payment_reconciliation_mismatch",
            "No Razorpay payment attempts matched expected order, amount, and currency.",
            status_code=409,
        )

    # Deterministic selection: highest status precedence (captured > authorized > created > failed),
    # breaking ties by latest created_at then payment id.
    chosen = max(
        matching,
        key=lambda p: (
            _STATUS_PRECEDENCE.get(str(p.get("status") or "").lower(), 0),
            int(p.get("created_at") or 0),
            str(p.get("id") or ""),
        ),
    )

    payment.provider_response_metadata = {
        **(payment.provider_response_metadata or {}),
        "reconciled_attempts": observed_attempts,
    }
    _apply_razorpay_payment_entity(payment, chosen)
    await session.flush()

    await record_audit_event(
        session,
        trip_id=proposal.trip_id,
        entity_type="payment_attempt",
        entity_id=payment.id,
        actor=actor,
        action="payment.reconciled",
        metadata={
            "payment_status": payment.payment_status,
            "chosen_payment_id": payment.provider_payment_ref,
            "observed_attempt_count": len(observed_attempts),
        },
    )

    if payment.payment_status == "captured":
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="reconciled",
            message="Payment reconciled to captured.",
        )
    if payment.payment_status == "failed":
        return ReconciliationResult(
            entity_type="payment_attempt",
            entity_id=payment.id,
            status="failed",
            message="Payment reconciled to failed.",
        )
    return ReconciliationResult(
        entity_type="payment_attempt",
        entity_id=payment.id,
        status="still_pending",
        message=f"Payment currently '{payment.payment_status}'.",
    )


async def request_razorpay_refund(
    session: AsyncSession,
    *,
    trip_id: UUID,
    payment_attempt_id: UUID,
    refund_amount_paise: int | None,
    reason: str,
    idempotency_key: str,
    razorpay_client: RazorpayClient,
    speed: str = "normal",
    actor: str = "user",
) -> RefundRecord:
    """Create an idempotent full or partial refund in Razorpay Test Mode."""
    # Row lock on PaymentAttempt serializes concurrent refund requests against refundable balance.
    payment = await session.get(PaymentAttempt, payment_attempt_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, payment.booking_proposal_id)
    if proposal is None or proposal.trip_id != trip_id:
        raise BookingError(
            "payment_attempt_not_found", "PaymentAttempt not found for trip", status_code=404
        )

    if payment.payment_status not in {"captured", "partially_refunded"}:
        raise BookingError(
            "payment_not_refundable",
            f"Cannot refund payment in status '{payment.payment_status}'; must be 'captured' or 'partially_refunded'.",
            status_code=409,
        )
    if not payment.provider_payment_ref:
        raise BookingError(
            "missing_provider_payment_ref",
            "PaymentAttempt has no provider_payment_ref to refund.",
            status_code=409,
        )

    existing = (
        await session.execute(
            select(RefundRecord)
            .where(
                RefundRecord.payment_attempt_id == payment.id,
                RefundRecord.idempotency_key == idempotency_key,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if existing is not None:
        if refund_amount_paise is not None and existing.refund_amount_paise != refund_amount_paise:
            raise BookingError(
                "idempotency_key_conflict",
                "Refund idempotency key was already used with a different refund amount.",
                status_code=409,
            )
        return existing

    prior_refunds = (
        await session.execute(
            select(RefundRecord)
            .where(RefundRecord.payment_attempt_id == payment.id)
            .with_for_update()
        )
    ).scalars().all()
    reserved_paise = sum(
        r.refund_amount_paise for r in prior_refunds if r.refund_status in _RESERVED_REFUND_STATUSES
    )
    refundable_balance = payment.amount_paise - reserved_paise
    target_amount = refund_amount_paise if refund_amount_paise is not None else refundable_balance

    if target_amount <= 0 or target_amount > refundable_balance:
        raise BookingError(
            "invalid_refund_amount",
            f"Requested refund {target_amount} exceeds refundable balance {refundable_balance}.",
            status_code=400,
        )

    try:
        validate_currency_and_amount(payment.currency, target_amount)
    except RazorpayError as exc:
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    refund = RefundRecord(
        payment_attempt_id=payment.id,
        refund_amount_paise=target_amount,
        currency=payment.currency,
        refund_status="requested",
        reason=reason,
        idempotency_key=idempotency_key,
    )
    session.add(refund)
    await session.flush()

    try:
        rzp_refund = await razorpay_client.create_refund(
            payment_id=payment.provider_payment_ref,
            amount_paise=target_amount,
            speed=speed,
            receipt=idempotency_key,
            notes={"reason": reason[:200], "refund_record_id": str(refund.id)},
        )
    except RazorpayError as exc:
        if exc.is_timeout:
            assert_transition(REFUND_TRANSITIONS, refund.refund_status, "uncertain", "RefundRecord")
            refund.refund_status = "uncertain"
        else:
            assert_transition(REFUND_TRANSITIONS, refund.refund_status, "failed", "RefundRecord")
            refund.refund_status = "failed"
        refund.updated_at = _utcnow()
        await session.flush()
        if exc.is_timeout:
            return refund
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    _apply_razorpay_refund_entity(
        refund, payment, rzp_refund, prior_refunds=[*prior_refunds, refund]
    )
    await session.flush()

    await record_audit_event(
        session,
        trip_id=trip_id,
        entity_type="refund_record",
        entity_id=refund.id,
        actor=actor,
        action="refund.razorpay_requested",
        metadata={
            "provider_refund_ref": refund.provider_refund_ref,
            "refund_amount_paise": refund.refund_amount_paise,
            "refund_status": refund.refund_status,
        },
    )
    return refund


async def reconcile_razorpay_refund(
    session: AsyncSession,
    *,
    refund_id: UUID,
    razorpay_client: RazorpayClient,
    actor: str = "reconciler",
) -> ReconciliationResult:
    """Reconcile an uncertain or processing RefundRecord via GET /v1/refunds/{id}."""
    refund = await session.get(RefundRecord, refund_id, with_for_update=True)
    if refund is None:
        raise BookingError("refund_not_found", "RefundRecord not found", status_code=404)

    payment = await session.get(PaymentAttempt, refund.payment_attempt_id, with_for_update=True)
    if payment is None:
        raise BookingError("payment_attempt_not_found", "PaymentAttempt not found", status_code=404)

    proposal = await session.get(BookingProposal, payment.booking_proposal_id)
    if proposal is None:
        raise BookingError("booking_proposal_not_found", "BookingProposal not found", status_code=404)

    if not refund.provider_refund_ref:
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="unsupported",
            manual_reconciliation_required=True,
            message="RefundRecord has no provider_refund_ref for lookup.",
        )

    try:
        rzp_refund = await razorpay_client.fetch_refund(refund.provider_refund_ref)
    except RazorpayError as exc:
        if exc.is_timeout:
            return ReconciliationResult(
                entity_type="refund_record",
                entity_id=refund.id,
                status="uncertain",
                manual_reconciliation_required=True,
                message=exc.message,
            )
        raise BookingError(exc.code, exc.message, status_code=exc.status_code) from exc

    all_refunds = (
        await session.execute(
            select(RefundRecord)
            .where(RefundRecord.payment_attempt_id == payment.id)
            .with_for_update()
        )
    ).scalars().all()
    _apply_razorpay_refund_entity(refund, payment, rzp_refund, prior_refunds=list(all_refunds))
    await session.flush()

    await record_audit_event(
        session,
        trip_id=proposal.trip_id,
        entity_type="refund_record",
        entity_id=refund.id,
        actor=actor,
        action="refund.reconciled",
        metadata={"refund_status": refund.refund_status},
    )

    if refund.refund_status == "succeeded":
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="reconciled",
            message="Refund reconciled to succeeded.",
        )
    if refund.refund_status == "failed":
        return ReconciliationResult(
            entity_type="refund_record",
            entity_id=refund.id,
            status="failed",
            message="Refund reconciled to failed.",
        )
    return ReconciliationResult(
        entity_type="refund_record",
        entity_id=refund.id,
        status="still_pending",
        message=f"Refund currently '{refund.refund_status}'.",
    )


def _apply_razorpay_payment_entity(payment: PaymentAttempt, entity: dict[str, Any]) -> None:
    rzp_status = str(entity.get("status") or "").lower()
    if rzp_status == "captured":
        if payment.payment_status in {"created", "pending", "authorized", "uncertain"}:
            assert_transition(
                PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "captured", "PaymentAttempt"
            )
            payment.payment_status = "captured"
            if entity.get("id"):
                payment.provider_payment_ref = str(entity["id"])
    elif rzp_status == "authorized":
        if payment.payment_status in {"created", "pending", "uncertain"}:
            assert_transition(
                PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "authorized", "PaymentAttempt"
            )
            payment.payment_status = "authorized"
            if entity.get("id"):
                payment.provider_payment_ref = str(entity["id"])
    elif rzp_status == "failed":
        # Never allow a failed attempt to overwrite authorized, captured, or refunded states.
        if payment.payment_status in {"created", "pending", "uncertain"}:
            assert_transition(
                PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, "failed", "PaymentAttempt"
            )
            payment.payment_status = "failed"
            if entity.get("id"):
                payment.provider_payment_ref = str(entity["id"])
    payment.updated_at = _utcnow()


def _apply_razorpay_refund_entity(
    refund: RefundRecord,
    payment: PaymentAttempt,
    entity: dict[str, Any],
    *,
    prior_refunds: list[RefundRecord],
) -> None:
    if entity.get("id"):
        refund.provider_refund_ref = str(entity["id"])
    rzp_status = str(entity.get("status") or "").lower()
    if rzp_status == "processed" and refund.refund_status != "succeeded":
        assert_transition(REFUND_TRANSITIONS, refund.refund_status, "succeeded", "RefundRecord")
        refund.refund_status = "succeeded"
    elif rzp_status in {"pending", "created"} and refund.refund_status in {"requested", "uncertain"}:
        if refund.refund_status == "requested":
            assert_transition(
                REFUND_TRANSITIONS, refund.refund_status, "processing", "RefundRecord"
            )
            refund.refund_status = "processing"
    elif rzp_status == "failed" and refund.refund_status != "failed":
        assert_transition(REFUND_TRANSITIONS, refund.refund_status, "failed", "RefundRecord")
        refund.refund_status = "failed"
    refund.updated_at = _utcnow()

    succeeded_total = sum(
        r.refund_amount_paise for r in prior_refunds if r.refund_status == "succeeded"
    )
    if succeeded_total >= payment.amount_paise and payment.payment_status != "refunded":
        if "refunded" in PAYMENT_ATTEMPT_TRANSITIONS.get(payment.payment_status, set()):
            payment.payment_status = "refunded"
    elif succeeded_total > 0 and payment.payment_status in {"captured", "refund_pending"}:
        payment.payment_status = "partially_refunded"
    elif refund.refund_status == "processing" and payment.payment_status == "captured":
        payment.payment_status = "refund_pending"
    payment.updated_at = _utcnow()


def _build_checkout_out(
    payment: PaymentAttempt, order_id: str, client: RazorpayClient
) -> RazorpayCheckoutConfigOut:
    return RazorpayCheckoutConfigOut(
        payment_attempt_id=payment.id,
        booking_proposal_id=payment.booking_proposal_id,
        mode="live" if client.config.mode == "live" else "test",
        key_id=client.config.key_id,
        order_id=order_id,
        amount_paise=payment.amount_paise,
        currency=payment.currency,
        payment_status=payment.payment_status,  # type: ignore[arg-type]
    )
