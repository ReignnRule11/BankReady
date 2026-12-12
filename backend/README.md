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

The initial schema contains businesses and business memberships. Membership roles are constrained to owner, admin, bookkeeper, and viewer. These tables establish the data model only: authenticated identity verification, tenant-scoped authorization, row-level security, and business CRUD endpoints are not implemented yet.

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```

The health endpoint confirms that the API process responds. It does not assert that a database or external dependency is ready.
