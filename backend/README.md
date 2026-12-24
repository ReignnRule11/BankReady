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

Never commit credentials. Never expose Clerk secret keys or database credentials to the frontend.

## Financial API

All routes are scoped to a business UUID and require current membership.

| Method | Route | Access |
|---|---|---|
| POST | `/businesses` | Authenticated user; creator becomes owner atomically |
| GET | `/businesses` | Authenticated user; own memberships only |
| GET | `/businesses/{business_id}/access` | Any member |
| POST | `/businesses/{business_id}/financial-records` | owner, admin, bookkeeper |
| GET | `/businesses/{business_id}/financial-records` | Any member |
| POST | `/businesses/{business_id}/credit-sales/{credit_record_id}/repayments` | owner, admin, bookkeeper |
| GET | `/businesses/{business_id}/financial-summary` | Any member |
| GET | `/businesses/{business_id}/financial-summary/period?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Any member |
| GET | `/businesses/{business_id}/financial-records/export.csv?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Any member |
| POST | `/businesses/{business_id}/financial-records/{record_id}/adjustments` | owner, admin, bookkeeper |

Financial write requests require an `Idempotency-Key` header (8–100 characters). Repeating the same key and payload for the same actor/business replays the original resource; reusing a key with a different payload returns HTTP 409. Amounts are positive integer minor units, and the currency must match the business operating currency.

Credit repayments are linked to an existing credit sale, use that sale's currency, and cannot exceed its remaining balance. Sales and repayments are reported separately: repayment receipts do not inflate sales totals.

The period summary accepts inclusive `start_date` and `end_date` filters (either may be omitted). Sales and expenses are grouped by the effective record date after corrections; repayments are grouped by their received date. The outstanding customer-credit figure is a balance as of `end_date` (or the latest recorded activity when omitted), not merely the net movement during the selected period. Reversed date ranges return HTTP 422.

The CSV export contains financial-record and repayment activity as separate rows. It applies the same effective-date and void rules, includes adjustment reason/status, and does not double-count repayments as sales. Text cells beginning with spreadsheet formula characters are neutralised; the response is private, non-cacheable, UTF-8 CSV, and marked `nosniff`. CSV values remain in integer minor units; the export does not perform locale-specific currency formatting.

Successful financial writes and their audit metadata are committed in the same database transaction. Audit metadata records the verified actor, action, target, business and optional request ID; it does not store transaction notes or document contents.

Corrections and voids append a numbered adjustment snapshot; the original financial row is never updated. A correction supplies the complete replacement values and a reason. A voided record is excluded from summaries but remains visible with its original values and void status. Adjustment writes require an idempotency key. A credit sale with repayments cannot be voided or changed to another record type, and its corrected amount cannot fall below repayments already received.

Corrections and voids append numbered adjustment snapshots; source financial rows are never updated. Corrections require the complete replacement values and a reason. Voided records remain visible with their original values and are excluded from financial summaries. Adjustment requests require an idempotency key. Record type and currency remain immutable; a credit sale with repayments cannot be voided, and its corrected amount cannot fall below repayments already received.

## Important current limitations

- The API supports business creation and owner provisioning, business listing, financial record creation, read/list/summary operations. Delete, membership invitations/administration, exports and document storage are not implemented by this milestone.
- RLS permits business insertion only when `created_by` matches the verified transaction subject; the first membership must be that same subject with the `owner` role. Membership INSERT does not permit self-enrolment in an existing business. Financial records, repayments, audit events and financial adjustments have tenant-scoped INSERT policies. UPDATE and DELETE remain denied, including on adjustment history.
- The opt-in PostgreSQL RLS integration suite must be run against a migrated disposable PostgreSQL database with a non-BYPASSRLS application role and a separate privileged test seeding role. SQLite tests do not prove PostgreSQL RLS.
- Configure production Clerk and Neon credentials, database grants, backups and restore testing before handling real SME data.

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
