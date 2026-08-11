import pytest

from app.config import settings
from app.crypto import create_access_token, encrypt_admin_master, hash_password, verify_password


async def _create_recoverable_user(db, recovery_key: str) -> int:
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)
    cursor = await db.execute(
        """
        INSERT INTO users (
            username, password_hash, encrypted_blob, salt, iv,
            encrypted_recovery_key, passkey_only_enabled,
            passkey_encrypted_blob_key, totp_secret, totp_enabled,
            passkey_credentials, passkey_enabled, ssh_public_keys
        )
        VALUES (?, ?, ?, ?, ?, ?, 1, ?, 'old-totp-secret', 1, '[{"credential_id":"old"}]', 1, '[{"public_key":"old"}]')
        """,
        (
            "recover-me",
            hash_password("old-password"),
            "old-blob",
            "old-salt",
            "old-iv",
            encrypted_key,
            "old-passkey-blob-key",
        ),
    )
    await db.commit()
    return cursor.lastrowid


@pytest.mark.asyncio
async def test_self_recovery_sets_new_password_and_clears_old_encrypted_data(
    client,
    test_db,
    monkeypatch,
):
    monkeypatch.setattr(settings, "admin_master_key", "test-admin-master-key")
    user_id = await _create_recoverable_user(test_db, "recovery-secret")
    room_cursor = await test_db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, ?, ?, ?)",
        (user_id, "old-room", "old-config", "old-config-iv"),
    )
    await test_db.execute(
        "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, ?, ?, ?, ?)",
        (room_cursor.lastrowid, "user", "用户", "old-message", "old-message-iv"),
    )
    await test_db.execute(
        """
        INSERT INTO refresh_tokens (jti, user_id, family_id, token_version, status, expires_at)
        VALUES ('old-jti', ?, 'old-family', 1, 'active', '2099-01-01T00:00:00+00:00')
        """,
        (user_id,),
    )
    await test_db.commit()

    old_access = create_access_token(user_id, "user", 1, auth_method="password")

    response = await client.post(
        "/api/auth/recovery",
        json={
            "username": "recover-me",
            "recovery_key": "recovery-secret",
            "new_password": "new-password",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "encrypted_data_cleared": True}
    user = (
        await test_db.execute_fetchall(
            """
            SELECT password_hash, encrypted_blob, salt, iv, encrypted_recovery_key,
                   passkey_only_enabled, passkey_encrypted_blob_key,
                   totp_secret, totp_enabled, passkey_credentials,
                   passkey_enabled, ssh_public_keys, auth_version
            FROM users WHERE id = ?
            """,
            (user_id,),
        )
    )[0]
    assert verify_password("new-password", user["password_hash"])
    assert not verify_password("old-password", user["password_hash"])
    assert user["encrypted_blob"] == "new-blob"
    assert user["salt"] == "new-salt"
    assert user["iv"] == "new-iv"
    assert user["encrypted_recovery_key"] is None
    assert user["passkey_only_enabled"] == 0
    assert user["passkey_encrypted_blob_key"] is None
    assert user["totp_secret"] is None
    assert user["totp_enabled"] == 0
    assert user["passkey_credentials"] == "[]"
    assert user["passkey_enabled"] == 0
    assert user["ssh_public_keys"] == "[]"
    assert user["auth_version"] == 2
    assert (await test_db.execute_fetchall("SELECT id FROM rooms WHERE user_id = ?", (user_id,))) == []
    assert (await test_db.execute_fetchall("SELECT id FROM messages")) == []
    refresh = (
        await test_db.execute_fetchall(
            "SELECT status, revocation_reason FROM refresh_tokens WHERE jti = 'old-jti'"
        )
    )[0]
    assert refresh["status"] == "revoked"
    assert refresh["revocation_reason"] == "account_recovery"
    revoked_access = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {old_access}"}
    )
    assert revoked_access.status_code == 401

    old_login = await client.post(
        "/api/auth/login",
        json={"username": "recover-me", "password": "old-password"},
    )
    assert old_login.status_code == 401
    new_login = await client.post(
        "/api/auth/login",
        json={"username": "recover-me", "password": "new-password"},
    )
    assert new_login.status_code == 200
    assert new_login.json()["encrypted_blob"] == "new-blob"


@pytest.mark.asyncio
async def test_self_recovery_rejects_short_password_before_mutation(
    client,
    test_db,
    monkeypatch,
):
    monkeypatch.setattr(settings, "admin_master_key", "test-admin-master-key")
    user_id = await _create_recoverable_user(test_db, "recovery-secret")

    response = await client.post(
        "/api/auth/recovery",
        json={
            "username": "recover-me",
            "recovery_key": "recovery-secret",
            "new_password": "short",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )

    assert response.status_code == 422
    user = (
        await test_db.execute_fetchall(
            "SELECT encrypted_blob, encrypted_recovery_key FROM users WHERE id = ?",
            (user_id,),
        )
    )[0]
    assert user["encrypted_blob"] == "old-blob"
    assert user["encrypted_recovery_key"] is not None
