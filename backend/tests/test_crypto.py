import pytest
from app.crypto import (
    hash_password, verify_password,
    create_jwt, create_refresh_token, decode_jwt,
    encrypt_admin_master, decrypt_admin_master,
    generate_recovery_key, generate_first_admin_token,
)


def test_hash_and_verify_password():
    pw = "my-secure-password"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_create_and_decode():
    payload = {"sub": "1", "role": "user", "auth_level": "normal", "auth_method": "password"}
    token = create_jwt(payload)
    decoded = decode_jwt(token)
    assert decoded["sub"] == "1"
    assert decoded["role"] == "user"
    assert decoded["auth_level"] == "normal"
    assert "exp" in decoded


def test_jwt_invalid_token():
    from app.crypto import JWTError
    with pytest.raises(JWTError):
        decode_jwt("invalid.token.here")


def test_refresh_token_contains_lineage_claims():
    token, jti, family_id, version, expires_at = create_refresh_token(7, "user")
    decoded = decode_jwt(token)
    assert decoded["sub"] == "7"
    assert decoded["type"] == "refresh"
    assert decoded["jti"] == jti
    assert decoded["family"] == family_id
    assert decoded["version"] == version == 1
    assert decoded["auth_version"] == 1
    assert expires_at.tzinfo is not None


def test_encrypt_decrypt_admin_master():
    master_key = "test-master-key-32bytes!!!!!!!!!!"
    plaintext = "my-recovery-key-data"
    encrypted = encrypt_admin_master(plaintext, master_key)
    assert encrypted != plaintext
    decrypted = decrypt_admin_master(encrypted, master_key)
    assert decrypted == plaintext


def test_generate_recovery_key():
    key = generate_recovery_key()
    assert isinstance(key, str)
    assert len(key) == 43  # base64url of 32 bytes


def test_generate_first_admin_token():
    token = generate_first_admin_token()
    assert isinstance(token, str)
    assert len(token) > 20
