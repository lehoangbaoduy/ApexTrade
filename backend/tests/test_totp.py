import pyotp

from app.auth.totp import generate_totp_secret, provisioning_uri, verify_totp_code


def test_generate_totp_secret_is_valid_base32():
    secret = generate_totp_secret()
    pyotp.TOTP(secret)  # raises if not valid base32


def test_verify_totp_code_accepts_current_code():
    secret = generate_totp_secret()
    current_code = pyotp.TOTP(secret).now()
    assert verify_totp_code(secret, current_code) is True


def test_verify_totp_code_rejects_wrong_code():
    secret = generate_totp_secret()
    assert verify_totp_code(secret, "000000") is False


def test_provisioning_uri_contains_issuer_and_account():
    secret = generate_totp_secret()
    uri = provisioning_uri(secret, account_email="trader@example.com")
    assert "ApexTrade" in uri
    assert "trader%40example.com" in uri or "trader@example.com" in uri
