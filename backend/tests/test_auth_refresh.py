import pytest

from app.crypto import decode_jwt, hash_password


async def _create_user(
    db,
    username: str = "refresh-user",
    password: str = "password123",
    role: str = "user",
) -> int:
    cursor = await db.execute(
        """
        INSERT INTO users (username, password_hash, role, encrypted_blob, salt, iv)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (username, hash_password(password), role, "blob", "salt", "iv"),
    )
    await db.commit()
    return cursor.lastrowid


@pytest.mark.asyncio
async def test_refresh_rotates_token_and_invalidates_old_one(client, test_db):
    await _create_user(test_db)
    login = await client.post("/api/auth/login", json={"username": "refresh-user", "password": "password123"})
    assert login.status_code == 200

    first_refresh = login.json()["refresh_token"]
    first_claims = decode_jwt(first_refresh)
    assert first_claims["auth_method"] == "password"

    refresh = await client.post("/api/auth/refresh", json={"refresh_token": first_refresh})
    assert refresh.status_code == 200
    body = refresh.json()
    assert "token" in body
    assert "refresh_token" in body
    assert decode_jwt(body["token"])["auth_method"] == "password"

    second_claims = decode_jwt(body["refresh_token"])
    assert second_claims["jti"] != first_claims["jti"]
    assert second_claims["family"] == first_claims["family"]
    assert second_claims["version"] == first_claims["version"] + 1
    assert second_claims["auth_method"] == "password"

    rows = await test_db.execute_fetchall(
        "SELECT jti, status, replaced_by_jti FROM refresh_tokens WHERE family_id = ? ORDER BY token_version",
        (first_claims["family"],),
    )
    assert [row["status"] for row in rows] == ["rotated", "active"]
    assert rows[0]["replaced_by_jti"] == second_claims["jti"]

    replay = await client.post("/api/auth/refresh", json={"refresh_token": first_refresh})
    assert replay.status_code == 401


@pytest.mark.asyncio
async def test_refresh_preserves_factor_separation_for_admin_elevation(client, test_db):
    await _create_user(test_db, username="refresh-admin", role="admin")
    login = await client.post(
        "/api/auth/login",
        json={"username": "refresh-admin", "password": "password123"},
    )
    refresh = await client.post(
        "/api/auth/refresh",
        json={"refresh_token": login.json()["refresh_token"]},
    )

    refreshed_access = refresh.json()["token"]
    assert decode_jwt(refreshed_access)["auth_method"] == "password"
    upgrade = await client.post(
        "/api/auth/admin/upgrade",
        headers={"Authorization": f"Bearer {refreshed_access}"},
        json={"method": "password", "password": "password123"},
    )

    assert upgrade.status_code == 400
    assert upgrade.json()["detail"] == "Must use a different factor than login method"


@pytest.mark.asyncio
async def test_refresh_reuse_revokes_entire_family(client, test_db):
    await _create_user(test_db, username="reuse-user")
    login = await client.post("/api/auth/login", json={"username": "reuse-user", "password": "password123"})
    first_refresh = login.json()["refresh_token"]

    refresh = await client.post("/api/auth/refresh", json={"refresh_token": first_refresh})
    assert refresh.status_code == 200
    second_refresh = refresh.json()["refresh_token"]
    family_id = decode_jwt(second_refresh)["family"]

    replay = await client.post("/api/auth/refresh", json={"refresh_token": first_refresh})
    assert replay.status_code == 401

    family_rows = await test_db.execute_fetchall(
        "SELECT status, revocation_reason FROM refresh_tokens WHERE family_id = ? ORDER BY token_version",
        (family_id,),
    )
    assert all(row["status"] in {"reused", "revoked"} for row in family_rows)
    assert any(row["revocation_reason"] == "refresh token reuse detected" for row in family_rows)

    chained_refresh = await client.post("/api/auth/refresh", json={"refresh_token": second_refresh})
    assert chained_refresh.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_refresh_family(client, test_db):
    await _create_user(test_db, username="logout-user")
    login = await client.post("/api/auth/login", json={"username": "logout-user", "password": "password123"})
    refresh_token = login.json()["refresh_token"]
    family_id = decode_jwt(refresh_token)["family"]

    logout = await client.post("/api/auth/logout", json={"refresh_token": refresh_token})
    assert logout.status_code == 200
    assert logout.json() == {"ok": True}

    family_rows = await test_db.execute_fetchall(
        "SELECT status, revocation_reason FROM refresh_tokens WHERE family_id = ?",
        (family_id,),
    )
    assert family_rows
    assert all(row["status"] == "revoked" for row in family_rows)
    assert all(row["revocation_reason"] == "logout" for row in family_rows)

    refresh = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh.status_code == 401
