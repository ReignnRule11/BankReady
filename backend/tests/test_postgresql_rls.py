"""PostgreSQL-only RLS integration tests.

Set TEST_POSTGRESQL_URL to a disposable PostgreSQL database migrated to head.
The test role must not have BYPASSRLS; FORCE ROW LEVEL SECURITY is enabled.
"""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import Business, BusinessMembership, FinancialRecord

DATABASE_URL = os.getenv("TEST_POSTGRESQL_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="TEST_POSTGRESQL_URL is not configured; PostgreSQL RLS is not exercised",
)


def test_rls_isolates_business_and_financial_rows():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    business_a_id = uuid.uuid4()
    business_b_id = uuid.uuid4()

    try:
        with Session(engine) as session, session.begin():
            business_a = Business(id=business_a_id, name="Tenant A", currency="NGN")
            business_b = Business(id=business_b_id, name="Tenant B", currency="NGN")
            session.add_all([business_a, business_b])
            session.flush()
            session.add_all(
                [
                    BusinessMembership(
                        business_id=business_a_id,
                        user_subject="clerk_user_a",
                        role="owner",
                    ),
                    BusinessMembership(
                        business_id=business_b_id,
                        user_subject="clerk_user_b",
                        role="owner",
                    ),
                ]
            )
            session.add_all(
                [
                    FinancialRecord(
                        business_id=business_a_id,
                        record_type="cash_sale",
                        amount_minor=10000,
                        currency_code="NGN",
                        occurred_on="2026-12-24",
                    ),
                    FinancialRecord(
                        business_id=business_b_id,
                        record_type="cash_sale",
                        amount_minor=20000,
                        currency_code="NGN",
                        occurred_on="2026-12-24",
                    ),
                ]
            )

        with Session(engine) as session, session.begin():
            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": "clerk_user_a"},
            )
            visible_businesses = session.execute(
                text("SELECT id FROM businesses")
            ).scalars().all()
            visible_records = session.execute(
                text("SELECT business_id FROM financial_records")
            ).scalars().all()

            assert visible_businesses == [business_a_id]
            assert visible_records == [business_a_id]

        with Session(engine) as session, session.begin():
            # An unset tenant context must reveal no tenant rows.
            visible_businesses = session.execute(
                text("SELECT id FROM businesses")
            ).scalars().all()
            visible_records = session.execute(
                text("SELECT business_id FROM financial_records")
            ).scalars().all()

            assert visible_businesses == []
            assert visible_records == []
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM businesses WHERE id IN (:a, :b)"),
                {"a": business_a_id, "b": business_b_id},
            )
        engine.dispose()
