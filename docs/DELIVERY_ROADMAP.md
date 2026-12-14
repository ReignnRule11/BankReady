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
- [ ] Add CI for formatting, linting, type checks, unit tests, dependency/security checks.
- [ ] Define environment variable contract and example environment file.
- [x] Add database models and migrations for businesses, memberships, financial records and repayments.
- [x] Add tested business-membership authorization primitive; it accepts only a trusted identity subject.
- [x] Select Supabase Auth and implement server-side asymmetric JWT verification (ES256/RS256), issuer/audience/expiry/subject checks, and protected identity endpoint.
- [ ] Configure a dedicated BankReady Supabase project and validate the live signing-key configuration.
- [ ] Wire business-role authorization into private API dependencies and routes.
- [ ] Add PostgreSQL row-level security and integration tests for cross-tenant isolation.
- [ ] Add append-oriented audit-event model and tests.
- [ ] Add observability and error handling.

Exit gate: CI passes; unauthorised and cross-business access tests pass against the production database engine and authenticated API.

## Phase 2 — Ledger vertical slice
- [ ] Create business profile.
- [ ] Record sale and expense.
- [ ] Record customer credit and repayments.
- [ ] Enforce repayment currency and outstanding-balance rules transactionally.
- [ ] Correct/void records with reason and audit history.
- [ ] Build deterministic daily and period summaries.
- [ ] Add CSV export.
- [ ] Verify calculations against hand-worked fixtures.

Exit gate: pilot user completes a representative workflow on Android; calculations reconcile exactly.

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

Each issue needs an owner, acceptance criteria, test plan, and linked PR. Merge only after CI and review pass.
