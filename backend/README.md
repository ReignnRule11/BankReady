# BankReady API

## Requirements
- Python 3.12
- pip
- PostgreSQL for deployed environments; SQLite is supported for local development and tests.

## Local development

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

The API is available at http://127.0.0.1:8000.
- Health: GET /healthz
- Verified identity: GET /auth/me (requires Clerk session token)
- OpenAPI: /docs

## Configuration
Set DATABASE_URL to a PostgreSQL SQLAlchemy URL in deployed environments. Configure Clerk server-side using:
- CLERK_JWT_KEY: PEM public signing key from Clerk (not the secret API key).
- CLERK_ISSUER: exact issuer for the Clerk instance.
- CLERK_AUTHORIZED_PARTIES: comma-separated trusted frontend origins.

Never commit credentials. Never expose CLERK_SECRET_KEY or database credentials to the frontend.

## Database migrations

```bash
alembic upgrade head
alembic downgrade -1
alembic revision --autogenerate -m "describe schema change"
```

Money is stored as integer minor units with a currency code. Repayments link to originating credit sales and are not counted as second sales.

Verified identity is not business authorization. Private routes must check the verified Clerk subject against current BankReady BusinessMembership records. PostgreSQL RLS and production-engine tenant-isolation tests remain release gates.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```
