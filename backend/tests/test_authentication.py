from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.security.authentication import verify_supabase_access_token

ISSUER = "https://bankready-test.supabase.co/auth/v1"
AUDIENCE = "authenticated"


class StubJwksClient:
    def __init__(self, public_key: str) -> None:
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token: str) -> SimpleNamespace:
        return SimpleNamespace(key=self.public_key)


@pytest.fixture
def signing_keys() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return private_pem, public_pem


def make_token(
    private_key: str,
    *,
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    subject: str = "user-123",
    expires_delta: timedelta = timedelta(minutes=5),
    algorithm: str = "RS256",
) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "role": "authenticated",
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(claims, private_key, algorithm=algorithm)


def verify(token: str, public_key: str):
    return verify_supabase_access_token(
        token,
        jwks_client=StubJwksClient(public_key),
        issuer=ISSUER,
        audience=AUDIENCE,
    )


def test_valid_supabase_token_returns_verified_subject(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    user = verify(make_token(private_key), public_key)

    assert user.subject == "user-123"
    assert user.role == "authenticated"


def test_wrong_issuer_is_rejected(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    with pytest.raises(HTTPException) as error:
        verify(make_token(private_key, issuer="https://attacker.example/auth/v1"), public_key)
    assert error.value.status_code == 401


def test_wrong_audience_is_rejected(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    with pytest.raises(HTTPException) as error:
        verify(make_token(private_key, audience="anon"), public_key)
    assert error.value.status_code == 401


def test_expired_token_is_rejected(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    with pytest.raises(HTTPException) as error:
        verify(make_token(private_key, expires_delta=timedelta(seconds=-5)), public_key)
    assert error.value.status_code == 401


def test_invalid_signature_is_rejected(
    signing_keys: tuple[str, str],
) -> None:
    private_key, _ = signing_keys
    other_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_public = other_private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    with pytest.raises(HTTPException) as error:
        verify(make_token(private_key), other_public)
    assert error.value.status_code == 401


def test_shared_secret_algorithm_is_rejected(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    token = make_token(private_key, algorithm="HS256")
    with pytest.raises(HTTPException) as error:
        verify(token, public_key)
    assert error.value.status_code == 401


def test_empty_subject_is_rejected(signing_keys: tuple[str, str]) -> None:
    private_key, public_key = signing_keys
    with pytest.raises(HTTPException) as error:
        verify(make_token(private_key, subject=" "), public_key)
    assert error.value.status_code == 401


def test_private_identity_route_rejects_missing_bearer_token() -> None:
    response = TestClient(app).get("/auth/me")
    assert response.status_code == 401
