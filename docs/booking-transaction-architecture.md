# Booking Transaction & Recovery Architecture (Milestone 7.9)

## 1. Core Domain Entities (Proposed — Not Yet Implemented)

1. **`BookingProposal`**: Immutable snapshot of one or more bookable items (flight order, hotel stay) derived from an **approved** `ItineraryVersion`, containing exact provider ID, product/rate-plan ID, dates/times, passenger/guest manifest, currency, total payable amount (in paise), cancellation policy snapshot, `proposal_hash` (SHA-256), and `expires_at`.
2. **`BookingAuthorization`**: Explicit user authorization bound to `(proposal_id, proposal_hash, expires_at, user_id/trip_access_context)` with `status` (`authorized`, `consumed`, `expired`, `revoked`).
3. **`PaymentAttempt`**: Tracks gateway order creation (`order_id`), payment capture (`payment_id`), `idempotency_key`, amount/currency, and gateway status (`created`, `authorized`, `captured`, `failed`, `refund_pending`, `refunded`).
4. **`BookingAttempt`**: Tracks each outbound provider booking submission (`idempotency_key`, `provider`, `request_hash`, `status`: `pending`, `submitted`, `uncertain_timeout`, `confirmed`, `failed`).
5. **`BookingRecord`**: Authoritative confirmed/cancelled supplier reservation (`provider_order_id` / `pnr`, `status`: `confirmed`, `cancellation_requested`, `cancelled`, `refund_pending`, `refunded`).
6. **`RefundRecord`**: Tracks supplier cancellation penalty, refundable amount, gateway `refund_id`, and `status` (`initiated`, `pending`, `processed`, `failed`).
7. **`ProviderWebhookEvent`**: Append-only deduplicated inbox keyed by `(provider, event_id)` storing signature verification status, payload, and processing state.
8. **`BookingAuditEvent`**: Immutable append-only audit log of every state transition, authorization, provider call, and webhook.

---

## 2. Transaction & Execution Flow

```mermaid
flowchart TD
    A["Approved Itinerary (HITL)"] --> B["Create BookingProposal (snapshot + proposal_hash + expires_at)"]
    B --> C{"Explicit User Authorization?"}
    C -- No / Expired / Price Drift --> D["Invalidate Proposal (re-quote required)"]
    C -- Yes --> E["Create PaymentAttempt (Razorpay/Cashfree Order)"]
    E --> F["Payment Captured (verified via Webhook/API)"]
    F --> G["Create BookingAttempt (FOR UPDATE lock + idempotency_key)"]
    G --> H{"Provider Response"}
    H -- Confirmed --> I["Persist BookingRecord (PNR/Order ID)"]
    H -- Timeout / Uncertain --> J["Mark uncertain_timeout -> Reconcile via Provider GET"]
    H -- Confirmed Failure --> K["Trigger Automatic RefundRecord"]
```

---

## 3. Failure & Recovery Analysis

| Failure Scenario | Safe Recovery Behavior |
| :--- | :--- |
| **Provider timeout after booking submission** | **Never assume failure and never blindly retry.** Mark `BookingAttempt` as `uncertain_timeout` and enqueue reconciliation polling (`GET /orders/{id}` or lookup by `client_reference_id`) before deciding whether to confirm or refund. |
| **Duplicate booking request** | Enforce `(booking_proposal_id, idempotency_key)` uniqueness in DB and pass supplier reference IDs (`affiliate_reference_id` / `receipt`). Return original `BookingRecord` on identical retry. |
| **Payment succeeds, booking fails** | Record `BookingAttempt=failed`, transition `BookingProposal=failed`, and immediately initiate a `RefundRecord` against the captured `payment_id` with full audit trail. |
| **Booking succeeds, payment response lost** | Reconcile payment status via gateway `GET /orders/{id}/payments` and verified webhooks; do not issue a duplicate charge. |
| **Webhook duplication** | Deduplicate in `provider_webhook_events` by `(provider, event_id)` unique constraint; verify cryptographic signature first; return `200 OK` idempotently if already processed. |
| **Out-of-order webhook** | Enforce monotonic state transitions in DB under `FOR UPDATE` lock (e.g., `refund.processed` cannot revert to `payment.captured`). |
| **Partial cancellation** | Track cancellation and refund per `BookingRecord` (e.g., flight cancelled while hotel remains confirmed) and recalculate remaining trip budget. |
| **Application crash mid-execution** | Separate DB commits for `BookingAuthorization(consumed)` -> `PaymentAttempt` -> `BookingAttempt(submitted)` -> `BookingRecord`. Startup reconciliation (`WorkflowRuntime`) resolves `uncertain_timeout` and `refund_pending` rows. |

---

## 4. Security, PCI DSS & Indian Compliance

- **PCI DSS Scope Reduction**: Never collect, log, or store raw card numbers (PAN) or CVV on Travel-Genie servers. Use Razorpay/Cashfree hosted checkout or drop-in SDKs (targeting SAQ-A scope).
- **RBI Card-on-File (CoF) Tokenization**: Rely exclusively on RBI-compliant payment aggregator tokens if saved cards are ever offered; never store raw card credentials.
- **Webhook Security**: Reject any webhook without a valid HMAC-SHA256 signature (`X-Razorpay-Signature` / `X-Webhook-Signature`) verified with constant-time comparison (`hmac.compare_digest`).
- **Credentials & Rotation**: Store `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, and supplier OAuth secrets in `SecretStr` / secret manager; never log secrets or expose them in API errors.
- **PII Minimization & DPDP Act 2023**: Collect passenger/guest details (legal name, age, contact) only when creating a `BookingProposal`, encrypt/protect at rest, enforce explicit consent, and retain only as required for ticketing, tax (GST), and audit compliance.
