"""Sandbox hotel checkout. Every price and supplier identifier originates on the server."""
from decimal import Decimal, InvalidOperation
from time import time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.db.models.booking import BookingProposal, BookingRecord, PaymentAttempt, BookingAttempt
from app.schemas.booking import BookingProposalCreateRequest
from app.services.booking_foundation import create_booking_proposal
from app.tools.hotelbeds import sign_selection, supplier_request
from hmac import compare_digest


class Guest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=50)
    surname: str = Field(min_length=1, max_length=50)


class HotelQuote(BaseModel):
    selection: dict
    signature: str = Field(pattern=r"^[a-f0-9]{64}$")
    guests: list[Guest] = Field(min_length=1, max_length=50)


async def prepare(session, trip, body: HotelQuote):
    offer = body.selection
    if (not compare_digest(sign_selection(offer), body.signature)
            or offer.get("trip") != str(trip.id) or offer["expires"] < time()):
        raise AppError("stale_offer", "Search again for a current hotel rate.", 409)
    if trip.currency != "INR" or len(body.guests) != trip.travellers:
        raise AppError("invalid_guests", "INR checkout requires a name for each traveller.")
    data = await supplier_request("checkrates", {"rooms": [{"rateKey": offer["rate_key"]}]})
    try:
        hotel = data["hotel"]
        room = hotel["rooms"][0]
        rate = room["rates"][0]
        amount = Decimal(str(rate.get("sellingRate") or rate["net"])) * Decimal(offer["fx"])
        if (rate["rateType"] != "BOOKABLE" or hotel["code"] != offer["hotel_code"]
                or hotel["currency"] != offer["currency"] or not amount.is_finite()
                or amount < 1 or amount > min(trip.budget, Decimal(offer["budget"]))):
            raise AppError("rate_changed", "The checked rate is unavailable or outside your budget.", 409)
        payload = {"hotel": hotel["name"], "room": room["name"], "rate_key": rate["rateKey"],
                   "guests": [guest.model_dump() for guest in body.guests],
                   "arrival": str(trip.departure_date), "departure": str(trip.return_date),
                   "comments": rate.get("rateComments", ""), "currency": hotel["currency"],
                   "policies": rate.get("cancellationPolicies", [])}
    except (KeyError, IndexError, TypeError, InvalidOperation) as exc:
        raise AppError("invalid_rate", "Hotelbeds did not confirm a complete room rate.", 409) from exc
    proposal = await create_booking_proposal(session, trip.id, BookingProposalCreateRequest(
        candidate_ref=str(hotel["code"]), candidate_category="hotel", provider_id="hotelbeds_test",
        proposal_payload=payload, total_payable_paise=int((amount * 100).to_integral_value()),
        price_verification_status="verified", inventory_verification_status="verified"))
    return {"id": proposal.id, "hash": proposal.proposal_hash, "amount": proposal.total_payable_paise,
            **{k: payload[k] for k in ("hotel","room","arrival","departure","comments","policies","currency")}}


async def fulfill(session: AsyncSession, trip_id: UUID, proposal_id: UUID):
    proposal = await session.get(BookingProposal, proposal_id, with_for_update=True)
    if not proposal or proposal.trip_id != trip_id or proposal.provider_id != "hotelbeds_test":
        raise AppError("missing_quote", "Hotel quote unavailable.", 404)
    record = await session.scalar(select(BookingRecord).where(BookingRecord.booking_proposal_id == proposal_id))
    if record:
        return record.confirmation_details
    payment = await session.scalar(select(PaymentAttempt).where(
        PaymentAttempt.booking_proposal_id == proposal_id, PaymentAttempt.payment_status == "captured",
        PaymentAttempt.amount_paise == proposal.total_payable_paise, PaymentAttempt.currency == "INR"))
    if not payment or payment.provider_response_metadata.get("mode") != "test":
        raise AppError("awaiting_payment", "Waiting for verified Razorpay test payment.", 409)
    attempt = await session.scalar(select(BookingAttempt).where(BookingAttempt.booking_proposal_id == proposal_id))
    if proposal.status != "executing" or not attempt or attempt.execution_status != "created":
        raise AppError("pending_confirmation", "Payment recorded. Supplier confirmation requires reconciliation.", 409)
    payload = proposal.proposal_payload
    attempt_id = attempt.id
    # Commit the submission marker before network I/O. Retrying cannot submit twice.
    attempt.execution_status = "submitted"
    await session.commit()
    result = await supplier_request("bookings", {"holder": payload["guests"][0],
        "rooms": [{"rateKey": payload["rate_key"], "paxes": [
            {"roomId": 1, "type": "AD", **guest} for guest in payload["guests"]]}],
        "clientReference": proposal_id.hex[:20], "tolerance": 0})
    booking = result.get("booking") or {}
    if booking.get("status") != "CONFIRMED" or not booking.get("reference"):
        raise AppError("pending_confirmation", "Payment recorded. Hotelbeds confirmation is pending.", 409)
    ticket = {k: payload[k] for k in ("hotel", "room", "arrival", "departure")}
    ticket.update(reference=booking["reference"], amount=payment.amount_paise)
    attempt = await session.get(BookingAttempt, attempt_id)
    attempt.execution_status = "confirmed"
    attempt.provider_reference = booking["reference"]
    proposal.status = "confirmed"
    session.add(BookingRecord(booking_proposal_id=proposal_id, provider_reference=booking["reference"],
                              confirmation_details=ticket))
    await session.commit()
    return ticket
