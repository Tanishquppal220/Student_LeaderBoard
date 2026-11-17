import uuid
from datetime import timedelta

import pytest
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    verify_password,
)


def test_password_hashing_and_verification():
    """Test bcrypt hashing and password matching."""
    plain = "SuperSecretP@ssw0rd!"
    hashed = get_password_hash(plain)

    # Hash should not equal plain text
    assert hashed != plain
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

    # Correct password verifies True
    assert verify_password(plain, hashed) is True

    # Incorrect password verifies False
    assert verify_password("WrongPassword123", hashed) is False


def test_create_and_decode_access_token():
    """Test access token issuance, claims, and successful decode."""
    user_id = str(uuid.uuid4())
    data = {"sub": user_id, "role": "student"}

    token = create_access_token(data=data)
    assert isinstance(token, str)

    payload = decode_token(token)
    assert payload["sub"] == user_id
    assert payload["role"] == "student"
    assert payload["type"] == "access"
    assert "exp" in payload
    assert "iat" in payload


def test_create_and_decode_refresh_token():
    """Test refresh token issuance with distinct type claim."""
    user_id = str(uuid.uuid4())
    data = {"sub": user_id, "role": "admin"}

    token = create_refresh_token(data=data)
    payload = decode_token(token)

    assert payload["sub"] == user_id
    assert payload["role"] == "admin"
    assert payload["type"] == "refresh"


def test_expired_token_raises_jwt_error():
    """Test that expired tokens are strictly rejected."""
    user_id = str(uuid.uuid4())
    data = {"sub": user_id, "role": "student"}

    # Issue token that expired 10 minutes ago
    expired_token = create_access_token(
        data=data,
        expires_delta=timedelta(minutes=-10),
    )

    with pytest.raises(JWTError):
        decode_token(expired_token)


def test_tampered_token_raises_jwt_error():
    """Test that tampering with token payload invalidates cryptographic signature."""
    user_id = str(uuid.uuid4())
    token = create_access_token(data={"sub": user_id, "role": "student"})

    # Tamper with token string
    tampered_token = token[:-5] + "AAAAA"

    with pytest.raises(JWTError):
        decode_token(tampered_token)
