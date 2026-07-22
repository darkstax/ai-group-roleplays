import base64
import json
from types import SimpleNamespace

import pyotp
import pytest

from app.crypto import decode_jwt, generate_totp_secret, hash_password
from app.routers import passkey as passkey_router


async def _assert_refreshable_session(client, test_db, body: dict, auth_method: str) -> None:
    refresh_token = body.get("refresh_token")
    assert isinstance(refresh_token, str) and refresh_token
    claims = decode_jwt(refresh_token)
    assert claims["auth_method"] == auth_method

    stored = await test_db.execute_fetchall(
        "SELECT status FROM refresh_tokens WHERE jti = ?",
        (claims["jti"],),
    )
    assert len(stored) == 1
    assert stored[0]["status"] == "active"

    rotated = await client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert rotated.status_code == 200
    assert decode_jwt(rotated.json()["token"])["auth_method"] == auth_method
    assert decode_jwt(rotated.json()["refresh_token"])["auth_method"] == auth_method


@pytest.mark.asyncio
async def test_registration_issues_tracked_refresh_session(client, test_db):
    await test_db.execute(
        "INSERT INTO invite_codes (code) VALUES (?)",
        ("registration-invite",),
    )
    await test_db.commit()

    response = await client.post(
        "/api/auth/register",
        json={
            "username": "registered-user",
            "password": "password123",
            "invite_code": "registration-invite",
            "encrypted_blob": "blob",
            "salt": "salt",
            "iv": "iv",
        },
    )

    assert response.status_code == 200
    await _assert_refreshable_session(client, test_db, response.json(), "password")


@pytest.mark.asyncio
async def test_totp_login_issues_tracked_refresh_session(client, test_db):
    secret = generate_totp_secret()
    await test_db.execute(
        """
        INSERT INTO users (
            username, password_hash, encrypted_blob, salt, iv,
            totp_secret, totp_enabled
        )
        VALUES (?, ?, 'blob', 'salt', 'iv', ?, 1)
        """,
        ("totp-user", hash_password("password123"), secret),
    )
    await test_db.commit()

    response = await client.post(
        "/api/auth/login/totp",
        json={"username": "totp-user", "code": pyotp.TOTP(secret).now()},
    )

    assert response.status_code == 200
    await _assert_refreshable_session(client, test_db, response.json(), "totp")


@pytest.mark.asyncio
async def test_passkey_login_persists_sign_count_and_refresh_session(
    client,
    test_db,
    monkeypatch,
):
    credential_id = base64.urlsafe_b64encode(b"credential-id").rstrip(b"=").decode()
    public_key = base64.urlsafe_b64encode(b"public-key").rstrip(b"=").decode()
    credentials = [{
        "credential_id": credential_id,
        "public_key": public_key,
        "sign_count": 1,
    }]
    await test_db.execute(
        """
        INSERT INTO users (
            username, password_hash, encrypted_blob, salt, iv,
            passkey_credentials, passkey_enabled
        )
        VALUES (?, ?, 'blob', 'salt', 'iv', ?, 1)
        """,
        ("passkey-user", hash_password("password123"), json.dumps(credentials)),
    )
    await test_db.commit()

    passkey_router._set_challenge("auth:passkey-user", b"challenge")
    monkeypatch.setattr(
        passkey_router,
        "verify_authentication_response",
        lambda **_kwargs: SimpleNamespace(new_sign_count=7),
    )
    response = await client.post(
        "/api/auth/passkey/login/verify",
        json={
            "username": "passkey-user",
            "credential": {"id": credential_id, "rawId": credential_id, "response": {}},
        },
    )

    assert response.status_code == 200
    await _assert_refreshable_session(client, test_db, response.json(), "passkey")
    row = (
        await test_db.execute_fetchall(
            "SELECT passkey_credentials FROM users WHERE username = ?",
            ("passkey-user",),
        )
    )[0]
    assert json.loads(row["passkey_credentials"])[0]["sign_count"] == 7
