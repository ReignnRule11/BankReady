# BankReady

[![BankReady CI](https://github.com/ReignnRule11/BankReady/actions/workflows/ci.yml/badge.svg)](https://github.com/ReignnRule11/BankReady/actions/workflows/ci.yml)

**BankReady** is an AI-assisted business-record organisation and financial-readiness project for Nigerian micro, small and informal businesses.

Built by **AFRINOVA AI** for the African Technology Forum (ATF) AI Challenge Cohort 2.

> Organise business records. Understand financial position. Prepare credible evidence for funding opportunities.

## The problem and product direction

Small businesses may struggle to demonstrate readiness for loans, grants, investment and commercial opportunities because records and supporting documents are incomplete, scattered or difficult to prepare. BankReady is designed to help owners record business activity, reconcile financial summaries and identify evidence gaps.

BankReady does **not** guarantee funding, certify compliance, make lending decisions, or replace qualified accountants, lawyers, tax professionals or lenders.

## Current implementation

The repository has a working **FastAPI backend foundation and financial-ledger API**. Implemented backend capabilities include:

- Clerk RS256 bearer-token verification and authenticated user identity.
- Business creation, owner provisioning, business listing and membership-based access checks.
- PostgreSQL row-level security (RLS) for tenant isolation, tested with a restricted application role separate from the migration/admin role.
- Cash-sale, credit-sale and expense recording with idempotency keys and atomic audit events.
- Credit repayments linked to credit sales, with currency, chronology and outstanding-balance validation.
- Immutable correction and void adjustments with reasons and audit history.
- Lifetime and date-bounded financial summaries.
- CSV ledger export with spreadsheet-formula injection protections.
- Cursor pagination for financial-record listing and bounded database batch reads for report/export processing.

See [backend/README.md](backend/README.md) for local API setup and [docs/DELIVERY_ROADMAP.md](docs/DELIVERY_ROADMAP.md) for acceptance gates.

### Important deployment limitations

These backend capabilities are not the same as a production launch. A production Neon database and Clerk application have not been configured or verified. No production credentials are committed. The repository does not yet provide a completed Next.js user interface, private document storage, document-to-checklist workflow, AI extraction, production observability, or validated backup/restore operations. The current CSV export still constructs the final response in memory; streaming should be considered if measured pilot exports require it.

The API and its PostgreSQL integration tests provide engineering evidence, not proof of live customer use or validated business impact. Do not enter real customer financial or identity data into an unreviewed deployment.

## Product principles

- **Evidence before inference:** distinguish user-entered facts, extracted data, estimates and AI-generated suggestions.
- **No fabricated financials:** never silently fill missing figures or present estimates as actual results.
- **Human review:** extracted fields and AI suggestions must be confirmed before they become saved records.
- **Privacy by design:** private documents, least-privilege access, tenant isolation and auditable sensitive actions.
- **Accessible by default:** mobile-first, low-bandwidth-conscious and usable on common Android devices.
- **Transparent limitations:** readiness guidance is not a credit decision, legal opinion, tax filing or funding guarantee.

## Architecture and security

The current backend uses FastAPI, SQLAlchemy, Alembic and PostgreSQL. Clerk is the selected identity integration, but production tenant configuration remains outstanding. PostgreSQL tests exercise RLS using a non-superuser, non-BYPASSRLS application role.

Financial amounts are stored as integer minor units with an ISO currency code. Repayments are separate events linked to credit sales; corrections and voids preserve the original record and append adjustment history.

- [Product requirements and user journeys](docs/PRODUCT_REQUIREMENTS.md)
- [System architecture](docs/ARCHITECTURE.md)
- [Security, privacy and threat model](docs/SECURITY_AND_PRIVACY.md)
- [Delivery roadmap and acceptance gates](docs/DELIVERY_ROADMAP.md)
- [Development guide](docs/DEVELOPMENT.md)

## Development

- API source: backend/app/
- API tests: backend/tests/
- Local API instructions: [backend/README.md](backend/README.md)
- CI workflow: [BankReady CI](.github/workflows/ci.yml)

The CI workflow checks formatting, linting, unit/API tests, migrations and PostgreSQL RLS integration coverage. A passing CI run does not replace production configuration, security review, user validation or deployment checks.

## Contributing

Contributions should be scoped to an issue or agreed milestone. Do not commit real customer financial records, identity documents, credentials, API keys or production data. Use synthetic fixtures clearly labelled as synthetic for automated tests and demos.

## Disclaimer

BankReady is a business-record organisation and preparation tool. It must not represent itself as a bank, lender, credit bureau, regulated financial adviser, accounting firm or government agency. Financial calculations and readiness outputs must be explainable and traceable to their source records.