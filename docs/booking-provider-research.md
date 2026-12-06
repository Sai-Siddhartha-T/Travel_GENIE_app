# Booking Provider & Execution Architecture Research (Milestone 7.9)

## 1. Existing Travel-Genie Architecture Reuse Audit

| Existing Component | Location | Role in Future Booking Execution |
| :--- | :--- | :--- |
| `TripTransportCandidate` & `TripHospitalityCandidate` | `backend/app/db/models/` | Source of `selected` flight/hotel candidates (`is_booking_confirmed=False`). Never treated as confirmed bookings. |
| `ItineraryVersion` & `WorkflowRun` | `backend/app/db/models/` | Immutable itinerary snapshot (`itinerary_version`, `content_hash`). Booking proposals must bind to an approved `ItineraryVersion`. |
| `PendingModification` | `backend/app/services/pending_modifications.py` | Reference pattern for TTL-bound, hash-bound, row-locked (`FOR UPDATE`) state machine (`pending -> confirmed -> executed/failed`). |
| `HumanDecision` & `record_decision()` | `backend/app/services/decisions.py` | Reference pattern for `idempotency_key` + `request_hash` + `result_snapshot` replay and `409 idempotency_key_conflict`. |
| `calculate_budget_breakdown()` | `backend/app/services/budget.py` | Reused to compute payable subtotals and detect price drift between proposal creation and booking authorization. |
| `WorkflowRuntime` | `backend/app/workflows/runtime.py` | Reference pattern for outbox-style crash recovery on startup (`reconcile_workflows()`). |

---

## 2. Provider Capabilities & Commercial Access Research

### 2.1 Flights

#### Amadeus for Developers (Enterprise APIs)
- **API Availability**: Flight Offers Search, Flight Offers Price, Flight Create Orders (`/v1/booking/flight-orders`), Order Management (`/v1/booking/flight-orders/{id}` for retrieval/cancellation).
- **Public vs. Commercial Access**: The legacy Amadeus Self-Service portal was decommissioned for new integrations. All new integrations require **Amadeus Enterprise** onboarding and signed commercial contracts.
- **Sandbox Availability**: Enterprise Sandbox (Test) available upon commercial inquiry; generates dummy PNRs without live ticketing or card charges.
- **Production Approval**: Requires business registration, GST/tax compliance in India, technical certification, and **IATA/ARC accreditation** (or linkage to an accredited Indian consolidator/host agency for BSP settlement).
- **India Coverage**: Broad GDS/NDC coverage including major Indian domestic carriers (IndiGo, Air India, etc.) and international routes.
- **Booking, Cancellation, Refund**: Supports synchronous order creation (`flight-orders`) and order cancellation; refunds depend on airline fare rules and BSP settlement.
- **Webhooks & Idempotency**: Primarily synchronous request/response; schedule changes/queues are polled or handled via NDC/GDS queues; client-side order reference tracking is required.
- **Credentials**: OAuth2 `client_id` + `client_secret` + IATA/office ID mapping.

#### Travelport / Sabre
- **API Availability**: Full GDS Air Shopping, Pricing, PNR/Booking, Ticketing, Void/Cancel/Exchange APIs (Travelport JSON Air APIs / Sabre REST & SOAP).
- **Public vs. Commercial Access**: **Commercial partner access only**; no public self-serve sandbox signup.
- **Sandbox & Production**: Sandboxes provisioned after NDA/commercial agreement; production requires IATA accreditation or consolidator sub-agency agreement.
- **India Coverage**: Full GDS carrier coverage in India; LCCs often require additional aggregator/NDC connectors.

### 2.2 Hotels

#### Expedia Group Rapid API
- **API Availability**: Rapid Shopping (availability/rates/cancellation policies), Price Check, Booking (`POST /v3/itineraries`), Retrieve/Cancel/Modify.
- **Public vs. Commercial Access**: **Commercial partner onboarding required** via Expedia Partner Solutions (EPS) portal (business model validation, volume projections, Expedia Collect vs. Partner Collect settlement).
- **Sandbox Availability**: Dedicated test credentials and sample properties available after partner onboarding.
- **India Coverage**: Extensive India hotel inventory.
- **Cancellation & Refunds**: Exposes tri-state refundability and exact penalty windows during shopping; synchronous cancellation endpoint; refund settlement depends on Expedia Collect vs. Partner Collect.
- **Idempotency**: Supports `affiliate_reference_id` / customer reference for deduplication.

#### Booking.com Demand API (v3.2)
- **API Availability**: Search, Availability, Order Preview, Order Create, Order Cancel.
- **Public vs. Commercial Access**: **Connectivity/Affiliate partner onboarding required**.
- **Sandbox Availability**: `https://demandapi-sandbox.booking.com/3.2` available to onboarded partners using standard partner credentials.
- **India Coverage**: Extensive India hotel inventory.
- **Cancellation & Refunds**: Synchronous cancellation respecting rate-plan free-cancellation windows.

#### Amadeus Hotel Booking API (`/v2/booking/hotel-orders`)
- **API Availability**: Hotel Search, Hotel Offers, Hotel Orders.
- **Access & Sandbox**: **Amadeus Enterprise** commercial onboarding required (same portal transition as Flights).

### 2.3 Trains (India)

#### IRCTC / CRIS (RDS, ICS, TIES)
- **API Availability**: Official B2C/Agent booking APIs (historically SOAP/XML RDS/ICS) and CRIS enterprise feeds (Project Pravah / NTES).
- **Public vs. Commercial Access**: **Strictly restricted** to authorized Principal Service Providers (PSPs), registered travel agents, and corporate partners. No public self-serve developer portal or sandbox exists.
- **Production Approval**: Formal legal agreements with IRCTC, digital certificates, significant security/integration deposits, and Rolling Deposit System (RDS) prepaid accounts.
- **Status**: **Not currently implementable** without formal IRCTC PSP/B2B onboarding.

### 2.4 Intercity Buses (India)

#### redBus (SeatSeller) & AbhiBus
- **API Availability**: Inventory, seat layout, block/lock seat, confirm ticket, cancel ticket.
- **Public vs. Commercial Access**: **Closed B2B partner model** (no public self-serve developer keys or instant sandbox). Requires business vetting, commercial agreement, and minimum volume commitments (or integration via licensed travel-tech middleware such as SRDV/Trawex/Provab).
- **Status**: **Not currently implementable** without commercial B2B partner onboarding.

### 2.5 Ground Transportation (India)

#### Ola Cabs & Uber
- **Ola Cabs**: Native booking API (`POST /v1.5/bookings/create`) is **invite-only / case-by-case** via `affiliates@olacabs.com`, requiring app metrics, monthly volume projections, and flow certification.
- **Uber**: Developer Dashboard uses OAuth 2.0 (`request` scope), but programmatic third-party ride-request scopes require compliance/partnership review and regional eligibility. Deep-linking (handing off pickup/dropoff to the Uber/Ola app) does not execute a server-side booking.
- **Status**: Requires partner approval for server-side booking; deep-link handoff is the only un-gated option.

### 2.6 Payments (India)

#### Razorpay
- **API Availability**: Orders (`POST /v1/orders`), Payments, Refunds (`POST /v1/payments/{id}/refund`), Webhooks (`payment.captured`, `payment.failed`, `refund.processed`), Route/Transfers.
- **Public vs. Commercial Access**: Self-serve signup + **Test Mode sandbox** available immediately; **Live Mode** requires Indian KYC/business verification (PAN, GST/incorporation, bank account, website/app policy review) under RBI Payment Aggregator rules.
- **India Coverage & Compliance**: Native INR, UPI, NetBanking, Cards (with **RBI Card-on-File Tokenization**), EMI, Wallets.
- **Webhooks & Idempotency**: HMAC-SHA256 signature verification (`X-Razorpay-Signature`), server-side `receipt` / `order_id` binding, and `event_id` deduplication.

#### Cashfree Payments
- **API Availability**: PG Orders, Payments, Refunds, Webhooks (`X-Webhook-Signature` HMAC verification).
- **Public vs. Commercial Access**: Self-serve **Sandbox** available; **Production** requires RBI-compliant merchant KYC.
- **India Coverage**: Full INR/UPI/Cards/NetBanking coverage with RBI CoF tokenization.
