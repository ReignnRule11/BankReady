"""Add append-only financial-record corrections and voids.

Revision ID: 0006_financial_adjustments
Revises: 0005_business_onboarding
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_financial_adjustments"
down_revision = "0005_business_onboarding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_financial_records_business_id_id", "financial_records", ["business_id", "id"]
    )
    op.create_table(
        "financial_record_adjustments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("financial_record_id", sa.Uuid(), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=10), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("actor_subject", sa.String(length=255), nullable=False),
        sa.Column("idempotency_key", sa.String(length=100), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("replacement_record_type", sa.String(length=20), nullable=True),
        sa.Column("replacement_amount_minor", sa.BigInteger(), nullable=True),
        sa.Column("replacement_occurred_on", sa.Date(), nullable=True),
        sa.Column("replacement_customer_reference", sa.String(length=120), nullable=True),
        sa.Column("replacement_category", sa.String(length=80), nullable=True),
        sa.Column("replacement_note", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["business_id", "financial_record_id"],
            ["financial_records.business_id", "financial_records.id"],
            name="fk_financial_adjustment_same_business_record",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "financial_record_id",
            "revision_number",
            name="uq_financial_adjustment_revision",
        ),
        sa.UniqueConstraint(
            "business_id",
            "actor_subject",
            "idempotency_key",
            name="uq_financial_adjustment_idempotency",
        ),
        sa.CheckConstraint(
            "action IN ('correct', 'void')", name="financial_adjustment_action_allowed"
        ),
        sa.CheckConstraint("revision_number > 0", name="financial_adjustment_revision_positive"),
        sa.CheckConstraint(
            "(action = 'void' AND replacement_record_type IS NULL "
            "AND replacement_amount_minor IS NULL AND replacement_occurred_on IS NULL) "
            "OR (action = 'correct' AND replacement_record_type IN "
            "('cash_sale', 'credit_sale', 'expense') AND replacement_amount_minor > 0 "
            "AND replacement_occurred_on IS NOT NULL)",
            name="financial_adjustment_snapshot_valid",
        ),
    )
    op.create_index(
        "ix_financial_adjustments_business_record",
        "financial_record_adjustments",
        ["business_id", "financial_record_id", "revision_number"],
    )
    op.execute("ALTER TABLE financial_record_adjustments ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE financial_record_adjustments FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY financial_adjustments_tenant_select
        ON financial_record_adjustments FOR SELECT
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
        CREATE POLICY financial_adjustments_tenant_insert
        ON financial_record_adjustments FOR INSERT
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
    op.execute(
        "DROP POLICY IF EXISTS financial_adjustments_tenant_insert ON financial_record_adjustments"
    )
    op.execute(
        "DROP POLICY IF EXISTS financial_adjustments_tenant_select ON financial_record_adjustments"
    )
    op.execute("ALTER TABLE financial_record_adjustments NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE financial_record_adjustments DISABLE ROW LEVEL SECURITY")
    op.drop_index(
        "ix_financial_adjustments_business_record", table_name="financial_record_adjustments"
    )
    op.drop_table("financial_record_adjustments")
    op.drop_constraint("uq_financial_records_business_id_id", "financial_records", type_="unique")
