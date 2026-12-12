# SANAD business transformation

## What remains

- Python/FastAPI backend, SQLite persistence, JSON APIs, React frontend, and the existing LLM-agent runtime.
- Deterministic medication/stock checks as a safety input.
- Consent records, auditability, multilingual support, and traceable operational states.

## What changed

SANAD is no longer primarily an insurance-entitlement navigator or a CNAM revolving-float rail. It is a medication-solidarity network:

1. A patient or representative submits a consented assistance request through an assisted channel.
2. A reviewer verifies the request and applies the published priority rubric.
3. A donor or institution records a confirmed contribution with optional geography restrictions.
4. The matcher proposes constrained allocations. It cannot release money or declare a patient eligible.
5. A named reviewer approves each proposed allocation.
6. A participating pharmacy records fulfillment, creating the evidence that assistance became medication access.

## Business safeguards implemented

- No consent, no request in the network.
- A request must name a real pharmacy and a catalog medication; stockouts are rejected before funding.
- Priority is explainable: clinical urgency (reviewed), financial need, access barrier, and wait time. It has no hidden demographic or donor-appeal score.
- Donor restrictions are applied during matching.
- Contributions can be combined across allocations, but donor balances are only debited after human approval.
- Fulfillment is rejected until a proposed allocation receives human approval.
- The UI shows identifiers and status, not a donor-facing patient profile.

## Deliberate MVP boundaries

- Authentication/RBAC, a regulated payment provider, receipt issuance, actual SMS/WhatsApp, document upload/review, and pharmacy-system integration are not present in the inherited technical foundation. They are not represented as working integrations.
- The LLM patient-support agent requires `OPENAI_API_KEY`; without it, the backend returns an explicit unavailable error and never fabricates a response.
- Browser automation, screenshots, responsive review, and accessibility auditing are blocked because Playwright is not installed.
