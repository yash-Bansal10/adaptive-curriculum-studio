import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Adaptive Curriculum Studio API"
    database_url: str = "sqlite+aiosqlite:///./storage/app.db"
    chroma_path: str = "./storage/chroma"
    videos_dir: str = "./assets/videos"

    jwt_secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    gemini_api_key: str = ""
    groq_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_model: str = "llama-3.3-70b-versatile"

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    max_upload_bytes: int = 10 * 1024 * 1024

    @property
    def videos_path(self) -> Path:
        return Path(self.videos_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()
