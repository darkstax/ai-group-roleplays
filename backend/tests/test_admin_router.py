import pytest

from app.config import settings
from app.crypto import create_jwt, encrypt_admin_master, verify_password


async def _create_user(db, username: str, role: str = "user", encrypted_recovery_key: str | None = None) -> int:
    cursor = await db.execute(
        """
        INSERT INTO users (username, password_hash, role, encrypted_blob, salt, iv, encrypted_recovery_key)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (username, "hashed-password", role, "old-blob", "old-salt", "old-iv", encrypted_recovery_key),
    )
    await db.commit()
    return cursor.lastrowid


@pytest.mark.asyncio
async def test_reset_with_recovery_requires_authentication(client, test_db, monkeypatch):
    monkeypatch.setattr(settings, "admin_master_key", "test-admin-master-key")
    recovery_key = "recovery-secret"
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)
    user_id = await _create_user(test_db, "target-user", encrypted_recovery_key=encrypted_key)

    response = await client.post(
        f"/api/admin/users/{user_id}/reset-with-recovery",
        json={
            "recovery_key": recovery_key,
            "new_password": "new-password",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authenticated"


@pytest.mark.asyncio
async def test_reset_with_recovery_rejects_non_elevated_admin(client, test_db, monkeypatch):
    monkeypatch.setattr(settings, "admin_master_key", "test-admin-master-key")
    recovery_key = "recovery-secret"
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)
    user_id = await _create_user(test_db, "target-user", encrypted_recovery_key=encrypted_key)
    admin_id = await _create_user(test_db, "plain-admin", role="admin")
    token = create_jwt(
        {"sub": str(admin_id), "role": "admin", "auth_level": "normal", "auth_method": "password"}
    )

    response = await client.post(
        f"/api/admin/users/{user_id}/reset-with-recovery",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "recovery_key": recovery_key,
            "new_password": "new-password",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Elevated auth required"


@pytest.mark.asyncio
async def test_reset_with_recovery_allows_elevated_admin(client, test_db, monkeypatch):
    monkeypatch.setattr(settings, "admin_master_key", "test-admin-master-key")
    recovery_key = "recovery-secret"
    encrypted_key = encrypt_admin_master(recovery_key, settings.admin_master_key)
    user_id = await _create_user(test_db, "target-user", encrypted_recovery_key=encrypted_key)
    admin_id = await _create_user(test_db, "elevated-admin", role="admin")
    token = create_jwt(
        {"sub": str(admin_id), "role": "admin", "auth_level": "elevated", "auth_method": "password"}
    )

    response = await client.post(
        f"/api/admin/users/{user_id}/reset-with-recovery",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "recovery_key": recovery_key,
            "new_password": "new-password",
            "new_encrypted_blob": "new-blob",
            "salt": "new-salt",
            "iv": "new-iv",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "note": "Password and encrypted data reset.",
    }

    rows = await test_db.execute_fetchall(
        "SELECT password_hash, encrypted_blob, salt, iv, encrypted_recovery_key FROM users WHERE id = ?",
        (user_id,),
    )
    assert len(rows) == 1
    assert rows[0]["encrypted_blob"] == "new-blob"
    assert rows[0]["salt"] == "new-salt"
    assert rows[0]["iv"] == "new-iv"
    assert rows[0]["encrypted_recovery_key"] is None
    assert verify_password("new-password", rows[0]["password_hash"])
