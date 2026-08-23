import pytest
from pydantic import ValidationError

from app.auth.schemas import LoginRequest, ResetPasswordRequest


def test_login_request_accepts_valid_email_and_password():
    req = LoginRequest(email="trader@example.com", password="a-long-enough-password")
    assert req.email == "trader@example.com"


def test_login_request_rejects_invalid_email():
    with pytest.raises(ValidationError):
        LoginRequest(email="not-an-email", password="a-long-enough-password")


def test_reset_password_request_rejects_short_password():
    with pytest.raises(ValidationError):
        ResetPasswordRequest(token="sometoken", new_password="short1")


def test_reset_password_request_accepts_12_char_password():
    req = ResetPasswordRequest(token="sometoken", new_password="exactly12chr")
    assert req.new_password == "exactly12chr"
