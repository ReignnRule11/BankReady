# BankReady — Proposed System Architecture

Status: Architecture proposal; implementation choices remain subject to team review.

## 1. Goals

- Deliver a reliable Android-first product with a small operational footprint.
- Keep financial calculations deterministic and auditable.
- Enforce business/tenant isolation at every data access boundary.
- Keep AI and external providers optional.
- Avoid premature microservices.

## 2. Proposed logical components

A modular monolith is recommended for the MVP.

- Web/PWA client: responsive interface, form validation, accessible feedback, optional offline draft queue.
- API service: identity integration, business membership checks, transaction workflows, reporting, document metadata, audit events.
- Relational database: PostgreSQL source of truth for users, businesses, memberships, transactions, receivables, documents, readiness items, and audit events.
- Private object storage: encrypted private bucket/container for uploaded documents; never public by default.
- AI adapter: isolated interface for optional document extraction and language assistance. Core domain workflows must work without it.
- Background worker later: document scanning/extraction and report generation with tenant-bound jobs and idempotency.

Potential stack direction: Next.js + TypeScript client; FastAPI + Python API; PostgreSQL persistence. This is a proposal, not a claim that services are deployed or configured.

## 3. Trust boundaries and request flow

1. Client authenticates with the identity provider.
2. API validates the session/token and resolves user identity.
3. API loads current business membership and role from trusted server-side data.
4. Every business-scoped operation authorises the action against that membership.
5. Database queries include verified business scope; row-level security may provide defence in depth.
6. Document operations authorise the exact document and business before issuing a short-lived signed URL or proxying the file.
7. Audit events record actor, business, action, target, timestamp, and safe metadata without secrets or unnecessary document contents.

A client-supplied business_id is a requested context, never proof of membership.

## 4. Suggested module boundaries

- Identity and access: users, sessions, business membership, roles.
- Business profile: business details and settings.
- Ledger: transactions, categories, receivables, repayments, adjustments.
- Reporting: deterministic period summaries and export snapshots.
- Documents: metadata, private object references, upload/download authorisation.
- Readiness: versioned requirement templates, checklist items, evidence links.
- AI assistance: provider adapters, extraction jobs, human confirmation.
- Audit: append-oriented security and financial change history.

Keep modules in one deployable API until scale or team ownership justifies splitting them.

## 5. Domain invariants

- Money is integer minor units plus currency; arithmetic is decimal-safe.
- A transaction belongs to exactly one business.
- A receivable belongs to one business and customer reference; repayments cannot exceed outstanding balance without explicit adjustment policy.
- A document belongs to one business and has private storage metadata.
- A readiness item references a versioned requirement and optional evidence; status is not certification.
- Financial corrections are traceable; no silent destructive update.
- AI output is a proposal until a user confirms it.
- Every tenant-owned read, write, export, and download is scoped to verified membership.

## 6. Environments

- Local development: synthetic fixtures only.
- CI: isolated test database; no production secrets.
- Preview/staging: synthetic or explicitly consented pilot data with restricted access.
- Production: private secrets, backups, monitoring, retention policy, and restricted operator access.

Secrets must never be committed. Document required variable names in an example environment file with placeholders only.

## 7. Reliability and low-connectivity behaviour

Prioritise fast pages, small payloads, explicit retry, and graceful errors. Do not promise offline ledger writes until the client queue has:
- stable client-generated idempotency keys,
- conflict rules for edits and duplicate submissions,
- visible pending/synced/failed states,
- server-side deduplication,
- tests for interrupted sync and multiple devices.

A read-only cached dashboard can be considered separately with clear stale-data labels.

## 8. Observability

Capture structured logs with request ID, actor ID, business scope, operation, status, and latency. Avoid logging financial details, uploaded document contents, credentials, tokens, or full personal data. Monitor failed authorisation, upload errors, background job failures, and calculation exceptions.

## 9. Architecture decision records

Create an ADR before material decisions about authentication/session model, PostgreSQL hosting and row-level security, private object storage and signed URL policy, AI provider and consent, offline sync/conflict resolution, deployment, and backup/restore.

## 10. Security references

- OWASP Multi-Tenant Security: https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html
- OWASP File Upload: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP Authorization: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
