from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.security.authentication import verify_clerk_token


@pytest.fixture
def clerk_keys(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    monkeypatch.setenv("CLERK_JWT_KEY", public_pem)
    monkeypatch.setenv("CLERK_ISSUER", "https://example.clerk.accounts.dev")
    monkeypatch.setenv("CLERK_AUTHORIZED_PARTIES", "https://bankready.example")
    return private_pem


def make_token(private_key, **overrides):
    now = datetime.now(UTC)
    claims = {
        "iss": "https://example.clerk.accounts.dev",
        "sub": "user_test_123",
        "sid": "sess_test_123",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "azp": "https://bankready.example",
    }
    claims.update(overrides)
    return jwt.encode(claims, private_key, algorithm="RS256")


def test_valid_clerk_token_returns_verified_identity(clerk_keys):
    user = verify_clerk_token(make_token(clerk_keys))
    assert user.subject == "user_test_123"
    assert user.session_id == "sess_test_123"


def test_wrong_issuer_is_rejected(clerk_keys):
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(make_token(clerk_keys, iss="https://attacker.example"))
    assert error.value.status_code == 401


def test_expired_token_is_rejected(clerk_keys):
    expired = datetime.now(UTC) - timedelta(minutes=5)
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(make_token(clerk_keys, exp=expired))
    assert error.value.status_code == 401


def test_untrusted_authorized_party_is_rejected(clerk_keys):
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(make_token(clerk_keys, azp="https://attacker.example"))
    assert error.value.status_code == 401


def test_missing_authorized_party_is_rejected_in_production(clerk_keys, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(make_token(clerk_keys, azp=None))
    assert error.value.status_code == 401


def test_authorized_party_requires_allowlist_in_production(clerk_keys, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("CLERK_AUTHORIZED_PARTIES")
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(make_token(clerk_keys))
    assert error.value.status_code == 401


def test_missing_subject_is_rejected(clerk_keys):
    token = make_token(clerk_keys)
    decoded = jwt.decode(token, options={"verify_signature": False})
    decoded.pop("sub")
    unsigned = jwt.encode(decoded, clerk_keys, algorithm="RS256")
    with pytest.raises(HTTPException) as error:
        verify_clerk_token(unsigned)
    assert error.value.status_code == 401


def test_missing_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("CLERK_JWT_KEY", raising=False)
    monkeypatch.delenv("CLERK_ISSUER", raising=False)
    with pytest.raises(RuntimeError, match="not configured"):
        verify_clerk_token("not-a-token")
