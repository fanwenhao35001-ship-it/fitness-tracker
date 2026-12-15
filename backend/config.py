import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_DATA_DIR = Path(os.getenv("FITNESS_PUBLIC_DATA_DIR", "data")).resolve()


class Settings(BaseSettings):
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    ai_model_name: str = "gpt-4.1-mini"
    ai_vision_model_name: str = "gpt-4.1-mini"
    ai_timeout_seconds: int = 45
    database_url: str = f"sqlite:///{(DEFAULT_DATA_DIR / 'app.sqlite3').as_posix()}"

    model_config = SettingsConfigDict(
        env_prefix="FITNESS_PUBLIC_", env_file=(".env.local", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
