import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base, Business, BusinessMembership
from app.security.authorization import require_business_access


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def seed_membership(session: Session, role: str = "owner"):
    business = Business(name="Test shop", currency="NGN")
    session.add(business)
    session.flush()
    session.add(
        BusinessMembership(
            business_id=business.id,
            user_subject="user_verified_123",
            role=role,
        )
    )
    session.commit()
    return business


def test_member_can_access_business(db_session: Session):
    business = seed_membership(db_session)

    membership = require_business_access(
        db_session,
        business_id=business.id,
        authenticated_user_subject="user_verified_123",
    )

    assert membership.role == "owner"


def test_non_member_cannot_access_business(db_session: Session):
    business = seed_membership(db_session)

    with pytest.raises(HTTPException) as error:
        require_business_access(
            db_session,
            business_id=business.id,
            authenticated_user_subject="another_user",
        )

    assert error.value.status_code == 404


def test_role_restriction_is_enforced(db_session: Session):
    business = seed_membership(db_session, role="viewer")

    with pytest.raises(HTTPException) as error:
        require_business_access(
            db_session,
            business_id=business.id,
            authenticated_user_subject="user_verified_123",
            allowed_roles={"owner", "admin"},
        )

    assert error.value.status_code == 403


def test_empty_verified_subject_is_rejected(db_session: Session):
    with pytest.raises(HTTPException) as error:
        require_business_access(
            db_session,
            business_id=uuid.uuid4(),
            authenticated_user_subject=" ",
        )

    assert error.value.status_code == 401
