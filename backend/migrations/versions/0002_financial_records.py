"""Add financial records and linked credit repayments.

Revision ID: 0002_financial_records
Revises: 0001_initial
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_financial_records"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "financial_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("record_type", sa.String(length=20), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("customer_reference", sa.String(length=120), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "record_type IN ('cash_sale', 'credit_sale', 'expense')",
            name="ck_financial_records_financial_record_type_allowed",
        ),
        sa.CheckConstraint(
            "amount_minor > 0", name="ck_financial_records_financial_record_amount_positive"
        ),
        sa.CheckConstraint(
            "length(currency_code) = 3",
            name="ck_financial_records_financial_record_currency_code_length",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"],
            ["businesses.id"],
            name="fk_financial_records_business_id_businesses",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_financial_records"),
        sa.UniqueConstraint(
            "business_id",
            "id",
            "record_type",
            "currency_code",
            name="uq_financial_records_repayment_reference",
        ),
    )
    op.create_index("ix_financial_records_business_id", "financial_records", ["business_id"])

    op.create_table(
        "credit_repayments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("credit_record_id", sa.Uuid(), nullable=False),
        sa.Column(
            "credit_record_type",
            sa.String(length=20),
            server_default="credit_sale",
            nullable=False,
        ),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "credit_record_type = 'credit_sale'",
            name="ck_credit_repayments_credit_repayment_source_must_be_credit_sale",
        ),
        sa.CheckConstraint(
            "amount_minor > 0",
            name="ck_credit_repayments_credit_repayment_amount_positive",
        ),
        sa.CheckConstraint(
            "length(currency_code) = 3",
            name="ck_credit_repayments_credit_repayment_currency_code_length",
        ),
        sa.ForeignKeyConstraint(
            ["business_id", "credit_record_id", "credit_record_type", "currency_code"],
            [
                "financial_records.business_id",
                "financial_records.id",
                "financial_records.record_type",
                "financial_records.currency_code",
            ],
            name="fk_credit_repayments_credit_sale_same_currency",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_credit_repayments"),
    )
    op.create_index("ix_credit_repayments_business_id", "credit_repayments", ["business_id"])


def downgrade() -> None:
    op.drop_index("ix_credit_repayments_business_id", table_name="credit_repayments")
    op.drop_table("credit_repayments")
    op.drop_index("ix_financial_records_business_id", table_name="financial_records")
    op.drop_table("financial_records")
