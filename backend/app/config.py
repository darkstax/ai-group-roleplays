from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    app_name: str = "AI Group Roleplays"
    database_url: str = "sqlite+aiosqlite:///./data/chat.db"
    database_path: str = "data/chat.db"
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    admin_master_key: str = ""  # Set via env var for encrypting recovery keys
    providers_config: str = "config/providers.json"
    first_admin_token: str = ""  # One-time setup token, generated on first run

    class Config:
        env_file = ".env"


settings = Settings()
