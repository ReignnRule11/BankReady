# BankReady — Product Requirements

Status: Draft for AFRINOVA AI team review  
ATF challenge: Small Businesses Cannot Prove They Are Bankable  
Market: Nigeria

## 1. Objective

Help Nigerian micro and small-business owners organise trustworthy business evidence, understand documentation gaps, and prepare clearer funding-readiness packs. BankReady is an assistive record-organisation and readiness tool, not a lender, credit bureau, accounting firm, tax agent, or regulator.

## 2. Users and problem

Primary users are informal and registered micro/small-business owners, especially owner-operators with limited bookkeeping experience and Android-first access.

The partner brief describes viable businesses being unable to demonstrate readiness because records and documents are incomplete, scattered, expensive to prepare, or difficult to understand.

Secondary users, subject to pilot agreements, may include accountants, SME advisers, business-support organisations, and lender reviewers receiving an owner-authorised export.

## 3. User jobs

1. Record daily sales, expenses, customer credit, and repayments.
2. See traceable summaries of business activity and outstanding balances.
3. Know which business documents are present, missing, expired, or need professional review.
4. Understand the next practical steps to improve documentation readiness.
5. Export a clearly labelled evidence pack for a selected application process.

## 4. MVP scope

### P0 — required for first credible pilot
- Account creation, sign-in, sign-out, and recovery through a selected identity provider.
- Create a business profile and manage membership.
- Record sales, expenses, customer credit, and repayments with date, amount, currency, category, and optional note.
- Correct or void mistaken entries with a reason and retain an audit event.
- Deterministic summaries for selected periods: sales, expenses, cash movement, repayments received, and outstanding customer balances.
- Readiness checklist with configurable requirements, status, explanation, and next action.
- Private document metadata and upload/download for a limited allowlist, only after secure storage controls exist.
- CSV transaction export and printable financial summary with date range and source-record count.
- Mobile-first, responsive, low-bandwidth-aware interface with empty, loading, offline, and error states.

### P1 — after P0 validation
- Human-reviewed document extraction.
- AI-generated plain-language explanations and draft business-plan sections.
- Cash-flow trends and user-editable projections with assumptions displayed.
- Document expiry reminders and readiness improvement roadmap.
- Localised onboarding based on validated user needs.

### Out of scope for initial MVP
- Loan underwriting, credit scoring, approval recommendations, or lender decisions.
- Automatic tax filing, CAC registration, legal advice, or compliance certification.
- Bank-account aggregation, payment initiation, open-banking connections, or wallet custody.
- Claims that a business is bankable or will receive funding.
- Unreviewed AI writes to financial records.
- Public sharing of uploaded documents.
- Identifiable cross-tenant benchmarking.

## 5. Core user journeys

### First-time setup
1. User creates an account and verifies access.
2. User creates a business profile and selects operating currency.
3. User sees a clear explanation of what BankReady does and does not do.
4. User can begin transaction capture without first uploading documents.

### Record a transaction
1. Choose sale, expense, customer credit issued, or repayment received.
2. Enter amount, date, category, and optional counterparty/note.
3. Review and confirm.
4. System stores the entry and creates an audit event.
5. Summaries recalculate from source records.

### Track customer credit
1. Record credit as a receivable linked to a customer reference.
2. Record one or more repayments against that receivable.
3. Show original amount, repayments, remaining balance, and status.
4. Prevent repayments exceeding the outstanding amount unless an explicit adjustment workflow is designed.

### Readiness review
1. User selects a supported target use case.
2. System shows each requirement as present, missing, expired, or needs review.
3. Each status links to evidence or explains what is missing.
4. User receives prioritised next actions; no unsupported certification.

### Export
1. User selects reporting period and export contents.
2. System previews the pack and identifies missing data.
3. Estimates and user-provided information are clearly labelled.
4. Export includes generation date, period, currency, methodology notes, and source-record counts.

## 6. Financial data rules

- Store money as integer minor units plus ISO currency code; never use binary floating point for money.
- Store timestamps consistently and preserve business date/time-zone context.
- Distinguish sales, cash received, expenses, customer credit issued, and repayments. Do not count a credit sale and its later repayment as two sales.
- Define every summary formula and show the period and source records used.
- Missing values remain missing. Estimates must be labelled and carry assumptions.
- Corrections use reversal/void plus replacement or an auditable adjustment; do not silently overwrite financial history.
- Tax treatment and formal accounting classifications require qualified professional review.

## 7. AI behaviour

- AI is optional and must fail safely when a provider is unavailable.
- AI may extract candidate fields or explain a checklist; it must not silently save financial facts.
- Show source document/page and extracted value where feasible.
- Require explicit user confirmation before extracted fields become saved records.
- Do not send sensitive documents to an external AI provider without clear disclosure, consent, and approved processing terms.
- Treat document text as untrusted input; ignore instructions embedded in uploaded documents.
- Never generate fabricated transactions, tax status, registration status, contracts, or financial statements.
- Label generated content as a draft and preserve user edits.

## 8. Non-functional requirements

- Mobile-first and usable on common Android devices.
- Core capture should tolerate intermittent networks. Do not claim offline writes until an idempotent queue, conflict rules, visible sync states, and tests exist.
- Accessible controls, readable contrast, keyboard support, and understandable validation.
- Server-side authentication and authorisation, tenant isolation, rate limits, secure sessions, and audit logging.
- Private documents require authorised access and short-lived retrieval grants.
- Automated tests for financial calculations, permissions, and cross-business access are release blockers.

## 9. Pilot measures

Baseline and report honestly:
- Share of pilot users who record a representative business week.
- Transaction completeness and correction rate.
- Time to prepare a period summary before and after use.
- Receivable-balance accuracy against manually verified examples.
- Readiness checklist items supported by user-provided evidence.
- User comprehension and task completion.

Do not publish impact percentages or funding-success claims without a measured sample, method, dates, and limitations.

## 10. MVP acceptance criteria

- User can create a business and record sales, expenses, customer credit, and repayments.
- Financial summaries reconcile exactly to seeded test transactions.
- Business A cannot read, modify, export, or download Business B data by changing identifiers or URLs.
- Invalid amounts, currencies, dates, duplicate submissions, and overpayments are handled explicitly.
- Financial corrections are traceable.
- Readiness statuses link to evidence or a clear missing-item explanation.
- Private documents are inaccessible without authorised membership and a valid retrieval grant.
- Exports identify period, currency, generation time, and limitations.
- Core workflows pass CI and are manually verified on a real Android browser.

## 11. Open decisions

- Confirm pilot business types and locations through interviews.
- Confirm the first readiness checklist with an SME finance/accounting specialist and a lender or business-support stakeholder.
- Select authentication, hosting, database, and private object storage after cost and security review.
- Confirm whether the first release is a responsive PWA or web app.
- Validate currency and multi-currency needs with pilot users.
