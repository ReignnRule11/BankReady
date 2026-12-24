"""PostgreSQL RLS integration tests; CI supplies isolated admin and app roles."""

import os
import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models import Business, BusinessMembership, FinancialRecord

APP_URL = os.getenv("TEST_POSTGRESQL_URL")
ADMIN_URL = os.getenv("TEST_POSTGRESQL_ADMIN_URL")
pytestmark = pytest.mark.skipif(
    not APP_URL or not ADMIN_URL,
    reason="Set TEST_POSTGRESQL_URL and TEST_POSTGRESQL_ADMIN_URL to test PostgreSQL RLS",
)


def test_rls_isolates_tenants_and_enforces_insert_only_writes():
    app_engine = create_engine(APP_URL, pool_pre_ping=True)
    admin_engine = create_engine(ADMIN_URL, pool_pre_ping=True)
    business_a_id = uuid.uuid4()
    business_b_id = uuid.uuid4()
    credit_a_id = uuid.uuid4()
    credit_b_id = uuid.uuid4()
    new_business_id = uuid.uuid4()

    try:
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
                        id=credit_a_id,
                        business_id=business_a_id,
                        record_type="credit_sale",
                        amount_minor=10000,
                        currency_code="NGN",
                        occurred_on=date(2026, 12, 24),
                    ),
                    FinancialRecord(
                        id=credit_b_id,
                        business_id=business_b_id,
                        record_type="credit_sale",
                        amount_minor=20000,
                        currency_code="NGN",
                        occurred_on=date(2026, 12, 24),
                    ),
                ]
            )

        with Session(app_engine) as session, session.begin():
            assert (
                session.scalar(
                    text("SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user")
                )
                is False
            )
            table_owner = session.scalar(
                text(
                    "SELECT pg_get_userbyid(relowner) FROM pg_class "
                    "WHERE relname = 'financial_records'"
                )
            )
            assert table_owner != session.scalar(text("SELECT current_user"))

            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": "clerk_user_a"},
            )
            assert session.execute(text("SELECT id FROM businesses")).scalars().all() == [
                business_a_id
            ]
            assert session.execute(
                text("SELECT business_id FROM business_memberships")
            ).scalars().all() == [business_a_id]
            assert session.execute(
                text("SELECT business_id FROM financial_records")
            ).scalars().all() == [business_a_id]

            new_record_id = uuid.uuid4()
            session.execute(
                text(
                    """
                    INSERT INTO financial_records
                    (id, business_id, record_type, amount_minor, currency_code,
                     occurred_on, created_by, idempotency_key, request_fingerprint)
                    VALUES
                    (:id, :business_id, 'cash_sale', 500, 'NGN',
                     :occurred_on, :actor, :key, :fingerprint)
                    """
                ),
                {
                    "id": new_record_id,
                    "business_id": business_a_id,
                    "occurred_on": date(2026, 12, 24),
                    "actor": "clerk_user_a",
                    "key": "tenant-a-write-001",
                    "fingerprint": "a" * 64,
                },
            )
            session.execute(
                text(
                    """
                    INSERT INTO credit_repayments
                    (id, business_id, credit_record_id, credit_record_type,
                     amount_minor, currency_code, received_on, created_by,
                     idempotency_key, request_fingerprint)
                    VALUES
                    (:id, :business_id, :credit_id, 'credit_sale',
                     100, 'NGN', :received_on, :actor, :key, :fingerprint)
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "business_id": business_a_id,
                    "credit_id": credit_a_id,
                    "received_on": date(2026, 12, 24),
                    "actor": "clerk_user_a",
                    "key": "tenant-a-repay-001",
                    "fingerprint": "b" * 64,
                },
            )
            session.execute(
                text(
                    """
                    INSERT INTO audit_events
                    (id, business_id, actor_subject, action, target_type, target_id)
                    VALUES (:id, :business_id, :actor, 'financial_record.created',
                            'financial_record', :target_id)
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "business_id": business_a_id,
                    "actor": "clerk_user_a",
                    "target_id": str(new_record_id),
                },
            )
            session.execute(
                text(
                    """
                    INSERT INTO financial_record_adjustments
                    (id, business_id, financial_record_id, revision_number, action,
                     reason, actor_subject, idempotency_key, request_fingerprint)
                    VALUES
                    (:id, :business_id, :record_id, 1, 'void',
                     'Duplicate source entry', :actor, 'tenant-a-adjust-001', :fingerprint)
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "business_id": business_a_id,
                    "record_id": new_record_id,
                    "actor": "clerk_user_a",
                    "fingerprint": "d" * 64,
                },
            )

            with pytest.raises(DBAPIError), session.begin_nested():
                session.execute(
                    text(
                        """
                        INSERT INTO financial_records
                        (id, business_id, record_type, amount_minor, currency_code,
                         occurred_on, created_by, idempotency_key, request_fingerprint)
                        VALUES
                        (:id, :business_id, 'cash_sale', 500, 'NGN',
                         :occurred_on, :actor, :key, :fingerprint)
                        """
                    ),
                    {
                        "id": uuid.uuid4(),
                        "business_id": business_b_id,
                        "occurred_on": date(2026, 12, 24),
                        "actor": "clerk_user_a",
                        "key": "cross-tenant-write",
                        "fingerprint": "c" * 64,
                    },
                )

            # The app role cannot update or delete rows even when SQL privileges exist.
            updated = session.execute(
                text(
                    "UPDATE financial_records SET note = 'tampered' "
                    "WHERE business_id = :business_id"
                ),
                {"business_id": business_a_id},
            )
            deleted = session.execute(
                text("DELETE FROM financial_records WHERE business_id = :business_id"),
                {"business_id": business_a_id},
            )
            adjustment_update = session.execute(
                text(
                    "UPDATE financial_record_adjustments SET reason = 'tampered' "
                    "WHERE business_id = :business_id"
                ),
                {"business_id": business_a_id},
            )
            adjustment_delete = session.execute(
                text(
                    "DELETE FROM financial_record_adjustments WHERE business_id = :business_id"
                ),
                {"business_id": business_a_id},
            )
            assert updated.rowcount == 0
            assert deleted.rowcount == 0
            assert adjustment_update.rowcount == 0
            assert adjustment_delete.rowcount == 0

        # A newly authenticated subject can bootstrap only a business it created,
        # and can attach itself only as that business's first owner.
        with Session(app_engine) as session, session.begin():
            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": "clerk_new_owner"},
            )
            session.execute(
                text(
                    "INSERT INTO businesses (id, name, currency, created_by) "
                    "VALUES (:id, 'New Owner Shop', 'NGN', :subject)"
                ),
                {"id": new_business_id, "subject": "clerk_new_owner"},
            )
            session.execute(
                text(
                    "INSERT INTO business_memberships "
                    "(id, business_id, user_subject, role) "
                    "VALUES (:id, :business_id, :subject, 'owner')"
                ),
                {
                    "id": uuid.uuid4(),
                    "business_id": new_business_id,
                    "subject": "clerk_new_owner",
                },
            )
            session.execute(
                text(
                    """
                    INSERT INTO audit_events
                    (id, business_id, actor_subject, action, target_type, target_id)
                    VALUES (:id, :business_id, :subject, 'business.created',
                            'business', :target_id)
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "business_id": new_business_id,
                    "subject": "clerk_new_owner",
                    "target_id": str(new_business_id),
                },
            )
            assert session.execute(text("SELECT id FROM businesses")).scalars().all() == [
                new_business_id
            ]
            assert session.execute(
                text("SELECT role FROM business_memberships")
            ).scalars().all() == ["owner"]

            # Knowing another tenant's UUID does not permit self-enrolment.
            with pytest.raises(DBAPIError), session.begin_nested():
                session.execute(
                    text(
                        "INSERT INTO business_memberships "
                        "(id, business_id, user_subject, role) "
                        "VALUES (:id, :business_id, :subject, 'owner')"
                    ),
                    {
                        "id": uuid.uuid4(),
                        "business_id": business_b_id,
                        "subject": "clerk_new_owner",
                    },
                )

        with Session(app_engine) as session, session.begin():
            assert session.execute(text("SELECT id FROM businesses")).scalars().all() == []
            assert session.execute(text("SELECT id FROM financial_records")).scalars().all() == []
            assert session.execute(text("SELECT id FROM audit_events")).scalars().all() == []
    finally:
        with admin_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM businesses WHERE id IN (:a, :b, :c)"),
                {"a": business_a_id, "b": business_b_id, "c": new_business_id},
            )
        app_engine.dispose()
        admin_engine.dispose()
