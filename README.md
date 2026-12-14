# BankReady

**BankReady** is a proposed AI-assisted business management and financial-readiness platform for Nigerian micro, small and informal businesses.

Built by **AFRINOVA AI** for the African Technology Forum (ATF) AI Challenge Cohort 2.

> Organise business records. Understand financial position. Prepare credible evidence for funding opportunities.

## Challenge

Nigerian small businesses can struggle to demonstrate readiness for loans, grants, investment and commercial opportunities because essential records and documents are incomplete, scattered or difficult to prepare. Daily sales, expenses, customer debts and repayments may be kept in notebooks or memory, while registration, tax, financial statements, projections and business plans may be missing.

BankReady is intended to help owners organise evidence and understand what needs attention. It does **not** guarantee funding, certify compliance, or replace qualified accountants, lawyers, tax professionals or lenders.

## Product direction

1. Capture daily sales, expenses, customer credit and repayments.
2. Produce traceable summaries of revenue, costs, cash movement and outstanding balances.
3. Organise business documents and show missing or expired items.
4. Provide an explainable readiness checklist based on configurable requirements.
5. Help prepare evidence-backed reports and funding application packs.
6. Use AI to assist with document extraction and explanations, with user review before saved changes.

## Product principles

- **Evidence before inference:** distinguish user-entered facts, extracted data, estimates and AI-generated suggestions.
- **No fabricated financials:** never silently fill missing figures or present estimates as actual results.
- **Human review:** users confirm extracted documents and AI suggestions.
- **Privacy by design:** private documents, least-privilege access, tenant isolation and auditable sensitive actions.
- **Accessible by default:** mobile-first, low-bandwidth-conscious and usable on common Android devices.
- **Transparent limitations:** readiness guidance is not a credit decision, legal opinion, tax filing or funding guarantee.

## Project documentation

- [Product requirements and user journeys](docs/PRODUCT_REQUIREMENTS.md)
- [Proposed system architecture](docs/ARCHITECTURE.md)
- [Security, privacy and threat model](docs/SECURITY_AND_PRIVACY.md)
- [Delivery roadmap and acceptance gates](docs/DELIVERY_ROADMAP.md)

## Repository status

The repository now contains a FastAPI service, SQLAlchemy business and membership models, financial-record and credit-repayment models with Alembic migrations, CI checks, tested business-membership authorization primitives, and a protected Supabase Auth identity-verification endpoint. These are foundational backend slices, not a complete usable application. No BankReady Supabase project is configured, business authorization is not yet wired to private data routes, and no private business-data endpoint is exposed. The proposed Next.js/TypeScript client and PostgreSQL deployment remain subject to team review and cost/security validation.

## Delivery sequence

1. SME discovery and validation.
2. Development environment, CI, database schema and migrations.
3. Verified identity integration, business membership enforcement and audit trail.
4. Transaction capture, receivables and deterministic financial summaries.
5. Private documents and readiness checklist.
6. AI-assisted extraction with human confirmation.
7. Pilot validation and demo readiness.

## Contributing

Contributions should be scoped to an issue or agreed milestone. Do not commit real customer financial records, identity documents, credentials, API keys or production data. Use synthetic fixtures clearly labelled as synthetic for automated tests and demos.

## Disclaimer

BankReady is a planning and record-organisation tool. It must not represent itself as a bank, lender, credit bureau, regulated financial adviser, accounting firm or government agency. Financial calculations and readiness outputs must be explainable and traceable to their source records.

## Engineering foundation

- API source: `backend/app/`
- API tests: `backend/tests/`
- Local API instructions: [backend/README.md](backend/README.md)
- CI workflow: [BankReady CI](.github/workflows/ci.yml)
- Contributor workflow: [Development guide](docs/DEVELOPMENT.md)

The API exposes `GET /healthz` and protected `GET /auth/me`. Supabase Auth access tokens are verified server-side against asymmetric JWKS keys. The business authorization helper is not yet wired to private data routes. The health endpoint confirms process responsiveness only; it does not indicate database readiness.

Run the backend locally using the instructions in [backend/README.md](backend/README.md).
