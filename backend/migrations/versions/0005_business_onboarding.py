"""Allow authenticated users to create a business and bootstrap its owner membership.

Revision ID: 0005_business_onboarding
Revises: 0004_audited_financial_writes
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_business_onboarding"
down_revision = "0004_audited_financial_writes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("businesses", sa.Column("created_by", sa.String(length=255), nullable=True))
    op.execute("DROP POLICY businesses_tenant_select ON businesses")
    op.execute(
        """
        CREATE POLICY businesses_tenant_select ON businesses FOR SELECT
        USING (
            created_by = current_setting('app.user_subject', true)
            OR id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
        )
        """
    )
    op.execute(
        """
        CREATE POLICY businesses_tenant_insert ON businesses FOR INSERT
        WITH CHECK (
            created_by IS NOT NULL
            AND created_by = current_setting('app.user_subject', true)
        )
        """
    )
    op.execute(
        """
        CREATE POLICY business_memberships_owner_bootstrap
        ON business_memberships FOR INSERT
        WITH CHECK (
            user_subject = current_setting('app.user_subject', true)
            AND role = 'owner'
            AND EXISTS (
                SELECT 1 FROM businesses
                WHERE businesses.id = business_memberships.business_id
                  AND businesses.created_by = current_setting('app.user_subject', true)
            )
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS business_memberships_owner_bootstrap ON business_memberships")
    op.execute("DROP POLICY IF EXISTS businesses_tenant_insert ON businesses")
    op.execute("DROP POLICY businesses_tenant_select ON businesses")
    op.execute(
        """
        CREATE POLICY businesses_tenant_select ON businesses FOR SELECT
        USING (
            id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
        )
        """
    )
    op.drop_column("businesses", "created_by")
