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
