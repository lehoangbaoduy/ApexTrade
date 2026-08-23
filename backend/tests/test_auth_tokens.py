from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.auth.tokens import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.core.settings import get_settings


def test_access_token_round_trips_user_id():
    token = create_access_token(user_id="user-123")
    claims = decode_access_token(token)
    assert claims["sub"] == "user-123"


def test_access_token_has_short_expiry_in_the_future():
    token = create_access_token(user_id="user-123")
    claims = decode_access_token(token)
    exp = datetime.fromtimestamp(claims["exp"], tz=UTC)
    assert datetime.now(UTC) < exp < datetime.now(UTC) + timedelta(minutes=30)


def test_decode_access_token_rejects_expired_token():
    expired = jwt.encode(
        {"sub": "user-123", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired)


def test_decode_access_token_rejects_tampered_signature():
    token = create_access_token(user_id="user-123")
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(tampered)


def test_generate_refresh_token_is_unpredictable_and_long():
    token_a = generate_refresh_token()
    token_b = generate_refresh_token()
    assert token_a != token_b
    assert len(token_a) >= 32


def test_hash_refresh_token_is_deterministic_and_not_reversible_looking():
    token = generate_refresh_token()
    hashed_a = hash_refresh_token(token)
    hashed_b = hash_refresh_token(token)
    assert hashed_a == hashed_b
    assert hashed_a != token
