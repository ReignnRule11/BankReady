# Security, Privacy and Data Handling

**Status:** Minimum design requirements; not a completed security certification.

## 1. Data classification

Treat the following as sensitive business data:
- Owner and staff identity/contact information.
- Business registration and tax documents.
- Sales, expenses, customer names, credit balances and repayments.
- Bank or payment evidence uploaded by users.
- AI extraction results and generated financial reports.

Collect only data required for a clearly explained product purpose.

## 2. Access control

- Every request must authenticate the actor and authorise the requested action against the relevant business workspace.
- Never trust a workspace ID supplied by the browser without checking membership.
- Apply tenant scoping in service/repository queries and test cross-tenant access explicitly.
- Use least-privilege roles. Define owner, administrator, staff and read-only access only when actual workflows require them.
- Sensitive actions (document access, exports, membership changes, financial record adjustments) should create audit events.

## 3. Document security

- Private buckets/containers only; no public document URLs.
- Authorise every upload, preview and download.
- Use short-lived signed access where supported.
- Validate file size, extension and detected media type; do not trust browser MIME headers.
- Generate opaque object keys; do not use user-provided filenames as storage paths.
- Scan files where a suitable service is available.
- Keep document metadata separate from extracted content and confirmed business records.
- Define retention and deletion behaviour before production launch.

## 4. Application security

- Store secrets only in deployment secret managers or local ignored environment files.
- Use TLS for network traffic.
- Apply CSRF protections where cookie-based sessions require them.
- Rate-limit authentication, uploads, exports and AI endpoints.
- Validate inputs on the server and use parameterised database access.
- Avoid logging credentials, full documents, bank details or unnecessary personal data.
- Keep dependencies patched and run automated dependency/security checks.
- Use secure headers and restrictive CORS configuration.

## 5. AI and prompt-injection controls

- Treat all uploaded documents, OCR text and retrieved content as untrusted data.
- Do not follow instructions embedded in uploaded documents.
- Restrict model output to typed, validated suggestions.
- Require explicit user confirmation before extracted values enter the business ledger or readiness record.
- Never expose one tenant's content to another tenant through prompts, retrieval or logs.
- Do not send sensitive data to an AI provider until the provider's retention, training, location and processing terms have been reviewed and disclosed.

## 6. Financial integrity

- Preserve a history of material financial changes.
- Use idempotency keys for retryable transaction creation.
- Validate currency and decimal precision.
- Reconcile derived balances against ledger entries.
- Make report provenance inspectable.
- Mark incomplete or estimated data clearly.

## 7. Incident readiness

Before production:
- Document how to report a suspected incident.
- Identify who can revoke sessions and storage access.
- Maintain backups and test restoration.
- Define data retention, deletion and breach-response procedures.
- Review applicable Nigerian data-protection obligations with qualified counsel.

## 8. Release gate

Do not launch with real customer records until authentication, tenant isolation, private document access, backup/restore, audit logging and incident-response ownership have been tested.
