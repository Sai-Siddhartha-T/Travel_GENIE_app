"""Secure webhook ingestion for booking, payment, and refund status updates."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.booking import (
    BookingProposal,
    BookingRecord,
    PaymentAttempt,
    ProviderWebhookEvent,
    RefundRecord,
)
from app.schemas.booking import SENSITIVE_PAYMENT_KEYS, WebhookIngestResponse
from app.services.booking_foundation import (
    PAYMENT_ATTEMPT_TRANSITIONS,
    REFUND_TRANSITIONS,
    BookingError,
    assert_transition,
    record_audit_event,
)

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_payload(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            k: (
                "[REDACTED]"
                if str(k).casefold() in SENSITIVE_PAYMENT_KEYS
                else _sanitize_payload(v)
            )
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_sanitize_payload(item) for item in data]
    return data


def verify_hmac_sha256_signature(
    *,
    raw_body: bytes,
    signature_header: str | None,
    secret: str | None,
) -> bool:
    """Verify HMAC-SHA256 webhook signature using constant-time comparison."""
    if not secret or not signature_header:
        return False
    provided = signature_header.strip()
    if provided.startswith("sha256="):
        provided = provided[len("sha256="):]
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, provided)


async def ingest_provider_webhook(
    session: AsyncSession,
    *,
    provider: str,
    raw_body: bytes,
    signature_header: str | None,
    webhook_secret: str | None,
    event_id_header: str | None = None,
) -> WebhookIngestResponse:
    """Verify, deduplicate, persist, and monotonically apply a provider webhook event."""
    if not verify_hmac_sha256_signature(
        raw_body=raw_body,
        signature_header=signature_header,
        secret=webhook_secret,
    ):
        raise BookingError(
            "invalid_webhook_signature", "Webhook signature verification failed", status_code=401
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise BookingError(
            "invalid_webhook_payload", "Malformed JSON webhook body", status_code=400
        ) from exc

    if not isinstance(payload, dict):
        raise BookingError(
            "invalid_webhook_payload", "Webhook payload must be a JSON object", status_code=400
        )

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    provider_event_id = str(
        event_id_header
        or payload.get("event_id")
        or payload.get("id")
        or ""
    ).strip()
    event_type = str(payload.get("event_type") or payload.get("event") or "").strip()
    if not event_type:
        raise BookingError(
            "invalid_webhook_payload",
            "Webhook payload requires 'event_type' or 'event'",
            status_code=400,
        )
    if not provider_event_id:
        if provider == "razorpay":
            provider_event_id = f"rzp_hash_{payload_hash[:32]}"
        else:
            raise BookingError(
                "invalid_webhook_payload",
                "Webhook payload requires 'event_id' and 'event_type'",
                status_code=400,
            )

    sanitized = _sanitize_payload(payload)

    existing = (
        await session.execute(
            select(ProviderWebhookEvent)
            .where(
                ProviderWebhookEvent.provider == provider,
                ProviderWebhookEvent.provider_event_id == provider_event_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()

    if existing is not None:
        if existing.processing_status == "processed":
            return WebhookIngestResponse(
                event_id=existing.id,
                provider=provider,
                provider_event_id=provider_event_id,
                processing_status="processed",
                duplicate=True,
            )
        webhook_event = existing
        webhook_event.processing_status = "pending"
    else:
        webhook_event = ProviderWebhookEvent(
            provider=provider,
            provider_event_id=provider_event_id,
            event_type=event_type,
            signature_verification_status="verified",
            payload_hash=payload_hash,
            processing_status="pending",
            sanitized_metadata=sanitized,
        )
        session.add(webhook_event)
        await session.flush()

    try:
        await _apply_webhook_effect(session, provider=provider, event_type=event_type, payload=payload)
        webhook_event.processing_status = "processed"
        webhook_event.processed_at = _utcnow()
        await session.flush()
        return WebhookIngestResponse(
            event_id=webhook_event.id,
            provider=provider,
            provider_event_id=provider_event_id,
            processing_status="processed",
            duplicate=False,
        )
    except Exception:
        webhook_event.processing_status = "failed"
        await session.flush()
        raise


async def _apply_webhook_effect(
    session: AsyncSession,
    *,
    provider: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """Apply monotonic state updates for payment, booking, or refund webhooks."""
    target_status = str(payload.get("status") or "").strip()

    if event_type.startswith("payment."):
        rzp_entity = ((payload.get("payload") or {}).get("payment") or {}).get("entity")
        if isinstance(rzp_entity, dict):
            notes = rzp_entity.get("notes") if isinstance(rzp_entity.get("notes"), dict) else {}
            payment_id_raw = payload.get("payment_attempt_id") or notes.get("payment_attempt_id")
            rzp_pay_id = rzp_entity.get("id")
            rzp_order_id = rzp_entity.get("order_id")
            if not target_status:
                target_status = str(rzp_entity.get("status") or event_type.split(".", 1)[1]).strip()
            payment = None
            if payment_id_raw:
                payment = await session.get(
                    PaymentAttempt, uuid.UUID(str(payment_id_raw)), with_for_update=True
                )
            elif rzp_pay_id:
                payment = (
                    await session.execute(
                        select(PaymentAttempt)
                        .where(PaymentAttempt.provider_payment_ref == str(rzp_pay_id))
                        .with_for_update()
                    )
                ).scalar_one_or_none()
            if payment is None and rzp_order_id:
                payment = (
                    await session.execute(
                        select(PaymentAttempt)
                        .where(
                            PaymentAttempt.provider_response_metadata["razorpay_order_id"].astext
                            == str(rzp_order_id)
                        )
                        .with_for_update()
                    )
                ).scalar_one_or_none()
        else:
            payment_id_raw = payload.get("payment_attempt_id")
            rzp_pay_id = None
            payment = (
                await session.get(
                    PaymentAttempt, uuid.UUID(str(payment_id_raw)), with_for_update=True
                )
                if payment_id_raw
                else None
            )

        if payment is None or not target_status:
            return
        # Authoritative state-machine check using PAYMENT_ATTEMPT_TRANSITIONS (no numeric ranks).
        allowed = PAYMENT_ATTEMPT_TRANSITIONS.get(payment.payment_status, set())
        if target_status == payment.payment_status or target_status not in allowed:
            proposal = await session.get(BookingProposal, payment.booking_proposal_id)
            if proposal is not None:
                await record_audit_event(
                    session,
                    trip_id=proposal.trip_id,
                    entity_type="payment_attempt",
                    entity_id=payment.id,
                    actor=f"webhook:{provider}",
                    action="payment.webhook_transition_ignored",
                    metadata={
                        "current_status": payment.payment_status,
                        "ignored_target_status": target_status,
                    },
                )
            return
        assert_transition(
            PAYMENT_ATTEMPT_TRANSITIONS, payment.payment_status, target_status, "PaymentAttempt"
        )
        prev = payment.payment_status
        payment.payment_status = target_status
        if payload.get("provider_payment_ref") or rzp_pay_id:
            payment.provider_payment_ref = str(payload.get("provider_payment_ref") or rzp_pay_id)
        payment.updated_at = _utcnow()

        proposal = await session.get(BookingProposal, payment.booking_proposal_id)
        if proposal is not None:
            await record_audit_event(
                session,
                trip_id=proposal.trip_id,
                entity_type="payment_attempt",
                entity_id=payment.id,
                actor=f"webhook:{provider}",
                action="payment.webhook_updated",
                metadata={"previous_status": prev, "new_status": target_status},
            )
        return

    if event_type.startswith("refund."):
        rzp_refund = ((payload.get("payload") or {}).get("refund") or {}).get("entity")
        if isinstance(rzp_refund, dict):
            notes = rzp_refund.get("notes") if isinstance(rzp_refund.get("notes"), dict) else {}
            refund_id_raw = payload.get("refund_id") or notes.get("refund_record_id")
            rzp_refund_id = rzp_refund.get("id")
            raw_status = str(rzp_refund.get("status") or event_type.split(".", 1)[1]).strip().lower()
            status_map = {
                "created": "processing",
                "pending": "processing",
                "processed": "succeeded",
                "failed": "failed",
            }
            if not target_status:
                target_status = status_map.get(raw_status, raw_status)
            refund = None
            if refund_id_raw:
                refund = await session.get(
                    RefundRecord, uuid.UUID(str(refund_id_raw)), with_for_update=True
                )
            elif rzp_refund_id:
                refund = (
                    await session.execute(
                        select(RefundRecord)
                        .where(RefundRecord.provider_refund_ref == str(rzp_refund_id))
                        .with_for_update()
                    )
                ).scalar_one_or_none()
        else:
            refund_id_raw = payload.get("refund_id")
            rzp_refund_id = None
            refund = (
                await session.get(
                    RefundRecord, uuid.UUID(str(refund_id_raw)), with_for_update=True
                )
                if refund_id_raw
                else None
            )

        if refund is None or not target_status:
            return
        # Authoritative state-machine check using REFUND_TRANSITIONS (no numeric ranks).
        allowed_refund = REFUND_TRANSITIONS.get(refund.refund_status, set())
        if target_status == refund.refund_status or target_status not in allowed_refund:
            payment = await session.get(PaymentAttempt, refund.payment_attempt_id)
            if payment is not None:
                proposal = await session.get(BookingProposal, payment.booking_proposal_id)
                if proposal is not None:
                    await record_audit_event(
                        session,
                        trip_id=proposal.trip_id,
                        entity_type="refund_record",
                        entity_id=refund.id,
                        actor=f"webhook:{provider}",
                        action="refund.webhook_transition_ignored",
                        metadata={
                            "current_status": refund.refund_status,
                            "ignored_target_status": target_status,
                        },
                    )
            return
        assert_transition(REFUND_TRANSITIONS, refund.refund_status, target_status, "RefundRecord")
        prev = refund.refund_status
        refund.refund_status = target_status
        if payload.get("provider_refund_ref") or rzp_refund_id:
            refund.provider_refund_ref = str(payload.get("provider_refund_ref") or rzp_refund_id)
        refund.updated_at = _utcnow()

        payment = await session.get(PaymentAttempt, refund.payment_attempt_id, with_for_update=True)
        if payment is not None:
            if target_status == "succeeded":
                all_refunds = (
                    await session.execute(
                        select(RefundRecord).where(RefundRecord.payment_attempt_id == payment.id)
                    )
                ).scalars().all()
                succeeded_total = sum(
                    r.refund_amount_paise for r in all_refunds if r.refund_status == "succeeded"
                )
                if succeeded_total >= payment.amount_paise and "refunded" in PAYMENT_ATTEMPT_TRANSITIONS.get(payment.payment_status, set()):
                    payment.payment_status = "refunded"
                elif succeeded_total > 0 and payment.payment_status in {"captured", "refund_pending"}:
                    payment.payment_status = "partially_refunded"
                payment.updated_at = _utcnow()
            proposal = await session.get(BookingProposal, payment.booking_proposal_id)
            if proposal is not None:
                await record_audit_event(
                    session,
                    trip_id=proposal.trip_id,
                    entity_type="refund_record",
                    entity_id=refund.id,
                    actor=f"webhook:{provider}",
                    action="refund.webhook_updated",
                    metadata={"previous_status": prev, "new_status": target_status},
                )
        return

    if event_type.startswith("booking."):
        record_id_raw = payload.get("booking_record_id")
        if not record_id_raw:
            return
        record = await session.get(
            BookingRecord, uuid.UUID(str(record_id_raw)), with_for_update=True
        )
        if record is None or not target_status:
            return
        if record.booking_status == "cancelled" and target_status == "confirmed":
            return  # Never regress a cancelled booking back to confirmed
        prev = record.booking_status
        record.booking_status = target_status
        record.updated_at = _utcnow()

        proposal = await session.get(BookingProposal, record.booking_proposal_id)
        if proposal is not None:
            await record_audit_event(
                session,
                trip_id=proposal.trip_id,
                entity_type="booking_record",
                entity_id=record.id,
                actor=f"webhook:{provider}",
                action="booking_record.webhook_updated",
                metadata={"previous_status": prev, "new_status": target_status},
            )
