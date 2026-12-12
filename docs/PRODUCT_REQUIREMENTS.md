# Product Requirements — BankReady

**Status:** Draft for team review  
**Product team:** AFRINOVA AI  
**Challenge direction:** Small Businesses Cannot Prove They Are Bankable

## 1. Problem

Many Nigerian small businesses cannot readily demonstrate financial and operational readiness to lenders, investors and buyers. Records may be incomplete or scattered; owners may not know which documents are missing or what to do first; obtaining support from multiple professionals can be costly and confusing.

## 2. Target users

### Primary
- Informal traders and micro/small-business owners who need a simple way to capture business activity.
- Formalising SMEs that need to organise records and supporting documents.

### Secondary
- Accountants and SME business advisers helping owners organise records.
- Business-support organisations supporting SME readiness.
- Lenders or programme reviewers, only where a formal pilot relationship and permission exist.

## 3. Jobs to be done

- When I make a sale or pay a business expense, I want to record it quickly so I can understand where my money goes.
- When a customer buys on credit or repays, I want the balance updated so I know what is outstanding.
- When I need a financial summary, I want it calculated from my recorded transactions with a clear period and explanation.
- When I prepare for funding, I want to see which documents and records are missing and what action to take next.
- When I upload a document, I want extracted details shown for my review before they become trusted records.

## 4. MVP scope

### P0 — required for first usable pilot
1. Business profile and owner-controlled workspace.
2. Transaction capture for sales and expenses.
3. Customer credit ledger and repayment recording.
4. Deterministic summaries for selected date ranges.
5. Document checklist with status, source and last-reviewed date.
6. Readiness assessment that explains every requirement and its evidence status.
7. Exportable summary with a clear reporting period and data limitations.

### P1 — after P0 validation
1. Private document upload and retrieval.
2. AI-assisted document classification and field extraction.
3. User confirmation/editing of extracted fields.
4. Financial statement and cash-flow report templates.
5. Action plan for incomplete requirements.
6. Low-connectivity resilience and safe retry/sync behaviour.

### Explicitly out of scope for the initial MVP
- Loan underwriting, credit scoring or approval recommendations.
- Automated tax filing or legal incorporation services.
- Direct access to bank accounts without a reviewed integration and explicit consent.
- Autonomous submission of applications to lenders.
- Claims that a business is legally compliant or guaranteed to obtain funding.

## 5. Functional requirements

- Every transaction records amount, currency, transaction date, category, type, creator and optional note.
- Amounts use decimal-safe storage and explicit currency; do not use binary floating-point for money.
- Edits and deletions of financial records are auditable. Prefer reversal/void events over destructive deletion once records are relied upon in reports.
- Customer balances are derived from credit sales and repayments, not manually overwritten totals.
- Reports show date range, currency, calculation definitions and data completeness warnings.
- Document status distinguishes missing, uploaded, needs review, verified by user and expired where applicable. User verification is not professional certification.
- AI extraction is a suggestion until confirmed by an authorised user.
- All business data access is scoped to the authenticated user's authorised business workspace.

## 6. Non-functional requirements

- Mobile-first responsive interface.
- Low-bandwidth-conscious pages and graceful empty/error states.
- Accessible labels, keyboard navigation and readable contrast.
- Secure authentication and server-side authorisation.
- Tenant isolation enforced in the data layer, not only in UI filters.
- Backups, recovery and retention policies documented before production use.
- Automated tests for financial calculations, access control and critical workflows.
- No secrets or real personal/financial data in source control.

## 7. Success measures

Baseline and target values must be set after discovery; do not invent impact claims.

- Share of business transactions captured during the pilot period.
- Reconciliation error rate for recorded sales, expenses and balances.
- Time taken to produce a period financial summary.
- Completion rate for the document checklist.
- Number and type of readiness gaps owners can correctly identify.
- Task completion and usability feedback from participating owners.

## 8. Open questions for discovery

- Which SME segment and business type should the first pilot serve?
- What languages and literacy needs must the first release support?
- Which records do owners already maintain, and in what formats?
- What documents do target lenders or programmes actually request?
- How do owners distinguish personal and business cash?
- What connectivity, device and data-cost constraints occur during daily use?
- Which local accounting or compliance professionals can review the guidance?

## 9. Acceptance standard

A feature is not complete merely because its screen exists. It must have validated user flows, server-side permission checks, meaningful error handling, tests for critical rules, and documentation of known limitations.
