"""PostgreSQL RLS integration test; requires isolated app and admin roles."""

import os
import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import Business, BusinessMembership, FinancialRecord

APP_URL = os.getenv("TEST_POSTGRESQL_URL")
ADMIN_URL = os.getenv("TEST_POSTGRESQL_ADMIN_URL")
pytestmark = pytest.mark.skipif(
    not APP_URL or not ADMIN_URL,
    reason="Set TEST_POSTGRESQL_URL and TEST_POSTGRESQL_ADMIN_URL to test PostgreSQL RLS",
)


def test_rls_isolates_business_and_financial_rows():
    app_engine = create_engine(APP_URL, pool_pre_ping=True)
    admin_engine = create_engine(ADMIN_URL, pool_pre_ping=True)
    business_a_id = uuid.uuid4()
    business_b_id = uuid.uuid4()

    try:
        # Seed through a privileged test-only connection; assertions use the
        # application role, which must not have BYPASSRLS.
        with Session(admin_engine) as session, session.begin():
            session.add_all(
                [
                    Business(id=business_a_id, name="Tenant A", currency="NGN"),
                    Business(id=business_b_id, name="Tenant B", currency="NGN"),
                ]
            )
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
                        occurred_on=date(2026, 12, 24),
                    ),
                    FinancialRecord(
                        business_id=business_b_id,
                        record_type="cash_sale",
                        amount_minor=20000,
                        currency_code="NGN",
                        occurred_on=date(2026, 12, 24),
                    ),
                ]
            )

        with Session(app_engine) as session, session.begin():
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

        with Session(app_engine) as session, session.begin():
            # Missing tenant context must expose no tenant rows.
            visible_businesses = session.execute(
                text("SELECT id FROM businesses")
            ).scalars().all()
            visible_records = session.execute(
                text("SELECT business_id FROM financial_records")
            ).scalars().all()
            assert visible_businesses == []
            assert visible_records == []
    finally:
        with admin_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM businesses WHERE id IN (:a, :b)"),
                {"a": business_a_id, "b": business_b_id},
            )
        app_engine.dispose()
        admin_engine.dispose()
