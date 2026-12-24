import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class FinancialRecordAdjustment(Base):
    """Append-only correction or void snapshot for an immutable source record."""

    __tablename__ = "financial_record_adjustments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    financial_record_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    actor_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    replacement_record_type: Mapped[str | None] = mapped_column(String(20))
    replacement_amount_minor: Mapped[int | None] = mapped_column(BigInteger)
    replacement_occurred_on: Mapped[date | None] = mapped_column(Date)
    replacement_customer_reference: Mapped[str | None] = mapped_column(String(120))
    replacement_category: Mapped[str | None] = mapped_column(String(80))
    replacement_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["business_id", "financial_record_id"],
            ["financial_records.business_id", "financial_records.id"],
            name="fk_financial_adjustment_same_business_record",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "business_id",
            "financial_record_id",
            "revision_number",
            name="uq_financial_adjustment_revision",
        ),
        UniqueConstraint(
            "business_id",
            "actor_subject",
            "idempotency_key",
            name="uq_financial_adjustment_idempotency",
        ),
    )
