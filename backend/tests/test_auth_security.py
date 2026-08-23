from app.auth.security import hash_password, verify_password


def test_verify_password_accepts_correct_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("correct-horse-battery-staple", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("wrong-password-entirely", hashed) is False


def test_hash_password_is_not_the_plaintext():
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed != "correct-horse-battery-staple"


def test_hash_password_is_salted_differently_each_time():
    hashed_a = hash_password("same-password-both-times")
    hashed_b = hash_password("same-password-both-times")
    assert hashed_a != hashed_b
