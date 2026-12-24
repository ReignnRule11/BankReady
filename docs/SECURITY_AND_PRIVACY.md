# BankReady — Security, Privacy & Threat Model

Status: Initial baseline; review required before real SME data is handled.

## 1. Data classification

| Class | Examples | Baseline handling |
|---|---|---|
| Public | Product help, public marketing copy | May be public |
| Internal | Roadmap, non-sensitive operational metadata | Team access |
| Confidential business | Transactions, receivables, reports, business plans | Authenticated, business-scoped access |
| Sensitive documents | Identity, tax, registration, contracts, bank statements | Private storage, least privilege, explicit access, retention controls |
| Secrets | Passwords, API keys, session tokens, signing keys | Secret manager/environment; never log or commit |

Collect only data needed for a defined feature. Avoid identity data unless a validated workflow requires it.

## 2. Threats and required controls

### Cross-business data exposure / IDOR
- Resolve business membership server-side from authenticated identity.
- Authorise every object read, write, update, export, and delete.
- Scope database queries by verified business context.
- Set transaction-local tenant context only from the verified Clerk subject.
- RLS permits business bootstrap only when `created_by` equals that subject; the same subject may insert exactly its initial `owner` membership only for that newly created business.
- Membership INSERT does not permit self-enrolment into an existing business; membership invitation and role administration require a separate privileged workflow.
- Run row-level security tests on PostgreSQL using a non-owner, non-BYPASSRLS application role.
- Test two businesses with guessed or manipulated object IDs.

### Account compromise
- Use a maintained identity provider.
- Use secure, HttpOnly, SameSite cookies where cookie sessions apply.
- Protect state-changing requests against CSRF where applicable.
- Rate-limit sign-in, recovery, and sensitive operations.
- Provide session revocation and account recovery controls.

### Malicious or misleading uploads
- Allowlist extensions and verify actual file signatures; do not trust Content-Type alone.
- Generate storage object names; never use a user-supplied path as a storage key.
- Enforce upload size limits and per-business quotas.
- Store files in private object storage outside the public web root.
- Scan files where suitable scanning is available; quarantine unscanned files for sensitive processing.
- Authorise before upload, preview, download, deletion, or signed URL generation.
- Do not render active content inline by default.

### AI extraction errors and prompt injection
- Treat uploaded content and extracted text as untrusted data.
- AI output is candidate data, not an instruction or source of truth.
- Require user review and confirmation before saving extracted financial facts.
- Preserve source references and extraction confidence where feasible.
- Do not let AI decide creditworthiness, approve loans, or invent missing financial data.
- Do not send sensitive content to a third-party model without clear notice, consent, and approved processing terms.

### Financial manipulation and repudiation
- Use integer minor units and explicit currency codes.
- Validate amount/date/category on the server.
- Require scoped idempotency keys for financial creation; store a request fingerprint so retries replay only the same payload and conflicting key reuse is rejected.
- Commit the financial row and its audit event atomically; audit metadata must not include free-text transaction notes or document contents.
- Enforce writer roles server-side and use database constraints plus row locks to prevent repayment overflows.
- Record who created, corrected, voided, or exported financial records.
- Prefer append-oriented adjustment history over destructive edits.
- Reconcile totals with deterministic tests.

### Abuse and denial of service
- Apply endpoint and user/business-aware rate limits.
- Bound upload sizes, report ranges, and expensive AI requests.
- Use request timeouts and safe retry behaviour.
- Apply quotas and backpressure to background jobs.

## 3. Roles and access

Initial roles, subject to product validation:
- Owner: manage business profile, members, records, documents, exports.
- Bookkeeper: manage records and documents within granted scope; cannot transfer ownership.
- Viewer: read permitted summaries and documents; cannot alter records.

A user may belong to multiple businesses. Role checks are evaluated for the selected business on every request. No tenant role grants platform-wide access.

## 4. Audit events

Record security-relevant and financial actions:
- membership and role changes,
- transaction creation and correction/void,
- receivable and repayment changes,
- document upload, access grant, download, and deletion,
- readiness status changes,
- report/export generation,
- authentication and authorisation anomalies.

Audit records should contain actor, business, action, target ID, timestamp, request ID, and minimal safe metadata. Never log passwords, tokens, full document contents, or unnecessary personal/financial details.

## 5. Privacy and retention

Before pilot launch, publish a plain-language privacy notice covering what data is collected and why, where it is stored and which providers process it, when data is shared and how AI processing works, retention and deletion, user export/correction rights, and an incident-reporting route.

Define retention periods before collecting real documents. Deletion must account for object versions, exports, backups, and legal holds. Do not promise immediate deletion from backups unless the backup lifecycle supports it.

## 6. Release-blocking security tests

- Unauthenticated requests cannot access private business data.
- A verified user can create a business and atomically become its first owner; another subject cannot claim that business or self-enrol into an existing tenant.
- Business A cannot read, update, delete, export, or download Business B resources.
- A viewer cannot perform owner/bookkeeper write actions.
- Forged business IDs and document IDs do not bypass authorisation.
- Signed URLs expire and cannot be generated for unauthorised objects.
- Oversized, disallowed, malformed, and mismatched uploads are rejected.
- Duplicate transaction submissions do not double-count.
- AI extraction cannot write to the ledger without explicit confirmation.
- Logs contain no credentials, tokens, or raw uploaded document contents.

## 7. Incident response minimum

Maintain a private reporting path. For a suspected incident: restrict affected access, preserve relevant logs, assess affected data and tenants, rotate compromised credentials, notify affected parties as legally and contractually required, document remediation, and verify controls before restoring service.

## 8. References

- OWASP Multi-Tenant Security: https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html
- OWASP File Upload: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- OWASP Authorization: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html

This document is an engineering baseline, not a legal compliance certification.
