from shared.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_roundtrip():
    stored = hash_password("S3cret!Pass")
    assert stored.startswith("pbkdf2$")
    assert verify_password("S3cret!Pass", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("S3cret!Pass", "garbage")


def test_unique_hashes_per_password():
    assert hash_password("same-pass") != hash_password("same-pass")


def test_access_token_roundtrip():
    token = create_access_token(42, {"email": "a@b.c"})
    payload = decode_token(token, expected_type="access")
    assert payload["sub"] == "42"
    assert payload["email"] == "a@b.c"


def test_refresh_token_type_guard():
    import pytest

    from shared.core.errors import UnauthorizedError

    token = create_refresh_token(7)
    payload = decode_token(token, expected_type="refresh")
    assert payload["sub"] == "7"
    with pytest.raises(UnauthorizedError):
        decode_token(token, expected_type="access")


def test_decode_rejects_garbage():
    import pytest

    from shared.core.errors import UnauthorizedError

    with pytest.raises(UnauthorizedError):
        decode_token("not.a.jwt")
