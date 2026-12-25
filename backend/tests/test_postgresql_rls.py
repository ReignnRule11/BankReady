"""PostgreSQL RLS integration tests; CI supplies isolated admin and app roles."""

import os
import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import create_app
from app.models import AuditEvent, Business, BusinessMembership, FinancialRecord
from app.security.authentication import AuthenticatedUser, get_current_user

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
                text("DELETE FROM financial_record_adjustments WHERE business_id = :business_id"),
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


def test_postgresql_api_reports_reconcile_corrections_voids_and_repayments():
    """Exercise period summary and CSV through the restricted PostgreSQL app role."""
    app_engine = create_engine(APP_URL, pool_pre_ping=True)
    admin_engine = create_engine(ADMIN_URL, pool_pre_ping=True)
    business_id = uuid.uuid4()
    subject = "clerk_report_owner"

    try:
        with Session(admin_engine) as session, session.begin():
            business = Business(
                id=business_id,
                name="PostgreSQL Reconciliation Shop",
                currency="NGN",
            )
            session.add(business)
            session.flush()
            session.add(
                BusinessMembership(
                    business_id=business_id,
                    user_subject=subject,
                    role="owner",
                )
            )

        application = create_app()

        def authenticated_user():
            return AuthenticatedUser(subject=subject, session_id="postgres-report-session")

        def override_session():
            with Session(app_engine) as session:
                yield session

        application.dependency_overrides[get_current_user] = authenticated_user
        application.dependency_overrides[get_session] = override_session

        def record_payload(
            record_type: str,
            amount_minor: int,
            occurred_on: str,
            note: str,
        ) -> dict[str, object]:
            return {
                "record_type": record_type,
                "amount_minor": amount_minor,
                "currency_code": "NGN",
                "occurred_on": occurred_on,
                "customer_reference": "Customer 17",
                "category": "groceries",
                "note": note,
            }

        with TestClient(application) as client:
            base_url = f"/businesses/{business_id}/financial-records"
            cash = client.post(
                base_url,
                json=record_payload("cash_sale", 5000, "2026-12-23", "Original till total"),
                headers={"Idempotency-Key": "pg-fixture-cash-01"},
            )
            credit = client.post(
                base_url,
                json=record_payload("credit_sale", 12000, "2026-12-24", "Customer credit"),
                headers={"Idempotency-Key": "pg-fixture-credit-01"},
            )
            expense = client.post(
                base_url,
                json=record_payload("expense", 3000, "2026-12-24", "Duplicate expense"),
                headers={"Idempotency-Key": "pg-fixture-expense-01"},
            )
            assert cash.status_code == credit.status_code == expense.status_code == 201

            correction = client.post(
                f"{base_url}/{cash.json()['id']}/adjustments",
                json={
                    "action": "correct",
                    "reason": "Reconcile against till receipt",
                    "record_type": "cash_sale",
                    "amount_minor": 6000,
                    "occurred_on": "2026-12-23",
                    "customer_reference": "Customer 17",
                    "category": "groceries",
                    "note": "Corrected till total",
                },
                headers={"Idempotency-Key": "pg-fixture-cash-correction-01"},
            )
            void = client.post(
                f"{base_url}/{expense.json()['id']}/adjustments",
                json={"action": "void", "reason": "Duplicate entry"},
                headers={"Idempotency-Key": "pg-fixture-expense-void-01"},
            )
            assert correction.status_code == 201, correction.text
            assert void.status_code == 201, void.text

            repayment = client.post(
                f"/businesses/{business_id}/credit-sales/{credit.json()['id']}/repayments",
                json={"amount_minor": 4000, "received_on": "2026-12-25"},
                headers={"Idempotency-Key": "pg-fixture-repayment-01"},
            )
            assert repayment.status_code == 201

            report = client.get(
                f"/businesses/{business_id}/financial-summary/period",
                params={"start_date": "2026-12-23", "end_date": "2026-12-25"},
            )
            assert report.status_code == 200
            assert report.json() == {
                "business_id": str(business_id),
                "currency_code": "NGN",
                "start_date": "2026-12-23",
                "end_date": "2026-12-25",
                "cash_sales_minor": 6000,
                "credit_sales_minor": 12000,
                "sales_total_minor": 18000,
                "expenses_minor": 0,
                "repayments_received_minor": 4000,
                "cash_received_minor": 10000,
                "outstanding_customer_credit_minor": 8000,
                "source_record_count": 2,
                "repayment_count": 1,
                "balance_as_of": "2026-12-25",
            }

            export = client.get(
                f"/businesses/{business_id}/financial-records/export.csv",
                params={"start_date": "2026-12-23", "end_date": "2026-12-25"},
            )
            assert export.status_code == 200
            csv_text = export.content.decode("utf-8-sig")
            assert "6000" in csv_text
            assert "12000" in csv_text
            assert "4000" in csv_text
            assert "Corrected till total" in csv_text
            assert "Duplicate entry" not in csv_text
            assert "3000" not in csv_text
            assert "credit_repayment" in csv_text

            # A different authenticated subject cannot read this tenant's report.
            subject = "clerk_unrelated_user"
            unauthorised = client.get(
                f"/businesses/{business_id}/financial-summary/period",
                params={"start_date": "2026-12-23", "end_date": "2026-12-25"},
            )
            assert unauthorised.status_code == 404

        with Session(admin_engine) as session:
            audit_count = session.query(AuditEvent).filter_by(business_id=business_id).count()
            assert audit_count == 6
    finally:
        with admin_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM businesses WHERE id = :business_id"),
                {"business_id": business_id},
            )
        app_engine.dispose()
        admin_engine.dispose()


def test_postgresql_bounded_history_batches_and_cursor_pages_reconcile():
    """Exercise pagination and multi-batch reports through the restricted app role."""
    app_engine = create_engine(APP_URL, pool_pre_ping=True)
    admin_engine = create_engine(ADMIN_URL, pool_pre_ping=True)
    business_id = uuid.uuid4()
    subject = "clerk_bounded_history_owner"
    record_ids = [uuid.uuid4() for _ in range(501)]

    try:
        with Session(admin_engine) as session, session.begin():
            session.add(
                Business(
                    id=business_id,
                    name="PostgreSQL Bounded History Shop",
                    currency="NGN",
                )
            )
            session.flush()
            session.add(
                BusinessMembership(
                    business_id=business_id,
                    user_subject=subject,
                    role="owner",
                )
            )
            session.add_all(
                [
                    FinancialRecord(
                        id=record_id,
                        business_id=business_id,
                        record_type="cash_sale",
                        amount_minor=1,
                        currency_code="NGN",
                        occurred_on=date(2026, 12, 24),
                        created_by=subject,
                        idempotency_key=f"bounded-history-{index:04d}",
                        request_fingerprint="e" * 64,
                    )
                    for index, record_id in enumerate(record_ids)
                ]
            )

        application = create_app()
        application.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
            subject=subject, session_id="postgres-bounded-history-session"
        )

        def override_session():
            with Session(app_engine) as session:
                yield session

        application.dependency_overrides[get_session] = override_session
        with TestClient(application) as client:
            base_url = f"/businesses/{business_id}/financial-records"
            cursor = None
            seen_ids = []
            page_sizes = []
            while True:
                params = {"limit": 200}
                if cursor:
                    params["cursor"] = cursor
                page = client.get(base_url, params=params)
                assert page.status_code == 200, page.text
                page_sizes.append(page.json()["count"])
                seen_ids.extend(item["id"] for item in page.json()["items"])
                cursor = page.json()["next_cursor"]
                if cursor is None:
                    break

            assert page_sizes == [200, 200, 101]
            assert len(seen_ids) == 501
            assert len(set(seen_ids)) == 501

            summary = client.get(f"/businesses/{business_id}/financial-summary")
            assert summary.status_code == 200, summary.text
            assert summary.json()["cash_sales_minor"] == 501
            assert summary.json()["source_record_count"] == 501

            period = client.get(
                f"/businesses/{business_id}/financial-summary/period",
                params={"start_date": "2026-12-24", "end_date": "2026-12-24"},
            )
            assert period.status_code == 200, period.text
            assert period.json()["cash_sales_minor"] == 501
            assert period.json()["source_record_count"] == 501

            export = client.get(f"/businesses/{business_id}/financial-records/export.csv")
            assert export.status_code == 200
            assert len(export.content.decode("utf-8-sig").splitlines()) == 502

        with Session(app_engine) as session, session.begin():
            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": "clerk_other_tenant"},
            )
            assert (
                session.execute(
                    text("SELECT id FROM financial_records WHERE business_id = :business_id"),
                    {"business_id": business_id},
                )
                .scalars()
                .all()
                == []
            )
    finally:
        with admin_engine.begin() as connection:
            connection.execute(
                text("DELETE FROM businesses WHERE id = :business_id"),
                {"business_id": business_id},
            )
        app_engine.dispose()
        admin_engine.dispose()
