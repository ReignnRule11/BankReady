"""Add audited financial write support and idempotency.

Revision ID: 0004_audited_financial_writes
Revises: 0003_tenant_rls
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_audited_financial_writes"
down_revision = "0003_tenant_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("financial_records", sa.Column("created_by", sa.String(length=255)))
    op.add_column("financial_records", sa.Column("idempotency_key", sa.String(length=100)))
    op.add_column("financial_records", sa.Column("request_fingerprint", sa.String(length=64)))
    op.create_unique_constraint(
        "uq_financial_record_idempotency",
        "financial_records",
        ["business_id", "created_by", "idempotency_key"],
    )

    op.add_column("credit_repayments", sa.Column("created_by", sa.String(length=255)))
    op.add_column("credit_repayments", sa.Column("idempotency_key", sa.String(length=100)))
    op.add_column("credit_repayments", sa.Column("request_fingerprint", sa.String(length=64)))
    op.create_unique_constraint(
        "uq_credit_repayment_idempotency",
        "credit_repayments",
        ["business_id", "created_by", "idempotency_key"],
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_subject", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("target_type", sa.String(length=80), nullable=False),
        sa.Column("target_id", sa.String(length=36), nullable=False),
        sa.Column("request_id", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name="fk_audit_events_business_id_businesses",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
    )
    op.create_index(
        "ix_audit_events_business_created", "audit_events", ["business_id", "created_at"]
    )

    # Explicit INSERT policies are scoped to the verified transaction-local
    # subject. UPDATE and DELETE remain unavailable until correction workflows
    # with append-only audit semantics are implemented.
    op.execute(
        """
        CREATE POLICY financial_records_tenant_insert
        ON financial_records FOR INSERT
        WITH CHECK (
            business_id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
            AND created_by = current_setting('app.user_subject', true)
        )
        """
    )
    op.execute(
        """
        CREATE POLICY credit_repayments_tenant_insert
        ON credit_repayments FOR INSERT
        WITH CHECK (
            business_id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
            AND created_by = current_setting('app.user_subject', true)
        )
        """
    )
    op.execute("ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_events FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY audit_events_tenant_select ON audit_events FOR SELECT
        USING (
            business_id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
        )
        """
    )
    op.execute(
        """
        CREATE POLICY audit_events_tenant_insert ON audit_events FOR INSERT
        WITH CHECK (
            business_id IN (
                SELECT business_id FROM business_memberships
                WHERE user_subject = current_setting('app.user_subject', true)
            )
            AND actor_subject = current_setting('app.user_subject', true)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_events_tenant_insert ON audit_events")
    op.execute("DROP POLICY IF EXISTS audit_events_tenant_select ON audit_events")
    op.execute("ALTER TABLE audit_events NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE audit_events DISABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS credit_repayments_tenant_insert ON credit_repayments")
    op.execute("DROP POLICY IF EXISTS financial_records_tenant_insert ON financial_records")
    op.drop_index("ix_audit_events_business_created", table_name="audit_events")
    op.drop_table("audit_events")

    op.drop_constraint(
        "uq_credit_repayment_idempotency", "credit_repayments", type_="unique"
    )
    op.drop_column("credit_repayments", "request_fingerprint")
    op.drop_column("credit_repayments", "idempotency_key")
    op.drop_column("credit_repayments", "created_by")

    op.drop_constraint("uq_financial_record_idempotency", "financial_records", type_="unique")
    op.drop_column("financial_records", "request_fingerprint")
    op.drop_column("financial_records", "idempotency_key")
    op.drop_column("financial_records", "created_by")
