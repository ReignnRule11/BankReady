import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class FinancialRecord(Base):
    """A source financial event; credit sales are distinct from cash sales."""

    __tablename__ = "financial_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    record_type: Mapped[str] = mapped_column(String(20), nullable=False)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    occurred_on: Mapped[date] = mapped_column(Date, nullable=False)
    customer_reference: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str | None] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    repayments: Mapped[list["CreditRepayment"]] = relationship(
        back_populates="credit_record",
        cascade="all, delete-orphan",
        primaryjoin="and_(FinancialRecord.id == CreditRepayment.credit_record_id, "
        "FinancialRecord.business_id == CreditRepayment.business_id)",
    )

    __table_args__ = (
        UniqueConstraint("business_id", "id", name="uq_financial_records_business_id_id"),
        CheckConstraint(
            "record_type IN ('cash_sale', 'credit_sale', 'expense')",
            name="financial_record_type_allowed",
        ),
        CheckConstraint("amount_minor > 0", name="financial_record_amount_positive"),
        CheckConstraint("length(currency_code) = 3", name="financial_record_currency_code_length"),
    )


class CreditRepayment(Base):
    """A payment against one credit sale, not a second sale."""

    __tablename__ = "credit_repayments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    credit_record_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    amount_minor: Mapped[int] = mapped_column(nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    credit_record: Mapped[FinancialRecord] = relationship(
        back_populates="repayments",
        primaryjoin="and_(CreditRepayment.credit_record_id == FinancialRecord.id, "
        "CreditRepayment.business_id == FinancialRecord.business_id)",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["business_id", "credit_record_id"],
            ["financial_records.business_id", "financial_records.id"],
            name="fk_credit_repayments_business_credit_record",
            ondelete="CASCADE",
        ),
        CheckConstraint("amount_minor > 0", name="credit_repayment_amount_positive"),
        CheckConstraint("length(currency_code) = 3", name="credit_repayment_currency_code_length"),
    )
