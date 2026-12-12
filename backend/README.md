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
- OpenAPI: `/docs`

SQLite is used when `DATABASE_URL` is not set. For PostgreSQL, set a SQLAlchemy URL using the psycopg 3 driver, for example `postgresql+psycopg://user:password@host:5432/bankready`. Keep credentials in environment variables or the deployment secret manager; never commit them.

## Database migrations

```bash
alembic upgrade head
alembic downgrade -1
alembic revision --autogenerate -m "describe schema change"
```

The schema contains businesses, memberships, financial records, and linked credit repayments. Money is stored as integer minor units with a currency code. Financial record types are cash sale, credit sale, and expense; a repayment links to its originating credit sale and is not a second sale. The composite business/credit-record foreign key prevents a repayment from linking across businesses.

## Business authorization boundary

`app.security.authorization.require_business_access` checks that a verified identity subject has membership in the requested business and optionally enforces an allowed-role set. A non-member receives 404 to avoid disclosing another business; a member with an insufficient role receives 403.

**Critical integration rule:** the `authenticated_user_subject` argument must come from a verified server-side identity/session integration. Never populate it from a request body, query parameter, or untrusted header. No identity provider or authentication middleware has been configured yet, and the helper is not currently wired to API routes. Therefore the API still exposes only the health endpoint; no private business data endpoint is available.

PostgreSQL row-level security, production identity verification, audit-event persistence, overpayment enforcement, and business CRUD endpoints remain outstanding. SQLite tests do not replace PostgreSQL integration tests.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```

The health endpoint confirms that the API process responds. It does not assert that a database or external dependency is ready.
