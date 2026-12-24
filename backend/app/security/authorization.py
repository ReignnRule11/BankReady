import uuid
from collections.abc import Collection

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import BusinessMembership


def require_business_access(
    session: Session,
    *,
    business_id: uuid.UUID,
    authenticated_user_subject: str,
    allowed_roles: Collection[str] | None = None,
) -> BusinessMembership:
    """Resolve access only from a verified identity and a current DB membership."""
    if not authenticated_user_subject or not authenticated_user_subject.strip():
        raise HTTPException(status_code=401, detail="Authenticated identity required")

    # RLS reads this transaction-local value. It is set from the verified token,
    # never from request data, before querying the protected membership table.
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.user_subject', :subject, true)"),
            {"subject": authenticated_user_subject},
        )

    membership = (
        session.query(BusinessMembership)
        .filter_by(
            business_id=business_id,
            user_subject=authenticated_user_subject,
        )
        .one_or_none()
    )

    if membership is None:
        # Avoid disclosing whether a business exists to a non-member.
        raise HTTPException(status_code=404, detail="Business not found")

    if allowed_roles is not None and membership.role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Insufficient business permissions")

    return membership
