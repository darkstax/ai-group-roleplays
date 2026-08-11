import pytest
from fastapi import HTTPException

from app.crypto import (
    create_access_token,
    create_jwt,
    create_refresh_token,
    decode_jwt,
    hash_password,
)
from app.routers.debug import _authorize_terminal_token
from app.services.auth_sessions import mark_refresh_rotated, revoke_refresh_family


async def _create_user(db, *, username: str, role: str = "user") -> int:
    cursor = await db.execute(
        """
        INSERT INTO users (
            username, password_hash, role, encrypted_blob, salt, iv,
            passkey_only_enabled, passkey_encrypted_blob_key
        )
        VALUES (?, ?, ?, 'blob', 'salt', 'iv', 1, 'old-blob-key')
        """,
        (username, hash_password("old-password"), role),
    )
    await db.commit()
    return cursor.lastrowid


@pytest.mark.asyncio
async def test_refresh_token_cannot_authenticate_as_api_bearer(client, test_db):
    user_id = await _create_user(test_db, username="refresh-as-access")
    refresh, *_ = create_refresh_token(user_id, "user", 1)

    response = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {refresh}"}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token type"


@pytest.mark.asyncio
async def test_auth_version_revokes_existing_access_token(client, test_db):
    user_id = await _create_user(test_db, username="versioned-user")
    legacy_token = create_jwt(
        {"sub": str(user_id), "role": "user", "auth_level": "normal"}
    )
    before = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {legacy_token}"}
    )
    assert before.status_code == 200

    await test_db.execute(
        "UPDATE users SET auth_version = auth_version + 1 WHERE id = ?", (user_id,)
    )
    await test_db.commit()

    after = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {legacy_token}"}
    )
    assert after.status_code == 401
    replacement = create_access_token(user_id, "user", 2, auth_method="password")
    current = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {replacement}"}
    )
    assert current.status_code == 200


@pytest.mark.asyncio
async def test_password_change_replaces_current_session_and_revokes_old_one(client, test_db):
    user_id = await _create_user(test_db, username="change-password")
    login = await client.post(
        "/api/auth/login",
        json={"username": "change-password", "password": "old-password"},
    )
    assert login.status_code == 200
    old_access = login.json()["token"]
    old_refresh = login.json()["refresh_token"]

    changed = await client.post(
        "/api/users/me/change-password",
        headers={"Authorization": f"Bearer {old_access}"},
        json={
            "old_password": "old-password",
            "new_password": "new-password",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )
    assert changed.status_code == 200
    new_access = changed.json()["token"]
    new_refresh = changed.json()["refresh_token"]
    assert decode_jwt(new_access)["auth_version"] == 2

    old_session = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {old_access}"}
    )
    assert old_session.status_code == 401
    current_session = await client.get(
        "/api/users/me", headers={"Authorization": f"Bearer {new_access}"}
    )
    assert current_session.status_code == 200
    old_refresh_result = await client.post(
        "/api/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert old_refresh_result.status_code == 401
    new_refresh_result = await client.post(
        "/api/auth/refresh", json={"refresh_token": new_refresh}
    )
    assert new_refresh_result.status_code == 200

    user = (
        await test_db.execute_fetchall(
            """
            SELECT auth_version, passkey_only_enabled, passkey_encrypted_blob_key
            FROM users WHERE id = ?
            """,
            (user_id,),
        )
    )[0]
    assert user["auth_version"] == 2
    assert user["passkey_only_enabled"] == 0
    assert user["passkey_encrypted_blob_key"] is None


@pytest.mark.asyncio
async def test_debug_terminal_authorization_uses_database_role_and_version(test_db):
    user_id = await _create_user(test_db, username="not-admin")
    forged_role = create_access_token(
        user_id,
        "admin",
        1,
        auth_level="elevated",
        auth_method="password",
    )
    with pytest.raises(HTTPException) as role_error:
        await _authorize_terminal_token(forged_role, test_db)
    assert role_error.value.status_code == 403

    admin_id = await _create_user(test_db, username="old-admin", role="admin")
    revoked = create_access_token(
        admin_id,
        "admin",
        1,
        auth_level="elevated",
        auth_method="password",
    )
    await test_db.execute("UPDATE users SET auth_version = 2 WHERE id = ?", (admin_id,))
    await test_db.commit()
    with pytest.raises(HTTPException) as version_error:
        await _authorize_terminal_token(revoked, test_db)
    assert version_error.value.status_code == 401


@pytest.mark.asyncio
async def test_mark_refresh_rotated_only_marks_active_tokens(test_db):
    user_id = await _create_user(test_db, username="rotated-guard")
    _, jti, family, _, _ = create_refresh_token(user_id, "user", 1)
    await test_db.execute(
        """
        INSERT INTO refresh_tokens (jti, user_id, family_id, token_version, status, expires_at)
        VALUES (?, ?, ?, 1, 'active', '2099-01-01T00:00:00+00:00')
        """,
        (jti, user_id, family),
    )
    await test_db.commit()

    await mark_refresh_rotated(
        test_db, jti=jti, replaced_by_jti="new-jti-1", rotated_at="2026-01-01T00:00:00+00:00"
    )
    # Rotating again must be a no-op: the row is no longer active
    await mark_refresh_rotated(
        test_db, jti=jti, replaced_by_jti="new-jti-2", rotated_at="2026-01-02T00:00:00+00:00"
    )

    row = (
        await test_db.execute_fetchall("SELECT * FROM refresh_tokens WHERE jti = ?", (jti,))
    )[0]
    assert row["status"] == "rotated"
    assert row["replaced_by_jti"] == "new-jti-1"
    assert row["rotated_at"] == "2026-01-01T00:00:00+00:00"


@pytest.mark.asyncio
async def test_revoke_refresh_family_preserves_reused_status(test_db):
    user_id = await _create_user(test_db, username="family-revoke")
    _, jti_active, family, _, _ = create_refresh_token(user_id, "user", 1)
    _, jti_reused, _, _, _ = create_refresh_token(
        user_id, "user", 1, family_id=family, token_version=2
    )
    await test_db.execute(
        """
        INSERT INTO refresh_tokens (jti, user_id, family_id, token_version, status, expires_at)
        VALUES (?, ?, ?, 1, 'active', '2099-01-01T00:00:00+00:00'),
               (?, ?, ?, 2, 'reused', '2099-01-01T00:00:00+00:00')
        """,
        (jti_active, user_id, family, jti_reused, user_id, family),
    )
    await test_db.commit()

    await revoke_refresh_family(
        test_db,
        family_id=family,
        revoked_at="2026-01-01T00:00:00+00:00",
        reason="test",
    )

    rows = await test_db.execute_fetchall(
        "SELECT jti, status FROM refresh_tokens WHERE family_id = ?", (family,)
    )
    by_jti = {r["jti"]: r for r in rows}
    assert by_jti[jti_active]["status"] == "revoked"
    assert by_jti[jti_reused]["status"] == "reused"
