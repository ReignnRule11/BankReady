"""Server-side verification of Supabase Auth access tokens."""

from dataclasses import dataclass
from urllib.error import URLError

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError, PyJWTError

from app.config import get_supabase_audience, get_supabase_issuer, get_supabase_jwks_url

ALLOWED_ALGORITHMS = ["ES256", "RS256"]
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Identity claims accepted only after cryptographic token verification."""

    subject: str
    email: str | None = None
    role: str | None = None


def verify_supabase_access_token(
    token: str,
    *,
    jwks_client: PyJWKClient | None = None,
    issuer: str | None = None,
    audience: str | None = None,
) -> AuthenticatedUser:
    """Verify signature and required claims against the project's asymmetric JWKS.

    Authorization decisions must use the verified subject and current database
    membership. JWT metadata and role claims are not business permissions.
    """
    expected_issuer = issuer or get_supabase_issuer()
    expected_audience = audience or get_supabase_audience()
    client = jwks_client or PyJWKClient(get_supabase_jwks_url(), timeout=5)

    try:
        signing_key = client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=ALLOWED_ALGORITHMS,
            audience=expected_audience,
            issuer=expected_issuer,
            options={"require": ["exp", "iat", "iss", "sub", "aud"]},
        )
    except PyJWKClientConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity verification service temporarily unavailable",
        ) from exc
    except (PyJWTError, PyJWKClientError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity verification service temporarily unavailable",
        ) from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has no valid subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    email = claims.get("email")
    role = claims.get("role")
    return AuthenticatedUser(
        subject=subject,
        email=email if isinstance(email, str) else None,
        role=role if isinstance(role, str) else None,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """FastAPI dependency that rejects requests without a verified bearer token."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return verify_supabase_access_token(credentials.credentials)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider is not configured",
        ) from exc
