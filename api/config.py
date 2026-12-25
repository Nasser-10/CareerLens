from __future__ import annotations

import os
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="CareerLens AI API")
    app_env: str = Field(default="development")
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000)

    # Shared secret between Flask BFF and FastAPI core API.
    # If set, every /api/v1/* request (except /health) must supply X-API-Key.
    internal_api_key: str = Field(default="")

    # Strict comma-separated CORS allowlist (never '*' in production)
    cors_origins: str = Field(
        default="http://127.0.0.1:5000,http://localhost:5000"
    )

    # Upload & payload protection
    max_upload_bytes: int = Field(default=5 * 1024 * 1024)  # 5 MB
    max_raw_text_chars: int = Field(default=60_000)

    # Rate limits (requests per minute per client IP)
    rate_limit_default_rpm: int = Field(default=120)
    rate_limit_upload_rpm: int = Field(default=20)
    rate_limit_jobs_rpm: int = Field(default=15)
    rate_limit_assistant_rpm: int = Field(default=40)

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
