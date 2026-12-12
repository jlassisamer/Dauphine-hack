# SANAD: professional MVP roadmap

## Product target

SANAD is a controlled medication-solidarity coordination service—not a public crowdfunding site. Its MVP outcome is a verified medication need that progresses through review, approved funding, pharmacy fulfillment, and privacy-preserving reconciliation.

## What exists today

- A Python/FastAPI application with a migration-managed SQLAlchemy operational core; SQLite remains the local-development default and PostgreSQL is enforced for production configuration.
- A React workspace connected to the API.
- An explainable, deterministic allocation rubric and traceable state transitions.
- An optional LLM support-agent integration that honestly blocks if its provider credential is absent.
- Secure-pilot authentication: signed expiring bearer sessions, PBKDF2 password hashes, server-side roles, protected solidarity routes, and server-side security audit events.

## What must exist before a pilot with real people

### 1. Identity, permissions, and audit

- Authenticate users; do not rely on user-selected roles in the browser.
- Create roles: beneficiary/representative, caseworker, allocation reviewer, pharmacy operator, donor, finance reviewer, and administrator.
- Enforce permissions server-side for every route and record an immutable audit event for sensitive reads and state changes.
- Add account recovery, staff offboarding, session expiry, and MFA for privileged users.

### 2. Production data foundation

- Replace seed-only SQLite operation with a managed relational database (PostgreSQL) and versioned migrations.
- Separate identity/contact data from case, funding, and donor-reporting records.
- Encrypt sensitive data at rest and in transit; manage secrets outside the repository.
- Define retention, deletion, export, backup, recovery, and incident-response procedures before collecting real patient data.

### 3. Financial and pharmacy controls

- Select a lawful payment/charity-administration partner before receiving real funds.
- Integrate a payment provider through verified webhooks; never mark a donation confirmed from browser input alone.
- Require pharmacy availability confirmation before allocation approval.
- Make fulfillment a pharmacy-authenticated event with an invoice/dispensing reference and a reconciliation exception queue.
- Issue donor impact confirmations only from reconciled, privacy-minimized data.

### 4. Case-management quality

- Add document upload with malware scanning, secure storage, review queues, and a human-only verification decision.
- Support authorised representatives, appeals, correction requests, and accessibility-assisted intake.
- Add configurable published policies rather than hardcoding eligibility or priority values.
- Support recurring medication needs only through explicit opt-in and reviewed refill plans.

### 5. Responsible AI

- Keep AI limited to translation, plain-language explanations, document extraction drafts, and case summaries.
- Keep eligibility, clinical urgency, allocation approval, and payment release under deterministic rules and named human accountability.
- Log provider/model/version, redacted inputs, tool calls, output, reviewer override, latency, cost, and failure state.
- Build an evaluation set in French, Derja, and Arabic before enabling the model for users.

### 6. Engineering and release discipline

- Add environment-based configuration, structured logs, health/readiness endpoints, metrics, alerting, and error tracking.
- Add unit, API-integration, migration, authorization, and end-to-end browser tests.
- Install Playwright, run desktop/tablet/mobile flows, accessibility checks, and screenshot review in CI.
- Add CI/CD with linting, type checks, tests, dependency scanning, migration checks, and staged deployments.

## Recommended delivery order

1. **Pilot operating model:** confirm partner pharmacies, reviewers, payment administrator, policies, consent, and legal basis.
2. **Secure platform core:** authentication/RBAC, PostgreSQL+migrations, audit events, configuration/secrets, secure document storage.
3. **Controlled operational flow:** availability confirmation, reviewer queues, payment webhook/reconciliation, pharmacy fulfillment proof.
4. **Quality gate:** Playwright, accessibility, security testing, observability, backups, incident runbooks, pilot training.
5. **AI assistance:** activate only after the real workflow is stable and multilingual evaluation passes.

## Definition of a real pilot release

No feature is release-ready until it has a named owner, server-side authorization, a persisted audit trail, explicit error/exception handling, automated tests, and browser evidence. A live model call or a payment flow is not considered operational merely because a UI button exists.
