# BankReady

**BankReady** is a proposed AI-assisted business management and financial-readiness platform for Nigerian micro, small and informal businesses.

Built by **AFRINOVA AI** for the African Technology Forum (ATF) AI Challenge Cohort 2.

> Organise business records. Understand financial position. Prepare credible evidence for funding opportunities.

## Challenge

Nigerian small businesses can struggle to demonstrate that they are ready for loans, grants, investment and commercial opportunities because essential records and documents are incomplete, scattered or difficult to prepare. Daily sales, expenses, customer debts and repayments may be kept in notebooks or memory, while registration, tax, financial statements, projections and business plans may be missing.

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

## Proposed technology direction

The initial architecture is expected to use a TypeScript/Next.js web application, a Python/FastAPI service and PostgreSQL. Final implementation choices will be documented and validated before feature work. External AI, identity, storage and payment services must be optional integrations with safe failure paths.

## Repository status

This repository has just been created. No application functionality is claimed as implemented yet. The first engineering milestone is to agree the requirements, threat model, data model and test strategy before building the vertical slice.

## Planned delivery sequence

- [ ] Product requirements and user journeys
- [ ] Architecture, data classification and threat model
- [ ] SME discovery and validation plan
- [ ] Development environment and CI checks
- [ ] Authentication, organisation isolation and audit trail
- [ ] Transaction capture and debt tracking
- [ ] Financial summaries with deterministic calculations
- [ ] Document vault and readiness checklist
- [ ] AI-assisted extraction with human confirmation
- [ ] Reports, pilot validation and demo readiness

## Contributing

Contributions should be scoped to an issue or agreed milestone. Do not commit real customer financial records, identity documents, credentials, API keys or production data. Use synthetic fixtures clearly labelled as synthetic for automated tests and demos.

## Disclaimer

BankReady is a planning and record-organisation tool. It must not represent itself as a bank, lender, credit bureau, regulated financial adviser, accounting firm or government agency. Financial calculations and readiness outputs must be explainable and traceable to their source records.
