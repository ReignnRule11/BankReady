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
- [x] Implement Clerk token verification and business membership authorisation (production Clerk configuration remains outstanding).
- [x] Add tenant RLS policies and an audit-event foundation.
- [x] Run PostgreSQL RLS isolation tests with separate application/admin roles.
- [ ] Add production observability, backup and restore validation.

Exit gate: CI passes; unauthorised and cross-business access tests pass on PostgreSQL, not only SQLite; production configuration is independently reviewed.

## Phase 2 — Ledger vertical slice
- [x] Create business profile and safe owner provisioning.
- [x] Record cash sales, credit sales and expenses through authenticated API.
- [x] Record customer credit repayments with outstanding-balance validation.
- [x] Build deterministic lifetime financial summary endpoint.
- [x] Add idempotent financial writes and atomic audit metadata.
- [x] Correct/void records with reason and append-only adjustment history.
- [x] Add date-bounded summaries and CSV export; post-merge CI passes.
- [x] Add hand-worked reconciliation fixture for corrections, voids, repayments, period summary and CSV export (SQLite API test).
- [x] Add PostgreSQL API-level reconciliation coverage using the restricted runtime role; post-merge CI passes.
- [ ] Verify cursor pagination and bounded history processing with the merged change's post-merge CI run.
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

1. Complete post-merge CI verification for bounded history processing, then manually verify the authenticated ledger workflow on Android.
2. Conduct SME and accounting-domain discovery before defining readiness checklist requirements.
3. Implement private document storage and evidence metadata only after the storage provider, access model, retention and upload threat controls are reviewed.
4. Add streaming CSV response generation if measured pilot-scale exports demonstrate response-buffer memory pressure.

Each issue needs an owner, acceptance criteria, test plan, and linked PR. Merge only after CI and review pass.