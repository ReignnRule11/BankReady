import os
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError


@dataclass(frozen=True)
class AuthenticatedUser:
    subject: str
    session_id: str | None = None


bearer_scheme = HTTPBearer(auto_error=False)


def verify_clerk_token(token: str) -> AuthenticatedUser:
    """Verify a Clerk RS256 session token using the configured PEM public key."""
    public_key = os.getenv("CLERK_JWT_KEY")
    issuer = os.getenv("CLERK_ISSUER")
    if not public_key or not issuer:
        raise RuntimeError("Clerk authentication is not configured")

    try:
        claims = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(status_code=401, detail="Token subject is missing")

    authorized_party = claims.get("azp")
    if authorized_party_is_invalid(authorized_party):
        raise HTTPException(status_code=401, detail="Untrusted token origin")

    session_id = claims.get("sid")
    return AuthenticatedUser(
        subject=subject, session_id=session_id if isinstance(session_id, str) else None
    )


def authorized_party_is_invalid(authorized_party: object) -> bool:
    """Require a configured, matching azp claim in production."""
    allowed = {
        origin.strip()
        for origin in os.getenv("CLERK_AUTHORIZED_PARTIES", "").split(",")
        if origin.strip()
    }
    production = os.getenv("APP_ENV", "development").strip().lower() == "production"
    if production:
        return (
            not isinstance(authorized_party, str)
            or not allowed
            or authorized_party not in allowed
        )
    if authorized_party is None:
        return False
    return not isinstance(authorized_party, str) or authorized_party not in allowed


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> AuthenticatedUser:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Bearer authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_clerk_token(credentials.credentials)
