import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base, Business, BusinessMembership


@pytest.fixture
def session() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db_session:
        yield db_session
    engine.dispose()


def test_business_and_membership_persist(session: Session) -> None:
    business = Business(name="Market Stall", currency="NGN")
    session.add(business)
    session.flush()
    membership = BusinessMembership(
        business_id=business.id,
        user_subject="identity-provider|subject-123",
        role="owner",
    )
    session.add(membership)
    session.commit()

    stored = session.scalar(select(Business).where(Business.id == business.id))
    assert stored is not None
    assert stored.name == "Market Stall"
    assert stored.currency == "NGN"
    assert stored.memberships[0].role == "owner"


def test_duplicate_membership_is_rejected(session: Session) -> None:
    business = Business(name="Duplicate Test")
    session.add(business)
    session.flush()
    session.add_all(
        [
            BusinessMembership(business_id=business.id, user_subject="user-1", role="owner"),
            BusinessMembership(business_id=business.id, user_subject="user-1", role="viewer"),
        ]
    )

    with pytest.raises(IntegrityError):
        session.commit()


def test_invalid_membership_role_is_rejected(session: Session) -> None:
    business = Business(name="Role Test")
    session.add(business)
    session.flush()
    session.add(
        BusinessMembership(
            business_id=business.id,
            user_subject=str(uuid.uuid4()),
            role="superuser",
        )
    )

    with pytest.raises(IntegrityError):
        session.commit()
