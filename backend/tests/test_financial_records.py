from datetime import date

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base, Business, CreditRepayment, FinancialRecord


@pytest.fixture
def session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def make_business(session: Session, name: str = "Corner Shop") -> Business:
    business = Business(name=name, currency="NGN")
    session.add(business)
    session.flush()
    return business


def test_credit_sale_and_repayment_are_separate_records(session: Session) -> None:
    business = make_business(session)
    credit_sale = FinancialRecord(
        business_id=business.id,
        record_type="credit_sale",
        amount_minor=125000,
        currency_code="NGN",
        occurred_on=date(2026, 12, 1),
        customer_reference="CUSTOMER-001",
    )
    session.add(credit_sale)
    session.flush()
    repayment = CreditRepayment(
        business_id=business.id,
        credit_record_id=credit_sale.id,
        amount_minor=25000,
        currency_code="NGN",
        received_on=date(2026, 12, 5),
    )
    session.add(repayment)
    session.commit()

    stored = session.scalar(select(FinancialRecord).where(FinancialRecord.id == credit_sale.id))
    assert stored is not None
    assert stored.record_type == "credit_sale"
    assert sum(item.amount_minor for item in stored.repayments) == 25000
    assert stored.amount_minor - sum(item.amount_minor for item in stored.repayments) == 100000


@pytest.mark.parametrize(
    "record_type,amount",
    [("unknown", 100), ("cash_sale", 0), ("expense", -1)],
)
def test_invalid_financial_record_is_rejected(
    session: Session, record_type: str, amount: int
) -> None:
    business = make_business(session)
    session.add(
        FinancialRecord(
            business_id=business.id,
            record_type=record_type,
            amount_minor=amount,
            currency_code="NGN",
            occurred_on=date(2026, 12, 1),
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_repayment_cannot_link_to_another_business_record(session: Session) -> None:
    first_business = make_business(session, "First Shop")
    second_business = make_business(session, "Second Shop")
    credit_sale = FinancialRecord(
        business_id=first_business.id,
        record_type="credit_sale",
        amount_minor=50000,
        currency_code="NGN",
        occurred_on=date(2026, 12, 1),
    )
    session.add(credit_sale)
    session.flush()
    session.add(
        CreditRepayment(
            business_id=second_business.id,
            credit_record_id=credit_sale.id,
            amount_minor=10000,
            currency_code="NGN",
            received_on=date(2026, 12, 2),
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_repayment_amount_must_be_positive(session: Session) -> None:
    business = make_business(session)
    credit_sale = FinancialRecord(
        business_id=business.id,
        record_type="credit_sale",
        amount_minor=50000,
        currency_code="NGN",
        occurred_on=date(2026, 12, 1),
    )
    session.add(credit_sale)
    session.flush()
    session.add(
        CreditRepayment(
            business_id=business.id,
            credit_record_id=credit_sale.id,
            amount_minor=0,
            currency_code="NGN",
            received_on=date(2026, 12, 2),
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
