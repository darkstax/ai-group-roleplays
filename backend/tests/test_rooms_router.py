import pytest

from app.crypto import create_jwt


async def _create_user(db, username: str) -> int:
    cursor = await db.execute(
        """
        INSERT INTO users (username, password_hash, encrypted_blob, salt, iv)
        VALUES (?, 'hash', '{}', 'salt', 'iv')
        """,
        (username,),
    )
    await db.commit()
    return cursor.lastrowid


@pytest.mark.asyncio
async def test_message_update_persists_ciphertext_for_room_owner(client, test_db):
    user_id = await _create_user(test_db, "message-owner")
    room = await test_db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, 'room', 'config', 'iv')",
        (user_id,),
    )
    message = await test_db.execute(
        "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, 'assistant', 'Alice', 'old', 'old-iv')",
        (room.lastrowid,),
    )
    await test_db.commit()
    token = create_jwt({"sub": str(user_id), "role": "user", "auth_level": "normal"})

    response = await client.put(
        f"/api/rooms/{room.lastrowid}/messages/{message.lastrowid}",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "new-ciphertext", "iv": "new-iv"},
    )

    assert response.status_code == 200
    row = (
        await test_db.execute_fetchall(
            "SELECT content, iv FROM messages WHERE id = ?",
            (message.lastrowid,),
        )
    )[0]
    assert row["content"] == "new-ciphertext"
    assert row["iv"] == "new-iv"


@pytest.mark.asyncio
async def test_message_update_hides_other_users_messages(client, test_db):
    owner_id = await _create_user(test_db, "owner")
    other_id = await _create_user(test_db, "other")
    room = await test_db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, 'room', 'config', 'iv')",
        (owner_id,),
    )
    message = await test_db.execute(
        "INSERT INTO messages (room_id, role, speaker, content, iv) VALUES (?, 'assistant', 'Alice', 'old', 'old-iv')",
        (room.lastrowid,),
    )
    await test_db.commit()
    token = create_jwt({"sub": str(other_id), "role": "user", "auth_level": "normal"})

    response = await client.put(
        f"/api/rooms/{room.lastrowid}/messages/{message.lastrowid}",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "stolen", "iv": "stolen-iv"},
    )

    assert response.status_code == 404
