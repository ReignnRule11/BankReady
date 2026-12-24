import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import get_session
from app.main import create_app
from app.models import AuditEvent, Base, Business, BusinessMembership
from app.security.authentication import AuthenticatedUser, get_current_user


@pytest.fixture
def business_api():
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
    application = create_app()

    def current_user():
        return AuthenticatedUser(subject="clerk_business_owner", session_id="session-owner")

    def override_session():
        with Session(engine) as session:
            yield session

    application.dependency_overrides[get_current_user] = current_user
    application.dependency_overrides[get_session] = override_session
    with TestClient(application) as client:
        yield client, engine
    engine.dispose()


def test_create_business_assigns_creator_as_owner_and_audits_atomically(business_api):
    client, engine = business_api

    response = client.post(
        "/businesses",
        json={"name": "  Sunrise   Provisions  ", "currency": "NGN"},
        headers={"X-Request-ID": "business-create-test"},
    )

    assert response.status_code == 201
    result = response.json()
    assert result["name"] == "Sunrise Provisions"
    assert result["currency"] == "NGN"
    assert result["role"] == "owner"
    business_id = uuid.UUID(result["id"])

    with Session(engine) as session:
        business = session.get(Business, business_id)
        assert business is not None
        assert business.created_by == "clerk_business_owner"
        memberships = session.scalars(
            select(BusinessMembership).where(BusinessMembership.business_id == business_id)
        ).all()
        assert len(memberships) == 1
        assert memberships[0].user_subject == "clerk_business_owner"
        assert memberships[0].role == "owner"
        events = session.scalars(
            select(AuditEvent).where(AuditEvent.business_id == business_id)
        ).all()
        assert len(events) == 1
        assert events[0].actor_subject == "clerk_business_owner"
        assert events[0].action == "business.created"
        assert events[0].request_id == "business-create-test"


def test_business_listing_returns_only_current_users_memberships(business_api):
    client, engine = business_api
    own = client.post("/businesses", json={"name": "My Shop"}).json()
    other_business = Business(name="Private Other Shop", currency="NGN", created_by="other_user")

    with Session(engine) as session:
        session.add(other_business)
        session.flush()
        session.add(
            BusinessMembership(
                business_id=other_business.id,
                user_subject="other_user",
                role="owner",
            )
        )
        session.commit()

    response = client.get("/businesses")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["items"][0]["id"] == own["id"]
    assert payload["items"][0]["role"] == "owner"


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   "},
        {"name": "Valid Shop", "currency": "NG"},
        {"name": "Valid Shop", "currency": "ngn"},
        {"name": "Valid Shop", "unexpected": "field"},
    ],
)
def test_invalid_business_payload_is_rejected(business_api, payload):
    client, _engine = business_api
    response = client.post("/businesses", json=payload)
    assert response.status_code == 422
