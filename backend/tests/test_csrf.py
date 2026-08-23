from app.auth.csrf import generate_csrf_token, verify_csrf


def test_verify_csrf_accepts_matching_cookie_and_header():
    token = generate_csrf_token()
    assert verify_csrf(cookie_value=token, header_value=token) is True


def test_verify_csrf_rejects_mismatched_values():
    token = generate_csrf_token()
    other = generate_csrf_token()
    assert verify_csrf(cookie_value=token, header_value=other) is False


def test_verify_csrf_rejects_missing_header():
    token = generate_csrf_token()
    assert verify_csrf(cookie_value=token, header_value=None) is False


def test_verify_csrf_rejects_missing_cookie():
    token = generate_csrf_token()
    assert verify_csrf(cookie_value=None, header_value=token) is False


def test_generate_csrf_token_is_unpredictable():
    assert generate_csrf_token() != generate_csrf_token()
