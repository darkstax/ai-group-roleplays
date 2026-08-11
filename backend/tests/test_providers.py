import json
import socket

import pytest

from app.crypto import create_jwt
from app.routers import providers


def _auth_headers(user_id: int = 1) -> dict[str, str]:
    token = create_jwt({"sub": str(user_id), "role": "user", "auth_level": "normal", "auth_method": "password"})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_fetch_models_requires_auth(client):
    resp = await client.post(
        "/api/providers/models",
        json={"base_url": "https://api.openai.com/v1", "api_key": "sk-test"},
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_fetch_models_rejects_private_targets(client, test_db):
    await test_db.execute(
        "INSERT INTO users (id, username, password_hash, encrypted_blob, salt, iv, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, "alice", "hash", "blob", "salt", "iv", "user"),
    )
    await test_db.commit()

    resp = await client.post(
        "/api/providers/models",
        headers=_auth_headers(),
        json={"base_url": "http://127.0.0.1:8000/v1", "api_key": "sk-test"},
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Requests to internal/private addresses are not allowed"


@pytest.mark.asyncio
async def test_fetch_models_allows_public_https_and_filters_chat_models(client, test_db, monkeypatch, tmp_path):
    await test_db.execute(
        "INSERT INTO users (id, username, password_hash, encrypted_blob, salt, iv, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (1, "alice", "hash", "blob", "salt", "iv", "user"),
    )
    await test_db.commit()

    providers_path = tmp_path / "providers.json"
    providers_path.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "id": "openai-like",
                        "base_url": "https://api.example.com/v1",
                        "models": [],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(providers.settings, "providers_config", str(providers_path))

    requested = {}

    def fake_getaddrinfo(host, port, type=0, proto=0, flags=0):
        requested["host"] = host
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port or 443))]

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "data": [
                    {"id": "gpt-4o-mini"},
                    {"id": "text-embedding-3-small"},
                    {"id": "whisper-1"},
                ]
            }

    class FakeAsyncClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, headers):
            requested["url"] = url
            requested["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr(providers.socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(providers.httpx, "AsyncClient", FakeAsyncClient)

    resp = await client.post(
        "/api/providers/models",
        headers=_auth_headers(),
        json={"base_url": "https://api.example.com/v1", "api_key": "sk-test"},
    )

    assert resp.status_code == 200
    assert resp.json() == {"models": ["gpt-4o-mini"], "cached_provider_id": "openai-like"}
    assert requested["host"] == "api.example.com"
    assert requested["url"] == "https://api.example.com/v1/models"
    assert requested["headers"]["Authorization"] == "Bearer sk-test"


@pytest.mark.asyncio
async def test_list_providers_serves_configured_file(client, monkeypatch, tmp_path):
    providers_path = tmp_path / "providers.json"
    providers_path.write_text(
        json.dumps(
            {
                "providers": [
                    {
                        "id": "custom",
                        "name": "Custom",
                        "base_url": "https://api.custom.example/v1",
                        "models": ["custom-chat"],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(providers.settings, "providers_config", str(providers_path))

    resp = await client.get("/api/providers")

    assert resp.status_code == 200
    assert resp.json() == {
        "providers": [
            {
                "id": "custom",
                "name": "Custom",
                "base_url": "https://api.custom.example/v1",
                "models": ["custom-chat"],
            }
        ]
    }
