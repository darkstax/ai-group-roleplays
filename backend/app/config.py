import ipaddress
import logging
from urllib.parse import urlparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("uvicorn.error")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "AI Group Roleplays"
    environment: str = "development"
    app_env: str = ""
    database_url: str = "sqlite+aiosqlite:///./data/chat.db"
    database_path: str = "data/chat.db"
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 15
    jwt_refresh_expire_days: int = 7
    admin_master_key: str = ""  # Set via env var for encrypting recovery keys
    providers_config: str = "config/providers.json"
    first_admin_token: str = ""  # One-time setup token, generated on first run
    enable_debug_api: bool = False
    enable_frontend_deploy_api: bool = False
    frontend_dist: str = ""
    trusted_proxy_ips: list[str] = []
    public_origin: str = ""
    webauthn_rp_id: str = ""

    @property
    def is_production(self) -> bool:
        return (self.app_env or self.environment).strip().lower() in {"prod", "production"}

    def get_public_origin(self, request) -> str:
        if self.public_origin:
            return self.public_origin.rstrip("/")
        proto = request.headers.get("x-forwarded-proto", request.url.scheme)
        host = request.headers.get("x-forwarded-host", request.headers.get("host", "localhost"))
        return f"{proto}://{host}"

    def get_webauthn_rp_id(self, request) -> str:
        if self.webauthn_rp_id:
            return self.webauthn_rp_id
        return request.headers.get("host", "localhost").split(":")[0]

    @field_validator("trusted_proxy_ips", mode="before")
    @classmethod
    def parse_trusted_proxy_ips(cls, value):
        if value in (None, ""):
            return []
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return []
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]
        raise TypeError("TRUSTED_PROXY_IPS must be a list of IPs/CIDRs or a comma-separated string")

    @model_validator(mode="after")
    def validate_secret_key(self):
        if self.secret_key in ("", "change-me-in-production"):
            message = (
                "SECRET_KEY is insecure. Set a strong random value in .env. "
                "Generate one: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
            if self.is_production:
                raise ValueError(message)
            logger.critical(message)
        if self.is_production and not self.admin_master_key:
            raise ValueError("ADMIN_MASTER_KEY must be configured in production")
        if self.is_production and self.enable_debug_api:
            raise ValueError("ENABLE_DEBUG_API cannot be enabled in production")
        if self.public_origin:
            parsed = urlparse(self.public_origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path not in {"", "/"}:
                raise ValueError("PUBLIC_ORIGIN must be a valid origin like https://chat.example.com")
        if self.webauthn_rp_id and any(ch in self.webauthn_rp_id for ch in (":", "/", " ")):
            raise ValueError("WEBAUTHN_RP_ID must be a hostname without scheme, port, or path")
        if self.is_production and not self.public_origin:
            raise ValueError("PUBLIC_ORIGIN must be configured in production")
        if self.is_production and not self.webauthn_rp_id:
            raise ValueError("WEBAUTHN_RP_ID must be configured in production")
        for proxy in self.trusted_proxy_ips:
            try:
                ipaddress.ip_network(proxy, strict=False)
            except ValueError as exc:
                raise ValueError(f"Invalid TRUSTED_PROXY_IPS entry: {proxy}") from exc
        return self


settings = Settings()
