# Booking Authorization & State Machine Specification (Milestone 7.9)

## 1. Mandatory Separation of Concerns

1. **Itinerary Approval != Booking Authorization**: Approving an itinerary (`WorkflowRun.approval_status == "approved"`) freezes the travel plan only. Zero financial or supplier commitments are permitted.
2. **Candidate Selection != Booking Authorization**: Selecting a hotel (`TripHospitalityCandidate.status == "selected"`) or transport (`TripTransportCandidate.status == "selected"`) updates itinerary optimization and budget estimates only.
3. **Explicit Proposal Binding**: Before any payment or supplier booking API is called, the system must construct a `BookingProposal` displaying:
   - Exact supplier/provider name and product/rate-plan
   - Exact dates, times, and terminal/property details
   - Passenger / guest manifest
   - Currency and total payable amount (with breakdown of taxes/fees)
   - Cancellation and refund policy summary
   - `proposal_hash` (canonical SHA-256) and `expires_at`
4. **Strict Invalidation**: Any change to price, dates, inventory availability, passenger count, or itinerary invalidates `BookingAuthorization` immediately and requires a fresh proposal and explicit user re-authorization.
5. **Separate Cancellation/Refund Authorization**: Cancelling a confirmed `BookingRecord` (especially when supplier penalties apply) requires its own explicit user confirmation bound to the quoted penalty/refund amount.

---

## 2. State Machines

### 2.1 BookingProposal & BookingAuthorization Lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> awaiting_authorization: quote_verified
    awaiting_authorization --> authorized: explicit_user_confirm(proposal_hash)
    awaiting_authorization --> expired: expires_at_passed
    awaiting_authorization --> invalidated: price_or_inventory_changed
    awaiting_authorization --> cancelled_by_user: user_declined
    authorized --> payment_pending: payment_order_created
    payment_pending --> booking_executing: payment_captured
    payment_pending --> failed: payment_failed_or_expired
    booking_executing --> booked: all_records_confirmed
    booking_executing --> partially_booked: partial_success_needs_reconcile
    booking_executing --> refund_initiated: booking_failed_after_payment
    refund_initiated --> refunded: gateway_refund_processed
```

### 2.2 BookingRecord Lifecycle

```mermaid
stateDiagram-v2
    [*] --> confirmed
    confirmed --> cancellation_requested: explicit_cancel_auth
    cancellation_requested --> cancelled: supplier_cancelled
    cancelled --> refund_pending: refundable_amount_gt_0
    refund_pending --> refunded: gateway_refund_settled
```

---

## 3. Authorization & Replay Protection Rules

- `BookingAuthorization` is valid only when:
  - `proposal.status == "awaiting_authorization"`
  - `now < proposal.expires_at`
  - `submitted_proposal_hash == proposal.proposal_hash`
  - `itinerary_version == workflow_run.itinerary_version`
  - Live price-check (`Flight Offers Price` / `Rapid Price Check`) matches `proposal.total_payable_paise`
- Once `BookingAuthorization` transitions `authorized -> consumed` (under PostgreSQL `FOR UPDATE`), it can **never** be replayed to create a second `PaymentAttempt` or `BookingAttempt`.
