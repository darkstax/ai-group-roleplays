import pytest

from app.crypto import create_jwt
from app.routers import relay as relay_router


@pytest.mark.asyncio
async def test_unexpected_relay_failure_emits_terminal_error_event(
    client,
    test_db,
    monkeypatch,
):
    user = await test_db.execute(
        """
        INSERT INTO users (username, password_hash, encrypted_blob, salt, iv)
        VALUES ('relay-user', 'hash', '{}', 'salt', 'iv')
        """
    )
    room = await test_db.execute(
        "INSERT INTO rooms (user_id, name, encrypted_config, config_iv) VALUES (?, 'room', 'config', 'iv')",
        (user.lastrowid,),
    )
    await test_db.commit()
    token = create_jwt({"sub": str(user.lastrowid), "role": "user", "auth_level": "normal"})

    async def fail_relay(*_args, **_kwargs):
        raise RuntimeError("provider exploded")

    monkeypatch.setattr(relay_router, "execute_relay", fail_relay)
    monkeypatch.setattr(relay_router, "_check_ssrf", lambda _url: None)

    response = await client.post(
        f"/api/rooms/{room.lastrowid}/relay",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Api-Key": "request-scoped-key",
        },
        json={
            "config": {"model": "test-model"},
            "history": [],
            "base_url": "https://provider.example",
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: error" in response.text
    assert "接力服务异常，请稍后重试" in response.text
    assert "provider exploded" not in response.text
    assert "event: round_done" not in response.text
