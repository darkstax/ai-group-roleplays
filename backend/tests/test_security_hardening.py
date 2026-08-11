import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.mark.asyncio
async def test_debug_router_disabled_by_default(client):
    response = await client.get("/api/debug/data/state")

    assert response.status_code == 404


def test_production_rejects_default_secret_key():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="change-me-in-production",
            admin_master_key="admin-master",
            first_admin_token="setup-token",
        )


def test_production_requires_admin_master_key():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="not-the-default-secret",
            admin_master_key="",
            first_admin_token="setup-token",
        )


def test_production_rejects_debug_api():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="not-the-default-secret",
            admin_master_key="admin-master",
            first_admin_token="setup-token",
            enable_debug_api=True,
        )


def test_production_requires_public_webauthn_settings():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="not-the-default-secret",
            admin_master_key="admin-master",
            first_admin_token="setup-token",
        )


def test_fixed_webauthn_settings_override_request_headers():
    class Request:
        class Url:
            scheme = "http"

        url = Url()
        headers = {
            "host": "attacker.example",
            "x-forwarded-host": "evil.example",
            "x-forwarded-proto": "http",
        }

    app_settings = Settings(
        public_origin="https://chat.example.com",
        webauthn_rp_id="chat.example.com",
    )

    assert app_settings.get_public_origin(Request()) == "https://chat.example.com"
    assert app_settings.get_webauthn_rp_id(Request()) == "chat.example.com"
