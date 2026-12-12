import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import Base, Business, BusinessMembership
from app.security.authorization import require_business_access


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


def add_member(session: Session, role: str = "owner") -> tuple[Business, BusinessMembership]:
    business = Business(name="Test Shop", currency="NGN")
    session.add(business)
    session.flush()
    membership = BusinessMembership(
        business_id=business.id,
        user_subject="idp|user-123",
        role=role,
    )
    session.add(membership)
    session.commit()
    return business, membership


def test_member_can_access_their_business(session: Session) -> None:
    business, membership = add_member(session)

    result = require_business_access(
        session,
        business_id=business.id,
        authenticated_user_subject="idp|user-123",
        allowed_roles={"owner", "admin"},
    )

    assert result.id == membership.id


def test_user_without_membership_gets_not_found(session: Session) -> None:
    business, _ = add_member(session)

    with pytest.raises(HTTPException) as error:
        require_business_access(
            session,
            business_id=business.id,
            authenticated_user_subject="idp|another-user",
        )

    assert error.value.status_code == 404


def test_member_of_another_business_cannot_access_target(session: Session) -> None:
    first, _ = add_member(session)
    second = Business(name="Other Shop", currency="NGN")
    session.add(second)
    session.commit()

    with pytest.raises(HTTPException) as error:
        require_business_access(
            session,
            business_id=second.id,
            authenticated_user_subject="idp|user-123",
        )

    assert error.value.status_code == 404
    assert first.id != second.id


def test_viewer_cannot_use_owner_or_bookkeeper_operation(session: Session) -> None:
    business, _ = add_member(session, role="viewer")

    with pytest.raises(HTTPException) as error:
        require_business_access(
            session,
            business_id=business.id,
            authenticated_user_subject="idp|user-123",
            allowed_roles={"owner", "admin", "bookkeeper"},
        )

    assert error.value.status_code == 403


def test_empty_authenticated_subject_is_rejected(session: Session) -> None:
    with pytest.raises(HTTPException) as error:
        require_business_access(
            session,
            business_id=uuid.uuid4(),
            authenticated_user_subject=" ",
        )

    assert error.value.status_code == 401


def test_unknown_allowed_role_is_a_programming_error(session: Session) -> None:
    business, _ = add_member(session)

    with pytest.raises(ValueError, match="Unknown business role"):
        require_business_access(
            session,
            business_id=business.id,
            authenticated_user_subject="idp|user-123",
            allowed_roles={"superuser"},
        )
