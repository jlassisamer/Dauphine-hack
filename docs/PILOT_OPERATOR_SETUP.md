# Secure-pilot operator setup

## Required environment configuration

Set these values in the backend process environment; do not put them in source control or the frontend:

```powershell
$env:SANAD_ENV = "production"
$env:SANAD_AUTH_SECRET = "a-long-random-secret-managed-by-your-secret-store"
$env:SANAD_BOOTSTRAP_TOKEN = "a-separate-one-time-admin-provisioning-token"
$env:SANAD_TOKEN_TTL_SECONDS = "28800"
```

`SANAD_AUTH_SECRET` is mandatory in production. The server deliberately refuses the production default. Rotate both values after initial provisioning.

## Create the first operator

The public login screen never creates accounts. A deployment operator creates the first administrator using the bootstrap endpoint from a protected terminal or deployment job:

```powershell
$headers = @{ "X-Bootstrap-Token" = $env:SANAD_BOOTSTRAP_TOKEN; "Content-Type" = "application/json" }
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/auth/bootstrap" -Headers $headers -Body '{"username":"pilot-admin","password":"replace-with-a-unique-12-plus-character-password"}'
```

Treat the returned bearer token as sensitive. The current controlled-pilot implementation supports these roles in server-side policy:

| Role | Permitted actions |
|---|---|
| `caseworker` | Create assistance requests |
| `reviewer` | Review requests, run matching, approve allocations |
| `pharmacy` | Read the operational overview and confirm fulfillment |
| `donor` / `finance` | Record donations |
| `admin` | All pilot workflow actions |

## Operating safeguards

- Bootstrap is disabled unless `SANAD_BOOTSTRAP_TOKEN` is configured.
- Sensitive mutations write a server-side security-audit event.
- Passwords are stored with PBKDF2-SHA256 and a per-password random salt; plaintext passwords are never persisted.
- Sessions are HMAC-signed and expire according to `SANAD_TOKEN_TTL_SECONDS`.
- This is a controlled-pilot credential layer, not a finished identity program. Before a public launch, add MFA for privileged staff, password-reset controls, account lifecycle management, rate limiting, HTTPS enforcement, an external secret manager, and a managed identity provider or hardened session system.

## Operational probes

- `GET /api/health` answers whether the API process is running.
- `GET /api/ready` checks the backing data store and returns `503` when it cannot be reached.
- Every HTTP response includes `X-Request-ID`; send your own value for incident correlation.
- `GET /api/security/audit-events` is administrator-only and records access to the audit feed itself.
