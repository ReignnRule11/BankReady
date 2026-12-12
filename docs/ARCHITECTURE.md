# Architecture — BankReady

**Status:** Proposed; subject to team and implementation review.

## 1. Design goals

- A usable mobile-first experience for Nigerian SMEs.
- Correct, reproducible financial calculations.
- Strict separation of each business workspace's data.
- Human confirmation for document extraction and AI suggestions.
- Deployable in small increments with modest infrastructure costs.

## 2. Proposed system shape

```text
Mobile / Desktop Browser
        |
        v
Next.js Web App (TypeScript)
        |
        | authenticated HTTPS API
        v
FastAPI Service (Python)
        |
        +---- PostgreSQL
        |
        +---- Private Object Storage (documents)
        |
        +---- Optional AI Provider Adapter
```

The web app owns presentation and client-side interaction. The API is the authority for authentication, authorisation, validation, business rules and financial calculations. PostgreSQL is the system of record. Documents are stored privately; database rows hold metadata and opaque storage keys, not public URLs.

## 3. Suggested modules

### Web application
- Authentication and business workspace selection.
- Dashboard and transaction capture.
- Customer credit ledger.
- Financial summaries.
- Document checklist and private vault.
- Readiness roadmap.
- Account, consent and privacy controls.

### API
- Identity and workspace membership.
- Business profile.
- Transactions and ledger.
- Customers and credit/repayment records.
- Reporting and deterministic calculations.
- Documents and extraction review.
- Readiness rules and evidence mapping.
- Audit events.

### Data layer
- PostgreSQL with migrations.
- Explicit tenant/workspace foreign keys.
- Database constraints for valid amounts, currencies and relationships.
- Indexes based on actual query patterns.
- Row-level security may be added as defence in depth; application authorisation remains mandatory.

## 4. Financial correctness

- Store monetary values using fixed precision (for example PostgreSQL NUMERIC) or integer minor units with explicit currency rules.
- Never use JavaScript or Python binary floating-point for authoritative money calculations.
- Define rounding rules and currency precision explicitly.
- Derive balances from immutable or auditable ledger entries.
- Every report must include period, currency, formula definitions and missing-data caveats.
- Do not label revenue as profit or cash balance as available funding.

## 5. AI boundary

AI is an assistive component, not the source of truth.

- Use provider adapters so the core product can operate without an AI provider.
- Treat uploaded files and extracted text as untrusted input.
- Extracted fields require confidence metadata and human confirmation.
- Never let model output directly execute SQL, change permissions, submit applications or overwrite confirmed financial records.
- Log model/provider version and user confirmation decisions where appropriate, without retaining unnecessary sensitive prompt content.
- Provide deterministic fallback workflows when AI is unavailable.

## 6. API conventions

- Version external API routes (for example `/api/v1`).
- Validate all request and response schemas.
- Use consistent error envelopes and request IDs.
- Enforce pagination and sensible upload limits.
- Apply idempotency to retry-prone financial write operations.
- Use UTC timestamps in storage and display localised dates in the client.

## 7. Deployment shape

Initial environments: local development, test/CI and production. Keep credentials separate. Prefer managed PostgreSQL and private object storage with documented backup and restore procedures. Free-tier services may be used for a pilot only after checking limits, data residency, availability and retention terms.

## 8. Architecture decisions still required

- Authentication provider and session strategy.
- Monorepo layout and package manager.
- Hosting provider for web and API.
- PostgreSQL provider and migration tool.
- Private document storage provider.
- Offline data scope and conflict-resolution strategy.
- AI provider, data-processing terms and retention settings.
