# BankReady infrastructure decision

Status: Proposed; verify current provider pricing, regional availability, data-processing terms and operational requirements before production adoption.

## Direction
- Managed PostgreSQL: Neon.
- Identity provider: Clerk.
- API: existing FastAPI service.
- Frontend: planned Next.js/TypeScript client.
- BankReady business membership and roles remain in BankReady PostgreSQL tables.

This avoids consuming another Supabase project slot. It does not remove vendor dependencies or guarantee free tiers are sufficient for production.

## Authentication contract
The API accepts Clerk session JWTs signed with RS256. It validates the signature, issuer, expiry, issued-at time and subject. If Clerk's azp claim is present, it must match CLERK_AUTHORIZED_PARTIES.

Required server environment:
- DATABASE_URL: Neon PostgreSQL connection URL.
- CLERK_JWT_KEY: PEM public signing key from Clerk, not the secret API key.
- CLERK_ISSUER: exact issuer for the Clerk instance.
- CLERK_AUTHORIZED_PARTIES: comma-separated trusted frontend origins.

Never commit these values. Never expose CLERK_SECRET_KEY or database credentials to the frontend.

## Authorization boundary
A verified Clerk subject identifies the user; it does not grant access to a BankReady business. Business access must be checked against current BusinessMembership records on every private request. Do not trust Clerk organization claims or client-supplied user IDs as substitutes for BankReady membership.

## Release gates
- PostgreSQL integration tests, including cross-tenant isolation.
- PostgreSQL RLS with transaction-safe tenant context.
- Append-oriented audit events and private object storage.
- Verified Neon backup/restore and retention procedures.
- Confirm actual provider pricing and data-processing terms before pilot launch.

PR #6 remains unchanged and open as a separate Supabase-specific proposal. Do not merge both identity-provider implementations.