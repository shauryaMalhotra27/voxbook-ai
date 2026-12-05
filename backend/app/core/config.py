from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration settings for VoxBook AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VoxBook AI"
    app_env: str = "development"
    port: int = 8005
    frontend_url: str = "http://localhost:3005"

    database_url: str = "sqlite+aiosqlite:///./data/voxbook.db"
    jwt_secret: str = "voxbook-dev-secret-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 7

    gemini_api_key: str = ""
    gemini_live_model: str = "gemini-3.8-live"
    gemini_text_model: str = "gemini-3.5-flash-lite"
    google_calendar_credentials_json: str = ""

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def has_live_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
