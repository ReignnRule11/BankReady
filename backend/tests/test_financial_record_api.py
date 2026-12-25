import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import get_session
from app.main import create_app
from app.models import (
    AuditEvent,
    Base,
    Business,
    BusinessMembership,
    CreditRepayment,
    FinancialRecord,
    FinancialRecordAdjustment,
)
from app.security.authentication import AuthenticatedUser, get_current_user


@pytest.fixture
def api():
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
    with Session(engine) as session:
        business = Business(name="Test Market", currency="NGN")
        session.add(business)
        session.flush()
        session.add(
            BusinessMembership(
                business_id=business.id,
                user_subject="clerk_owner",
                role="owner",
            )
        )
        session.add(
            BusinessMembership(
                business_id=business.id,
                user_subject="clerk_viewer",
                role="viewer",
            )
        )
        session.commit()
        business_id = business.id

    application = create_app()

    def override_user():
        return AuthenticatedUser(subject="clerk_owner", session_id="session-owner")

    def override_session():
        with Session(engine) as session:
            yield session

    application.dependency_overrides[get_current_user] = override_user
    application.dependency_overrides[get_session] = override_session
    with TestClient(application) as client:
        yield client, engine, business_id
    engine.dispose()


def sale_payload(**overrides):
    payload = {
        "record_type": "credit_sale",
        "amount_minor": 100000,
        "currency_code": "NGN",
        "occurred_on": "2026-12-24",
        "customer_reference": "Customer 17",
        "category": "groceries",
        "note": "Weekly provisions",
    }
    payload.update(overrides)
    return payload


def test_create_financial_record_is_audited_and_idempotent(api):
    client, engine, business_id = api
    url = f"/businesses/{business_id}/financial-records"
    headers = {"Idempotency-Key": "sales-entry-0001"}
    response = client.post(url, json=sale_payload(), headers=headers)

    assert response.status_code == 201
    created = response.json()
    assert created["record_type"] == "credit_sale"
    assert created["amount_minor"] == 100000
    assert created["replayed"] is False

    replay = client.post(url, json=sale_payload(), headers=headers)
    assert replay.status_code == 201
    assert replay.json()["id"] == created["id"]
    assert replay.json()["replayed"] is True

    with Session(engine) as session:
        assert len(session.scalars(select(FinancialRecord)).all()) == 1
        events = session.scalars(select(AuditEvent)).all()
        assert len(events) == 1
        assert events[0].actor_subject == "clerk_owner"
        assert events[0].action == "financial_record.created.credit_sale"


def test_idempotency_key_cannot_be_reused_for_different_payload(api):
    client, _engine, business_id = api
    url = f"/businesses/{business_id}/financial-records"
    headers = {"Idempotency-Key": "sales-entry-0002"}
    assert client.post(url, json=sale_payload(), headers=headers).status_code == 201
    response = client.post(url, json=sale_payload(amount_minor=120000), headers=headers)
    assert response.status_code == 409


def test_invalid_currency_and_missing_idempotency_key_are_rejected(api):
    client, _engine, business_id = api
    url = f"/businesses/{business_id}/financial-records"
    invalid = client.post(
        url,
        json=sale_payload(currency_code="USD"),
        headers={"Idempotency-Key": "sales-entry-0003"},
    )
    assert invalid.status_code == 422
    missing_key = client.post(url, json=sale_payload())
    assert missing_key.status_code == 422


def test_list_and_summary_keep_credit_repayments_out_of_sales(api):
    client, engine, business_id = api
    response = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(),
        headers={"Idempotency-Key": "sales-entry-0004"},
    )
    assert response.status_code == 201
    credit_id = response.json()["id"]

    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{credit_id}/repayments",
        json={"amount_minor": 25000, "received_on": "2026-12-25", "note": "Part payment"},
        headers={"Idempotency-Key": "repayment-entry-0001"},
    )
    assert repayment.status_code == 201
    assert repayment.json()["currency_code"] == "NGN"

    summary = client.get(f"/businesses/{business_id}/financial-summary")
    assert summary.status_code == 200
    values = summary.json()
    assert values["credit_sales_minor"] == 100000
    assert values["sales_total_minor"] == 100000
    assert values["repayments_received_minor"] == 25000
    assert values["cash_received_minor"] == 25000
    assert values["outstanding_customer_credit_minor"] == 75000

    listing = client.get(f"/businesses/{business_id}/financial-records")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    with Session(engine) as session:
        assert len(session.scalars(select(CreditRepayment)).all()) == 1
        assert len(session.scalars(select(AuditEvent)).all()) == 2


def test_repayment_cannot_exceed_outstanding_credit(api):
    client, _engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=50000),
        headers={"Idempotency-Key": "sales-entry-0005"},
    ).json()
    response = client.post(
        f"/businesses/{business_id}/credit-sales/{created['id']}/repayments",
        json={"amount_minor": 50001, "received_on": date(2026, 12, 25).isoformat()},
        headers={"Idempotency-Key": "repayment-entry-0002"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["outstanding_minor"] == 50000


def test_correction_preserves_original_and_changes_effective_summary(api):
    client, engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=100000),
        headers={"Idempotency-Key": "original-sale-001"},
    ).json()
    correction = client.post(
        f"/businesses/{business_id}/financial-records/{created['id']}/adjustments",
        json={
            "action": "correct",
            "reason": "Entered amount incorrectly",
            "record_type": "credit_sale",
            "amount_minor": 80000,
            "occurred_on": "2026-12-23",
            "customer_reference": "Customer 17",
            "category": "groceries",
            "note": "Corrected weekly provisions",
        },
        headers={"Idempotency-Key": "correction-0001"},
    )
    assert correction.status_code == 201
    assert correction.json()["revision_number"] == 1

    listing = client.get(f"/businesses/{business_id}/financial-records").json()
    item = listing["items"][0]
    assert item["original"]["amount_minor"] == 100000
    assert item["amount_minor"] == 80000
    assert item["status"] == "corrected"
    assert item["revision_number"] == 1

    summary = client.get(f"/businesses/{business_id}/financial-summary").json()
    assert summary["credit_sales_minor"] == 80000

    with Session(engine) as session:
        original = session.get(FinancialRecord, uuid.UUID(created["id"]))
        assert original.amount_minor == 100000
        adjustments = session.scalars(select(FinancialRecordAdjustment)).all()
        assert len(adjustments) == 1
        events = session.scalars(select(AuditEvent)).all()
        assert events[-1].action == "financial_record.corrected"


def test_void_excludes_record_from_summary_and_cannot_be_repeated(api):
    client, _engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(record_type="cash_sale", amount_minor=45000),
        headers={"Idempotency-Key": "cash-sale-void-001"},
    ).json()
    url = f"/businesses/{business_id}/financial-records/{created['id']}/adjustments"
    voided = client.post(
        url,
        json={"action": "void", "reason": "Duplicate entry"},
        headers={"Idempotency-Key": "void-entry-0001"},
    )
    assert voided.status_code == 201
    summary = client.get(f"/businesses/{business_id}/financial-summary").json()
    assert summary["cash_sales_minor"] == 0
    assert summary["voided_record_count"] == 1
    listing = client.get(f"/businesses/{business_id}/financial-records").json()
    assert listing["items"][0]["status"] == "void"

    second = client.post(
        url,
        json={"action": "void", "reason": "Trying to void again"},
        headers={"Idempotency-Key": "void-entry-0002"},
    )
    assert second.status_code == 409


def test_credit_sale_with_repayments_cannot_be_voided_or_corrected_below_paid(api):
    client, _engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=100000),
        headers={"Idempotency-Key": "credit-with-payment-01"},
    ).json()
    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{created['id']}/repayments",
        json={"amount_minor": 30000, "received_on": "2026-12-24"},
        headers={"Idempotency-Key": "repayment-for-adjust-01"},
    )
    assert repayment.status_code == 201

    url = f"/businesses/{business_id}/financial-records/{created['id']}/adjustments"
    voided = client.post(
        url,
        json={"action": "void", "reason": "Wrong customer"},
        headers={"Idempotency-Key": "void-credit-0001"},
    )
    assert voided.status_code == 409
    correction = client.post(
        url,
        json={
            "action": "correct",
            "reason": "Fix amount",
            "record_type": "credit_sale",
            "amount_minor": 20000,
            "occurred_on": "2026-12-24",
            "customer_reference": "Customer 17",
            "category": "groceries",
            "note": "Corrected",
        },
        headers={"Idempotency-Key": "correct-credit-0001"},
    )
    assert correction.status_code == 409


def test_adjustment_idempotency_and_viewer_permission(api):
    client, _engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(),
        headers={"Idempotency-Key": "adjust-idem-source"},
    ).json()
    url = f"/businesses/{business_id}/financial-records/{created['id']}/adjustments"
    payload = {
        "action": "correct",
        "reason": "Fix date",
        "record_type": "credit_sale",
        "amount_minor": 100000,
        "occurred_on": "2026-12-22",
        "customer_reference": "Customer 17",
        "category": "groceries",
        "note": "Date corrected",
    }
    headers = {"Idempotency-Key": "adjust-idem-0001"}
    first = client.post(url, json=payload, headers=headers)
    replay = client.post(url, json=payload, headers=headers)
    assert first.status_code == replay.status_code == 201
    assert replay.json()["id"] == first.json()["id"]
    assert replay.json()["replayed"] is True


def test_viewer_cannot_adjust_financial_records(api):
    client, engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(),
        headers={"Idempotency-Key": "viewer-adjust-source"},
    ).json()
    application = create_app()

    def viewer():
        return AuthenticatedUser(subject="clerk_viewer")

    def override_session():
        with Session(engine) as session:
            yield session

    application.dependency_overrides[get_current_user] = viewer
    application.dependency_overrides[get_session] = override_session
    with TestClient(application) as viewer_client:
        response = viewer_client.post(
            f"/businesses/{business_id}/financial-records/{created['id']}/adjustments",
            json={"action": "void", "reason": "Duplicate"},
            headers={"Idempotency-Key": "viewer-adjust-0001"},
        )
    assert response.status_code == 403


def test_viewer_cannot_write_financial_records(api):
    _client, engine, business_id = api
    application = create_app()

    def viewer():
        return AuthenticatedUser(subject="clerk_viewer")

    def override_session():
        with Session(engine) as session:
            yield session

    application.dependency_overrides[get_current_user] = viewer
    application.dependency_overrides[get_session] = override_session
    with TestClient(application) as client:
        response = client.post(
            f"/businesses/{business_id}/financial-records",
            json=sale_payload(),
            headers={"Idempotency-Key": "viewer-entry-0001"},
        )
    assert response.status_code == 403


def test_period_summary_filters_activity_and_reports_balance_as_of_end_date(api):
    client, _engine, business_id = api
    cash = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(record_type="cash_sale", amount_minor=40000, occurred_on="2026-12-23"),
        headers={"Idempotency-Key": "period-cash-sale-01"},
    )
    credit = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=100000, occurred_on="2026-12-24"),
        headers={"Idempotency-Key": "period-credit-sale-01"},
    )
    assert cash.status_code == credit.status_code == 201
    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{credit.json()['id']}/repayments",
        json={"amount_minor": 20000, "received_on": "2026-12-25"},
        headers={"Idempotency-Key": "period-repayment-01"},
    )
    assert repayment.status_code == 201

    day_one = client.get(
        f"/businesses/{business_id}/financial-summary/period",
        params={"start_date": "2026-12-24", "end_date": "2026-12-24"},
    )
    assert day_one.status_code == 200
    assert day_one.json()["cash_sales_minor"] == 0
    assert day_one.json()["credit_sales_minor"] == 100000
    assert day_one.json()["repayments_received_minor"] == 0
    assert day_one.json()["outstanding_customer_credit_minor"] == 100000

    day_two = client.get(
        f"/businesses/{business_id}/financial-summary/period",
        params={"start_date": "2026-12-25", "end_date": "2026-12-25"},
    )
    assert day_two.status_code == 200
    assert day_two.json()["sales_total_minor"] == 0
    assert day_two.json()["repayments_received_minor"] == 20000
    assert day_two.json()["outstanding_customer_credit_minor"] == 80000


def test_period_balance_includes_earlier_repayments_outside_selected_period(api):
    client, _engine, business_id = api
    credit = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=100000, occurred_on="2026-12-24"),
        headers={"Idempotency-Key": "period-asof-credit-01"},
    )
    assert credit.status_code == 201
    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{credit.json()['id']}/repayments",
        json={"amount_minor": 20000, "received_on": "2026-12-25"},
        headers={"Idempotency-Key": "period-asof-repay-01"},
    )
    assert repayment.status_code == 201

    response = client.get(
        f"/businesses/{business_id}/financial-summary/period",
        params={"start_date": "2026-12-26", "end_date": "2026-12-26"},
    )
    assert response.status_code == 200
    assert response.json()["credit_sales_minor"] == 0
    assert response.json()["repayments_received_minor"] == 0
    assert response.json()["outstanding_customer_credit_minor"] == 80000


def test_repayment_cannot_precede_effective_credit_sale_date(api):
    client, _engine, business_id = api
    credit = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(occurred_on="2026-12-24"),
        headers={"Idempotency-Key": "repayment-date-credit-01"},
    )
    assert credit.status_code == 201
    response = client.post(
        f"/businesses/{business_id}/credit-sales/{credit.json()['id']}/repayments",
        json={"amount_minor": 1000, "received_on": "2026-12-23"},
        headers={"Idempotency-Key": "repayment-date-before-01"},
    )
    assert response.status_code == 422


def test_repayment_uses_corrected_credit_amount_and_blocks_future_date_correction(api):
    client, _engine, business_id = api
    credit = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(amount_minor=100000, occurred_on="2026-12-24"),
        headers={"Idempotency-Key": "corrected-credit-base-01"},
    )
    assert credit.status_code == 201
    record_id = credit.json()["id"]
    correction = client.post(
        f"/businesses/{business_id}/financial-records/{record_id}/adjustments",
        json={
            "action": "correct",
            "reason": "Correct original amount",
            "record_type": "credit_sale",
            "amount_minor": 80000,
            "occurred_on": "2026-12-24",
            "customer_reference": "Customer 17",
            "category": "groceries",
            "note": "Corrected amount",
        },
        headers={"Idempotency-Key": "corrected-credit-amount-01"},
    )
    assert correction.status_code == 201

    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{record_id}/repayments",
        json={"amount_minor": 75000, "received_on": "2026-12-25"},
        headers={"Idempotency-Key": "corrected-credit-repay-01"},
    )
    assert repayment.status_code == 201
    overpayment = client.post(
        f"/businesses/{business_id}/credit-sales/{record_id}/repayments",
        json={"amount_minor": 6000, "received_on": "2026-12-26"},
        headers={"Idempotency-Key": "corrected-credit-repay-02"},
    )
    assert overpayment.status_code == 422
    assert overpayment.json()["detail"]["outstanding_minor"] == 5000

    date_change = client.post(
        f"/businesses/{business_id}/financial-records/{record_id}/adjustments",
        json={
            "action": "correct",
            "reason": "Attempt to move sale after repayment",
            "record_type": "credit_sale",
            "amount_minor": 80000,
            "occurred_on": "2026-12-26",
            "customer_reference": "Customer 17",
            "category": "groceries",
            "note": "Invalid chronology",
        },
        headers={"Idempotency-Key": "corrected-credit-date-01"},
    )
    assert date_change.status_code == 409

    summary = client.get(
        f"/businesses/{business_id}/financial-summary/period",
        params={"start_date": "2026-12-26", "end_date": "2026-12-26"},
    )
    assert summary.status_code == 200
    assert summary.json()["credit_sales_minor"] == 0
    assert summary.json()["repayments_received_minor"] == 0
    assert summary.json()["outstanding_customer_credit_minor"] == 5000


def test_period_summary_rejects_reversed_dates(api):
    client, _engine, business_id = api
    response = client.get(
        f"/businesses/{business_id}/financial-summary/period",
        params={"start_date": "2026-12-26", "end_date": "2026-12-24"},
    )
    assert response.status_code == 422


def test_csv_export_filters_activity_and_neutralises_formula_cells(api):
    client, _engine, business_id = api
    created = client.post(
        f"/businesses/{business_id}/financial-records",
        json=sale_payload(
            record_type="cash_sale",
            amount_minor=45000,
            occurred_on="2026-12-24",
            customer_reference='=HYPERLINK("https://bad.example","open")',
            note=" \t=SUM(1+1)",
        ),
        headers={"Idempotency-Key": "csv-injection-record-01"},
    )
    assert created.status_code == 201
    response = client.get(
        f"/businesses/{business_id}/financial-records/export.csv",
        params={"start_date": "2026-12-24", "end_date": "2026-12-24"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["cache-control"] == "private, no-store"
    assert response.content.startswith(b"\xef\xbb\xbf")
    body = response.content.decode("utf-8-sig")
    assert "'=HYPERLINK" in body
    assert "' \t=SUM(1+1)" in body
    assert "45000" in body


def test_csv_export_rejects_reversed_dates(api):
    client, _engine, business_id = api
    response = client.get(
        f"/businesses/{business_id}/financial-records/export.csv",
        params={"start_date": "2026-12-26", "end_date": "2026-12-24"},
    )
    assert response.status_code == 422


def test_hand_worked_report_reconciles_corrections_voids_and_repayments(api):
    client, _engine, business_id = api
    base_url = f"/businesses/{business_id}/financial-records"

    cash = client.post(
        base_url,
        json=sale_payload(
            record_type="cash_sale",
            amount_minor=5000,
            occurred_on="2026-12-23",
        ),
        headers={"Idempotency-Key": "fixture-cash-sale-01"},
    )
    credit = client.post(
        base_url,
        json=sale_payload(
            amount_minor=12000,
            occurred_on="2026-12-24",
        ),
        headers={"Idempotency-Key": "fixture-credit-sale-01"},
    )
    expense = client.post(
        base_url,
        json=sale_payload(
            record_type="expense",
            amount_minor=3000,
            occurred_on="2026-12-24",
        ),
        headers={"Idempotency-Key": "fixture-expense-01"},
    )
    assert cash.status_code == credit.status_code == expense.status_code == 201

    corrected_cash = client.post(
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
        headers={"Idempotency-Key": "fixture-cash-correction-01"},
    )
    voided_expense = client.post(
        f"{base_url}/{expense.json()['id']}/adjustments",
        json={"action": "void", "reason": "Duplicate entry"},
        headers={"Idempotency-Key": "fixture-expense-void-01"},
    )
    assert corrected_cash.status_code == voided_expense.status_code == 201

    repayment = client.post(
        f"/businesses/{business_id}/credit-sales/{credit.json()['id']}/repayments",
        json={"amount_minor": 4000, "received_on": "2026-12-25"},
        headers={"Idempotency-Key": "fixture-credit-repayment-01"},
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


def test_financial_record_cursor_pages_are_stable_without_duplicates(api):
    client, _engine, business_id = api
    base_url = f"/businesses/{business_id}/financial-records"
    for index in range(5):
        response = client.post(
            base_url,
            json=sale_payload(
                record_type="cash_sale", amount_minor=1000 + index, occurred_on="2026-12-24"
            ),
            headers={"Idempotency-Key": f"cursor-page-{index:02d}"},
        )
        assert response.status_code == 201

    first = client.get(base_url, params={"limit": 2})
    assert first.status_code == 200
    assert first.json()["count"] == 2
    assert first.json()["next_cursor"]
    second = client.get(base_url, params={"limit": 2, "cursor": first.json()["next_cursor"]})
    assert second.status_code == 200
    third = client.get(base_url, params={"limit": 2, "cursor": second.json()["next_cursor"]})
    assert third.status_code == 200
    ids = [item["id"] for page in (first, second, third) for item in page.json()["items"]]
    assert len(ids) == 5
    assert len(set(ids)) == 5
    assert third.json()["next_cursor"] is None


def test_financial_record_cursor_rejects_malformed_values(api):
    client, _engine, business_id = api
    response = client.get(
        f"/businesses/{business_id}/financial-records", params={"cursor": "not-a-valid-cursor"}
    )
    assert response.status_code == 422
