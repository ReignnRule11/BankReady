"""Enable PostgreSQL row-level security for business tenant reads.

Revision ID: 0003_tenant_rls
Revises: 0002_financial_records
"""

from alembic import op

revision = "0003_tenant_rls"
down_revision = "0002_financial_records"
branch_labels = None
depends_on = None

TABLE_POLICIES = {
    "businesses": """
        id IN (
            SELECT business_id FROM business_memberships
            WHERE user_subject = current_setting('app.user_subject', true)
        )
    """,
    "business_memberships": """
        user_subject = current_setting('app.user_subject', true)
    """,
    "financial_records": """
        business_id IN (
            SELECT business_id FROM business_memberships
            WHERE user_subject = current_setting('app.user_subject', true)
        )
    """,
    "credit_repayments": """
        business_id IN (
            SELECT business_id FROM business_memberships
            WHERE user_subject = current_setting('app.user_subject', true)
        )
    """,
}


def upgrade() -> None:
    for table, predicate in TABLE_POLICIES.items():
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        # Read policies are explicit. No INSERT/UPDATE/DELETE policy is added:
        # writes remain denied until audited, role-aware write paths are shipped.
        op.execute(
            f'CREATE POLICY "{table}_tenant_select" ON "{table}" '
            f"FOR SELECT USING ({predicate})"
        )


def downgrade() -> None:
    for table in reversed(tuple(TABLE_POLICIES)):
        op.execute(f'DROP POLICY IF EXISTS "{table}_tenant_select" ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
