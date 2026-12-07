import pytest

from app.auth.security import hash_password, verify_password


def test_password_hash_is_salted_and_verifies():
    first = hash_password("Correct-Horse-Battery-42!")
    second = hash_password("Correct-Horse-Battery-42!")
    assert first != second
    assert verify_password("Correct-Horse-Battery-42!", first)
    assert not verify_password("wrong-password-123", first)


def test_short_password_is_rejected():
    with pytest.raises(ValueError):
        hash_password("short")


def test_malformed_hash_fails_closed():
    assert not verify_password("anything", "not-a-valid-hash")
