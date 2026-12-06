"""Pydantic v2 contracts for the booking transaction foundation (Milestone 8.0)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProposalStatus = Literal[
    "draft",
    "pending_authorization",
    "authorized",
    "executing",
    "confirmed",
    "rejected",
    "expired",
    "price_changed",
    "inventory_unavailable",
    "failed",
    "uncertain",
    "cancelled",
]

AuthorizationStatus = Literal[
    "pending",
    "authorized",
    "consumed",
    "rejected",
    "expired",
    "revoked",
]

BookingAttemptStatus = Literal[
    "created",
    "submitted",
    "processing",
    "confirmed",
    "failed",
    "uncertain_timeout",
    "reconciliation_required",
]

PaymentStatus = Literal[
    "created",
    "pending",
    "authorized",
    "captured",
    "failed",
    "uncertain",
    "refund_pending",
    "partially_refunded",
    "refunded",
]

RefundStatus = Literal[
    "requested",
    "processing",
    "succeeded",
    "failed",
    "uncertain",
]

SENSITIVE_PAYMENT_KEYS = frozenset(
    {"card_number", "pan", "cvv", "cvc", "cvv2", "card_pin", "pin", "raw_card"}
)


def assert_no_sensitive_payment_data(data: dict) -> None:
    """Recursively reject raw card/CVV fields to keep PCI scope out of the DB."""
    for k, v in data.items():
        if str(k).casefold() in SENSITIVE_PAYMENT_KEYS:
            raise ValueError(f"Sensitive payment field '{k}' must never be persisted")
        if isinstance(v, dict):
            assert_no_sensitive_payment_data(v)
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    assert_no_sensitive_payment_data(item)


class BookingProposalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    candidate_ref: str = Field(min_length=1, max_length=255)
    candidate_category: Literal["flight", "hotel", "train", "bus", "ground_transfer"]
    provider_id: str = Field(min_length=1, max_length=64)
    provider_product_id: str | None = Field(default=None, max_length=255)
    proposal_payload: dict
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    total_payable_paise: int = Field(strict=True, ge=0, le=10**12)
    price_verification_status: Literal["verified", "quoted", "estimated", "unavailable"] = "quoted"
    inventory_verification_status: Literal["verified", "available", "unknown", "unavailable"] = "available"
    ttl_seconds: int = Field(default=900, ge=60, le=86400)

    @field_validator("proposal_payload")
    @classmethod
    def check_no_card_data(cls, value: dict) -> dict:
        assert_no_sensitive_payment_data(value)
        return value


class BookingAuthorizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    proposal_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    user_authorization_ref: str = Field(min_length=1, max_length=255)
    idempotency_key: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )


class BookingRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500)


class BookingProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    trip_id: UUID
    candidate_ref: str
    candidate_category: str
    provider_id: str
    provider_product_id: str | None = None
    proposal_payload: dict
    proposal_hash: str
    currency: str
    total_payable_paise: int
    price_verification_status: str
    inventory_verification_status: str
    status: ProposalStatus
    created_at: datetime
    expires_at: datetime


class BookingAuthorizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_proposal_id: UUID
    proposal_hash: str
    status: AuthorizationStatus
    authorized_at: datetime | None = None
    expires_at: datetime
    consumed_at: datetime | None = None
    user_authorization_ref: str
    idempotency_key: str


class BookingAttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_proposal_id: UUID
    provider: str
    internal_idempotency_key: str
    attempt_number: int
    execution_status: BookingAttemptStatus
    provider_reference: str | None = None
    error_classification: str | None = None
    created_at: datetime
    updated_at: datetime


class BookingRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_proposal_id: UUID
    provider_reference: str
    booking_status: str
    confirmation_details: dict
    provider_confirmed_at: datetime | None = None
    cancellation_status: str


class PaymentAttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_proposal_id: UUID
    booking_attempt_id: UUID | None = None
    payment_provider: str
    provider_payment_ref: str | None = None
    amount_paise: int
    currency: str
    payment_status: PaymentStatus
    idempotency_key: str


class RefundRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    payment_attempt_id: UUID
    provider_refund_ref: str | None = None
    refund_amount_paise: int
    currency: str
    refund_status: RefundStatus
    reason: str
    idempotency_key: str


class BookingStatusSummaryOut(BaseModel):
    proposal: BookingProposalOut
    authorizations: list[BookingAuthorizationOut] = Field(default_factory=list)
    attempts: list[BookingAttemptOut] = Field(default_factory=list)
    record: BookingRecordOut | None = None
    payments: list[PaymentAttemptOut] = Field(default_factory=list)
    refunds: list[RefundRecordOut] = Field(default_factory=list)


class WebhookIngestResponse(BaseModel):
    event_id: UUID
    provider: str
    provider_event_id: str
    processing_status: str
    duplicate: bool = False


class ReconciliationResult(BaseModel):
    entity_type: str
    entity_id: UUID
    status: Literal["reconciled", "still_pending", "uncertain", "unsupported", "failed"]
    manual_reconciliation_required: bool = False
    message: str


class RazorpayOrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    idempotency_key: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )


class RazorpayCheckoutConfigOut(BaseModel):
    payment_attempt_id: UUID
    booking_proposal_id: UUID
    provider: Literal["razorpay"] = "razorpay"
    mode: Literal["test", "live"] = "test"
    key_id: str
    order_id: str
    amount_paise: int
    currency: str
    payment_status: PaymentStatus


class RazorpayCheckoutVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    payment_attempt_id: UUID
    razorpay_order_id: str = Field(min_length=1, max_length=128)
    razorpay_payment_id: str = Field(min_length=1, max_length=128)
    razorpay_signature: str = Field(min_length=1, max_length=256)


class RazorpayRefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    amount_paise: int | None = Field(default=None, strict=True, ge=100, le=10**12)
    reason: str = Field(min_length=1, max_length=500)
    idempotency_key: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )
    speed: Literal["normal", "optimum"] = "normal"
