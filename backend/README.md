# BankReady API

## Requirements

- Python 3.12
- pip
- PostgreSQL for deployed environments; SQLite is supported for local development and tests.

## Local development

From the repository root:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`.

- Health: `GET /healthz`
- Verified identity: `GET /auth/me` (requires a Supabase Auth access token)
- OpenAPI: `/docs`

SQLite is used when `DATABASE_URL` is not set. For PostgreSQL, set a SQLAlchemy URL using the psycopg 3 driver, for example `postgresql+psycopg://user:password@host:5432/bankready`. Keep credentials in environment variables or the deployment secret manager; never commit them.

## Supabase Auth configuration

Configure these server environment variables in the API deployment:

- `SUPABASE_URL`: the BankReady Supabase project URL (required for authenticated routes).
- `SUPABASE_JWT_AUDIENCE`: expected JWT audience; defaults to `authenticated`.

The API derives the expected issuer (`<SUPABASE_URL>/auth/v1`) and JWKS endpoint (`<issuer>/.well-known/jwks.json`). Configure Supabase Auth to use an asymmetric signing key (ES256 or RS256). The verifier explicitly rejects shared-secret HS256 tokens, validates the signature against the remote JWKS, and checks issuer, audience, expiry, issued-at time and subject. The JWKS client caches keys for a limited period and refreshes them as needed.

The frontend must send the Supabase **access token** in the `Authorization: Bearer <token>` header. Never send a refresh token to the API. A publishable key may be used by the client SDK; a Supabase secret/service-role key must never be exposed to the browser or mobile app.

No BankReady Supabase project has been configured by this change. Do not reuse another application's Supabase project. Until `SUPABASE_URL` is configured, authenticated API routes fail closed with a service-unavailable response.

## Database migrations

```bash
alembic upgrade head
alembic downgrade -1
alembic revision --autogenerate -m "describe schema change"
```

The schema contains businesses, memberships, financial records, and linked credit repayments. Money is stored as integer minor units with a currency code. Financial record types are cash sale, credit sale, and expense; a repayment links to its originating credit sale and is not a second sale. The composite business/credit-record foreign key prevents a repayment from linking across businesses.

## Authentication and business authorization boundary

`app.security.authentication.get_current_user` verifies Supabase-issued access tokens using the project's asymmetric JWKS. It produces a server-verified subject. `app.security.authorization.require_business_access` then checks that subject against the requested business membership and optional role allowlist.

Do not use client-provided user IDs, query parameters, request-body subjects, or editable user metadata for authorization. JWT role claims identify the Postgres role; they are not BankReady business permissions. Business roles must be read from current membership records.

The `GET /auth/me` endpoint is a minimal identity verification slice, not a business-data endpoint. Business CRUD and financial routes remain unavailable until their dependencies, PostgreSQL RLS policies and cross-tenant integration tests are implemented.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```

The health endpoint confirms that the API process responds. It does not assert that a database or external dependency is ready.
