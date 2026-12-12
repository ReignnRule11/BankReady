from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessMembership


BUSINESS_ROLES = frozenset({"owner", "admin", "bookkeeper", "viewer"})


def require_business_access(
    session: Session,
    *,
    business_id: UUID,
    authenticated_user_subject: str,
    allowed_roles: set[str] | frozenset[str] | None = None,
) -> BusinessMembership:
    """Return a user's membership or reject access to the requested business.

    ``authenticated_user_subject`` must come from a verified server-side identity
    provider integration. Never pass a subject supplied directly by the client.
    A missing membership returns 404 to avoid disclosing whether another
    business exists. A member with an insufficient role receives 403.
    """
    if not authenticated_user_subject.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    membership = session.scalar(
        select(BusinessMembership).where(
            BusinessMembership.business_id == business_id,
            BusinessMembership.user_subject == authenticated_user_subject,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found",
        )

    if allowed_roles is not None:
        unknown_roles = set(allowed_roles) - BUSINESS_ROLES
        if unknown_roles:
            raise ValueError(f"Unknown business role(s): {', '.join(sorted(unknown_roles))}")
        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient business permissions",
            )

    return membership
