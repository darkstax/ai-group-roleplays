import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from app.config import Settings, settings
from app.rate_limiter import RateLimiter


def _request(client_host: str, forwarded_for: str | None = None) -> Request:
    headers = []
    if forwarded_for is not None:
        headers.append((b"x-forwarded-for", forwarded_for.encode("ascii")))
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": headers,
        "client": (client_host, 12345),
        "scheme": "http",
        "server": ("testserver", 80),
    }
    return Request(scope)


def test_settings_parse_trusted_proxy_ips_from_csv():
    parsed = Settings(
        trusted_proxy_ips="127.0.0.1, 10.0.0.0/8",
        secret_key="dev-secret",
    )

    assert parsed.trusted_proxy_ips == ["127.0.0.1", "10.0.0.0/8"]


def test_settings_reject_invalid_trusted_proxy_ip():
    with pytest.raises(ValidationError):
        Settings(trusted_proxy_ips=["not-a-network"], secret_key="dev-secret")


@pytest.mark.asyncio
async def test_rate_limiter_ignores_spoofed_xff_by_default(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_ips", [])
    limiter = RateLimiter(times=1, window_seconds=60)

    await limiter._check(_request("198.51.100.10", "1.1.1.1"))

    with pytest.raises(HTTPException) as exc:
        await limiter._check(_request("198.51.100.10", "2.2.2.2"))

    assert exc.value.status_code == 429
    assert list(limiter._hits) == ["198.51.100.10"]


@pytest.mark.asyncio
async def test_rate_limiter_uses_xff_for_trusted_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_ips", ["198.51.100.0/24"])
    limiter = RateLimiter(times=1, window_seconds=60)

    await limiter._check(_request("198.51.100.10", "1.1.1.1"))
    await limiter._check(_request("198.51.100.10", "2.2.2.2"))

    assert sorted(limiter._hits) == ["1.1.1.1", "2.2.2.2"]
