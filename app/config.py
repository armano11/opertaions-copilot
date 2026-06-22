"""
Centralised application configuration.

Uses pydantic-settings to load and validate environment variables
from a .env file.  A module-level `settings` singleton is exported
so every other module can simply do:

    from app.config import settings
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed configuration for the Operations Copilot backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── NVIDIA NIM / Llama ────────────────────────────────────────────
    NVIDIA_API_KEY: str
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL_NAME: str = "meta/llama-3.1-8b-instruct"


# Module-level singleton – import this everywhere.
settings = Settings()
