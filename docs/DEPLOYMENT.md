# BankReady API deployment contract

Status: container packaging is provided; no hosting provider, production database, Clerk instance or live deployment is configured by this repository.

## Container build

Build from the repository root:

```bash
docker build -f backend/Dockerfile -t bankready-api:local backend
docker run --rm -p 8000:8000 --env-file backend/.env bankready-api:local
```

The image uses Python 3.12, installs only runtime dependencies, runs as a non-root user and exposes port 8000. Its health check calls `/healthz`.

Do not commit `.env`. Copy `backend/.env.example` to a local ignored `.env` only for development, and place production values in the hosting provider's secret manager.

## Required runtime configuration

- `APP_ENV=production`: enables fail-closed production configuration.
- `DATABASE_URL`: PostgreSQL URL for a restricted runtime role. Production startup rejects a missing URL or SQLite. Require TLS for managed database connections.
- `CLERK_JWT_KEY`: Clerk RS256 PEM public key, not a Clerk secret key.
- `CLERK_ISSUER`: exact issuer for the production Clerk instance.
- `CLERK_AUTHORIZED_PARTIES`: comma-separated exact frontend origins allowed by the API's Clerk `azp` check.

Production mode also requires every Clerk token to contain an `azp` claim matching the non-empty `CLERK_AUTHORIZED_PARTIES` allowlist. Development/test mode retains the optional-azp behavior for compatibility.

The sample values are placeholders, not working credentials. The API currently allows a missing `azp` claim; production Clerk token templates and the accepted claim policy must be verified before launch. Do not weaken issuer or signature validation to make a deployment pass.

## Database migration and role separation

1. Provision a managed PostgreSQL database and enable provider-supported TLS.
2. Apply Alembic migrations using a separate, privileged migration connection. The migration connection must not be the API runtime credential.
3. Configure the API's `DATABASE_URL` with a non-superuser role that does not have `BYPASSRLS`, and grant only the operations required by the API.
4. Verify RLS policies and tenant-isolation tests against the actual deployed database before entering any real business data.
5. Never expose database URLs, Clerk private/secret keys or the PEM key through frontend build variables.

The current Alembic environment reads `DATABASE_URL`; supply the migration connection only to the one-off migration process, then configure the service separately with the restricted runtime connection.

## Hosting-provider settings

Use a Docker deployment with build context `backend` and Dockerfile path `backend/Dockerfile` (or the equivalent provider-specific configuration). Set the service port to 8000 and configure the health-check path as `/healthz`. Run migrations as a controlled release/one-off command, not concurrently in every web process.

Set a restart policy and retain deployment logs, but ensure logs never contain bearer tokens, database credentials, transaction notes or document contents. Configure HTTPS at the provider edge.

## Release gates still outstanding

- Choose a provider after reviewing current pricing, region availability, data-processing terms and free-tier limits.
- Create and configure production Neon and Clerk resources; verify issuer, signing key rotation, authorized-party policy and frontend origin.
- Deploy the API and verify health, authenticated business onboarding, ledger writes, reports, CSV export and cross-tenant denial against production-like configuration using synthetic data.
- Verify runtime DB grants and RLS using the exact runtime role.
- Configure monitoring, alerting, backup retention and a successful restore exercise.
- Complete the Next.js client, private document storage and readiness workflow before calling the product a complete MVP.

A successful image build or healthy `/healthz` response proves only that the API process starts. It does not prove database connectivity, authentication, authorization, data durability or production readiness.
