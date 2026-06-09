from pydantic_settings import BaseSettings
from pydantic import model_validator
from pathlib import Path
import logging

logger = logging.getLogger("uvicorn.error")


class Settings(BaseSettings):
    app_name: str = "AI Group Roleplays"
    database_url: str = "sqlite+aiosqlite:///./data/chat.db"
    database_path: str = "data/chat.db"
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 15
    jwt_refresh_expire_days: int = 7
    admin_master_key: str = ""  # Set via env var for encrypting recovery keys
    providers_config: str = "config/providers.json"
    first_admin_token: str = ""  # One-time setup token, generated on first run

    class Config:
        env_file = ".env"

    @model_validator(mode="after")
    def validate_secret_key(self):
        if self.secret_key in ("", "change-me-in-production"):
            logger.critical(
                "⚠️  SECRET_KEY is insecure! Set a strong random value in .env. "
                "Generate one: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return self


settings = Settings()
