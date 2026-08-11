import json

import pytest

from app.crypto import create_jwt
from app.routers import relay as relay_router


def _auth_headers(user_id: int = 1) -> dict[str, str]:
    token = create_jwt({"sub": str(user_id), "role": "user", "auth_level": "normal", "auth_method": "password"})
    return {"Authorization": f"Bearer {token}"}


async def _seed_room_assets(db, *, allow_relay: int) -> tuple[int, int, int]:
    await db.execute(
        "INSERT INTO users (id, username, password_hash, encrypted_blob, salt, iv, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, "alice", "hash", "blob", "salt", "iv", "user"),
    )
    char = await db.execute(
        """
        INSERT INTO characters (user_id, name, card_text, model, temperature, avatar_url, allow_relay)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (1, "Alice", "Secret character card", "", 0.7, "", allow_relay),
    )
    wb = await db.execute(
        """
        INSERT INTO world_books (user_id, name, description, entries_json, allow_relay)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            1,
            "Lore",
            "",
            json.dumps(
                [
                    {
                        "id": "entry-1",
                        "title": "Secret lore",
                        "content": "Hidden world book text",
                        "keys": ["trigger"],
                        "enabled": True,
                        "is_constant": True,
                    }
                ]
            ),
            allow_relay,
        ),
    )
    room = await db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, ?, ?, ?)",
        (1, "Room", "encrypted", "iv"),
    )
    await db.commit()
    return room.lastrowid, char.lastrowid, wb.lastrowid


@pytest.mark.asyncio
async def test_relay_skips_library_assets_without_relay_permission(client, test_db, monkeypatch):
    room_id, char_id, wb_id = await _seed_room_assets(test_db, allow_relay=0)
    captured = {}

    async def fake_execute_relay(config, history, api_key, base_url, on_token, on_turn_done, on_error):
        captured["config"] = config
        return []

    monkeypatch.setattr(relay_router, "execute_relay", fake_execute_relay)

    response = await client.post(
        f"/api/rooms/{room_id}/relay",
        headers={**_auth_headers(), "X-Api-Key": "sk-test"},
        json={
            "config": {"character_ids": [char_id], "world_book_ids": [wb_id], "relay_order": [char_id]},
            "history": [{"role": "user", "speaker": "用户", "content": "trigger"}],
            "base_url": "https://93.184.216.34/v1",
        },
    )

    assert response.status_code == 200
    assert captured["config"]["character_cards"] == {}
    assert captured["config"]["matched_worldbook"] == []


@pytest.mark.asyncio
async def test_relay_loads_library_assets_with_relay_permission(client, test_db, monkeypatch):
    room_id, char_id, wb_id = await _seed_room_assets(test_db, allow_relay=1)
    captured = {}

    async def fake_execute_relay(config, history, api_key, base_url, on_token, on_turn_done, on_error):
        captured["config"] = config
        return []

    monkeypatch.setattr(relay_router, "execute_relay", fake_execute_relay)

    response = await client.post(
        f"/api/rooms/{room_id}/relay",
        headers={**_auth_headers(), "X-Api-Key": "sk-test"},
        json={
            "config": {"character_ids": [char_id], "world_book_ids": [wb_id], "relay_order": [char_id]},
            "history": [{"role": "user", "speaker": "用户", "content": "trigger"}],
            "base_url": "https://93.184.216.34/v1",
        },
    )

    assert response.status_code == 200
    assert str(char_id) in captured["config"]["character_cards"]
    assert captured["config"]["character_cards"][str(char_id)]["card_text"] == "Secret character card"
    assert any(entry["content"] == "Hidden world book text" for entry in captured["config"]["matched_worldbook"])
