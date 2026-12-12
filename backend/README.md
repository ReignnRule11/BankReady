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

These tables establish the data model only: authenticated identity verification, tenant-scoped API authorization, PostgreSQL row-level security, overpayment enforcement, and business CRUD endpoints are not implemented yet. SQLite tests do not replace PostgreSQL integration tests.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```

The health endpoint confirms that the API process responds. It does not assert that a database or external dependency is ready.
