import pytest

from app.config import settings
from app.crypto import decode_jwt


@pytest.mark.asyncio
async def test_setup_rejects_short_password_without_consuming_token(client, monkeypatch):
    monkeypatch.setattr(settings, "first_admin_token", "setup-token")

    response = await client.post(
        "/api/setup/init",
        json={
            "token": "setup-token",
            "username": "admin",
            "password": "short",
            "encrypted_blob": "blob",
            "salt": "salt",
            "iv": "iv",
        },
    )

    assert response.status_code == 422
    assert settings.first_admin_token == "setup-token"


@pytest.mark.asyncio
async def test_setup_token_is_invalidated_after_admin_init(client, test_db, monkeypatch):
    monkeypatch.setattr(settings, "first_admin_token", "setup-token")

    response = await client.post(
        "/api/setup/init",
        json={
            "token": "setup-token",
            "username": "admin",
            "password": "strong-password",
            "encrypted_blob": "blob",
            "salt": "salt",
            "iv": "iv",
        },
    )

    assert response.status_code == 200
    assert settings.first_admin_token == ""
    refresh_token = response.json()["refresh_token"]
    refresh_claims = decode_jwt(refresh_token)
    assert refresh_claims["auth_method"] == "password"
    tracked = await test_db.execute_fetchall(
        "SELECT status FROM refresh_tokens WHERE jti = ?",
        (refresh_claims["jti"],),
    )
    assert len(tracked) == 1
    assert tracked[0]["status"] == "active"

    refreshed = await client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refreshed.status_code == 200

    second = await client.post(
        "/api/setup/init",
        json={
            "token": "setup-token",
            "username": "admin2",
            "password": "strong-password",
            "encrypted_blob": "blob",
            "salt": "salt",
            "iv": "iv",
        },
    )

    assert second.status_code == 400
    assert second.json()["detail"] == "Setup token is not configured or has already been used"
