# Database infrastructure implementation report

## Pre-implementation audit

The application had one persistence implementation: `backend/sanad/store.py`, a SQLite `SanadStore`. It used a thread-shared `sqlite3` connection, created tables from application code at startup, and stored most Pydantic entities as JSON `payload` blobs. Direct store access exists in the API, eligibility engine, predictors, document copilot, AI agent, and tests.

The operational solidarity/auth data was specifically stored in JSON payload tables (`solidarity_requests`, `solidarity_donations`, `solidarity_allocations`, `users`, and `security_audit_events`) without foreign keys, database-level financial checks, migrations, or production database configuration.

## Implemented production core

The production operational core is now in `sanad/database.py` and `sanad/core_repository.py`, with schema ownership in Alembic migration `0001_production_core`.

| Entity | Design |
|---|---|
| `users` | Unique username, hashed password, active state, role, timestamp. |
| `pharmacies`, `medications` | Normalized reference records. |
| `assistance_requests` | Foreign keys to pharmacy/medication, consent and workflow fields, checked urgency/gap values. |
| `donations` | Monetary amounts, unique payment reference, available-balance constraint. |
| `allocations` | Foreign keys to request/donation/reviewer, lifecycle fields, unique pharmacy fulfillment reference. |
| `security_audit_events` | Append-only audit records with indexed timestamp and actor. |

The FastAPI authentication, RBAC, audit, readiness, and solidarity endpoints now use this normalized repository. Allocation approval updates the allocation, donation balance, and request state inside a single transaction. Failure rolls the transaction back.

## Compatibility and technical debt

The legacy catalog, CNAM/eligibility, patient tracker, voucher, analytics, and rule-curation APIs remain operational through the original SQLite JSON store. They were not removed or replaced with a mock. This preserves current functionality, but it means the application is **not yet a fully PostgreSQL-only system**. In particular, the legacy seed catalog must not become production patient/financial data. Its migration is a separate, carefully staged compatibility project because it touches every legacy feature and data model.

Production configuration requires PostgreSQL for the normalized operational core. The legacy store remains a known release blocker for a full production deployment until its data and read paths are migrated.

## Safe migration procedure

1. Provision managed PostgreSQL, TLS, a least-privilege application role, a separate migration role, and encrypted automated backups.
2. Set production environment variables and run `python -m alembic upgrade head`.
3. Load approved pharmacy and medication references through a controlled administrative import; do not enable demo seeding.
4. Provision the first admin with the protected bootstrap procedure.
5. Run smoke checks, restore-drill checks, and the authenticated request-to-fulfillment workflow.
6. Keep the legacy SQLite data read-only while planning a verified export/import migration for each remaining domain.

Exact commands and backup/restore procedures are in [DATABASE_OPERATIONS.md](DATABASE_OPERATIONS.md).
