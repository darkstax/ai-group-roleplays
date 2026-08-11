import pytest

from app.crypto import create_jwt


def _auth_headers(user_id: int) -> dict[str, str]:
    token = create_jwt({"sub": str(user_id), "role": "user", "auth_level": "normal", "auth_method": "password"})
    return {"Authorization": f"Bearer {token}"}


async def _create_user(db, user_id: int, username: str):
    await db.execute(
        "INSERT INTO users (id, username, password_hash, encrypted_blob, salt, iv, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (user_id, username, "hash", "blob", "salt", "iv", "user"),
    )
    await db.commit()


@pytest.mark.asyncio
async def test_identical_character_cards_share_one_content_blob(client, test_db):
    await _create_user(test_db, 1, "alice")
    await _create_user(test_db, 2, "bob")

    payload = {
        "name": "Different display name",
        "card_text": "same public character card",
        "model": "",
        "temperature": 0.7,
        "avatar_url": "",
        "allow_relay": True,
    }

    first = await client.post("/api/characters", headers=_auth_headers(1), json={**payload, "name": "Alice Copy"})
    second = await client.post("/api/characters", headers=_auth_headers(2), json={**payload, "name": "Bob Copy"})

    assert first.status_code == 200
    assert second.status_code == 200

    blobs = await test_db.execute_fetchall("SELECT kind, content_text, ref_count FROM content_blobs")
    assert len(blobs) == 1
    assert blobs[0]["kind"] == "character_card"
    assert blobs[0]["content_text"] == "same public character card"
    assert blobs[0]["ref_count"] == 2

    chars = await test_db.execute_fetchall("SELECT user_id, name, blob_id FROM characters ORDER BY user_id")
    assert [row["name"] for row in chars] == ["Alice Copy", "Bob Copy"]
    assert chars[0]["blob_id"] == chars[1]["blob_id"]


@pytest.mark.asyncio
async def test_identical_world_books_share_one_content_blob(client, test_db):
    await _create_user(test_db, 1, "alice")
    await _create_user(test_db, 2, "bob")

    entries = [{"id": "entry", "title": "Lore", "content": "same lore", "keys": ["same"]}]
    first = await client.post(
        "/api/worldbooks",
        headers=_auth_headers(1),
        json={"name": "Lore A", "description": "a", "entries": entries, "allow_relay": True},
    )
    second = await client.post(
        "/api/worldbooks",
        headers=_auth_headers(2),
        json={"name": "Lore B", "description": "b", "entries": entries, "allow_relay": False},
    )

    assert first.status_code == 200
    assert second.status_code == 200

    blobs = await test_db.execute_fetchall("SELECT kind, ref_count FROM content_blobs")
    assert len(blobs) == 1
    assert blobs[0]["kind"] == "world_book_entries"
    assert blobs[0]["ref_count"] == 2

    books = await test_db.execute_fetchall("SELECT user_id, name, allow_relay, blob_id FROM world_books ORDER BY user_id")
    assert [row["name"] for row in books] == ["Lore A", "Lore B"]
    assert [bool(row["allow_relay"]) for row in books] == [True, False]
    assert books[0]["blob_id"] == books[1]["blob_id"]
