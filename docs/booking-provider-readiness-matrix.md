# Booking Provider Readiness Matrix (Milestone 7.9)

## 1. Readiness Classification

| Category | Provider | Classification | India Coverage | Sandbox | Production Requirements |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Payments** | **Razorpay** | **Sandbox available / Commercial onboarding required (KYC)** | Full (INR, UPI, Cards, RBI CoF Tokenization) | Yes (immediate Test Mode) | Indian business KYC, PAN, GST, bank account, RBI PA compliance |
| **Payments** | **Cashfree** | **Sandbox available / Commercial onboarding required (KYC)** | Full (INR, UPI, Cards, RBI CoF Tokenization) | Yes (immediate Sandbox) | Indian business KYC, RBI PA compliance |
| **Flights** | **Amadeus Enterprise** | **Commercial onboarding required** | Broad GDS/NDC (IndiGo, Air India, etc.) | Enterprise Test (on request) | Commercial contract, GST, technical certification, IATA/ARC or consolidator |
| **Flights** | **Travelport / Sabre** | **Commercial onboarding required** | Full GDS | Partner-only | Commercial GDS contract + IATA/consolidator |
| **Hotels** | **Expedia Rapid API** | **Commercial onboarding required** | Extensive India inventory | Partner Sandbox | EPS commercial vetting, volume projections, settlement model |
| **Hotels** | **Booking.com Demand API** | **Commercial onboarding required** | Extensive India inventory | Partner Sandbox (`demandapi-sandbox.booking.com`) | Connectivity/Affiliate partner approval |
| **Hotels** | **Amadeus Hotel Orders** | **Commercial onboarding required** | Global + India | Enterprise Test | Amadeus Enterprise commercial contract |
| **Trains** | **IRCTC / CRIS (RDS/TIES)** | **Not currently implementable** | Full Indian Railways | None (closed) | Official IRCTC PSP/agent legal agreement, digital certs, RDS deposit |
| **Intercity Buses** | **redBus SeatSeller / AbhiBus** | **Not currently implementable** | Pan-India private & SRTC | None (closed) | Commercial B2B vetting, minimum volume commitments |
| **Ground Transport** | **Ola Cabs / Uber** | **Commercial onboarding required** (Deep-link only without approval) | Major Indian cities | Invite-only (`affiliates@olacabs.com`) / OAuth review | App metrics, compliance review, flow certification |

---

## 2. Recommended Initial Provider Strategy (for Milestone 8.0+)

1. **Payments First (Milestone 8.0 Prerequisite)**: Integrate **Razorpay** (primary) in Test Mode using server-side Orders (`POST /v1/orders`), hosted checkout (SAQ-A PCI scope), HMAC-SHA256 webhook verification, and `RefundRecord` support.
2. **Hotels First for Supply**: Target **Expedia Rapid API** or **Booking.com Demand API** (whichever commercial onboarding completes first), as both provide explicit cancellation/refundability policies, sandbox environments, and do not require IATA ticketing accreditation.
3. **Flights Second**: Integrate **Amadeus Enterprise** (`/v1/booking/flight-orders`) once commercial onboarding and IATA/consolidator linkage are established.
4. **Trains, Buses & Ride-Hailing**: Keep as **discovery/planning + deep-link handoff** until formal IRCTC PSP, redBus SeatSeller, or Ola/Uber B2B partner credentials are secured.
