# BankReady — Delivery Roadmap

Status: Proposed sequence; dates and owners to be agreed by AFRINOVA AI.

## Phase 0 — Discovery and team alignment
- [ ] Confirm partner brief and submission rules.
- [ ] Recruit an SME finance/accounting domain specialist.
- [ ] Interview 5–8 informal or small-business owners; record consent and anonymised findings.
- [ ] Interview at least one accountant, SME adviser, lender, or business-support organisation.
- [ ] Map actual documents and readiness requirements; distinguish universal from institution-specific requirements.
- [ ] Confirm MVP journey and pilot cohort.

Exit gate: evidence-backed problem definition, agreed target user, prioritised requirements, and no unsupported assumptions about lender criteria.

## Phase 1 — Engineering foundation
- [ ] Agree stack and hosting after cost/security review.
- [x] Add CI for formatting, linting, and unit tests.
- [x] Define environment variable contract and example environment file.
- [x] Add migrations and database schema.
- [x] Implement Clerk authentication and business membership authorisation.
- [x] Add tenant RLS policies and an audit-event foundation.
- [x] Run PostgreSQL RLS isolation tests with separate application/admin roles.
- [ ] Add production observability, backup and restore validation.

Exit gate: CI passes; unauthorised and cross-business access tests pass on PostgreSQL, not only SQLite.

## Phase 2 — Ledger vertical slice
- [x] Create business profile and safe owner provisioning.
- [x] Record cash sales, credit sales and expenses through authenticated API.
- [x] Record customer credit repayments with outstanding-balance validation.
- [x] Build deterministic lifetime financial summary endpoint.
- [x] Add idempotent financial writes and atomic audit metadata.
- [x] Correct/void records with reason and append-only adjustment history.
- [x] Add date-bounded summaries and CSV export; post-merge CI passes.
- [x] Add hand-worked reconciliation fixture for corrections, voids, repayments, period summary and CSV export (SQLite API test).\n- [ ] Add financial-report reconciliation fixtures against PostgreSQL in addition to the existing PostgreSQL RLS integration suite.
- [ ] Manually verify the API-backed workflow on Android.

Exit gate: pilot user completes a representative workflow on Android; calculations reconcile exactly; PostgreSQL tenant isolation and write permissions are verified.

## Phase 3 — Document and readiness workflow
- [ ] Define versioned readiness checklist with domain expert.
- [ ] Add private document metadata and storage.
- [ ] Enforce upload allowlist, size limits, private access, and signed URL expiry.
- [ ] Link evidence to checklist items.
- [ ] Show missing, present, expired, and needs-review states.
- [ ] Generate transparent readiness roadmap.

Exit gate: user understands what evidence is missing and why; no status implies certification.

## Phase 4 — AI-assisted workflow
- [ ] Select provider after privacy, cost, and data-processing review.
- [ ] Implement provider adapter with timeout, rate limit, and fallback.
- [ ] Extract candidate fields from approved document types.
- [ ] Show source and extracted value; require user confirmation.
- [ ] Evaluate extraction quality against a labelled test set.
- [ ] Add plain-language guidance grounded in user records or approved checklist.

Exit gate: AI can fail without blocking core workflows; extraction quality and limitations are documented.

## Phase 5 — Pilot, validation, and demo
- [ ] Run usability tests with consented SMEs.
- [ ] Record baseline and post-use task measurements.
- [ ] Verify calculations and access controls using independent test cases.
- [ ] Fix critical/high issues before demo.
- [ ] Prepare demo data that is clearly synthetic or consented.
- [ ] Prepare walkthrough, architecture diagram, impact evidence, limitations, and future roadmap.
- [ ] Rehearse on a real Android device and weak network.

Exit gate: reproducible demo, documented test evidence, validated user feedback, and honest impact claims.

## Priority policy

P0 work protects correctness, privacy, and the primary user journey. Avoid premature integrations, elaborate dashboards, native mobile apps, payments, and lender APIs until discovery demonstrates they are needed.

## Suggested next issues

1. Configure an isolated PostgreSQL CI service and execute the RLS suite using non-BYPASSRLS runtime credentials.
2. Implement safe business creation and owner membership provisioning.
3. Add correction/void workflows with append-only adjustment history.
4. Verify date-bounded reporting and CSV export in PostgreSQL CI, including correction-date and spreadsheet-formula edge cases.
5. Validate workflows with SMEs and an accounting domain reviewer.

Each issue needs an owner, acceptance criteria, test plan, and linked PR. Merge only after CI and review pass.
