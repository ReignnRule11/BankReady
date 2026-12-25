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

The API is available at http://127.0.0.1:8000. OpenAPI documentation is at /docs.

## Authentication and configuration

Private endpoints require a verified Clerk bearer token. Configure:
- `DATABASE_URL`: PostgreSQL SQLAlchemy URL for deployed environments.
- `CLERK_JWT_KEY`: PEM public signing key from Clerk (not the secret API key).
- `CLERK_ISSUER`: exact issuer for the Clerk instance.
- `CLERK_AUTHORIZED_PARTIES`: comma-separated trusted frontend origins.

Never commit credentials. Never expose Clerk secret keys or database credentials to the frontend. A production Clerk application and Neon database have not yet been configured or verified for this repository.

## Financial API

All business routes are scoped to a business UUID and require current membership.

| Method | Route | Access |
|---|---|---|
| POST | `/businesses` | Authenticated user; creator becomes owner atomically |
| GET | `/businesses` | Authenticated user; own memberships only |
| GET | `/businesses/{business_id}/access` | Any member |
| POST | `/businesses/{business_id}/financial-records` | owner, admin, bookkeeper |
| GET | `/businesses/{business_id}/financial-records` | Any member; cursor-paginated |
| POST | `/businesses/{business_id}/credit-sales/{credit_record_id}/repayments` | owner, admin, bookkeeper |
| GET | `/businesses/{business_id}/financial-summary` | Any member |
| GET | `/businesses/{business_id}/financial-summary/period?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Any member |
| GET | `/businesses/{business_id}/financial-records/export.csv?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Any member |
| POST | `/businesses/{business_id}/financial-records/{record_id}/adjustments` | owner, admin, bookkeeper |

Financial write requests require an `Idempotency-Key` header (8–100 characters). Repeating the same key and payload for the same actor/business replays the original resource; reusing a key with a different payload returns HTTP 409. Amounts are positive integer minor units, and the currency must match the business operating currency.

### Financial-record pagination

`GET /businesses/{business_id}/financial-records` accepts `limit` (1–200, default 100) and an optional opaque `cursor`. The response includes `items`, `count` and `next_cursor`. Pass the returned `next_cursor` to retrieve the next page; a null cursor means there are no more pages. Results are ordered by effective source-record date descending, then record UUID descending. Corrections are reflected in each item's effective fields while original values remain available in the response.

Lifetime summaries, period summaries and CSV export iterate source records and repayments in bounded database batches (500 rows per batch). The CSV response is still assembled in memory before it is returned; this is not a streaming export.

### Financial semantics

Credit repayments are linked to an existing credit sale, use that sale's currency, and cannot exceed its remaining balance. Repayments cannot predate the effective credit-sale date. Sales and repayments are reported separately: repayment receipts do not inflate sales totals.

The period summary accepts inclusive `start_date` and `end_date` filters (either may be omitted). Sales and expenses are grouped by the effective record date after corrections; repayments are grouped by their received date. The outstanding customer-credit figure is a balance as of `end_date` (or the latest recorded activity when omitted), not merely the net movement during the selected period. Reversed date ranges return HTTP 422.

The CSV export contains financial-record and repayment activity as separate rows. It applies effective-date and void rules, includes adjustment reason/status, and does not double-count repayments as sales. Text cells beginning with spreadsheet formula characters are neutralised; the response is private, non-cacheable, UTF-8 CSV, and marked `nosniff`. CSV values remain in integer minor units; the export does not perform locale-specific currency formatting.

### Corrections, voids and audit

Corrections and voids append numbered adjustment snapshots; source financial rows are never updated. Corrections require complete replacement values and a reason. Voided records remain visible in the ledger with original values and void status but are excluded from financial summaries and CSV export. Record type and currency remain immutable. A credit sale with repayments cannot be voided, and its corrected amount cannot fall below repayments already received.

Successful financial writes and their audit metadata are committed in the same database transaction. Audit metadata records the verified actor, action, target, business and optional request ID; it does not store transaction notes or document contents.

## Security and current limitations

- PostgreSQL RLS is enabled for tenant-owned data. CI tests use a non-superuser, non-BYPASSRLS application role separate from the privileged migration/test-seeding role.
- Business creation provisions the verified creator as owner in the same transaction. Membership INSERT does not permit self-enrolment in an existing business.
- Membership invitations and administration are not implemented. Existing roles include owner, admin, bookkeeper and viewer.
- UPDATE and DELETE remain denied by RLS for source financial rows and adjustment history; corrections and voids use append-only adjustment records.
- The backend API is implemented, but a completed Next.js user interface, private document storage, readiness checklist workflow and AI-assisted extraction are not yet implemented.
- Production Clerk and Neon configuration, production database grants, observability, backups and restore testing must be completed and reviewed before handling real SME data.
- Do not treat SQLite tests as proof of PostgreSQL RLS behaviour; use the PostgreSQL integration suite for that assurance.

## Database migrations

```bash
alembic upgrade head
alembic downgrade -1
alembic revision --autogenerate -m "describe schema change"
```

## Tests and quality checks

```bash
pytest
ruff check .
ruff format --check .
```