# Database operations

## Configuration by environment

| Environment | `SANAD_DATABASE_URL` | Seed data |
|---|---|---|
| Local development | `sqlite+pysqlite:///./sanad_core.db` | `SANAD_SEED_DEMO_DATA=true` only for local workflows |
| Automated tests | unique disposable SQLite URL | never share with development data |
| Production | `postgresql+psycopg://USER:PASSWORD@HOST:5432/sanad` | `SANAD_SEED_DEMO_DATA=false` |

The application rejects non-PostgreSQL `SANAD_DATABASE_URL` values when `SANAD_ENV=production`.

## Migration process

Run migrations before starting a new application version:

```powershell
cd backend
$env:SANAD_DATABASE_URL = "postgresql+psycopg://sanad_app:REDACTED@db.example:5432/sanad"
$env:SANAD_ENV = "production"
python -m alembic upgrade head
python -m alembic current
python -m uvicorn sanad.main:app --host 0.0.0.0 --port 8000
```

Never run `alembic downgrade` against a live production database as a deployment rollback mechanism. Deploy a forward corrective migration instead.

## Backup and recovery

Use a dedicated least-privilege backup account and store encrypted backups outside the application host. Example PostgreSQL commands:

```powershell
pg_dump --format=custom --no-owner --file sanad_YYYYMMDD.dump "postgresql://sanad_backup:REDACTED@db.example:5432/sanad"
pg_restore --clean --if-exists --no-owner --dbname "postgresql://sanad_restore:REDACTED@restore-host:5432/sanad_restore" sanad_YYYYMMDD.dump
```

Run and document a restore drill before the pilot. Verify: Alembic revision, user login, request creation, allocation approval, fulfillment, and security audit retrieval against the restored database. Set backup retention and recovery objectives with the operating organization; they are not encoded by this repository.

## Data design

The migration-managed production core uses normalized relational tables:

- `users` — credentials and role assignment.
- `pharmacies`, `medications` — reference entities.
- `assistance_requests` — verified need and review state, with foreign keys to pharmacy and medication.
- `donations` — committed funding and available balance.
- `allocations` — request/donation joins, reviewer approval, and fulfillment proof.
- `security_audit_events` — immutable append-only operational audit history.

Foreign keys, monetary and urgency checks, unique payment/fulfillment references, and query indexes enforce and accelerate the controlled workflow. The pre-existing catalog, eligibility, and analytics store remains a legacy SQLite compatibility component; it is not yet part of the PostgreSQL migration and must not be used as the production source of patient or financial records.
